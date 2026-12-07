import unittest
from tempfile import TemporaryDirectory
import json
from hueclub.catalog_build import catalog_data, configure_catalog
from pathlib import Path
from build import configure_homepage, configure_share_preview, SHARE_IMAGE
from test_analytics_readiness import DisabledBrowserAnalyticsTests  # Include the privacy gate in the existing CI command.

PAGE=Path('hueclub/site/index.html').read_text()

class ConfigurationTests(unittest.TestCase):
    def test_default_unavailable(self):
        html=configure_homepage(PAGE,{})
        self.assertEqual(html.count('In development · Not yet for sale'),3)
        self.assertNotIn('HUECLUB_BUY_',html)
    def test_valid_public_tokens_and_links(self):
        html=configure_homepage(PAGE,{'GOOGLE_SITE_VERIFICATION':'ci-test_123','BING_SITE_VERIFICATION':'ABCD1234','HUECLUB_BUY_SWATCH':'https://payhip.com/b/ci-test','HUECLUB_BUY_PALETTE':'https://www.etsy.com/listing/123456/test'})
        self.assertIn('name="google-site-verification" content="ci-test_123"',html)
        self.assertIn('name="msvalidate.01" content="ABCD1234"',html)
        self.assertIn('href="https://payhip.com/b/ci-test"',html)
        self.assertIn('href="https://www.etsy.com/listing/123456/test"',html)
        self.assertEqual(html.count('In development · Not yet for sale'),1)
    def test_reject_unapproved_url(self):
        for url in ['javascript:alert(1)','https://payhip.com.evil.invalid/b/x','http://payhip.com/b/x','https://payhip.com/b/x?redirect=evil','https://payhip.com@evil.invalid/b/x','https://payhip.com/store','https://www.etsy.com/listing/123/x#bad']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                configure_homepage(PAGE,{'HUECLUB_BUY_BUNDLE':url})
    def test_reject_html_in_token(self):
        with self.assertRaises(ValueError):
            configure_homepage(PAGE,{'GOOGLE_SITE_VERIFICATION':'"><script>'})
    def test_share_preview_builds_absolute_first_party_urls(self):
        html=configure_share_preview(PAGE,'https://preview.hueclub.invalid')
        image=f'https://preview.hueclub.invalid/{SHARE_IMAGE}'
        self.assertEqual(html.count(f'property="og:image" content="{image}"'),1)
        self.assertIn('property="og:url" content="https://preview.hueclub.invalid/"',html)
        self.assertIn('name="twitter:card" content="summary_large_image"',html)
        self.assertIn(f'name="twitter:image" content="{image}"',html)
        self.assertIn('property="og:image:alt"',html)
        self.assertTrue(Path('hueclub/site',SHARE_IMAGE).is_file())
class CatalogTests(unittest.TestCase):
    def test_seed_and_escape(self):
        rows = catalog_data(Path('hueclub/catalog-data.json'))
        self.assertGreaterEqual(len(rows),106)
        template = Path('hueclub/site/catalog.html').read_text()
        html = configure_catalog(template,rows)
        self.assertEqual(html.count('class="card" data-sku='),len(rows))
        self.assertEqual(html.count('referrerpolicy="no-referrer"'),len(rows)+1)
        self.assertNotIn('CATALOG_PRODUCTS',html)
        html = configure_catalog(template,[dict(rows[0], title='<b>Scarf & dots</b>')])
        self.assertIn('&lt;b&gt;Scarf &amp; dots&lt;/b&gt;',html)

    def test_catalog_rejects_private_unexpected_and_unsafe(self):
        valid = {'sku':'Z01','title':'Title','price':1.25,'category':'coloring','url':'https://payhip.com/b/sample'}
        bad = [
            [valid,valid], [valid,dict(valid,sku='Z02')],
            [dict(valid,url='https://payhip.com.evil.invalid/b/x')],
            [dict(valid,url='https://payhip.com/b/x?token=private')],
            [dict(valid,category='private')], [dict(valid,price='1.25')],
            [dict(valid,price=1.255)], [dict(valid,price=-1)],
            [dict(valid, internal_notes='private')],
        ]
        with TemporaryDirectory() as folder:
            path=Path(folder)/'data.json'
            for rows in bad:
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    path.write_text(json.dumps(rows))
                    catalog_data(path)

if __name__=='__main__': unittest.main()
