import os
from datetime import datetime

from flask import Flask, render_template
from sqlalchemy.exc import ProgrammingError

from config import BASE_DIR, Config
from . import admin, public
from .models import Category, bootstrap, db, get_site_settings, popular_articles
from .utils import logo_path, register_helpers


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    os.makedirs(os.path.join(BASE_DIR, 'instance'), exist_ok=True)

    if app.config['SECRET_KEY'] == 'dev-only-change-me' and os.environ.get('RENDER'):
        app.logger.warning('SECRET_KEY təyin edilməyib! Render-də Environment bölməsinə əlavə edin.')

    db.init_app(app)
    register_helpers(app)
    app.jinja_env.globals['popular_articles'] = popular_articles
    app.register_blueprint(public.bp)
    app.register_blueprint(admin.bp)

    @app.context_processor
    def inject_globals():
        site = get_site_settings()
        return {
            'site': site,
            'site_logo': logo_path(site),
            'nav_categories': (Category.query.filter_by(is_active=True)
                               .order_by(Category.sort_order, Category.name).all()),
            'current_year': datetime.now().year,
        }

    with app.app_context():
        try:
            db.create_all()
        except ProgrammingError:
            # Gunicorn worker-lər eyni anda cədvəl yarada bilər — cədvəl artıq varsa, davam edirik
            db.session.rollback()
        bootstrap(app)

    @app.errorhandler(404)
    def not_found(_error):
        return render_template('public/404.html'), 404

    @app.errorhandler(413)
    def too_large(_error):
        return 'Fayl çox böyükdür (maksimum 10 MB).', 413

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
        resp.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
        resp.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        return resp

    return app
