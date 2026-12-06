"""Render public catalog links from an allowlisted data file. No network calls."""
from decimal import Decimal, InvalidOperation
from html import escape
import json
import re

CATEGORIES = {
    'coloring': 'Coloring pages',
    'practice': 'Marker practice',
    'organization': 'Marker organization',
    'digital-tools': 'Digital tools',
    'bundles': 'Bundles',
}


def catalog_data(path):
    rows = json.loads(path.read_text(), parse_float=Decimal)
    if not isinstance(rows, list) or not rows:
        raise ValueError('Public catalog needs at least one listing')
    seen_skus, seen_urls = set(), set()
    for entry in rows:
        if not isinstance(entry, dict) or set(entry) != {'sku', 'title', 'price', 'category', 'url'}:
            raise ValueError('Public catalog accepts only five public fields')
        sku, title, price, category, url = (entry[key] for key in ('sku', 'title', 'price', 'category', 'url'))
        if not isinstance(sku, str) or not re.fullmatch(r'[A-Z0-9][A-Z0-9_-]{0,31}', sku) or sku in seen_skus:
            raise ValueError(f'Invalid or duplicate SKU: {sku!r}')
        if not isinstance(title, str) or not title.strip() or len(title) > 220 or any(ord(char) < 32 for char in title):
            raise ValueError(f'Invalid title: {sku}')
        if not isinstance(url, str) or not re.fullmatch(r'https://payhip\.com/b/[A-Za-z0-9_-]+', url) or url in seen_urls:
            raise ValueError(f'Unsafe or duplicate product URL: {sku}')
        if not isinstance(category, str) or category not in CATEGORIES:
            raise ValueError(f'Unknown catalog category: {sku}')
        if type(price) not in (int, Decimal):
            raise ValueError(f'USD amount must be a JSON number: {sku}')
        try:
            amount = Decimal(price)
            rounded = amount.quantize(Decimal('0.01'))
            if not 0 <= rounded <= 9999 or amount != rounded:
                raise ValueError(f'Invalid USD amount: {sku}')
        except InvalidOperation as exc:
            raise ValueError(f'Invalid USD amount: {sku}') from exc
        seen_skus.add(sku)
        seen_urls.add(url)
        entry['price'] = rounded
    return rows


def configure_catalog(page, rows):
    options = '\n'.join(f'<option value="{key}">{name}</option>' for key, name in CATEGORIES.items())
    cards = []
    for row in rows:
        sku, title, price, category, url = (row[key] for key in ('sku', 'title', 'price', 'category', 'url'))
        cost = f'${price:.2f}' if price else 'Free'
        label = escape(title)
        cards.append(
            f'<li class="card" data-sku="{sku}" data-category="{category}" data-price="{price:.2f}">'
            f'<p class="category">{CATEGORIES[category]}</p>'
            f'<h2>{label}</h2><p class="price">{cost}</p>'
            f'<a class="product-cta" href="{url}" aria-label="View on Payhip: {label}" '
            f'referrerpolicy="no-referrer">View on Payhip <span aria-hidden="true">→</span></a></li>'
        )
    for marker, contents in (
        ('CATALOG_CATEGORIES', options), ('CATALOG_PRODUCTS', '\n'.join(cards)),
        ('CATALOG_COUNT', f'{len(rows)} digital products'),
    ):
        slot = f'<!-- {marker} -->'
        if page.count(slot) != 1:
            raise ValueError(f'Missing or duplicate catalog slot: {marker}')
        page = page.replace(slot, contents, 1)
    return page
