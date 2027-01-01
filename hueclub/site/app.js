'use strict';

const $ = id => document.getElementById(id);
const C = HueColors;
const HEX = /^#[\da-f]{6}$/i;
const REGIONS = ['Sky', 'Sun', 'Hills', 'Lake', 'Cabin', 'Roof'];
const SCENE_MAP = [2, 1, 3, 4, 0, 5];
const controls = [];
let markers = readStorage('markers').filter(m => m && typeof m.brand === 'string' &&
  typeof m.code === 'string' && typeof m.color === 'string' && HEX.test(m.color)).slice(0, 1000);
let saved = readStorage('palettes').filter(p => Array.isArray(p) && p.length >= 1 &&
  p.length <= 6 && p.every(c => typeof c === 'string' && HEX.test(c)))
  .slice(0, 100).map(p => p.map(c => c.toUpperCase()));
let palette = C.generate('cozy');
let theme = 'cozy';
let locks = palette.map(() => false);
let selected = 0;
let sceneOverrides = {};
let matched = false;
let photoRequest = 0;
let previewUrl;

function readStorage(key) {
  try {
    const data = JSON.parse(localStorage.getItem('hueclub.' + key) || '[]');
    return Array.isArray(data) ? data : [];
  } catch { return []; }
}
function writeStorage(key, value) {
  try {
    localStorage.setItem('hueclub.' + key, JSON.stringify(value));
    return true;
  } catch { return false; }
}
function el(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}
function button(text, className, action) {
  const b = el('button', text, className);
  b.type = 'button';
  b.addEventListener('click', action);
  return b;
}
function announce(id, message) { $(id).textContent = message; }
function cancelPendingPhoto() {
  photoRequest++;
  if ($('photoStatus').textContent === 'Reading your photo on this device…') {
    announce('photoStatus', 'Photo extraction canceled. Choose a photo to try again.');
    $('photo').value = '';
  }
}
function dot(color) {
  const d = el('span', undefined, 'dot');
  d.style.backgroundColor = color;
  d.setAttribute('aria-hidden', 'true');
  return d;
}
function renderPalette() {
  // Keep the same controls during selection, locking and reroll to preserve keyboard focus.
  if (controls.length !== palette.length) {
    controls.length = 0;
    $('palette').replaceChildren();
    palette.forEach((_, i) => {
      const slot = el('div', undefined, 'swatch');
      const pick = button('', 'swatch-select', () => {
        selected = i;
        updatePaletteControls();
        announce('status', palette[i] + ' selected. Choose a scene area to paint.');
      });
      const copy = button('', 'hex-button', async () => {
        const value = palette[i];
        try {
          await navigator.clipboard.writeText(value);
          announce('status', 'Copied ' + value + '.');
        } catch { announce('status', 'Clipboard unavailable. Color code: ' + value + '.'); }
      });
      const lock = button('', 'lock', () => {
        locks[i] = !locks[i];
        updatePaletteControls();
        announce('status', palette[i] + (locks[i] ? ' locked.' : ' unlocked.'));
      });
      const actions = el('div', undefined, 'swatch-actions');
      actions.append(copy, lock);
      slot.append(pick, actions);
      $('palette').append(slot);
      controls.push({ pick, copy, lock });
    });
  }
  updatePaletteControls();
  renderScene();
  if (matched) renderMatches();
}
function updatePaletteControls() {
  controls.forEach(({pick, copy, lock}, i) => {
    const color = palette[i];
    pick.style.backgroundColor = color;
    pick.setAttribute('aria-label', 'Select color ' + (i + 1) + ', ' + color);
    pick.setAttribute('aria-pressed', String(i === selected));
    copy.textContent = color;
    copy.setAttribute('aria-label', 'Copy color ' + (i + 1) + ', ' + color);
    lock.textContent = locks[i] ? 'Locked' : 'Lock';
    lock.setAttribute('aria-label', 'Lock color ' + (i + 1) + ', ' + color);
    lock.setAttribute('aria-pressed', String(locks[i]));
  });
  // Keep the action focusable; an all-locked press explains how to proceed.
  $('generate').setAttribute('aria-disabled', String(locks.every(Boolean)));
}
function setTheme(current, colors, message) {
  theme = current;
  palette = colors;
  selected = 0;
  locks = colors.map(() => false);
  sceneOverrides = {};
  $('moods').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.theme === theme)));
  renderPalette();
  if (message) announce('status', message);
}
function renderScene() {
  $('scene').querySelectorAll('[data-region]').forEach(piece => {
    const i = Number(piece.dataset.region);
    piece.style.fill = sceneOverrides[i] || palette[SCENE_MAP[i] % palette.length];
  });
}
function paintRegion(i) {
  if (!Number.isInteger(i) || i < 0 || i >= REGIONS.length) return;
  sceneOverrides[i] = palette[selected];
  renderScene();
  announce('sceneStatus', REGIONS[i] + ' painted ' + palette[selected] + '.');
}
REGIONS.forEach((name, i) => {
  $('regions').append(button(name, 'quiet', () => paintRegion(i)));
});
$('scene').addEventListener('click', event => {
  const region = event.target.closest('[data-region]');
  if (region) paintRegion(Number(region.dataset.region));
});
$('resetScene').addEventListener('click', () => {
  sceneOverrides = {};
  renderScene();
  announce('sceneStatus', 'Scene reset to the current palette.');
});
$('moods').querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
  cancelPendingPhoto();
  setTheme(b.dataset.theme, C.generate(b.dataset.theme), b.textContent + ' palette loaded.');
}));
$('generate').addEventListener('click', () => {
  if (locks.every(Boolean)) {
    announce('status', 'All colors are locked. Unlock a color to reroll it.');
    return;
  }
  cancelPendingPhoto();
  palette = C.reroll(palette, locks);
  renderPalette();
  announce('status', 'Unlocked colors rerolled.');
});
$('save').addEventListener('click', () => {
  if (saved.some(p => p.length === palette.length && p.every((c, i) => c === palette[i]))) {
    announce('status', 'This palette is already in your saved list.');
    return;
  }
  if (saved.length >= 100) return announce('status', 'Palette limit reached (100). Remove one to save another.');
  saved.unshift([...palette]);
  const ok = writeStorage('palettes', saved);
  renderSaved();
  announce('status', ok ? 'Palette saved on this browser.' : 'Added for this session. Browser storage is unavailable.');
});
$('export').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob(['Color\n' + palette.join('\n') + '\n'], { type:'text/csv' }));
  const a = el('a');
  a.href = url;
  a.download = 'hueclub-palette.csv';
  document.body.append(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  announce('status', 'Palette CSV prepared.');
});
function renderSaved(focusIndex) {
  const target = $('saved');
  target.replaceChildren();
  if (!saved.length) {
    target.append(el('p', 'No saved palettes yet. Save a favorite from the studio.', 'subtle'));
    if (focusIndex !== undefined) $('save').focus();
  }
  const buttons = [];
  saved.forEach((p, i) => {
    const row = el('div', undefined, 'saved-row');
    const chips = el('div', undefined, 'saved-chips');
    chips.setAttribute('aria-hidden', 'true');
    p.forEach(c => chips.append(dot(c)));
    const use = button('Use', 'quiet use', () => {
      cancelPendingPhoto();
      setTheme('', [...p], 'Saved palette loaded.');
      $('generate').focus();
    });
    use.setAttribute('aria-label', 'Use saved palette ' + (i + 1) + ': ' + p.join(', '));
    const remove = button('Delete', 'quiet', () => {
      saved.splice(i, 1);
      const ok = writeStorage('palettes', saved);
      renderSaved(i);
      announce('savedStatus', ok ? 'Saved palette deleted.' : 'Deleted for this session only. Browser storage is unavailable.');
    });
    remove.setAttribute('aria-label', 'Delete saved palette ' + (i + 1));
    row.append(chips, use, remove);
    target.append(row);
    buttons.push(remove);
  });
  if (focusIndex !== undefined && buttons.length) buttons[Math.min(focusIndex, buttons.length - 1)].focus();
}
function renderMarkers(focusIndex) {
  const t = $('markers');
  t.replaceChildren();
  if (!markers.length) {
    t.append(el('p', 'No markers yet. Add your first swatch above.', 'subtle'));
    if (focusIndex !== undefined) $('code').focus();
  }
  const buttons = [];
  markers.forEach((m, i) => {
    const row = el('div', undefined, 'marker');
    const remove = button('Remove', 'quiet', () => {
      markers.splice(i, 1);
      const ok = writeStorage('markers', markers);
      renderMarkers(i);
      if (matched) renderMatches();
      announce('markerStatus', ok ? 'Marker removed.' : 'Removed for this session only. Browser storage is unavailable.');
    });
    remove.setAttribute('aria-label', 'Remove ' + m.brand + ' ' + m.code);
    row.append(dot(m.color), el('span', m.brand + ' · ' + m.code + ' · ' + m.color), remove);
    t.append(row);
    buttons.push(remove);
  });
  if (focusIndex !== undefined && buttons.length) buttons[Math.min(focusIndex, buttons.length - 1)].focus();
}
$('markerForm').addEventListener('submit', e => {
  e.preventDefault();
  const brand = $('brand').value.trim(), code = $('code').value.trim(), color = $('color').value.toUpperCase();
  if (!brand || !code || !HEX.test(color)) {
    announce('markerStatus', 'Enter both a brand and marker code.');
    return;
  }
  const found = markers.findIndex(m => m.brand.toLowerCase() === brand.toLowerCase() && m.code.toLowerCase() === code.toLowerCase());
  if (found < 0 && markers.length >= 1000) return announce('markerStatus', 'Marker limit reached (1,000). Remove a marker to add another.');
  const marker = {brand, code, color};
  if (found >= 0) markers[found] = marker;
  else markers.push(marker);
  const ok = writeStorage('markers', markers);
  renderMarkers();
  $('code').value = '';
  $('code').focus();
  if (matched) renderMatches();
  announce('markerStatus', (found >= 0 ? 'Marker updated.' : 'Marker added.') +
    (ok ? '' : ' Changes apply to this session only. Browser storage is unavailable.'));
});
$('print').addEventListener('click', () => window.print());
function renderMatches() {
  const target = $('matches');
  target.replaceChildren();
  if (!markers.length) return announce('matchStatus', 'Add at least one marker to compare.');
  palette.forEach(c => {
    const m = C.nearest(c, markers);
    const row = el('div', undefined, 'comparison');
    row.append(dot(c), el('span', c, 'mono'), el('span', '→'), dot(m.color),
      el('span', m.brand + ' ' + m.code + ' (' + m.color + ') · ΔE ' + m.distance.toFixed(1)));
    target.append(row);
  });
  announce('matchStatus', 'Matches follow your current palette and saved swatches.');
}
$('match').addEventListener('click', () => { matched = true; renderMatches(); });

