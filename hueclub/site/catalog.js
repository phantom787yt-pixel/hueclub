(() => {
  'use strict';
  const form = document.getElementById('catalog-controls');
  const list = document.getElementById('catalog-items');
  if (!form || !list) return;
  const query = document.getElementById('catalog-query');
  const category = document.getElementById('catalog-category');
  const sort = document.getElementById('catalog-sort');
  const count = document.getElementById('catalog-count');
  const empty = document.getElementById('catalog-empty');
  const collator = new Intl.Collator('en', {numeric: true, sensitivity: 'base'});
  const normalize = value => value.normalize('NFKD').toLowerCase().replace(/\p{M}/gu, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  // Fallback word forms so "swatches" finds "Swatch" and "blending" finds "Blend".
  // The typed term is still tried as-is, so results only ever grow.
  const wordForms = term => {
    const stem = /(?:ch|sh|ss|x|z)es$/.test(term) ? term.slice(0, -2)
      : /ing$/.test(term) ? term.slice(0, -3)
      : /[^s]s$/.test(term) ? term.slice(0, -1) : '';
    return stem.length >= 4 ? [term, stem] : [term];
  };
  const entries = Array.from(list.children).map((element, index) => {
    const title = element.querySelector('h2').textContent.trim();
    const words = normalize([title, element.querySelector('.category').textContent, element.dataset.sku].join(' '));
    return {element, index, title, words, price: Number(element.dataset.price), category: element.dataset.category};
  });
  function update() {
    const terms = normalize(query.value).split(' ').filter(Boolean);
    const selected = category.value;
    const ordered = entries.slice();
    if (sort.value === 'title') ordered.sort((a, b) => collator.compare(a.title, b.title) || a.index - b.index);
    if (sort.value === 'price-up') ordered.sort((a, b) => a.price - b.price || collator.compare(a.title, b.title));
    if (sort.value === 'price-down') ordered.sort((a, b) => b.price - a.price || collator.compare(a.title, b.title));
    const fragment = document.createDocumentFragment();
    let visible = 0;
    for (const entry of ordered) {
      const show = (!selected || entry.category === selected) && terms.every(term => wordForms(term).some(form => entry.words.includes(form)));
      entry.element.hidden = !show;
      visible += Number(show);
      fragment.append(entry.element);
    }
    list.append(fragment);
    count.textContent = visible === entries.length ? `${visible} digital products` : `${visible} of ${entries.length} digital products`;
    empty.hidden = visible !== 0;
  }
  form.addEventListener('submit', event => { event.preventDefault(); update(); });
  query.addEventListener('input', update);
  category.addEventListener('change', update);
  sort.addEventListener('change', update);
  form.addEventListener('reset', () => setTimeout(update, 0));
  form.hidden = false;
})();
