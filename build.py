#!/usr/bin/env python3
"""Build a strictly allowlisted, crawlable public site, without owner data."""
import argparse, os, re, shutil, tempfile
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import xml.etree.ElementTree as ET
from hueclub.catalog_build import catalog_data, configure_catalog
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'hueclub'/'site'
PAGES=('index.html','guides.html','alcohol-marker-color-matching.html','alcohol-marker-color-palettes.html','printable-alcohol-marker-swatch-chart.html','swatch.html','privacy.html','coloring-project-journal.html','free-alcohol-marker-starter-kit.html','catalog.html','paper-proof.html')
SHARE_IMAGE='hueclub-share-v1.jpg'
ASSETS=('app.js','colors.js','studio.css','catalog.js','paper-proof.js')
PUBLIC_FILES=PAGES+ASSETS+(SHARE_IMAGE,)
class Page(HTMLParser):
    def __init__(self): super().__init__(); self.h1=0;self.title=0;self.desc=0;self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);self.h1+=tag=='h1';self.title+=tag=='title';self.desc+=tag=='meta' and a.get('name')=='description' and bool(a.get('content'))
        if tag in ('a','img','script','link'):
            v=a.get('href') or a.get('src')
            if v:self.links.append(v)
def validate(folder):
    for name in PAGES:
        p=Page();p.feed((folder/name).read_text())
        if (p.h1,p.title,p.desc)!=(1,1,1):raise ValueError(f'{name}: missing/duplicate H1, title or description')
        for link in p.links:
            u=urlsplit(link)
            if u.scheme or u.netloc or not u.path:continue
            path=(folder/unquote(u.path.lstrip('/'))).resolve()
            if not path.is_relative_to(folder.resolve()) or not path.is_file():raise ValueError(f'{name}: broken/unsafe link {link}')

def configure_share_preview(page, base):
    """Expose a public, first-party image to link preview crawlers."""
    from html import escape
    title='HueClub | Free Alcohol Marker Studio'
    description='Build color palettes, match the markers you own, and print your own swatch charts.'
    image=f'{base}/{SHARE_IMAGE}'
    alt='HueClub: Color with confidence. A swatch chart and two markers in soft coral, green and lavender.'
    og={
        'type':'website','site_name':'HueClub','url':f'{base}/',
        'title':title,'description':description,'image':image,
        'image:type':'image/jpeg','image:width':'1200','image:height':'630','image:alt':alt,
    }
    card={'card':'summary_large_image','title':title,'description':description,'image':image,'image:alt':alt}
    tags=[f'<meta property="og:{k}" content="{escape(v,quote=True)}">' for k,v in og.items()]
    tags.extend(f'<meta name="twitter:{k}" content="{escape(v,quote=True)}">' for k,v in card.items())
    return page.replace('</head>', '\n'+'\n'.join(tags)+'\n</head>', 1)


def configure_homepage(page, env):
    """Public verification tokens and explicitly enabled product URLs only."""
    from html import escape
    for env_key, tag_name in (('GOOGLE_SITE_VERIFICATION','google-site-verification'), ('BING_SITE_VERIFICATION','msvalidate.01')):
        token=env.get(env_key,'').strip()
        if token:
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,256}',token):
                raise ValueError(f'Invalid public verification token: {env_key}')
            page=page.replace('</head>',f'<meta name="{tag_name}" content="{escape(token,quote=True)}"></head>',1)
    for sku in ('SWATCH','PALETTE','BUNDLE'):
        url=env.get('HUECLUB_BUY_'+sku,'').strip()
        marker='<!-- HUECLUB_BUY_'+sku+' -->'
        if marker not in page: raise ValueError('Missing shop slot: '+sku)
        if not url:
            button='<p class="muted">In development · Not yet for sale</p>'
        else:
            u=urlsplit(url)
            # Product-specific destinations only; no arbitrary redirects, credentials or query parameters.
            payhip=u.hostname=='payhip.com' and re.fullmatch(r'/b/[A-Za-z0-9_-]+/?',u.path)
            etsy=u.hostname in ('www.etsy.com','etsy.com') and re.fullmatch(r'/listing/[0-9]+(?:/[A-Za-z0-9_-]+)?/?',u.path)
            if u.scheme!='https' or u.username or u.password or u.port is not None or u.query or u.fragment or not (payhip or etsy):
                raise ValueError('Invalid approved checkout destination for '+sku)
            button='<a class="button" href="'+escape(url,quote=True)+'" rel="noopener">View product at '+('Payhip' if payhip else 'Etsy')+'</a>'
        page=page.replace(marker,button,1)
    return page


def enforce_no_browser_analytics(env):
    # Real Google tag traffic included full URLs and referrers despite sanitizing
    # the explicit dataLayer event. Fail closed if the old setting returns.
    if env.get('HUECLUB_GA4_MEASUREMENT_ID', '').strip():
        raise ValueError('Browser analytics are disabled; unset HUECLUB_GA4_MEASUREMENT_ID')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--origin',default=os.getenv('SITE_ORIGIN') or os.getenv('RENDER_EXTERNAL_URL'));ap.add_argument('--check',action='store_true');a=ap.parse_args()
    enforce_no_browser_analytics(os.environ)
    rows=catalog_data(ROOT/'hueclub'/'catalog-data.json')
    validate(SRC)
    if a.check: print(f'Validated {len(PAGES)} source pages');return
    if not a.origin:ap.error('Supply --origin or SITE_ORIGIN/RENDER_EXTERNAL_URL')
    u=urlsplit(a.origin);host=u.hostname
    if not host or not re.fullmatch(r'[a-zA-Z0-9.-]+',host) or u.scheme!='https' or u.path not in ('','/') or u.query or u.fragment or u.username or u.password or u.port is not None or host in ('localhost','example.com','example.org'):ap.error('Expected actual HTTPS hostname without a path')
    base='https://'+host
    ns='http://www.sitemaps.org/schemas/sitemap/0.9';ET.register_namespace('',ns);xml=ET.Element('{'+ns+'}urlset')
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        out=Path(tmp)/'public';out.mkdir()
        for name in PUBLIC_FILES:shutil.copyfile(SRC/name,out/name)
        for name in PAGES:
            f=out/name;page=f.read_text();canonical=base+'/'+('' if name=='index.html' else name)
            page=re.sub(r'<link rel="canonical"[^>]*>','',page);tag=f'<link rel="canonical" href="{canonical}">'
            page=page.replace('</head>',tag+'</head>',1) if '</head>' in page else page.replace('<title>',tag+'<title>',1)
            if name=='index.html': page=configure_share_preview(configure_homepage(page,os.environ),base)
            if name=='catalog.html': page=configure_catalog(page,rows)
            f.write_text(page)
            ET.SubElement(ET.SubElement(xml,'{'+ns+'}url'),'{'+ns+'}loc').text=canonical
        ET.ElementTree(xml).write(out/'sitemap.xml',encoding='utf-8',xml_declaration=True)
        (out/'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n')
        validate(out)
        assert set(p.name for p in out.iterdir())==set(PUBLIC_FILES+('sitemap.xml','robots.txt'))
        target=ROOT/'public'
        if target.exists():shutil.rmtree(target)
        shutil.move(str(out),str(target))
    print(f'Built {len(PAGES)} pages, 3 scripts, 1 stylesheet, 1 share image, sitemap and robots.txt. Public files only.')
if __name__=='__main__':main()
