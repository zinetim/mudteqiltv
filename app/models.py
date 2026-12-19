from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from .utils import make_slug

db = SQLAlchemy()

DEFAULT_SETTINGS = {
    'site_name': 'Müstəqil TV',
    'site_tagline': 'Müstəqil media, dəqiq xəbərlər',
    'site_description': ('Müstəqil TV — son xəbərlər, təhlillər və reportajlar: '
                         'siyasət, iqtisadiyyat, cəmiyyət, mədəniyyət və idman.'),
    'footer_text': 'Bütün hüquqlar qorunur.',
    'contact_email': '',
    'facebook_url': '',
    'youtube_url': '',
    'instagram_url': '',
    'telegram_url': '',
    'google_verification': '',
    'ga_id': '',
    'logo_id': '',
}

DEFAULT_CATEGORIES = [
    ('Siyasət', '#0b5394'),
    ('İqtisadiyyat', '#2e7d32'),
    ('Cəmiyyət', '#6a1b9a'),
    ('Mədəniyyət', '#ef6c00'),
    ('İdman', '#c62828'),
    ('Dünya', '#00838f'),
    ('Texnologiya', '#455a64'),
]


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Category(db.Model):
    __tablename__ = 'categories'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False)
    color = db.Column(db.String(7), nullable=False, default='#0b5394')
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    articles = db.relationship('Article', back_populates='category', lazy='dynamic')


class Media(db.Model):
    """Şəkillər birbaşa verilənlər bazasında saxlanılır — deploy-dan sonra itmir."""
    __tablename__ = 'media'

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False, default='')
    mimetype = db.Column(db.String(60), nullable=False)
    width = db.Column(db.Integer, nullable=False, default=0)
    height = db.Column(db.Integer, nullable=False, default=0)
    data = db.Column(db.LargeBinary, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Article(db.Model):
    __tablename__ = 'articles'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    slug = db.Column(db.String(280), unique=True, nullable=False, index=True)
    excerpt = db.Column(db.String(500), nullable=False, default='')
    body = db.Column(db.Text, nullable=False, default='')
    status = db.Column(db.String(12), nullable=False, default='draft', index=True)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    views = db.Column(db.Integer, nullable=False, default=0)

    # SEO sahələri
    cover_alt = db.Column(db.String(255), nullable=False, default='')
    seo_title = db.Column(db.String(255), nullable=False, default='')
    seo_description = db.Column(db.String(320), nullable=False, default='')

    published_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False, index=True)
    cover_id = db.Column(db.Integer, db.ForeignKey('media.id'), nullable=True)

    category = db.relationship('Category', back_populates='articles')
    cover = db.relationship('Media', foreign_keys=[cover_id])

    @property
    def meta_title(self):
        return self.seo_title or self.title

    @property
    def meta_description(self):
        return self.seo_description or self.excerpt


class Setting(db.Model):
    __tablename__ = 'settings'

    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.Text, nullable=False, default='')


class AdminUser(db.Model):
    __tablename__ = 'admin_users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)


# ---------- köməkçi sorğular ----------

def live_articles():
    """Yalnız ictimai görünən xəbərlər (dərc olunmuş və vaxtı çatmış)."""
    return Article.query.filter(Article.status == 'published', Article.published_at <= utcnow())


def popular_articles(limit=5):
    return (live_articles().order_by(Article.views.desc(), Article.published_at.desc())
            .limit(limit).all())


def get_site_settings():
    rows = {s.key: s.value for s in Setting.query.all()}
    return {**DEFAULT_SETTINGS, **rows}


def set_setting(key, value):
    row = db.session.get(Setting, key)
    if row is None:
        db.session.add(Setting(key=key, value=value))
    else:
        row.value = value


def bootstrap(app):
    """İlk işə salınmada kateqoriyaları və admin hesabını yaradır."""
    try:
        if Category.query.count() == 0:
            for order, (name, color) in enumerate(DEFAULT_CATEGORIES):
                db.session.add(Category(name=name, slug=make_slug(name), color=color, sort_order=order))

        if AdminUser.query.count() == 0:
            if app.config['ADMIN_PASSWORD']:
                db.session.add(AdminUser(
                    username=app.config['ADMIN_USERNAME'],
                    password_hash=generate_password_hash(app.config['ADMIN_PASSWORD']),
                ))
            else:
                app.logger.warning('Admin hesabı yaradılmadı: ADMIN_PASSWORD təyin edilməyib.')
        db.session.commit()
    except IntegrityError:
        # Bir neçə worker eyni anda işə düşəndə yarana bilər
        db.session.rollback()
