from datetime import timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

from flask import Blueprint, Response, abort, current_app, render_template, request, url_for
from sqlalchemy import or_

from .models import Article, Category, Media, db, get_site_settings, live_articles
from .utils import Pager, iso_utc, json_ld, logo_path

bp = Blueprint('public', __name__)


def _base():
    return current_app.config['SITE_URL']


def _article_schema(article, site):
    """Google üçün NewsArticle strukturlu məlumatı (JSON-LD)."""
    base = _base()
    data = {
        '@context': 'https://schema.org',
        '@type': 'NewsArticle',
        'headline': article.meta_title[:110],
        'description': article.meta_description,
        'mainEntityOfPage': {'@type': 'WebPage',
                             '@id': base + url_for('public.article', slug=article.slug)},
        'datePublished': iso_utc(article.published_at),
        'dateModified': iso_utc(article.updated_at),
        'articleSection': article.category.name,
        'author': {'@type': 'Organization', 'name': site['site_name']},
        'publisher': {
            '@type': 'Organization',
            'name': site['site_name'],
            'logo': {'@type': 'ImageObject', 'url': base + logo_path(site)},
        },
    }
    if article.cover_id:
        data['image'] = [base + url_for('public.media', media_id=article.cover_id)]
    return json_ld(data)


@bp.route('/')
def index():
    featured = (live_articles().filter(Article.is_featured.is_(True))
                .order_by(Article.published_at.desc()).first())
    query = live_articles().order_by(Article.published_at.desc())
    if featured:
        query = query.filter(Article.id != featured.id)
    pager = Pager(query, request.args.get('page', 1, type=int), current_app.config['PER_PAGE'])
    return render_template('public/index.html', featured=featured, pager=pager)


@bp.route('/kateqoriya/<slug>')
def category(slug):
    cat = Category.query.filter_by(slug=slug, is_active=True).first_or_404()
    query = (live_articles().filter(Article.category_id == cat.id)
             .order_by(Article.published_at.desc()))
    pager = Pager(query, request.args.get('page', 1, type=int), current_app.config['PER_PAGE'])
    return render_template('public/category.html', category=cat, pager=pager)


@bp.route('/xeber/<slug>')
def article(slug):
    item = live_articles().filter(Article.slug == slug).first()
    if item is None:
        abort(404)

    Article.query.filter_by(id=item.id).update(
        {Article.views: Article.views + 1}, synchronize_session=False)
    db.session.commit()

    related = (live_articles()
               .filter(Article.category_id == item.category_id, Article.id != item.id)
               .order_by(Article.published_at.desc()).limit(3).all())
    return render_template('public/article.html', article=item, related=related,
                           preview=False, schema=_article_schema(item, get_site_settings()))


@bp.route('/axtar')
def search():
    q = request.args.get('q', '').strip()[:100]
    pager = None
    if q:
        like = f'%{q}%'
        query = (live_articles()
                 .filter(or_(Article.title.ilike(like), Article.excerpt.ilike(like)))
                 .order_by(Article.published_at.desc()))
        pager = Pager(query, request.args.get('page', 1, type=int), current_app.config['PER_PAGE'])
    return render_template('public/search.html', q=q, pager=pager)


@bp.route('/media/<int:media_id>')
def media(media_id):
    item = db.get_or_404(Media, media_id)
    resp = Response(item.data, mimetype=item.mimetype)
    resp.cache_control.public = True
    resp.cache_control.max_age = 31536000
    return resp


@bp.route('/sitemap.xml')
def sitemap():
    base = _base()
    entries = [(base + '/', None)]
    for cat in Category.query.filter_by(is_active=True).all():
        entries.append((base + url_for('public.category', slug=cat.slug), None))
    for art in live_articles().order_by(Article.published_at.desc()).all():
        entries.append((base + url_for('public.article', slug=art.slug), art.updated_at))

    items = []
    for loc, lastmod in entries:
        lastmod_xml = f'<lastmod>{lastmod.date().isoformat()}</lastmod>' if lastmod else ''
        items.append(f'<url><loc>{escape(loc)}</loc>{lastmod_xml}</url>')

    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + '\n'.join(items) + '\n</urlset>')
    return Response(xml, mimetype='application/xml')


@bp.route('/robots.txt')
def robots():
    body = (f'User-agent: *\n'
            f'Allow: /\n'
            f'Disallow: /admin/\n\n'
            f'Sitemap: {_base()}/sitemap.xml\n')
    return Response(body, mimetype='text/plain')


@bp.route('/rss.xml')
def rss():
    base = _base()
    site = get_site_settings()
    items = []
    for art in live_articles().order_by(Article.published_at.desc()).limit(30).all():
        link = base + url_for('public.article', slug=art.slug)
        pub = format_datetime(art.published_at.replace(tzinfo=timezone.utc))
        items.append(
            '<item>'
            f'<title>{escape(art.title)}</title>'
            f'<link>{escape(link)}</link>'
            f'<guid isPermaLink="true">{escape(link)}</guid>'
            f'<pubDate>{pub}</pubDate>'
            f'<category>{escape(art.category.name)}</category>'
            f'<description>{escape(art.meta_description)}</description>'
            '</item>'
        )
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<rss version="2.0"><channel>'
           f'<title>{escape(site["site_name"])}</title>'
           f'<link>{escape(base)}</link>'
           f'<description>{escape(site["site_description"])}</description>'
           + ''.join(items) +
           '</channel></rss>')
    return Response(xml, mimetype='application/rss+xml')
