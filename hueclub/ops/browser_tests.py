"""Browser regression tests against either the CI build or the production website."""
import os, re, struct, zlib, unittest
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE=os.environ.get('HUECLUB_TEST_ORIGIN','http://127.0.0.1:8080').rstrip('/')
DIGITAL_CATALOG='catalog.html'
def png_fixture():
    def chunk(kind, data):
        return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
    row=b'\x00'+b'\xff\x00\x00'*8+b'\x00\x00\xff'*8
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',16,16,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(row*16))+chunk(b'IEND',b'')

class StudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw=sync_playwright().start()
        executable=os.environ.get('HUECLUB_TEST_CHROMIUM')
        cls.browser=cls.pw.chromium.launch(executable_path=executable)
    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
    def setUp(self):
        self.context=self.browser.new_context(viewport={'width':1280,'height':900},accept_downloads=True)
        self.page=self.context.new_page()
        self.errors=[]
        self.page.on('pageerror',lambda error:self.errors.append(str(error)))
        self.page.goto(BASE,wait_until='domcontentloaded')
        expect(self.page.locator('#palette .swatch')).to_have_count(6)
    def tearDown(self):
        self.context.close()
        self.assertEqual(self.errors,[])
    def test_palette_save_reload_restore_and_csv(self):
        p=self.page
        p.locator('[data-theme="winter"]').click()
        original=p.locator('#palette .hex-button').all_text_contents()
        self.assertEqual(len(original),6)
        p.locator('#save').click()
        expect(p.locator('#saved').get_by_role('button',name=re.compile('^Use saved palette'))).to_have_count(1)
        p.reload()
        p.locator('#saved').get_by_role('button',name=re.compile('^Use saved palette')).click()
        self.assertEqual(p.locator('#palette .hex-button').all_text_contents(),original)
        with p.expect_download() as download:
            p.locator('#export').click()
        file=download.value
        self.assertEqual(file.suggested_filename,'hueclub-palette.csv')
        self.assertEqual(Path(file.path()).read_text().splitlines(),['Color']+original)
        p.locator('#saved').get_by_role('button',name=re.compile('^Delete saved palette')).click()
        p.reload()
        expect(p.locator('#saved')).to_contain_text('No saved palettes yet.')
    def test_markers_match_persist_update_remove(self):
        p=self.page
        def add(color):
            p.locator('#brand').fill('Test brand')
            p.locator('#code').fill('T01')
            p.locator('#color').fill(color)
            p.locator('#markerForm button[type=submit]').click()
        add('#ff0000')
        add('#0000ff')
        expect(p.locator('#markers .marker')).to_have_count(1)
        expect(p.locator('#markers')).to_contain_text('#0000FF')
        p.reload()
        expect(p.locator('#markers')).to_contain_text('Test brand')
        p.locator('#match').click()
        expect(p.locator('#matches .comparison')).to_have_count(6)
        expect(p.locator('#matches')).to_contain_text('Test brand T01')
        p.locator('#markers').get_by_role('button',name=re.compile('^Remove')).click()
        expect(p.locator('#matches .comparison')).to_have_count(0)
        p.reload()
        expect(p.locator('#markers')).to_contain_text('No markers yet')
    def test_local_photo_extraction(self):
        p=self.page
        p.locator('details.photo summary').click()
        p.locator('#photo').set_input_files({'name':'fixture.png','mimeType':'image/png','buffer':png_fixture()})
        expect(p.locator('#photoStatus')).to_contain_text('Extracted 2 colors')
        expect(p.locator('#photoPreview')).to_be_visible()
        self.assertEqual(set(p.locator('#palette .hex-button').all_text_contents()),{'#FF0000','#0000FF'})
    def test_mobile_layout_and_printable(self):
        p=self.page
        for width in (320, 375, 768, 1440):
            p.set_viewport_size({'width':width,'height':812})
            for path in ('/','/guides.html','/swatch.html','/privacy.html','/alcohol-marker-color-matching.html','/alcohol-marker-color-palettes.html','/printable-alcohol-marker-swatch-chart.html','/coloring-project-journal.html','/free-alcohol-marker-starter-kit.html'):
                response=p.goto(BASE+path,wait_until='domcontentloaded')
                self.assertEqual(response.status,200,path)
                self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'),(width,path))
                expect(p.locator('link[rel=canonical]')).to_have_count(1)
        p.goto(BASE+'/swatch.html')
        expect(p.locator('#grid .cell')).to_have_count(48)
    def test_locked_colors_and_scene(self):
        p=self.page
        p.locator('[data-theme="garden"]').click()
        colors=p.locator('#palette .hex-button')
        original=colors.all_text_contents()
        p.get_by_role('button',name=re.compile('^Lock color 1,')).click()
        p.locator('#generate').click()
        changed=colors.all_text_contents()
        self.assertEqual(changed[0],original[0])
        self.assertTrue(all(a!=b for a,b in zip(original[1:],changed[1:])))
        p.get_by_role('button',name=re.compile('^Select color 1,')).click()
        p.get_by_role('button',name='Sky',exact=True).click()
        actual=p.locator('[data-region="0"]').evaluate('(el)=>getComputedStyle(el).fill')
        expected=p.evaluate("(hex)=>'rgb('+[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)).join(', ')+')'",changed[0])
        self.assertEqual(actual,expected)
        p.get_by_role('button',name='Reset scene colors').click()
        self.assertNotEqual(p.locator('[data-region="0"]').evaluate('(el)=>getComputedStyle(el).fill'),expected)
    def test_journal_save_restore_and_inventory(self):
        p=self.page
        p.locator('#save').click()
        p.locator('#brand').fill('Test brand')
        p.locator('#code').fill('R01')
        p.locator('#color').fill('#ff0000')
        p.locator('#markerForm button[type=submit]').click()
        p.goto(BASE+'/coloring-project-journal.html')
        expect(p.locator('#coverage')).to_contain_text('1 saved swatches')
        p.locator('#name').fill('Winter test')
        p.locator('#state').select_option('Completed')
        p.locator('#usePalette').click()
        expect(p.locator('#recipe .recipe')).to_have_count(6)
        p.locator('#recipe [data-field=code]').first.fill('R01')
        p.locator('#photo').set_input_files({'name':'fixture.png','mimeType':'image/png','buffer':png_fixture()})
        expect(p.locator('#status')).to_contain_text('Reference image prepared')
        p.locator('#form button[type=submit]').click()
        expect(p.locator('#status')).to_contain_text('Project saved')
        p.reload()
        p.locator('#projects button').first.click()
        expect(p.locator('#name')).to_have_value('Winter test')
        expect(p.locator('#preview')).to_be_visible()
        p.evaluate('window.print=()=>{}')
        p.locator('#print').click()
        expect(p.locator('#printCard')).to_contain_text('Winter test')
        with p.expect_download() as download:
            p.locator('#export').click()
        self.assertEqual(download.value.suggested_filename,'hueclub-projects.json')
        backup=Path(download.value.path()).read_bytes()
        p.once('dialog',lambda d:d.accept())
        p.locator('#delete').click()
        expect(p.locator('#count')).to_contain_text('0 projects')
        p.locator('#backupFile').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':backup})
        expect(p.locator('#count')).to_contain_text('1 projects')
        p.locator('#backupFile').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':backup})
        expect(p.locator('#libraryStatus')).to_contain_text('0 projects imported')
        expect(p.locator('#count')).to_contain_text('1 projects')
    def test_free_starter_kit_and_bundle_path(self):
        p=self.page
        p.get_by_role('link',name='Get the free starter kit').click()
        expect(p.locator('h1')).to_contain_text('free alcohol marker starter kit')
        expect(p.locator('.sheet')).to_have_count(3)
        expect(p.locator('#recipe .sample')).to_have_count(6)
        expect(p.locator('#challenge svg')).to_be_visible()
        p.evaluate("window.print=()=>{window.printCalled=true}")
        p.emulate_media(media='print')
        expect(p.locator('.sheet:visible')).to_have_count(3)
        p.emulate_media(media='screen')
        p.locator('[data-sheet=blend]').click()
        self.assertTrue(p.evaluate('window.printCalled'))
        p.emulate_media(media='print')
        expect(p.locator('.sheet:visible')).to_have_count(1)
        expect(p.locator('#blend')).to_be_visible()
        p.evaluate("window.dispatchEvent(new Event('afterprint'))")
        expect(p.locator('.sheet:visible')).to_have_count(3)
        p.emulate_media(media='screen')
        p.get_by_role('link',name='Explore the Studio Bundle').click()
        expect(p.locator('#bundle')).to_be_visible()
        expect(p.locator('#bundle h3')).to_contain_text('Complete Marker Studio Bundle')
    def test_custom_swatch_chart(self):
        p=self.page
        p.evaluate("""localStorage.setItem('hueclub.markers',JSON.stringify(Array.from({length:25},(_,i)=>({brand:'Test',code:'M'+(i+1),color:'#123456'}))))""")
        p.goto(BASE+'/swatch.html')
        expect(p.locator('#grid .cell')).to_have_count(48)
        p.locator('#count').select_option('12')
        expect(p.locator('#grid .cell')).to_have_count(12)
        p.locator('#import').click()
        expect(p.locator('#grid .cell small').first).to_have_text('Test M1')
        expect(p.locator('#status')).to_contain_text('25 saved markers')
        p.locator('#batch').select_option('2')
        expect(p.locator('#grid .cell small').first).to_have_text('Test M25')
        expect(p.locator('#grid .cell small').nth(1)).to_have_text('Code: ______')
        p.locator('#paper').select_option('A4')
        self.assertIn('size:A4',p.locator('#page-size').text_content())
        p.emulate_media(media='print')
        expect(p.locator('.controls')).not_to_be_visible()
        expect(p.locator('#grid .cell')).to_have_count(12)
        p.emulate_media(media='screen')
        p.locator('#blank').click()
        expect(p.locator('#grid .cell small').first).to_have_text('Code: ______')
        p.locator('#count').select_option('48')
        expect(p.locator('#grid .cell')).to_have_count(48)
    def test_swatch_conversion_offer_preserves_free_chart(self):
        p=self.page
        requests=[]
        p.on('request',lambda request: requests.append(request.url))
        for width in (320,375,768,1440):
            with self.subTest(width=width):
                p.set_viewport_size({'width':width,'height':812})
                response=p.goto(BASE+'/swatch.html',wait_until='domcontentloaded')
                self.assertEqual(response.status,200)
                self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
                expect(p.locator('#grid .cell')).to_have_count(48)
                expect(p.locator('#count')).to_have_value('48')
                expect(p.locator('#import')).to_be_visible()
                expect(p.locator('#blank')).to_be_visible()
                expect(p.locator('#print')).to_be_visible()
                expect(p.locator('#status')).to_contain_text('blank swatch spaces')
                primary=p.get_by_role('link',name='Get Complete Marker Studio',exact=True)
                expect(primary).to_be_visible()
                expect(primary).to_have_attribute('href','https://payhip.com/b/XJUkn')
                expect(primary).to_have_attribute('referrerpolicy','no-referrer')
                expect(primary).to_have_attribute('rel','noopener noreferrer')
                expect(p.locator('.offer-price')).to_have_text('$2.49')
                secondary=p.get_by_role('link',name='Marker Swatch Library · $1.14',exact=True)
                expect(secondary).to_be_visible()
                expect(secondary).to_have_attribute('href','https://payhip.com/b/I4Rwx')
                expect(p.locator('#offer-catalog-link')).to_have_attribute('href','catalog.html')
                expect(p.locator('#offer-free-link')).to_have_attribute('href','free-alcohol-marker-starter-kit.html')
                if width<=375:
                    self.assertGreaterEqual(primary.bounding_box()['height'],52)
                    self.assertGreaterEqual(secondary.bounding_box()['height'],48)
                    self.assertAlmostEqual(primary.bounding_box()['width'],p.locator('.offer-purchase').bounding_box()['width'],delta=1)
                p.evaluate('window.print=()=>{window.printCalled=true}')
                p.locator('#print').click()
                self.assertTrue(p.evaluate('window.printCalled'))
                p.emulate_media(media='print')
                expect(p.locator('.offer')).not_to_be_visible()
                expect(p.locator('#print')).not_to_be_visible()
                expect(p.locator('#grid .cell')).to_have_count(48)
                p.emulate_media(media='screen')
        self.assertTrue(all(url.startswith(BASE+'/') for url in requests),requests)

    def test_shop_has_no_unapproved_external_links(self):
        p=self.page
        for href in p.locator('#shop a[href]').evaluate_all('(els)=>els.map(a=>a.getAttribute("href"))'):
            if href==DIGITAL_CATALOG:
                continue
            if href.startswith('https://'):
                self.assertRegex(href,r'^https://(?:payhip\.com/b/[A-Za-z0-9_-]+/?|(?:www\.)?etsy\.com/listing/[0-9]+(?:/[A-Za-z0-9_-]+)?/?)$')
            else:
                self.assertIn(href,('swatch.html','free-alcohol-marker-starter-kit.html'))
    def test_catalog_links_and_free_actions(self):
        p=self.page
        paths=(
            ('/', 'Try the free starter kit first', 'free-alcohol-marker-starter-kit.html'),
            ('/guides.html', 'Free alcohol marker starter kit', 'free-alcohol-marker-starter-kit.html'),
            ('/free-alcohol-marker-starter-kit.html', 'Save a project for free', 'coloring-project-journal.html'),
        )
        for route,free_label,free_href in paths:
            with self.subTest(route=route):
                p.goto(BASE+route,wait_until='domcontentloaded')
                catalog=p.get_by_role('link',name='Browse all digital products',exact=True)
                expect(catalog).to_have_count(1)
                expect(catalog).to_be_visible()
                expect(catalog).to_have_attribute('href',DIGITAL_CATALOG)
                expect(p.get_by_role('link',name=free_label,exact=True)).to_have_attribute('href',free_href)
        expect(p.get_by_role('button',name='Print / save all 3 pages')).to_be_visible()
        p.emulate_media(media='print')
        expect(catalog).to_be_hidden()
    def test_public_catalog_filter_sort_and_reset(self):
        p=self.page
        requests=[]
        p.on('request', lambda request: requests.append(request.url))
        p.get_by_role('navigation',name='Studio sections').get_by_role('link',name='Shop',exact=True).click()
        expect(p).to_have_url(BASE+'/catalog.html')
        cards=p.locator('#catalog-items .card')
        total=cards.count()
        self.assertGreaterEqual(total,106)
        urls=cards.locator('.product-cta').evaluate_all('(links) => links.map(a => a.getAttribute("href"))')
        self.assertEqual(len(urls),len(set(urls)))
        self.assertTrue(all(re.fullmatch(r'https://payhip\.com/b/[a-zA-Z0-9_-]+',url) for url in urls))
        category=p.get_by_label('Category')
        expect(category.locator('option')).to_have_count(6)
        category.select_option('bundles')
        visible=p.locator('#catalog-items .card:visible')
        self.assertGreaterEqual(visible.count(),4)
        self.assertTrue(all(r=='bundles' for r in visible.evaluate_all('(rows) => rows.map(r => r.dataset.category)')))
        category.select_option('')
        query=p.get_by_label('Search products')
        query.fill('blénd láb')
        expect(visible).to_have_count(1)
        expect(visible.first).to_contain_text('Blend Lab',ignore_case=True)
        query.fill('not-a-real-product-no-match')
        expect(p.get_by_text('No products match.',exact=False)).to_be_visible()
        p.get_by_role('button',name='Clear filters').click()
        expect(visible).to_have_count(total)
        sort=p.get_by_label('Sort by')
        sort.select_option('price-up')
        a=visible.evaluate_all('(rows) => rows.map(r => Number(r.dataset.price))')
        self.assertEqual(a, sorted(a))
        sort.select_option('price-down')
        b=visible.evaluate_all('(rows) => rows.map(r => Number(r.dataset.price))')
        self.assertEqual(b, sorted(a,reverse=True))
        sort.select_option('title')
        titles=visible.locator('h2').all_text_contents()
        expected=p.evaluate('(titles) => titles.slice().sort(new Intl.Collator("en",{numeric:true,sensitivity:"base"}).compare)',titles)
        self.assertEqual(titles,expected)
        p.set_viewport_size({'width':320,'height':800})
        self.assertTrue(p.evaluate('document.documentElement.scrollWidth === 320'))
        header=p.get_by_role('banner')
        mobile_nav=header.get_by_role('navigation',name='HueClub')
        expect(mobile_nav.get_by_role('link')).to_have_count(3)
        expect(mobile_nav.get_by_role('link',name='Shop')).to_have_attribute('aria-current','page')
        expect(header.locator('.brand, img, svg')).to_have_count(0)
        expect(p.get_by_role('heading',level=1)).to_have_count(1)
        for link in mobile_nav.get_by_role('link').all():
            self.assertGreaterEqual(link.bounding_box()['height'],52)
        group=p.locator('#catalog-controls')
        full_width=group.bounding_box()['width']
        for target in (query, category, sort, p.get_by_role('button',name='Clear filters')):
            with self.subTest(target=target):
                bounds=target.bounding_box()
                self.assertGreaterEqual(bounds['height'],52)
                self.assertAlmostEqual(bounds['width'],full_width,delta=1)
        first_card=visible.first
        cta=first_card.get_by_role('link',name=re.compile(r'^View on Payhip: .+'))
        self.assertGreaterEqual(cta.bounding_box()['height'],52)
        self.assertGreaterEqual(cta.bounding_box()['width'],first_card.bounding_box()['width']-40)
        sort.focus()
        p.keyboard.press('Tab')
        p.keyboard.press('Tab')
        expect(cta).to_be_focused()
        self.assertTrue(cta.evaluate("(link) => getComputedStyle(link).outlineWidth === '3px'"))
        p.set_viewport_size({'width':1280,'height':900})
        self.assertGreaterEqual(cta.bounding_box()['height'],48)
        self.assertGreaterEqual(query.bounding_box()['height'],48)
        self.assertTrue(all(u.startswith(BASE+'/') for u in requests))

    def test_catalog_has_full_non_script_baseline(self):
        context=self.browser.new_context(java_script_enabled=False)
        try:
            p=context.new_page()
            p.goto(BASE+'/catalog.html',wait_until='domcontentloaded')
            self.assertGreaterEqual(p.locator('#catalog-items .product-cta').count(),106)
            expect(p.locator('#catalog-controls')).to_be_hidden()
            expect(p.locator('noscript p')).to_be_visible()
            expect(p.locator('link[rel=canonical]')).to_have_attribute('href',re.compile(r'^https://[^/]+/catalog\.html$'))
        finally:
            context.close()
    def test_catalog_search_suggestions_find_products(self):
        p=self.page
        p.goto(BASE+'/catalog.html',wait_until='domcontentloaded')
        query=p.locator('#catalog-query')
        suggestions=[w for w in re.findall(r'[a-z]+',query.get_attribute('placeholder').lower()) if w not in ('try','or')]
        self.assertGreaterEqual(len(suggestions),2)
        def visible(): return p.locator('#catalog-items .card:visible h2').all_text_contents()
        for term in suggestions:
            with self.subTest(term=term):
                query.fill(term)
                self.assertTrue(visible(),f'suggested search "{term}" returned no products')
                expect(p.locator('#catalog-empty')).to_be_hidden()
        query.fill('swatch'); exact=visible()
        query.fill('swatches'); self.assertEqual(sorted(visible()),sorted(exact))
        query.fill('blend'); exact=visible()
        query.fill('blending'); self.assertTrue(set(exact)<=set(visible()))
        query.fill('zzzz')
        expect(p.locator('#catalog-empty')).to_be_visible()
        self.assertEqual(visible(),[])


    def test_paper_proof_project(self):
        p=self.page
        p.get_by_role('link',name='Plan colors on your own page').click()
        p.set_viewport_size({'width':375,'height':667})
        self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth'),375)
        p.locator('#page').press('Enter')
        expect(p.locator('#undo')).to_be_enabled()
        p.locator('#undo').click()
        expect(p.locator('#undo')).to_be_disabled()
        fixture={'name':'test.png','mimeType':'image/png','buffer':png_fixture()}
        p.locator('#art').set_input_files(fixture)
        expect(p.locator('#page')).to_have_attribute('width','16')
        p.locator('#photo').set_input_files(fixture)
        expect(p.locator('#proof')).to_be_visible()
        p.locator('#notes').fill('Two coats on Bristol')
        with p.expect_download() as download:
            p.locator('#save').click()
        backup=Path(download.value.path()).read_bytes()
        p.reload()
        p.locator('#restore').set_input_files({'name':'proof.json','mimeType':'application/json','buffer':backup})
        expect(p.locator('#notes')).to_have_value('Two coats on Bristol')
        expect(p.locator('#proof')).to_be_visible()
        p.emulate_media(media='print')
        expect(p.locator('#save')).not_to_be_visible()
        expect(p.locator('#page')).to_be_visible()


    def test_sample_inventory_and_set_comparison(self):
        p=self.page
        p.goto(BASE+'/paper-proof.html')
        p.get_by_text('Calibrate markers from a paper swatch photo').click()
        p.locator('#swatchFile').set_input_files({'name':'sample.png','mimeType':'image/png','buffer':png_fixture()})
        expect(p.locator('#sheet')).to_be_visible()
        p.locator('#sampleX').fill('10')
        p.locator('#sampleButton').click()
        expect(p.locator('#sampleResult')).to_have_text('#FF0000')
        p.locator('#swatchBrand').fill('Test')
        p.locator('#swatchCode').fill('R1')
        p.locator('#addSample').click()
        expect(p.locator('#ink')).to_have_value('#ff0000')
        p.get_by_text('Match a color, build a shading trio or compare two marker sets').click()
        p.locator('#target').fill('cmyk(0,100,100,0)')
        p.locator('#match').click()
        expect(p.locator('#matches')).to_contain_text('Test R1')
        p.locator('#line').fill('Test')
        p.locator('#setA').fill('R1, R2')
        p.locator('#setB').fill('R2, R3')
        p.locator('#compare').click()
        expect(p.locator('#comparison')).to_contain_text('Buying both adds 2 distinct codes')


    def test_palette_card_and_link(self):
        p=self.page
        p.get_by_text('Build a harmony or share a palette').click()
        p.locator('#create-recipe').click()
        original=p.locator('#palette .hex-button').all_text_contents()
        p.locator('#share-palette').click()
        link=p.locator('#palette-url').input_value()
        with p.expect_download() as download:
            p.locator('#export-card').click()
        data=Path(download.value.path()).read_bytes()
        p.locator('[data-theme="winter"]').click()
        p.locator('#import-card').set_input_files({'name':'colors.png','mimeType':'image/png','buffer':data})
        expect(p.locator('#status')).to_have_text('Palette card restored.')
        self.assertEqual(p.locator('#palette .hex-button').all_text_contents(),original)
        p.goto(link)
        self.assertEqual(p.locator('#palette .hex-button').all_text_contents(),original)

if __name__=='__main__': unittest.main(verbosity=2)
