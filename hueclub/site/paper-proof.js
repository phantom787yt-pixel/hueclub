'use strict';
const field = id => document.getElementById(id);
const page = field('page');
const pen = page.getContext('2d', {willReadFrequently:true});
const note = message => { field('status').textContent = message; };
const validColor = value => typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value);
let base, used = [], history = [], cursor = [0,0], request = 0;
function legend() {
  const box = field('legend');
  box.replaceChildren();
  for (const item of used) {
    const chip = document.createElement('span'), dot = document.createElement('i');
    chip.className = 'chip';
    dot.style.backgroundColor = item.color;
    chip.append(dot, document.createTextNode(item.label || item.color));
    box.append(chip);
  }
  field('undo').disabled = !history.length;
}
function reset() {
  history = []; used = []; cursor = [Math.floor(page.width/2),Math.floor(page.height/2)];
  field('position').textContent = ''; field('proofBox').hidden = true;
  field('proof').removeAttribute('src'); field('notes').value = ''; legend();
}
function practice() {
  page.width = 640; page.height = 420;
  pen.fillStyle = '#fff'; pen.fillRect(0,0,640,420);
  pen.strokeStyle = '#333'; pen.lineWidth = 5; pen.strokeRect(28,28,584,364);
  for (const [x,y,r] of [[260,210,134],[380,210,134],[320,210,58]]) {
    pen.beginPath(); pen.arc(x,y,r,0,2*Math.PI); pen.stroke();
  }
  base = pen.getImageData(0,0,page.width,page.height); reset();
}
function fill(x,y) {
  const w = page.width, h = page.height, start = y*w+x;
  const pixels = base.data;
  const editable = pos => Math.min(pixels[pos*4],pixels[pos*4+1],pixels[pos*4+2]) >= 180;
  if (!editable(start)) { note('Choose a light area inside the outline.'); return; }
  const current = pen.getImageData(0,0,w,h), color = field('ink').value;
  const rgb = color.slice(1).match(/../g).map(v => parseInt(v,16));
  const next = new ImageData(new Uint8ClampedArray(current.data),w,h);
  const queue = new Int32Array(w*h), seen = new Uint8Array(w*h);
  let head=0, tail=0;
  function enqueue(pos) {
    if (seen[pos] || !editable(pos)) return;
    seen[pos]=1; queue[tail++]=pos;
  }
  enqueue(start);
  while (head<tail) {
    const pos = queue[head++], col = pos%w;
    for(let c=0;c<3;c++) next.data[pos*4+c] = rgb[c]*pixels[pos*4+c]/255;
    if(col>0) enqueue(pos-1);
    if(col+1<w) enqueue(pos+1);
    if(pos>=w) enqueue(pos-w);
    if(pos+w<w*h) enqueue(pos+w);
  }
  history.push({image:current,used:used.slice()});
  if(history.length>6) history.shift();
  pen.putImageData(next,0,0);
  const label = field('code').value.trim() || color;
  if(!used.some(item=>item.color===color && item.label===label)) used.push({color,label});
  legend(); note('Applied '+label+'.');
}
page.addEventListener('click', event => {
  const rect=page.getBoundingClientRect();
  cursor=[Math.min(page.width-1,Math.max(0,Math.floor((event.clientX-rect.left)*page.width/rect.width))), Math.min(page.height-1,Math.max(0,Math.floor((event.clientY-rect.top)*page.height/rect.height)))];
  fill(...cursor);
});
page.onkeydown = event => {
  const steps={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
  if(event.key==='Enter') {event.preventDefault(); fill(...cursor); return;}
  if(!Object.hasOwn(steps,event.key)) return;
  event.preventDefault();
  const step = event.shiftKey ? 1 : 10;
  cursor=cursor.map((value,i)=>Math.max(0,Math.min((i?page.height:page.width)-1,value+step*steps[event.key][i])));
  field('position').textContent='Position '+cursor.join(', ');
};
field('undo').onclick=()=>{const last=history.pop(); if(last){pen.putImageData(last.image,0,0);used=last.used;legend();note('Last fill undone.');}};
function imageCanvas(image) {
  const scale=Math.min(1,1000/Math.max(image.width,image.height));
  const canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(image.width*scale)); canvas.height=Math.max(1,Math.round(image.height*scale));
  const ctx=canvas.getContext('2d'); ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);
  ctx.drawImage(image,0,0,canvas.width,canvas.height); return canvas;
}
async function decode(url) {
  const im=new Image(); im.src=url; await im.decode(); return imageCanvas(im);
}
function showArt(canvas) {
  page.width=canvas.width;page.height=canvas.height;pen.drawImage(canvas,0,0);
  base=pen.getImageData(0,0,page.width,page.height);reset();
}
function showProof(canvas) {
  field('proof').src=canvas.toDataURL('image/jpeg',.88);field('proofBox').hidden=false;
}
function upload(id,handle) {
  field(id).onchange=async event=>{
    const file=event.target.files[0];if(!file)return;
    event.target.value='';
    const version=++request;
    try{
      if(file.size>24*1024*1024)throw Error();
      await handle(file,()=>version===request);
    }catch{if(version===request)note('Could not open that file. Choose a supported file under 24 MB.');}
  };
}
for(const id of ['art','photo']) upload(id,async(file,active)=>{
  if(!['image/png','image/jpeg','image/webp'].includes(file.type))throw Error();
  const url=URL.createObjectURL(file);
  try{const canvas=await decode(url);if(active()){if(id==='art')showArt(canvas);else showProof(canvas);note('Image ready.');}}
  finally{URL.revokeObjectURL(url);}
});
function download(blob,name) {
  const link=document.createElement('a'), url=URL.createObjectURL(blob);
  link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
field('save').onclick=()=>{
  const source=document.createElement('canvas');source.width=page.width;source.height=page.height;
  source.getContext('2d').putImageData(base,0,0);
  const data={format:'HueClubPaper1',art:source.toDataURL(),plan:page.toDataURL(),photo:field('proof').getAttribute('src'),notes:field('notes').value,used};
  download(new Blob([JSON.stringify(data)],{type:'application/json'}),'hueclub-paper-project.json');
};
upload('restore',async(file,active)=>{
  const data=JSON.parse(await file.text());
  const localImage=value=>typeof value==='string' && /^data:image\/(png|jpeg);base64,/.test(value);
  if(data.format!=='HueClubPaper1'||!localImage(data.art)||!localImage(data.plan)||(data.photo&&!localImage(data.photo))||typeof data.notes!=='string'||!Array.isArray(data.used)||!data.used.every(item=>item&&validColor(item.color)&&typeof item.label==='string'&&item.label.length<=80))throw Error();
  const [art,plan,photo]=await Promise.all([decode(data.art),decode(data.plan),data.photo?decode(data.photo):null]);
  if(!active())return;
  if(art.width!==plan.width||art.height!==plan.height)throw Error();
  showArt(art);pen.drawImage(plan,0,0);if(photo)showProof(photo);
  field('notes').value=data.notes.slice(0,4000);used=data.used;legend();note('Project restored.');
});
field('png').onclick=()=>page.toBlob(blob=>{if(blob)download(blob,'hueclub-color-plan.png');});
field('print').onclick=()=>window.print();
let markers=[];
try{markers=JSON.parse(localStorage.getItem('hueclub.markers')||'[]').filter(m=>m&&validColor(m.color)&&typeof m.code==='string'&&typeof m.brand==='string').slice(0,1000);}catch{}
for(const [index,marker] of markers.entries()) field('inventory').add(new Option(marker.brand+' '+marker.code,String(index)));
field('inventory').onchange=()=>{const marker=markers[field('inventory').value];if(marker){field('ink').value=marker.color;field('code').value=(marker.brand+' '+marker.code).slice(0,80);}};
field('ink').oninput=()=>{field('inventory').selectedIndex=0;field('code').value='';};
practice();

function targetHex(text) {
  const raw=text.trim();
  if(validColor(raw))return raw;
  const m=/^(rgb|cmyk)\(([^)]+)\)$/i.exec(raw);
  if(!m)return null;
  const parts=m[2].split(',').map(n=>n.trim());
  if(!parts.every(n=>/^\d+(\.\d+)?$/.test(n)))return null;
  const values=parts.map(Number);
  if(m[1].toLowerCase()==='rgb'){
    return values.length===3&&values.every(n=>Number.isInteger(n)&&n<=255)?HueColors.hex(...values):null;
  }
  if(values.length!==4||values.some(n=>n>100))return null;
  return HueColors.hex(...values.slice(0,3).map(n=>255*(1-n/100)*(1-values[3]/100)));
}
field('match').onclick=()=>{
  const hex=targetHex(field('target').value||field('ink').value), out=field('matches');
  if(!hex){out.textContent='Enter six HEX digits after #, RGB values from 0 to 255, or four CMYK percentages from 0 to 100.';return;}
  if(!markers.length){out.textContent='Add your markers in the HueClub studio, then reopen Paper Proof.';return;}
  const closest=HueColors.nearest(hex,markers), light=HueColors.lab(closest.color)[0];
  out.replaceChildren();
  for(const [label,marker] of [['Lighter',HueColors.nearest(hex,markers.filter(m=>HueColors.lab(m.color)[0]>light+5))],['Closest',closest],['Darker',HueColors.nearest(hex,markers.filter(m=>HueColors.lab(m.color)[0]<light-5))]]){
    if(!marker)continue;
    const b=document.createElement('button');b.type='button';b.textContent=label+' · '+marker.brand+' '+marker.code;
    b.onclick=()=>{field('ink').value=marker.color;field('code').value=(marker.brand+' '+marker.code).slice(0,80);note('Ready to fill with '+marker.code+'.');};out.append(b);
  }
};
field('compare').onclick=()=>{
  const norm=s=>s.trim().toUpperCase(), brand=norm(field('line').value);
  const out=field('comparison');
  if(!brand){out.textContent='Enter the brand or line to compare.';return;}
  const owned=new Set(markers.filter(m=>norm(m.brand)===brand).map(m=>norm(m.code)));
  const sets=['setA','setB'].map(id=>new Set(field(id).value.split(/[,\n]/).map(norm).filter(Boolean)));
  if(sets.some(set=>!set.size)){out.textContent='Enter marker codes in both sets.';return;}
  const extra=sets.map(set=>[...set].filter(code=>!owned.has(code)));
  out.textContent='First set adds '+extra[0].length+' ('+(extra[0].join(', ')||'none')+'). Second set adds '+extra[1].length+' ('+(extra[1].join(', ')||'none')+'). Buying both adds '+new Set(extra.flat()).size+' distinct codes.';
};
const sheet=field('sheet');
const samplePen=sheet.getContext('2d',{willReadFrequently:true});
let sample=null;
function showSample(xPercent,yPercent) {
  if(sheet.hidden)return;
  if(![xPercent,yPercent].every(n=>Number.isFinite(n)&&n>=0&&n<=100)){field('swatchStatus').textContent='Choose a position from 0 to 100 percent.';return;}
  const x=Math.round(xPercent*(sheet.width-1)/100),y=Math.round(yPercent*(sheet.height-1)/100);
  const originX=Math.max(0,x-2),originY=Math.max(0,y-2);
  const {data}=samplePen.getImageData(originX,originY,Math.min(sheet.width-originX,5),Math.min(sheet.height-originY,5));
  const sums=[0,0,0];
  for(let i=0;i<data.length;i+=4)for(let channel=0;channel<3;channel++)sums[channel]+=data[i+channel];
  sample=HueColors.hex(...sums.map(sum=>sum/(data.length/4)));
  field('sampleResult').textContent=sample;
  field('sampleResult').style.borderLeft='1.5em solid '+sample;
  field('addSample').disabled=false;
}
upload('swatchFile',async(file,active)=>{
  if(!['image/png','image/jpeg','image/webp'].includes(file.type))throw Error();
  const url=URL.createObjectURL(file);
  try{
    const image=await decode(url);if(!active())return;
    sheet.width=image.width;sheet.height=image.height;sheet.hidden=false;samplePen.drawImage(image,0,0);
    sample=null;field('sampleResult').textContent='';field('sampleResult').style.borderLeft='';field('addSample').disabled=true;
    field('swatchStatus').textContent='Choose a swatch.';
  }finally{URL.revokeObjectURL(url);}
});
sheet.onclick=event=>{
  const rect=sheet.getBoundingClientRect();
  const x=100*(event.clientX-rect.left)/rect.width,y=100*(event.clientY-rect.top)/rect.height;
  field('sampleX').value=x.toFixed(1);field('sampleY').value=y.toFixed(1);showSample(x,y);
};
field('sampleButton').onclick=()=>showSample(field('sampleX').valueAsNumber,field('sampleY').valueAsNumber);
field('addSample').onclick=()=>{
  const brand=field('swatchBrand').value.trim(),code=field('swatchCode').value.trim(),paper=field('swatchPaper').value.trim();
  const out=field('swatchStatus');
  if(!sample||!brand||!code){out.textContent='Select a color and enter a brand and code.';return;}
  const entry={brand:paper?brand+' · '+paper:brand,code,color:sample};
  try{
    const stored=JSON.parse(localStorage.getItem('hueclub.markers')||'[]');
    if(!Array.isArray(stored))throw Error();
    if(stored.some(m=>m&&m.brand===entry.brand&&m.code===code)){out.textContent='This code and paper are already in your inventory.';return;}
    if(stored.length>=1000){out.textContent='Your inventory already contains 1,000 entries.';return;}
    stored.push(entry);localStorage.setItem('hueclub.markers',JSON.stringify(stored));
    const index=markers.push(entry)-1;
    field('inventory').add(new Option(entry.brand+' '+code,String(index)));
    field('inventory').value=String(index);field('inventory').onchange();out.textContent='Saved '+code+' to your inventory.';
  }catch{out.textContent='Could not save the sample in this browser.';}
};

field('preset').onclick=()=>{
  field('line').value='Ohuhu Honolulu';
  field('setA').value='Y111, Y26, Y216, YR313, R014, R210, R413, RV08, RV311, V010, V18, V416, BV310, B08, B111, BG114, BG311, G36, G310, G312, G410, CG18, BGY24, 120';
  field('setB').value='Y07, Y111, Y26, Y213, Y216, YR07, YR112, YR39, YR313, YR515, E415, R014, R28, R210, R215, R412, R413, R514, RV08, RV212, RV311, RV314, V010, V13, V18, V416, BV38, BV310, B08, B111, B115, BG114, BG311, G114, G36, G310, G312, G315, G49, G410, YG012, YG211, YG510, CG18, BGY24, YGY11, WG10, 120';
  field('compare').click();
};
