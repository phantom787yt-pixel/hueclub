// Optional browser smoke test. Requires Playwright and its Chromium headless shell.
// Run from repo root after: python3 build.py --origin https://hueclub.onrender.com
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const fs = require('node:fs/promises');
const path = require('node:path');
const pages = ['/', '/guides.html', '/swatch.html', '/privacy.html', '/alcohol-marker-color-palettes.html', '/alcohol-marker-color-matching.html', '/printable-alcohol-marker-swatch-chart.html','/coloring-project-journal.html','/free-alcohol-marker-starter-kit.html'];
const pngData = async page => Buffer.from(
  (await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width=20; canvas.height=20;
    const ctx=canvas.getContext('2d');
    ctx.fillStyle='#ff0000'; ctx.fillRect(0,0,10,20);
    ctx.fillStyle='#0000ff'; ctx.fillRect(10,0,10,20);
    return canvas.toDataURL().split(',')[1];
  })), 'base64');
(async () => {
  const server = spawn('python3', ['-u','-m','http.server','0','--bind','127.0.0.1','--directory','public'], {stdio:['ignore','pipe','ignore']});
  let browser;
  try {
    const base = await new Promise((resolve, reject) => {
      const timeout=setTimeout(()=>reject(Error('HTTP server startup timed out')),5000);
      server.once('error',reject);
      server.stdout.on('data', data=> {
        const match=String(data).match(/port (\d+)/);
        if (match) { clearTimeout(timeout); resolve('http://127.0.0.1:'+match[1]); }
      });
    });
    browser = await chromium.launch(process.env.STUDIO_CHROMIUM_EXECUTABLE ? {executablePath:process.env.STUDIO_CHROMIUM_EXECUTABLE} : {});
    const mobile = await browser.newContext({viewport:{width:320,height:720}, isMobile:true, hasTouch:true, permissions:['clipboard-read','clipboard-write']});
    const page = await mobile.newPage();
    const errors=[], external=[];
    page.on('pageerror', err=>errors.push(err.message));
    page.on('request', req=>{if (/^https?:/.test(req.url()) && !req.url().startsWith(base+'/')) external.push(req.url());});
    assert.equal((await page.goto(base)).status(),200);
    assert.equal(await page.locator('h1').textContent(), 'Make every coloring page your favorite.');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),320, JSON.stringify(await page.evaluate(()=>[...document.querySelectorAll('body *')].map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().left,e.getBoundingClientRect().right]).filter(x=>x[4]>320.5).slice(0,12))));
    const colors = ()=>page.locator('.hex-button').allTextContents();
    await page.getByRole('button',{name:'Secret garden'}).click();
    const first=await colors();
    await page.getByRole('button',{name:/^Lock color 1,/}).click();
    await page.getByRole('button',{name:'Reroll unlocked'}).click();
    const second=await colors();
    assert.equal(second[0],first[0]);
    assert.ok(second.slice(1).every((c,i)=>c!==first[i+1]));
    await page.getByRole('button',{name:/^Select color 1,/}).click();
    await page.getByRole('button',{name:'Sky',exact:true}).click();
    const fill = row=>page.locator('[data-region="0"]').evaluate(e=>getComputedStyle(e).fill);
    const rgb = await page.evaluate(color=>{const x=document.createElement('i');x.style.color=color;document.body.append(x);const z=getComputedStyle(x).color;x.remove();return z;},second[0]);
    assert.equal(await fill(),rgb);
    await page.getByRole('button',{name:'Reset scene colors'}).click();
    assert.notEqual(await fill(),rgb);
    await page.locator('[data-region="0"]').click({position:{x:16,y:17}});
    assert.equal(await fill(),rgb);
    await page.getByRole('button',{name:'Reset scene colors'}).click();
    await page.getByRole('button',{name:/^Copy color 1,/}).click();
    assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),second[0]);
    await page.getByRole('button',{name:'Save palette'}).click();
    const downloaded=page.waitForEvent('download');
    await page.getByRole('button',{name:'Export CSV'}).click();
    const csv = await downloaded;
    assert.equal(csv.suggestedFilename(),'hueclub-palette.csv');
    assert.equal(await fs.readFile(await csv.path(),'utf8'),'Color\n'+second.join('\n')+'\n');
    await page.getByRole('textbox',{name:'Brand'}).fill('Personal');
    await page.getByRole('textbox',{name:'Marker code'}).fill('R12');
    await page.locator('#color').fill(second[0]);
    await page.getByRole('button',{name:'Add marker'}).click();
    await page.getByRole('button',{name:'Match my palette'}).click();
    assert.equal(await page.locator('#matches .comparison').count(),6);
    assert.match(await page.locator('#matches .comparison').first().textContent(),/Personal R12 .*ΔE 0\.0/);
    await page.reload();
    assert.match(await page.locator('#markers').textContent(),/Personal · R12/);
    await page.getByRole('button',{name:/^Use saved palette/}).click();
    assert.deepEqual(await colors(),second);
    await page.locator('summary').click();
    await page.locator('#photo').setInputFiles({name:'inspiration.png',mimeType:'image/png',buffer:await pngData(page)});
    await page.waitForFunction(()=>document.querySelector('#photoStatus').textContent==='Extracted 2 colors.');
    assert.deepEqual((await colors()).sort(),['#0000FF','#FF0000']);
    await page.getByRole('button',{name:'Match my palette'}).click();
    assert.equal(await page.locator('#matches .comparison').count(),2);
    const desktop = await browser.newPage({viewport:{width:1440,height:900}});
    for(const route of pages){
      assert.equal((await desktop.goto(base+route)).status(),200,route);
      assert.equal(await desktop.locator('link[rel=canonical]').getAttribute('href'),'https://hueclub.onrender.com'+route,route);
    }
    await desktop.goto(base+'/swatch.html');
    assert.equal(await desktop.locator('.cell').count(),48);
    for(const route of ['/dashboard.html','/snapshot.json','/private/dashboard.html','/hueclub-launch/']){
      assert.equal((await desktop.request.get(base+route)).status(),404,route);
    }
    assert.deepEqual(errors,[]);
    assert.deepEqual(external,[]);
    if(process.env.STUDIO_SCREENSHOT_DIR){
      await desktop.goto(base);
      await desktop.screenshot({path:path.join(process.env.STUDIO_SCREENSHOT_DIR,'hueclub-desktop.png'),fullPage:true});
      await page.goto(base);
      await page.screenshot({path:path.join(process.env.STUDIO_SCREENSHOT_DIR,'hueclub-mobile.png'),fullPage:true});
    }
    console.log('HueClub Chromium smoke passed: 320px layout, presets, locks, reroll, scene painting, clipboard, save/reload, CSV, exact marker match, local photo, public routes/canonicals, 48 swatches, owner paths denied and no external requests.');
  } finally { if(browser) await browser.close(); server.kill(); }
})().catch(err=>{console.error(err);process.exitCode=1});
