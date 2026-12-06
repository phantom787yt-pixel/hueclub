import unittest
from build import configure_analytics, SRC

class AnalyticsReadiness(unittest.TestCase):
    def test_disabled_default(self):
        page=(SRC/'guides.html').read_text()
        self.assertEqual(configure_analytics(page,'guides.html',{}),page)
    def test_invalid_identifier(self):
        with self.assertRaises(ValueError):
            configure_analytics('</body>','guides.html',{'HUECLUB_GA4_MEASUREMENT_ID':'bad'})
    def test_private_pages_excluded(self):
        env={'HUECLUB_GA4_MEASUREMENT_ID':'G-TEST123456'}
        for name in ('index.html','swatch.html','coloring-project-journal.html'):
            page=(SRC/name).read_text()
            self.assertEqual(configure_analytics(page,name,env),page)
    def test_opt_in_controls(self):
        page=configure_analytics((SRC/'guides.html').read_text(),'guides.html',{'HUECLUB_GA4_MEASUREMENT_ID':'G-TEST123456'})
        for expected in ('Allow analytics','Decline analytics','send_page_view:false',"if(read()==='yes')start()", 'location.origin+location.pathname'):
            self.assertIn(expected,page)
        for expected in ("ad_storage:'denied'", "page_referrer:''", "addEventListener('storage'", "addEventListener('pageshow'", "window['ga-disable-'+id]=true"):
            self.assertIn(expected,page)
        self.assertNotIn('<script src="https://www.googletagmanager.com',page)
    def test_privacy_notice(self):
        page=configure_analytics((SRC/'privacy.html').read_text(),'privacy.html',{'HUECLUB_GA4_MEASUREMENT_ID':'G-TEST123456'})
        self.assertIn('Optional Google Analytics',page)
        self.assertIn('withdraw consent',page)
        self.assertIn('does not remove existing cookies',page)

if __name__=='__main__':
    unittest.main()
