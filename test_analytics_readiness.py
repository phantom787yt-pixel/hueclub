import unittest
from build import ASSETS, PAGES, SRC, enforce_no_browser_analytics


class DisabledBrowserAnalyticsTests(unittest.TestCase):
    def test_missing_empty_and_blank_setting_are_safe(self):
        for config in ({}, {'HUECLUB_GA4_MEASUREMENT_ID': ''}, {'HUECLUB_GA4_MEASUREMENT_ID': '  '}):
            with self.subTest(config=config):
                self.assertIsNone(enforce_no_browser_analytics(config))

    def test_nonempty_setting_fails_closed_without_exposing_the_value(self):
        for value in ('G-SYNTHETIC12345', 'arbitrary nonempty setting'):
            with self.subTest(value=value), self.assertRaisesRegex(
                    ValueError, 'Browser analytics are disabled; unset HUECLUB_GA4_MEASUREMENT_ID') as cm:
                enforce_no_browser_analytics({'HUECLUB_GA4_MEASUREMENT_ID': value})
            self.assertNotIn(value, str(cm.exception))

    def test_public_source_has_no_browser_tracking_hooks(self):
        for name in PAGES + ASSETS:
            with self.subTest(name=name):
                source = (SRC / name).read_text().lower()
                for marker in ('googletagmanager.com', 'google-analytics.com', 'analytics.google.com',
                               'doubleclick.net', 'clarity.ms', 'hc-analytics-consent-v1'):
                    self.assertNotIn(marker, source)


if __name__ == '__main__':
    unittest.main()
