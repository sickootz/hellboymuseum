"""Build crawlable catalog pages and internal links for Hellboy Museum.

The homepage renders its exhibit cards with JavaScript, so search engines that do
not run it only see the sitemap. This script adds plain-HTML pages that link to
every exhibit and wires exhibit pages back to them. It is idempotent: run it
again after adding exhibits to refresh everything.

    python scripts/build-seo-pages.py
"""
import json, re, html, datetime
from pathlib import Path

root = Path(__file__).resolve().parents[1]
SITE = 'https://hellboymuseum.com'
TODAY = datetime.date.today().isoformat()
rows = json.loads((root / 'collection.json').read_text(encoding='utf-8'))
slug = lambda s: re.sub(r'\s+', '-', s.lower().replace('&', 'and'))
esc = lambda s: html.escape(s, quote=True)


def page_file(row):
    for name in (row['id'] + '.html', row['id'].lower() + '.html'):
        if (root / 'exhibits' / name).is_file():
            return name
    raise SystemExit('missing exhibit page for ' + row['id'])


def short(text, n=170):
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(' ', 1)[0].rstrip(',;:—-')
    return cut + '…'


items = []
for r in rows:
    f = page_file(r)
    src = (root / 'exhibits' / f).read_text(encoding='utf-8')
    photo = re.search(r'<div class="photo"><img src="\.\./([^"]+)"', src)
    meta = re.search(r'<meta name="description" content="([^"]*)"', src)
    items.append({
        'title': r['title'], 'category': r['category'], 'file': f,
        'image': photo.group(1) if photo else r.get('image', ''),
        'blurb': html.unescape(meta.group(1)) if meta else r['description'].split('\n')[0],
    })

cats = {}
for it in items:
    cats.setdefault(it['category'], []).append(it)
cat_order = sorted(cats, key=lambda c: (-len(cats[c]), c))

# ---- shared page chrome, copied from an existing exhibit page ----
sample = (root / 'exhibits' / items[0]['file']).read_text(encoding='utf-8')
base_style = re.search(r'<style>(.*?)</style>', sample, re.S).group(1)
base_style = re.sub(r'/\* seo-extra \*/.*', '', base_style, flags=re.S)
extra_css = ('/* seo-extra */'
             '.catnav{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0 28px}'
             '.catnav a{border:1px solid #363030;padding:6px 14px;text-decoration:none;font-size:13px}'
             '.catnav a:hover,.catnav a[aria-current]{border-color:#e34c34;color:#e34c34}'
             '.cgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:20px;list-style:none;padding:0;margin:20px 0 40px}'
             '.cgrid li{background:#141414;border:1px solid #363030}.cgrid a{text-decoration:none;display:block;height:100%}'
             '.cgrid img{width:100%;aspect-ratio:1/1;object-fit:cover;display:block;background:#080707}'
             '.cgrid h3{font:600 15px/1.3 Oswald,sans-serif;margin:12px 12px 6px;letter-spacing:.02em}'
             '.cgrid p{font-size:13px;color:#b7aba4;margin:0 12px 14px;line-height:1.5}'
             '.related{margin:40px 0 10px}.related h2{font:600 20px Oswald,sans-serif;letter-spacing:.04em}'
             'main.wide{max-width:1200px;margin:0 auto;padding:40px 5% 60px}h1.cat{font:700 clamp(28px,4vw,44px) Oswald,sans-serif;letter-spacing:.03em;margin:10px 0}')
FONT = '<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@400;600;700&family=DM+Sans:wght@400;600&display=swap" rel="stylesheet">'


def nav_links(prefix, current=None):
    out = ['<a href="%scollection/"%s>All exhibits</a>' % (prefix, ' aria-current="page"' if current == 'all' else '')]
    for c in cat_order:
        out.append('<a href="%scollection/%s.html"%s>%s <small>(%d)</small></a>' % (
            prefix, slug(c), ' aria-current="page"' if current == c else '', esc(c), len(cats[c])))
    return '<nav class="catnav" aria-label="Browse by category">' + ''.join(out) + '</nav>'


