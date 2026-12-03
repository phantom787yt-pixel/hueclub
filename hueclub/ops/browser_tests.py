"""Browser regression tests against either the CI build or the production website."""
import os, struct, zlib, unittest
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE=os.environ.get('HUECLUB_TEST_ORIGIN','http://127.0.0.1:8080').rstrip('/')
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
        p.locator('#theme').select_option('winter')
        p.locator('#generate').click()
        original=p.locator('#palette small').all_text_contents()
        self.assertEqual(len(original),6)
        p.locator('#save').click()
        expect(p.locator('#saved').get_by_role('button',name='Use',exact=True)).to_have_count(1)
        p.reload()
        p.locator('#saved').get_by_role('button',name='Use',exact=True).click()
        self.assertEqual(p.locator('#palette small').all_text_contents(),original)
        with p.expect_download() as download:
            p.locator('#export').click()
        file=download.value
        self.assertEqual(file.suggested_filename,'hueclub-palette.csv')
        self.assertEqual(Path(file.path()).read_text().splitlines(),['Color']+original)
        p.locator('#saved').get_by_role('button',name='Delete',exact=True).click()
        p.reload()
        expect(p.locator('#saved')).to_contain_text('Your saved palettes will appear here.')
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
        expect(p.locator('#matches .marker')).to_have_count(6)
        expect(p.locator('#matches')).to_contain_text('Test brand T01')
        p.locator('#markers').get_by_role('button',name='Remove').click()
        expect(p.locator('#matches .marker')).to_have_count(0)
        p.reload()
        expect(p.locator('#markers')).to_contain_text('No markers yet')
    def test_local_photo_extraction(self):
        p=self.page
        p.locator('#photo').set_input_files({'name':'fixture.png','mimeType':'image/png','buffer':png_fixture()})
        expect(p.locator('#photoStatus')).to_contain_text('Extracted 2 colors')
        expect(p.locator('#photoPreview')).to_be_visible()
        self.assertEqual(set(p.locator('#palette small').all_text_contents()),{'#FF0000','#0000FF'})
    def test_mobile_layout_and_printable(self):
        p=self.page
        p.set_viewport_size({'width':375,'height':812})
        for path in ('/','/guides.html','/swatch.html','/privacy.html'):
            p.goto(BASE+path,wait_until='domcontentloaded')
            self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'),path)
        p.goto(BASE+'/swatch.html')
        expect(p.locator('#grid .cell')).to_have_count(48)
    def test_shop_has_no_unapproved_external_links(self):
        p=self.page
        for href in p.locator('#shop a[href]').evaluate_all('(els)=>els.map(a=>a.getAttribute("href"))'):
            if href.startswith('https://'):
                self.assertRegex(href,r'^https://(?:payhip\.com/b/[A-Za-z0-9_-]+/?|(?:www\.)?etsy\.com/listing/[0-9]+(?:/[A-Za-z0-9_-]+)?/?)$')
            else:
                self.assertEqual(href,'swatch.html')
if __name__=='__main__': unittest.main(verbosity=2)
