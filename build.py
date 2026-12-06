#!/usr/bin/env python3
"""Build a strictly allowlisted, crawlable public site, without owner data."""
import argparse, os, re, shutil, tempfile
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'hueclub'/'site'
PAGES=('index.html','guides.html','alcohol-marker-color-matching.html','alcohol-marker-color-palettes.html','printable-alcohol-marker-swatch-chart.html','swatch.html','privacy.html','coloring-project-journal.html','free-alcohol-marker-starter-kit.html')
ASSETS=('app.js','colors.js','studio.css')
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


def configure_analytics(page, name, env):
    """Optional, consent-gated GA4 on public editorial pages only."""
    import json
    measurement_id=env.get('HUECLUB_GA4_MEASUREMENT_ID','').strip()
    if not measurement_id:
        return page
    if not re.fullmatch(r'G-[A-Z0-9]{6,20}',measurement_id):
        raise ValueError('Invalid public GA4 measurement ID')
    # The studio, swatch workspace and journal can contain private local data.
    allowed=('guides.html','alcohol-marker-color-matching.html','alcohol-marker-color-palettes.html','printable-alcohol-marker-swatch-chart.html','free-alcohol-marker-starter-kit.html','privacy.html')
    if name not in allowed:
        return page
    if name=='privacy.html':
        old='This preview has no customer account, integrated analytics or checkout. If those features are introduced, this notice will need to be updated to reflect the actual services and data practices.'
        new='This preview has no customer account or integrated checkout. Optional Google Analytics on public resource pages measures page visits after you choose Allow analytics. Google may receive device, network and page information and set cookies. Analytics is not enabled on the coloring studio, swatch workspace or journal. Use the controls below to withdraw consent for future collection. Withdrawing consent does not remove existing cookies or erase previously collected data.'
        if old not in page:
            raise ValueError('Review privacy notice before enabling analytics')
        page=page.replace(old,new,1)
    controls=r'''<section aria-label="Optional website analytics" style="max-width:920px;margin:16px auto;padding:12px 24px">
    <p>Optional analytics help improve our public coloring resources. <a href="privacy.html">Privacy information</a>.</p>
    <button type="button" id="hc-analytics-allow">Allow analytics</button>
    <button type="button" id="hc-analytics-decline">Decline analytics</button>
    <span id="hc-analytics-status" role="status"></span>
    </section>
    <script>
    (function(){
      var id=__MEASUREMENT_ID__, key='hc-analytics-consent-v1', started=false;
      var status=document.getElementById('hc-analytics-status');
      function read(){try{return localStorage.getItem(key);}catch(e){return null;}}
      function save(value){try{localStorage.setItem(key,value);return true;}catch(e){return false;}}
      function stop(){
        window['ga-disable-'+id]=true;
        status.textContent=' Analytics declined.';
      }
      function start(){
        if(started){
          // Tag was already shut off in this tab; use a fresh document for the new decision.
          if(window['ga-disable-'+id]&&read()==='yes')location.reload();
          return;
        }
        started=true;
        window['ga-disable-'+id]=false;
        window.dataLayer=window.dataLayer||[];
        function gtag(){window.dataLayer.push(arguments);}
        gtag('consent','default',{analytics_storage:'granted',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'});
        gtag('js',new Date());
        gtag('config',id,{send_page_view:false,allow_google_signals:false,allow_ad_personalization_signals:false,page_location:location.origin+location.pathname,page_referrer:''});
        gtag('event','page_view',{page_location:location.origin+location.pathname,page_referrer:'',page_title:document.title});
        var s=document.createElement('script');s.async=true;
        s.src='https://www.googletagmanager.com/gtag/js?id='+encodeURIComponent(id);
        document.head.appendChild(s);
        status.textContent=' Analytics allowed.';
      }
      document.getElementById('hc-analytics-allow').addEventListener('click',function(){save('yes');start();});
      document.getElementById('hc-analytics-decline').addEventListener('click',function(){
        var saved=save('no');stop();
        if(started&&saved)location.reload();
      });
      window.addEventListener('storage',function(event){
        if((event.key===key||event.key===null)&&read()!=='yes')stop();
      });
      window.addEventListener('pageshow',function(event){
        if(event.persisted&&read()!=='yes')stop();
      });
      if(read()==='yes')start();
      else if(read()==='no')stop();
      else status.textContent=' Analytics disabled.';
    })();
    </script>'''
    controls=controls.replace('__MEASUREMENT_ID__',json.dumps(measurement_id))
    if '</body>' not in page: raise ValueError('Missing closing body tag')
    return page.replace('</body>',controls+'</body>',1)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--origin',default=os.getenv('SITE_ORIGIN') or os.getenv('RENDER_EXTERNAL_URL'));ap.add_argument('--check',action='store_true');a=ap.parse_args()
    validate(SRC)
    if a.check: print(f'Validated {len(PAGES)} source pages');return
    if not a.origin:ap.error('Supply --origin or SITE_ORIGIN/RENDER_EXTERNAL_URL')
    u=urlsplit(a.origin);host=u.hostname
    if not host or not re.fullmatch(r'[a-zA-Z0-9.-]+',host) or u.scheme!='https' or u.path not in ('','/') or u.query or u.fragment or u.username or u.password or u.port is not None or host in ('localhost','example.com','example.org'):ap.error('Expected actual HTTPS hostname without a path')
    base='https://'+host
    ns='http://www.sitemaps.org/schemas/sitemap/0.9';ET.register_namespace('',ns);xml=ET.Element('{'+ns+'}urlset')
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        out=Path(tmp)/'public';out.mkdir()
        for name in PAGES+ASSETS:shutil.copyfile(SRC/name,out/name)
        for name in PAGES:
            f=out/name;page=f.read_text();canonical=base+'/'+('' if name=='index.html' else name)
            page=re.sub(r'<link rel="canonical"[^>]*>','',page);tag=f'<link rel="canonical" href="{canonical}">'
            page=page.replace('</head>',tag+'</head>',1) if '</head>' in page else page.replace('<title>',tag+'<title>',1)
            if name=='index.html': page=configure_homepage(page,os.environ)
            page=configure_analytics(page,name,os.environ)
            f.write_text(page)
            ET.SubElement(ET.SubElement(xml,'{'+ns+'}url'),'{'+ns+'}loc').text=canonical
        ET.ElementTree(xml).write(out/'sitemap.xml',encoding='utf-8',xml_declaration=True)
        (out/'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n')
        validate(out)
        assert set(p.name for p in out.iterdir())==set(PAGES+ASSETS+('sitemap.xml','robots.txt'))
        target=ROOT/'public'
        if target.exists():shutil.rmtree(target)
        shutil.move(str(out),str(target))
    print(f'Built {len(PAGES)} pages, 2 scripts, 1 stylesheet, sitemap and robots.txt. Public files only.')
if __name__=='__main__':main()
