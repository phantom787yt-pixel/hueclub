"""Browser regression tests against either the CI build or the production website."""
import os, re, struct, zlib, unittest
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE=os.environ.get('HUECLUB_TEST_ORIGIN','http://127.0.0.1:8080').rstrip('/')
DIGITAL_CATALOG='https://payhip.com/u179633190168927059482'
def png_fixture():
    def chunk(kind, data):
        return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
    row=b'\x00'+b'\xff\x00\x00'*8+b'\x00\x00\xff'*8
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',16,16,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(row*16))+chunk(b'IEND',b'')

class StudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw=sync_playwright().start()
        cls.browser=cls.pw.chromium.launch()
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
                expect(catalog).to_have_attribute('referrerpolicy','no-referrer')
                expect(p.get_by_role('link',name=free_label,exact=True)).to_have_attribute('href',free_href)
        expect(p.get_by_role('button',name='Print / save all 3 pages')).to_be_visible()
        p.emulate_media(media='print')
        expect(catalog).to_be_hidden()
if __name__=='__main__': unittest.main(verbosity=2)
