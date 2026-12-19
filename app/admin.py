from functools import wraps

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from .models import (AdminUser, Article, Category, Media, db, get_site_settings,
                     set_setting, utcnow)
from .utils import (Pager, baku_input_to_utc, check_csrf, clean_html, html_to_text,
                    make_excerpt, make_slug, process_image, unique_slug,
                    utc_to_baku_input, valid_color)

bp = Blueprint('admin', __name__, url_prefix='/admin')

TEXT_SETTINGS = ['site_name', 'site_tagline', 'site_description', 'footer_text',
                 'contact_email', 'google_verification', 'ga_id']
URL_SETTINGS = ['facebook_url', 'youtube_url', 'instagram_url', 'telegram_url']


@bp.before_request
def _csrf_guard():
    if request.method == 'POST' and not check_csrf():
        abort(400, description='Sessiya müddəti bitib. Səhifəni yeniləyib yenidən cəhd edin.')


@bp.after_request
def _no_cache(resp):
    resp.headers['Cache-Control'] = 'no-store'
    return resp


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get('admin_id'):
            flash('Zəhmət olmasa daxil olun.', 'warning')
            return redirect(url_for('admin.login', next=request.path))
        return view(*args, **kwargs)
    return wrapper


# ---------- giriş / çıxış ----------

