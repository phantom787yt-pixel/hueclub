import unittest
from pathlib import Path
from build import configure_homepage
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
if __name__=='__main__': unittest.main()