$('photo').addEventListener('change', async () => {
  const file = $('photo').files[0], request = ++photoRequest;
  if (!file) return;
  if (file.size > 15 * 1024 * 1024) return announce('photoStatus', 'Choose an image under 15 MB.');
  const url = URL.createObjectURL(file);
  announce('photoStatus', 'Reading your photo on this device…');
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    if (request !== photoRequest) { URL.revokeObjectURL(url); return; }
    const ratio = Math.min(1, 160 / Math.max(image.width, image.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(image.width * ratio));
    canvas.height = Math.max(1, Math.round(image.height * ratio));
    const ctx = canvas.getContext('2d', { willReadFrequently:true });
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    const colors = C.extract(ctx.getImageData(0, 0, canvas.width, canvas.height).data);
    if (!colors.length) throw Error('No opaque colors');
    setTheme('', colors, 'Photo palette loaded.');
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = url;
    $('photoPreview').src = url;
    $('photoPreview').hidden = false;
    announce('photoStatus', 'Extracted ' + colors.length + (colors.length === 1 ? ' color.' : ' colors.'));
  } catch {
    URL.revokeObjectURL(url);
    if (request === photoRequest) announce('photoStatus', 'Could not read this image. Try a JPG or PNG.');
  }
});

renderPalette();
renderMarkers();
renderSaved();

