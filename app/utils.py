import io
import json
import math
import re
import secrets
import unicodedata
from datetime import datetime, timedelta, timezone
from html import unescape

import bleach
from flask import request, session, url_for
from markupsafe import Markup
from PIL import Image, ImageOps

BAKU_TZ = timezone(timedelta(hours=4))
MONTHS_AZ = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun',
             'iyul', 'avqust', 'sentyabr', 'oktyabr', 'noyabr', 'dekabr']

AZ_TRANSLIT = str.maketrans({
    'ə': 'e', 'Ə': 'e', 'ı': 'i', 'I': 'i', 'İ': 'i', 'ş': 's', 'Ş': 's',
    'ç': 'c', 'Ç': 'c', 'ğ': 'g', 'Ğ': 'g', 'ö': 'o', 'Ö': 'o', 'ü': 'u', 'Ü': 'u',
})

IMAGE_FORMATS = {'JPEG', 'PNG', 'WEBP', 'GIF'}
MAX_IMAGE_SIDE = 1800

# Xəbər mətni üçün icazə verilən HTML (XSS-ə qarşı)
ALLOWED_TAGS = ['p', 'br', 'strong', 'b', 'em', 'i', 'u', 's', 'h2', 'h3', 'h4',
                'ul', 'ol', 'li', 'a', 'img', 'blockquote', 'figure', 'figcaption',
                'hr', 'span']
ALLOWED_ATTRS = {
    'a': ['href', 'title', 'target', 'rel'],
    'img': ['src', 'alt', 'width', 'height'],
    '*': ['class'],
}
ALLOWED_PROTOCOLS = ['http', 'https', 'mailto']


# ---------- slug ----------

def make_slug(text, fallback='xeber'):
    text = (text or '').translate(AZ_TRANSLIT)
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    slug = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:80].rstrip('-')
    return slug or f'{fallback}-{secrets.token_hex(3)}'


def unique_slug(model, base, exclude_id=None):
    slug, n = base, 2
    while True:
        query = model.query.filter(model.slug == slug)
        if exclude_id:
            query = query.filter(model.id != exclude_id)
        if query.first() is None:
            return slug
        slug = f'{base}-{n}'
        n += 1


# ---------- şəkil ----------

def process_image(file_storage):
    """Şəkli yoxlayır, ölçüsünü kiçildir və WEBP-ə çevirir."""
    raw = file_storage.read()
    if not raw:
        raise ValueError('Fayl boşdur.')
    try:
        img = Image.open(io.BytesIO(raw))
        fmt = img.format
        img.load()
    except Exception as exc:
        raise ValueError('Şəkil faylı düzgün deyil.') from exc

    if fmt not in IMAGE_FORMATS:
        raise ValueError('Yalnız JPG, PNG, WEBP və GIF formatları qəbul olunur.')

    img = ImageOps.exif_transpose(img)
    has_alpha = img.mode in ('RGBA', 'LA') or 'transparency' in img.info
    img = img.convert('RGBA' if has_alpha else 'RGB')
    img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)

    out = io.BytesIO()
    img.save(out, format='WEBP', quality=82, method=4)
    return {
        'data': out.getvalue(),
        'mimetype': 'image/webp',
        'width': img.width,
        'height': img.height,
    }


# ---------- mətn / HTML ----------

_DANGEROUS_BLOCK = re.compile(r'<(script|style|iframe|object|embed)\b.*?</\1\s*>', re.I | re.S)


def clean_html(html):
    # Təhlükəli blokları məzmunu ilə birlikdə sil (bleach yalnız teqi silir, mətni saxlayır)
    html = _DANGEROUS_BLOCK.sub('', html or '')
    return bleach.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS,
                        protocols=ALLOWED_PROTOCOLS, strip=True)


def html_to_text(html):
    text = bleach.clean(html or '', tags=[], attributes={}, strip=True)
    return re.sub(r'\s+', ' ', unescape(text)).strip()


def make_excerpt(html, limit=170):
    text = html_to_text(html)
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(' ', 1)[0]
    return cut.rstrip(' ,;:') + '…'


def valid_color(value, default='#0b5394'):
    value = (value or '').strip()
    return value if re.fullmatch(r'#[0-9a-fA-F]{6}', value) else default


def json_ld(data):
    """JSON-LD üçün təhlükəsiz serializasiya (</script> injection-a qarşı)."""
    return Markup(json.dumps(data, ensure_ascii=False).replace('</', '<\\/'))


# ---------- tarix ----------

def to_baku(dt):
    return dt.replace(tzinfo=timezone.utc).astimezone(BAKU_TZ)


def az_date(dt):
    if not dt:
        return ''
    local = to_baku(dt)
    return f'{local.day} {MONTHS_AZ[local.month - 1]} {local.year}'


def iso_utc(dt):
    return dt.replace(tzinfo=timezone.utc).isoformat() if dt else ''


def baku_input_to_utc(value):
    local = datetime.strptime(value, '%Y-%m-%dT%H:%M').replace(tzinfo=BAKU_TZ)
    return local.astimezone(timezone.utc).replace(tzinfo=None)


def utc_to_baku_input(dt):
    return to_baku(dt).strftime('%Y-%m-%dT%H:%M')


# ---------- logo ----------

def logo_path(site):
    try:
        if site.get('logo_id'):
            return url_for('public.media', media_id=int(site['logo_id']))
    except (ValueError, TypeError):
        pass
    return url_for('static', filename='img/logo.svg')


# ---------- CSRF ----------

def csrf_token():
    token = session.get('_csrf')
    if not token:
        token = secrets.token_urlsafe(32)
        session['_csrf'] = token
    return token


def check_csrf():
    sent = request.form.get('csrf_token') or request.headers.get('X-CSRFToken', '')
    expected = session.get('_csrf', '')
    return bool(sent and expected and secrets.compare_digest(sent, expected))


# ---------- səhifələmə ----------

class Pager:
    def __init__(self, query, page, per_page):
        self.total = query.order_by(None).count()
        self.pages = max(1, math.ceil(self.total / per_page))
        self.page = min(max(page or 1, 1), self.pages)
        self.has_prev = self.page > 1
        self.has_next = self.page < self.pages
        self.items = query.offset((self.page - 1) * per_page).limit(per_page).all()


def register_helpers(app):
    env = app.jinja_env
    env.filters['az_date'] = az_date
    env.filters['iso'] = iso_utc
    env.globals['csrf_token'] = csrf_token
