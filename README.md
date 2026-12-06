# HueClub public preview

Public-facing alcohol-marker coloring companion. Deploy on Render static hosting, main branch, build `node --test hueclub/ops/colors.test.cjs && python3 build.py`, publish `public`. Build generates sitemap and canonical URLs from the actual Render URL. Run `python3 build.py --check` locally. This is a public-only adaptation of v0.4, with the original color engine and tools, streamlined guide templates and minor responsive fixes. No customer accounts, paid checkout or integrated analytics yet. Never commit private owner data, dashboard snapshots, credentials or paid downloads. Keep operational records in a private workspace. See CONTRIBUTING.md for coordination.

## Public product catalog

`/catalog.html` is built from `hueclub/catalog-data.json`; the site does not fetch or synchronize it at runtime. When a Payhip listing is published, updated, or retired, reconcile this manifest with the public product page. For a new listing, confirm the public page is purchasable and record `sku`, `title`, numeric USD `price`, `category`, and the plain `https://payhip.com/b/…` product `url`; add new listings first so they appear first in the default view. Use `coloring`, `practice`, `organization`, `digital-tools`, or `bundles` for `category`. Keep paid downloads, previews intended only for buyers, internal notes, and seller/checkout URLs out of this repository. Payhip remains the authority for current prices, checkout, and delivery.

Run `python3 -m unittest test_build_config.py` and `python3 build.py --check` before opening a pull request. After deployment, confirm that the website catalog shows the updated listing and its link opens the correct public Payhip product.
