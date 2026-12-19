import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _database_url():
    url = os.environ.get('DATABASE_URL', '').strip()
    if url.startswith('postgres://'):
        # Render bəzən köhnə formatı verir, SQLAlchemy 'postgresql://' tələb edir
        url = 'postgresql://' + url[len('postgres://'):]
    if not url:
        # Lokal inkişaf üçün SQLite
        url = 'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'musteqil.db')
    return url


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-only-change-me')
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}

    # Yükləmə limiti (10 MB)
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    # Saytın tam ünvanı — canonical, sitemap, RSS üçün vacibdir
    SITE_URL = os.environ.get('SITE_URL', 'https://musteqil.tv').rstrip('/')

    # İlk admin hesabı (yalnız ilk işə salınmada yaradılır)
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '')

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = bool(os.environ.get('RENDER'))  # Render-də HTTPS var

    PER_PAGE = 9
    ADMIN_PER_PAGE = 20
