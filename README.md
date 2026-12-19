# Müstəqil TV — xəbər saytı

Flask + SQLAlchemy ilə yazılmış, SEO-ya hazır xəbər portalı və tam admin paneli.

## Xüsusiyyətlər

- **Sayt:** logo, ana səhifə (əsas xəbər + xəbər siyahısı), kateqoriya səhifələri, axtarış, ən çox oxunanlar, oxşar xəbərlər, paylaşım düymələri
- **Xəbər səhifəsi:** başlıq şəkli, zəngin mətn (**qalın**, *əyri*, başlıq, siyahı, sitat, link), mətnin içində şəkillər
- **Admin panel:** giriş/çıxış, xəbər CRUD, önizləmə, dərc/qaralama, planlaşdırılmış dərc tarixi, əsas (hero) xəbər, kateqoriya idarəsi (ad, rəng, sıra, gizlətmə), logo və sayt tənzimləmələri, parol dəyişmə
- **Şəkil yükləmə:** toolbar, **Ctrl+V** ilə yapışdırma və ya sürükləmə. Şəkillər avtomatik WEBP-yə çevrilir və sıxılır. Şəkillər verilənlər bazasında saxlanılır, buna görə Render-də deploy-dan sonra itmir.
- **SEO:** unikal URL (slug), meta title/description (xəbər üzrə ayrıca), Open Graph, Twitter Card, canonical, JSON-LD `NewsArticle`, `sitemap.xml`, `robots.txt`, RSS (`/rss.xml`), şəkillər üçün alt mətn, Google Search Console və Google Analytics dəstəyi
- **Təhlükəsizlik:** CSRF qoruması, HTML təmizlənməsi (XSS-ə qarşı), parol hash-ləmə, təhlükəsiz cookie-lər
- **Responsive:** masaüstü, planşet və telefon üçün dizayn; admin panel də mobil menyu ilə işləyir

## 1. Lokal işə salma

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export ADMIN_PASSWORD="gucluParol123"   # Windows: set ADMIN_PASSWORD=...
python run.py
```

- Sayt: http://127.0.0.1:5000
- Admin: http://127.0.0.1:5000/admin/giris (istifadəçi: `admin`, parol: yuxarıda təyin etdiyiniz)

Lokal rejimdə verilənlər bazası `instance/musteqil.db` (SQLite) faylıdır.

## 2. GitHub-a yükləmə

```bash
git init
git add .
git commit -m "Müstəqil TV — ilk versiya"
git branch -M main
git remote add origin https://github.com/<istifadəçi-adınız>/musteqil-tv.git
git push -u origin main
```

## 3. Render.com-da deploy

**Variant A — Blueprint (tövsiyə olunur):**

1. Render-də **New → Blueprint** seçin və GitHub repozitoriyanızı qoşun.
2. Render `render.yaml` faylını oxuyub həm web servisi, həm də PostgreSQL bazasını yaradacaq.
3. Soruşulanda `ADMIN_PASSWORD` dəyərini daxil edin (güclü parol seçin).
4. **Apply** düyməsinə basın. Deploy bitəndə sayt `https://musteqil-tv.onrender.com` ünvanında açılacaq.

**Variant B — əl ilə:**

1. **New → Web Service** → GitHub repo-nu seçin.
2. Runtime: `Python 3`, Build: `pip install -r requirements.txt`, Start: `gunicorn run:app --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT`
3. **New → PostgreSQL** ilə baza yaradın və servisin `DATABASE_URL` dəyişəninə onun **Internal Database URL**-ni əlavə edin.
4. Environment bölməsinə əlavə edin: `PYTHON_VERSION=3.12.7`, `SECRET_KEY` (uzun təsadüfi mətn), `ADMIN_PASSWORD`, `SITE_URL=https://musteqil.tv`.

> Qeyd: Render-in pulsuz planında baza müddətlidir, servis də bir müddət istifadə olunmayanda “yatır” (ilk açılış bir neçə saniyə çəkə bilər). Davamlı istifadə üçün ödənişli plana keçmək məsləhətdir. Dəqiq limitləri Render-in sənədlərindən yoxlayın.

## 4. Öz domeninizi qoşun (musteqil.tv)

1. Render-də servisin **Settings → Custom Domains** bölməsinə `musteqil.tv` və `www.musteqil.tv` əlavə edin.
2. Domen provayderinizdə (məsələn, Azərbaycanda və ya beynəlxalq registrator) Render-in göstərdiyi DNS qeydlərini (A və ya CNAME) yaradın.
3. HTTPS sertifikatı Render tərəfindən avtomatik verilir.
4. `SITE_URL` dəyişəninin `https://musteqil.tv` olduğundan əmin olun (canonical, sitemap və RSS bu ünvandan istifadə edir).

## 5. Admin paneldən istifadə

1. `https://musteqil.tv/admin/giris` ünvanına daxil olun.
2. **Tənzimləmələr** bölməsində logonu yükləyin, sayt adını, təsvirini və sosial şəbəkə linklərini doldurun.
3. **Kateqoriyalar** bölməsində kateqoriyaları redaktə edin, sıra və rəngi təyin edin, lazım olmayanı gizlədin.
4. **Yeni xəbər** ilə xəbər yazın:
   - Başlıq şəklini sağ paneldə yükləyin, alt mətnini (alt text) yazın.
   - Mətni yazın, qalın/əyri üçün toolbar-dan istifadə edin.
   - Şəkil üçün toolbar-dakı şəkil düyməsini basın, **Ctrl+V** ilə birbaşa yapışdırın və ya faylı sürükləyin.
   - SEO bölməsində SEO başlıq və meta təsviri yazın (boş qalsa avtomatik yaradılır).
   - Statusu “Dərc olunub” seçin. Gələcək tarix seçsəniz, xəbər həmin vaxtda avtomatik görünəcək.

## 6. SEO üçün son addımlar

1. [Google Search Console](https://search.google.com/search-console) → **URL prefix** ilə `https://musteqil.tv` əlavə edin.
2. Doğrulama üsulu olaraq “HTML teq” seçin, verilən `content` dəyərini **Tənzimləmələr → Google Search Console doğrulama kodu** sahəsinə yazın və saxlayın.
3. Search Console-da **Sitemaps** bölməsinə `sitemap.xml` ünvanını göndərin.
4. (İstəyə görə) **Google Analytics** ölçmə ID-sini (G-…) tənzimləmələrə yazın.

## Quruluş

```
musteqil-tv/
├── app/
│   ├── __init__.py        # Flask factory, context processor
│   ├── models.py          # Modellər: Article, Category, Media, Setting, AdminUser
│   ├── utils.py           # Slug, şəkil emalı, HTML təmizlənməsi, tarix, CSRF
│   ├── public.py          # Ictimai səhifələr, sitemap, robots, RSS
│   ├── admin.py           # Admin panel (giriş, xəbər, kateqoriya, tənzimləmə)
│   ├── templates/         # public/ və admin/ şablonları
│   └── static/            # css/, js/ (Quill redaktoru), img/logo.svg
├── config.py              # Env dəyişənləri əsasında konfiqurasiya
├── run.py                 # Giriş nöqtəsi (gunicorn run:app)
├── requirements.txt
└── render.yaml            # Render Blueprint
```