def cards(lst, prefix):
    out = []
    for it in lst:
        out.append('<li><a href="%sexhibits/%s"><img src="%s%s" alt="%s" width="400" height="400" loading="lazy" decoding="async">'
                   '<h3>%s</h3><p>%s</p></a></li>' % (prefix, it['file'], prefix, esc(it['image']), esc(it['title']),
                                                     esc(it['title']), esc(short(it['blurb']))))
    return '<ul class="cgrid">' + ''.join(out) + '</ul>'


def catalog_page(path, title, desc, h1, intro, body, crumbs, lst, current):
    url = SITE + '/' + path
    ld = [{
        '@context': 'https://schema.org', '@type': 'CollectionPage', 'name': title, 'url': url, 'description': desc,
        'isPartOf': {'@type': 'WebSite', 'name': 'Hellboy Museum', 'url': SITE + '/'},
        'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(lst), 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'url': SITE + '/exhibits/' + it['file'], 'name': it['title']}
            for i, it in enumerate(lst)]}}, {
        '@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': u} for i, (n, u) in enumerate(crumbs)]}]
    crumb_html = ' / '.join('<a href="%s">%s</a>' % (esc(u), esc(n)) if i < len(crumbs) - 1 else esc(n)
                            for i, (n, u) in enumerate(crumbs))
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><meta name="description" content="%s"><meta name="robots" content="index,follow,max-image-preview:large">'
            '<link rel="canonical" href="%s"><link rel="icon" href="../images/hellboy-museum-logo.jpg" type="image/jpeg">'
            '<meta property="og:type" content="website"><meta property="og:site_name" content="Hellboy Museum">'
            '<meta property="og:title" content="%s"><meta property="og:description" content="%s"><meta property="og:url" content="%s">'
            '<meta property="og:image" content="%s/images/hellboy-banner-clean.jpg"><meta name="twitter:card" content="summary_large_image">'
            '%s<script type="application/ld+json">%s</script><style>%s%s</style></head><body>'
            '<header><a class="brand" href="../"><img src="../images/hellboy-museum-logo.jpg" alt=""><span><strong>HELLBOY</strong> <em>MUSEUM</em></span></a>'
            '<a class="return" href="../">← Museum</a></header><main class="wide"><div class="crumb">%s</div><h1 class="cat">%s</h1><p>%s</p>%s%s</main>'
            '<footer><span>© Hellboy Museum · Independent collection archive</span><a href="../">Explore the museum ↗</a></footer></body></html>'
            % (esc(title), esc(desc), url, esc(title), esc(desc), url, SITE, FONT,
               json.dumps(ld, ensure_ascii=False), base_style, extra_css, crumb_html, esc(h1), esc(intro),
               nav_links('../', current), body))


out_dir = root / 'collection'
out_dir.mkdir(exist_ok=True)

# all-exhibits page, grouped by category
body = ''.join('<section><h2 id="%s">%s <small>(%d)</small></h2>%s</section>' % (
    slug(c), esc(c), len(cats[c]), cards(cats[c], '../')) for c in cat_order)
(out_dir / 'index.html').write_text(catalog_page(
    'collection/', 'Hellboy Collection Catalog | All Exhibits | Hellboy Museum',
    'Browse all %d exhibits in the Hellboy Museum archive: figures, statues, books, posters, original art, movie props and merchandise.' % len(items),
    'The Hellboy Collection', 'Every exhibit in the archive, grouped by category. Each entry opens its own page with photographs and specifications.',
    body, [('Museum', SITE + '/'), ('Collection', SITE + '/collection/')], items, 'all'), encoding='utf-8')

blurbs = {'Figures': 'action figures and collectible figures', 'Statues': 'statues and premium-format sculptures',
          'Merch': 'merchandise and wearable collectibles', 'Books': 'books, art books and signed editions',
          'Posters': 'posters and prints', 'Art': 'original and limited-edition artwork', 'Comics': 'comic books',
          'Movie Props': 'screen-used and replica movie props', 'Film & Music': 'film releases and music editions',
          'Other': 'other collectibles and replicas'}
for c in cat_order:
    lst = cats[c]
    what = blurbs.get(c, c.lower())
    (out_dir / (slug(c) + '.html')).write_text(catalog_page(
        'collection/%s.html' % slug(c), 'Hellboy %s | Collection | Hellboy Museum' % c,
        'Browse %d Hellboy %s in the Hellboy Museum archive, each with photographs and details.' % (len(lst), what),
        'Hellboy — %s' % c, '%d exhibits in this category.' % len(lst), cards(lst, '../'),
        [('Museum', SITE + '/'), ('Collection', SITE + '/collection/'), (c, SITE + '/collection/%s.html' % slug(c))], lst, c),
        encoding='utf-8')