function designRecipe(start,end,mode) {
  const channels=color=>color.slice(1).match(/../g).map(value=>parseInt(value,16));
  const a=channels(start), b=channels(end);
  if(mode==='gradient')return Array.from({length:6},(_,i)=>C.hex(...a.map((v,k)=>v+(b[k]-v)*i/5)));
  const [r,g,blue]=a.map(value=>value/255), max=Math.max(r,g,blue), min=Math.min(r,g,blue), d=max-min;
  const h=!d?0:max===r?(g-blue)/d:max===g?2+(blue-r)/d:4+(r-g)/d;
  const offsets={analogous:[-36,-18,0,12,24,36],complementary:[0,0,0,180,180,180],triad:[0,0,120,120,240,240]};
  const l0=(max+min)/2, s=d?d/(1-Math.abs(2*l0-1)):0;
  return offsets[mode].map((offset,i)=>{
    const hue=((h*60+offset)%360+360)%360, light=Math.min(.88,Math.max(.12,l0+[.18,.05,-.10,.14,0,-.15][i]));
    const amplitude=s*Math.min(light,1-light);
    const channel=n=>{const k=(n+hue/30)%12;return 255*(light-amplitude*Math.max(-1,Math.min(k-3,9-k,1)));};
    return C.hex(channel(0),channel(8),channel(4));
  });
}
$('create-recipe').onclick=()=>{
  let colors=designRecipe($('recipe-start').value,$('recipe-end').value,$('recipe-mode').value);
  if($('owned-only').checked){
    if(!markers.length){announce('status','Add at least one marker to your inventory.');return;}
    colors=colors.map(color=>C.nearest(color,markers).color);
  }
  cancelPendingPhoto();setTheme('',colors,'Palette ready.');
};
$('share-palette').onclick=()=>{
  const url=new URL('index.html',location.href);url.hash='palette='+palette.map(c=>c.slice(1)).join('-');
  $('share-output').hidden=false;$('palette-url').value=url.href;$('palette-url').select();
};
function importSharedPalette() {
  const match=/^#palette=([a-f0-9]{6}(?:-[a-f0-9]{6}){0,5})$/i.exec(location.hash);
  if(match){cancelPendingPhoto();setTheme('',match[1].split('-').map(c=>'#'+c.toUpperCase()),'Shared palette loaded.');}
}
window.addEventListener('hashchange',importSharedPalette);importSharedPalette();
$('export-card').onclick=()=>{
  const card=document.createElement('canvas');card.width=720;card.height=320;
  const ctx=card.getContext('2d');ctx.fillStyle='#F8F5EB';ctx.fillRect(0,0,720,320);
  ctx.fillStyle='#274538';ctx.font='36px Georgia';ctx.fillText('HueClub  /  Palette study',24,56);
  const width=672/palette.length;
  palette.forEach((color,i)=>{ctx.fillStyle=color;ctx.fillRect(24+i*width,88,width,150);ctx.fillStyle='#20352E';ctx.font='16px monospace';ctx.fillText(color,28+i*width,268);});
  // Three signature pixels identify an original card and its swatch count.
  ctx.fillStyle='#484355';ctx.fillRect(0,319,1,1);ctx.fillStyle='#50414C';ctx.fillRect(1,319,1,1);
  ctx.fillStyle=C.hex(palette.length,0,0);ctx.fillRect(2,319,1,1);
  card.toBlob(blob=>{if(!blob)return;const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download='hueclub-palette.png';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);});
};
$('import-card').onchange=async event=>{
  const file=event.target.files[0];if(!file)return;
  event.target.value='';cancelPendingPhoto();const version=photoRequest;
  const url=URL.createObjectURL(file);
  try{
    if(file.size>4000000)throw Error();
    const img=new Image();img.src=url;await img.decode();if(version!==photoRequest)return;
    if(img.width!==720||img.height!==320)throw Error();
    const canvas=document.createElement('canvas');canvas.width=720;canvas.height=320;
    const ctx=canvas.getContext('2d');ctx.drawImage(img,0,0);
    const pixel=(x,y)=>Array.from(ctx.getImageData(x,y,1,1).data).slice(0,3);
    const n=pixel(2,319)[0];
    if(C.hex(...pixel(0,319))!=='#484355'||C.hex(...pixel(1,319))!=='#50414C'||n<1||n>6)throw Error();
    const colors=Array.from({length:n},(_,i)=>C.hex(...pixel(Math.floor(24+(i+.5)*672/n),160)));
    setTheme('',colors,'Palette card restored.');
  }catch{if(version===photoRequest)announce('status','Choose an original HueClub palette PNG.');}finally{URL.revokeObjectURL(url);}
};