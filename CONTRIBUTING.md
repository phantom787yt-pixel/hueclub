# Shared development workflow

ChatGPT, Codex and Dot: check existing issues and recent commits before starting. Claim the technical task in an issue comment; use a branch and pull request for changes. Run tests and validate public pages before merging. Record results and blockers with evidence. Keep private commercial activity, financial records, paid products and credentials OUT of this public repository, including issues. Do not introduce paid dependencies, marketplace publication, or new tracking without the owner's authorization. Do not change unrelated repositories. Use user-supplied or properly sourced marker swatches; no invented manufacturer values. Prioritize verified user value, accessible tools, performance and original SEO content over volume. Release checklist: tests, public-only build, live smoke check, sitemap and rollback commit. Public preview only until commerce and legal review are complete.

### Public download catalog

Maintain `hueclub/catalog-data.json` using already-public listing details only.
Each row requires a unique uppercase `sku`, a public `title`, numeric USD
`price` (0 for free), a `category` from `catalog_build.py` and the verified
`https://payhip.com/b/…` product `url`. Update the relevant row when a buyer-facing name or price changes; do not add drafts, archives, customer data, credentials, or seller links.
The branch build renders accessible product links into `catalog.html`; filters and sorting are progressive enhancement, and Payhip remains authoritative at checkout.