# ---- exhibit pages: crawlable breadcrumb/back links, related block, breadcrumb schema ----
for c in cat_order:
    lst = cats[c]
    for i, it in enumerate(lst):
        p = root / 'exhibits' / it['file']
        s = p.read_text(encoding='utf-8')
        s = re.sub(r'<!-- seo-related -->.*?<!-- /seo-related -->', '', s, flags=re.S)
        s = re.sub(r'<script type="application/ld\+json" data-seo="crumbs">.*?</script>', '', s, flags=re.S)
        s = s.replace('href="../#collection/%s"' % slug(c), 'href="../collection/%s.html"' % slug(c))
        s = s.replace('<a href="../">Museum</a> / <a href="../collection/%s.html">%s</a>' % (slug(c), html.escape(c)),
                      '<a href="../">Museum</a> / <a href="../collection/">Collection</a> / <a href="../collection/%s.html">%s</a>' % (slug(c), html.escape(c)))
        rel = [lst[(i + k) % len(lst)] for k in (1, 2, 3, 4, -1, -2) if lst[(i + k) % len(lst)] is not it]
        seen = set()
        rel = [x for x in rel if not (x['file'] in seen or seen.add(x['file']))][:6]
        block = ('<!-- seo-related --><section class="related"><h2>More in %s</h2>%s'
                 '<p><a href="../collection/%s.html">All %s exhibits</a> · <a href="../collection/">Full collection catalog</a></p></section><!-- /seo-related -->'
                 % (esc(c), cards(rel, '../'), slug(c), esc(c)))
        s = s.replace('</main>', block + '</main>', 1)
        crumbs = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Museum', 'item': SITE + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': 'Collection', 'item': SITE + '/collection/'},
            {'@type': 'ListItem', 'position': 3, 'name': c, 'item': SITE + '/collection/%s.html' % slug(c)},
            {'@type': 'ListItem', 'position': 4, 'name': it['title'], 'item': SITE + '/exhibits/' + it['file']}]}
        s = s.replace('</head>', '<script type="application/ld+json" data-seo="crumbs">%s</script></head>' % json.dumps(crumbs, ensure_ascii=False), 1)
        if '/* seo-extra */' not in s:
            s = s.replace('</style>', extra_css + '</style>', 1)
        p.write_text(s, encoding='utf-8')

# ---- homepage: static links (no JavaScript needed) ----
idx = root / 'index.html'
s = idx.read_text(encoding='utf-8')
s = re.sub(r'<!-- seo-browse -->.*?<!-- /seo-browse -->', '', s, flags=re.S)
browse = ('<!-- seo-browse --><nav class="seo-browse" aria-label="Browse the archive" style="padding:26px 5%%;border-top:1px solid #363030;font-size:14px">'
          '<strong style="letter-spacing:.12em;font-size:12px">BROWSE THE ARCHIVE</strong><p style="margin:10px 0 0;line-height:2">'
          '<a href="collection/">All %d exhibits</a>%s · <a href="play/">Play the mini-game</a></p></nav><!-- /seo-browse -->'
          % (len(items), ''.join(' · <a href="collection/%s.html">%s</a>' % (slug(c), esc(c)) for c in cat_order)))
s = s.replace('<footer>', browse + '<footer>', 1)
idx.write_text(s, encoding='utf-8')

# ---- sitemap ----
urls = [('/', 1.0)] + [('/collection/', 0.9)] + [('/play/', 0.7)] + [('/collection/%s.html' % slug(c), 0.8) for c in cat_order] + \
       [('/exhibits/' + it['file'], 0.6) for it in items]
sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for u, pr in urls:
    sm.append('<url><loc>%s%s</loc><lastmod>%s</lastmod></url>' % (SITE, u, TODAY))
sm.append('</urlset>')
(root / 'sitemap.xml').write_text('\n'.join(sm) + '\n', encoding='utf-8')
print('built %d catalog pages, linked %d exhibits, sitemap has %d URLs' % (len(cat_order) + 1, len(items), len(urls)))