@bp.route('/giris', methods=['GET', 'POST'])
def login():
    if session.get('admin_id'):
        return redirect(url_for('admin.dashboard'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        user = AdminUser.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, request.form.get('password', '')):
            session.clear()
            session['admin_id'] = user.id
            nxt = request.args.get('next', '')
            return redirect(nxt if nxt.startswith('/admin') else url_for('admin.dashboard'))
        flash('İstifadəçi adı və ya parol yanlışdır.', 'danger')
    return render_template('admin/login.html')


@bp.route('/cixis', methods=['POST'])
def logout():
    session.clear()
    flash('Hesabdan çıxış etdiniz.', 'success')
    return redirect(url_for('admin.login'))


# ---------- panel ----------

@bp.route('/')
@login_required
def dashboard():
    stats = {
        'articles': Article.query.count(),
        'published': Article.query.filter_by(status='published').count(),
        'drafts': Article.query.filter_by(status='draft').count(),
        'categories': Category.query.filter_by(is_active=True).count(),
        'views': db.session.query(func.coalesce(func.sum(Article.views), 0)).scalar(),
        'media': Media.query.count(),
    }
    latest = Article.query.order_by(Article.updated_at.desc()).limit(6).all()
    top = Article.query.order_by(Article.views.desc()).limit(5).all()
    return render_template('admin/dashboard.html', stats=stats, latest=latest, top=top)


# ---------- xəbərlər ----------

@bp.route('/xeberler')
@login_required
def articles():
    query = Article.query
    status = request.args.get('status', '')
    category_id = request.args.get('kateqoriya', type=int)
    search = request.args.get('q', '').strip()[:100]

    if status in ('draft', 'published'):
        query = query.filter(Article.status == status)
    if category_id:
        query = query.filter(Article.category_id == category_id)
    if search:
        query = query.filter(Article.title.ilike(f'%{search}%'))

    pager = Pager(query.order_by(Article.updated_at.desc()),
                  request.args.get('page', 1, type=int),
                  current_app.config['ADMIN_PER_PAGE'])
    categories = Category.query.order_by(Category.sort_order, Category.name).all()
    return render_template('admin/articles.html', pager=pager, categories=categories,
                           status=status, category_id=category_id, search=search)


def _values_from_article(article):
    if article is None:
        return {'title': '', 'slug': '', 'excerpt': '', 'body': '', 'cover_alt': '',
                'seo_title': '', 'seo_description': '', 'status': 'draft',
                'category_id': None, 'is_featured': False, 'published_at': ''}
    return {
        'title': article.title,
        'slug': article.slug,
        'excerpt': article.excerpt,
        'body': article.body,
        'cover_alt': article.cover_alt,
        'seo_title': article.seo_title,
        'seo_description': article.seo_description,
        'status': article.status,
        'category_id': article.category_id,
        'is_featured': article.is_featured,
        'published_at': utc_to_baku_input(article.published_at),
    }


def _save_article(article):
    categories = Category.query.order_by(Category.sort_order, Category.name).all()
    if request.method == 'GET':
        return render_template('admin/article_form.html', article=article,
                               categories=categories, v=_values_from_article(article))

    form = request.form
    errors = []
    title = form.get('title', '').strip()[:255]
    category = db.session.get(Category, form.get('category_id', 0, type=int))
    body = clean_html(form.get('body', ''))
    status = form.get('status') if form.get('status') in ('draft', 'published') else 'draft'

    raw_date = form.get('published_at', '').strip()
    published_at = utcnow()
    if raw_date:
        try:
            published_at = baku_input_to_utc(raw_date)
        except ValueError:
            errors.append('Tarix formatı düzgün deyil.')

    if not title:
        errors.append('Başlıq mütləqdir.')
    if category is None:
        errors.append('Kateqoriya seçin.')
    if not html_to_text(body):
        errors.append('Xəbərin mətni boş ola bilməz.')

    new_cover = None
    cover_file = request.files.get('cover')
    if cover_file and cover_file.filename:
        try:
            new_cover = Media(filename=secure_filename(cover_file.filename)[:255],
                              **process_image(cover_file))
        except ValueError as exc:
            errors.append(str(exc))

    if errors:
        for msg in errors:
            flash(msg, 'danger')
        v = {
            'title': title, 'slug': form.get('slug', '').strip(),
            'excerpt': form.get('excerpt', '').strip(), 'body': body,
            'cover_alt': form.get('cover_alt', '').strip(),
            'seo_title': form.get('seo_title', '').strip(),
            'seo_description': form.get('seo_description', '').strip(),
            'status': status, 'category_id': category.id if category else None,
            'is_featured': bool(form.get('is_featured')), 'published_at': raw_date,
        }
        return render_template('admin/article_form.html', article=article,
                               categories=categories, v=v)

    # Slug yalnız yeni xəbərdə və ya istifadəçi slug-u dəyişəndə yenilənir
    slug = unique_slug(Article, make_slug(form.get('slug', '').strip() or title),
                       exclude_id=article.id if article else None)

    if article is None:
        article = Article()
        db.session.add(article)

    article.title = title
    article.slug = slug
    article.category = category
    article.excerpt = (form.get('excerpt', '').strip() or make_excerpt(body))[:500]
    article.body = body
    article.status = status
    article.is_featured = bool(form.get('is_featured')) and status == 'published'
    article.published_at = published_at
    article.cover_alt = form.get('cover_alt', '').strip()[:255]
    article.seo_title = form.get('seo_title', '').strip()[:255]
    article.seo_description = form.get('seo_description', '').strip()[:320]
    article.updated_at = utcnow()

    old_cover = article.cover
    if new_cover is not None:
        db.session.add(new_cover)
        article.cover = new_cover
        if old_cover is not None:
            db.session.delete(old_cover)
    elif form.get('remove_cover') and old_cover is not None:
        article.cover = None
        db.session.delete(old_cover)

    db.session.add(article)
    db.session.flush()

    # Ana səhifədə yalnız bir əsas (hero) xəbər olsun
    if article.is_featured:
        (Article.query
         .filter(Article.is_featured.is_(True), Article.id != article.id)
         .update({Article.is_featured: False}, synchronize_session=False))

    db.session.commit()
    flash('Xəbər yadda saxlanıldı.', 'success')
    return redirect(url_for('admin.articles'))


@bp.route('/xeberler/yeni', methods=['GET', 'POST'])
@login_required
def article_new():
    return _save_article(None)


@bp.route('/xeberler/<int:article_id>/redakte', methods=['GET', 'POST'])
@login_required
def article_edit(article_id):
    return _save_article(db.get_or_404(Article, article_id))


@bp.route('/xeberler/<int:article_id>/sil', methods=['POST'])
@login_required
def article_delete(article_id):
    item = db.get_or_404(Article, article_id)
    cover = item.cover
    db.session.delete(item)
    if cover is not None:
        db.session.delete(cover)
    db.session.commit()
    flash('Xəbər silindi.', 'success')
    return redirect(url_for('admin.articles'))


@bp.route('/xeberler/<int:article_id>/onizleme')
@login_required
def article_preview(article_id):
    item = db.get_or_404(Article, article_id)
    return render_template('public/article.html', article=item, related=[],
                           preview=True, schema=None)


# ---------- kateqoriyalar ----------

@bp.route('/kateqoriyalar')
@login_required
def categories():
    items = Category.query.order_by(Category.sort_order, Category.name).all()
    return render_template('admin/categories.html', categories=items)


@bp.route('/kateqoriyalar/yeni', methods=['POST'])
@login_required
def category_create():
    name = request.form.get('name', '').strip()[:120]
    if not name:
        flash('Kateqoriya adı mütləqdir.', 'danger')
        return redirect(url_for('admin.categories'))

    category = Category(
        name=name,
        slug=unique_slug(Category, make_slug(name)),
        color=valid_color(request.form.get('color')),
        sort_order=request.form.get('sort_order', 0, type=int),
        is_active=True,
    )
    db.session.add(category)
    db.session.commit()
    flash(f'"{name}" kateqoriyası əlavə edildi.', 'success')
    return redirect(url_for('admin.categories'))


@bp.route('/kateqoriyalar/<int:cat_id>/yenile', methods=['POST'])
@login_required
def category_update(cat_id):
    category = db.get_or_404(Category, cat_id)
    name = request.form.get('name', '').strip()[:120]
    if not name:
        flash('Kateqoriya adı boş ola bilməz.', 'danger')
        return redirect(url_for('admin.categories'))

    # URL (slug) qəsdən dəyişmir ki, mövcud SEO və linklər itməsin
    category.name = name
    category.color = valid_color(request.form.get('color'), category.color)
    category.sort_order = request.form.get('sort_order', 0, type=int)
    category.is_active = bool(request.form.get('is_active'))
    db.session.commit()
    flash(f'"{name}" kateqoriyası yeniləndi.', 'success')
    return redirect(url_for('admin.categories'))


@bp.route('/kateqoriyalar/<int:cat_id>/sil', methods=['POST'])
@login_required
def category_delete(cat_id):
    category = db.get_or_404(Category, cat_id)
    count = category.articles.count()
    if count:
        flash(f'Bu kateqoriyada {count} xəbər var. Əvvəlcə xəbərləri başqa kateqoriyaya köçürün.',
              'danger')
    else:
        db.session.delete(category)
        db.session.commit()
        flash('Kateqoriya silindi.', 'success')
    return redirect(url_for('admin.categories'))


# ---------- şəkil yükləmə (redaktor üçün) ----------

@bp.route('/yukle', methods=['POST'])
@login_required
def upload():
    file = request.files.get('file')
    if file is None or not file.filename:
        return jsonify(error='Fayl seçilməyib.'), 400
    try:
        info = process_image(file)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    media = Media(filename=secure_filename(file.filename)[:255], **info)
    db.session.add(media)
    db.session.commit()
    return jsonify(id=media.id, url=url_for('public.media', media_id=media.id),
                   width=media.width, height=media.height)


# ---------- tənzimləmələr ----------

@bp.route('/tenzimlemeler', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        for key in TEXT_SETTINGS:
            set_setting(key, request.form.get(key, '').strip()[:500])
        for key in URL_SETTINGS:
            value = request.form.get(key, '').strip()[:500]
            set_setting(key, value if value.startswith(('http://', 'https://')) else '')

        if request.form.get('remove_logo'):
            set_setting('logo_id', '')

        logo = request.files.get('logo')
        if logo and logo.filename:
            try:
                media = Media(filename=secure_filename(logo.filename)[:255], **process_image(logo))
                db.session.add(media)
                db.session.flush()
                set_setting('logo_id', str(media.id))
            except ValueError as exc:
                flash(str(exc), 'danger')

        db.session.commit()
        flash('Tənzimləmələr yadda saxlanıldı.', 'success')
        return redirect(url_for('admin.settings'))

    return render_template('admin/settings.html', site=get_site_settings())


@bp.route('/parol', methods=['POST'])
@login_required
def change_password():
    user = db.session.get(AdminUser, session['admin_id'])
    current = request.form.get('current_password', '')
    new = request.form.get('new_password', '')
    if user is None or not check_password_hash(user.password_hash, current):
        flash('Cari parol yanlışdır.', 'danger')
    elif len(new) < 8:
        flash('Yeni parol ən azı 8 simvol olmalıdır.', 'danger')
    else:
        user.password_hash = generate_password_hash(new)
        db.session.commit()
        flash('Parol uğurla dəyişdirildi.', 'success')
    return redirect(url_for('admin.settings'))
