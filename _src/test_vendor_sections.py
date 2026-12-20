"""Exercise the real generator without Sheets, payments or publication."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

GENERATOR=Path(__file__).with_name('build_vendors.py')
class VendorSectionsTests(unittest.TestCase):
    def test_only_current_participants_in_menu_but_keep_historical_pages_and_home(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            vendors=[dict(name=name,slug=name,dates=[],participation={'2026':past,'2027':now})
                     for name,past,now in [('past',True,False),('both',True,True),('current',False,True)]]
            data=root/'build.json'
            data.write_text(json.dumps(dict(vendors=vendors,years=[2026,2027],dates={})))
            subprocess.run([sys.executable,str(GENERATOR),str(root),str(data)],check=True,capture_output=True)
            menu=(root/'_includes/vendors_dropdown.html').read_text()
            home=(root/'_includes/home_vendors.html').read_text()
            for v in vendors:
                link='/'+v['slug']+'/'
                self.assertEqual(link in menu,v['participation']['2027'])
                self.assertIn(link,home)
                self.assertTrue((root/v['slug']/'index.html').exists())

    def render(self,description,products,public=None):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);vendor=root/'fixture';vendor.mkdir()
            sources={'description.txt':description,'products.txt':products}
            for name,text in sources.items():
                if text is not None:(vendor/name).write_text(text)
            data=root/'build.json'
            data.write_text(json.dumps({'vendors':[{'name':'Fixture','slug':'fixture','short_description':'About text','dates':[],'website':'https://example.com','order_email':'private@example.com','order_phone':'555-private','contactName':'Private Contact',**(public or {})}],'dates':{}}))
            subprocess.run([sys.executable,str(GENERATOR),str(root),str(data)],check=True,capture_output=True,text=True)
            for name,text in sources.items():
                if text is not None:self.assertEqual((vendor/name).read_text(),text)
            original=(vendor/'index.html').read_text()
            marked=original+'\n<!-- eol-approved:'+'a'*64+' -->\n'
            (vendor/'index.html').write_text(marked)
            subprocess.run([sys.executable,str(GENERATOR),str(root),str(data)],check=True,capture_output=True,text=True)
            self.assertEqual((vendor/'index.html').read_text(),marked)
            return original
    def test_both_populated_in_editor_order_even_when_description_matches_summary(self):
        html=self.render('About text','Products text\n- Handmade items')
        self.assertLess(html.index('<h3>About the vendor</h3>'),html.index('<h3>Products and services</h3>'))
        self.assertIn('<h3>Contact & Links</h3>',html);self.assertNotIn('<h2>About the vendor',html);self.assertNotIn('<h2>Products and services',html)
        self.assertIn('<p>About text</p>',html);self.assertIn('<li>Handmade items</li>',html)
    def test_description_only_legacy_page(self):
        for products in [None,'',' \n\t']:
            with self.subTest(products=products):
                html=self.render('About text',products)
                self.assertIn('<h3>About the vendor</h3>',html);self.assertNotIn('<h3>Products and services</h3>',html)
    def test_horse_dog_products_and_contact(self):
        fixture=GENERATOR.parent.parent/'horse-dog-creations'
        about=(fixture/'description.txt').read_text()+'\n\nSecond paragraph.\n\n\nLast paragraph.'
        products=(fixture/'products.txt').read_text()+'\n\nWe make these by hand,\none at a time.'
        html=self.render(about,products,{'public_phone':'219-555'})
        self.assertIn('<li>dog collars</li>\n<li>dog leashes</li>',html)
        self.assertIn('<p>We make these by hand,</p>',html)
        self.assertIn('<p>Second paragraph.</p>\n<br>\n<br>\n<p>Last paragraph.</p>',html)
        self.assertNotIn('tel:',html)
        self.assertNotIn('219-555',html)

    def test_products_only(self):
        for description in [None,'',' \n\t']:
            with self.subTest(description=description):
                html=self.render(description,'Products text')
                self.assertNotIn('<h3>About the vendor</h3>',html);self.assertIn('<h3>Products and services</h3>',html)
    def test_both_missing_empty_or_whitespace(self):
        for description,products in [(None,None),('',''),(' \n','\t '),(None,' ')]:
            with self.subTest(description=description,products=products):
                html=self.render(description,products)
                self.assertNotIn('class="vendor-profile-section"',html)
                self.assertNotIn('<h3>About the vendor</h3>',html);self.assertNotIn('<h3>Products and services</h3>',html)
    def test_display_links_without_changing_source(self):
        html=self.render(None,None,{'website':'example.org','facebook':'mybusiness','instagram':'@shop','youtube':'channel/abc','tiktok':'invalid link'})
        for url in ['example.org','www.facebook.com/mybusiness','www.instagram.com/shop/','www.youtube.com/channel/abc']:
            self.assertIn('href="https://'+url+'"',html)
        self.assertNotIn('invalid link',html)
    def test_youtube_handle_and_complete_url(self):
        url='https://www.youtube.com/channel/UCExample?view=1'
        for value,expected in [('@MyShop','https://www.youtube.com/@MyShop'),(url,url)]:
            self.assertIn('href="'+expected+'"',self.render(None,None,{'youtube':value}))
        self.assertNotIn('>Youtube</a>',self.render(None,None,{'youtube':'UnverifiedName'}))
    def test_only_explicit_public_contacts_are_published(self):
        for public in [None,{'public_email':'public@example.com','public_phone':'(219) 555-0123'}]:
            html=self.render('About text','Products text',public)
            for private in ['private@example.com','555-private','Private Contact']:self.assertNotIn(private,html)
            if public:
                self.assertIn('mailto:public@example.com',html);self.assertIn('tel:(219) 555-0123',html)
            else:
                self.assertNotIn('mailto:',html);self.assertNotIn('tel:',html)
if __name__=='__main__':unittest.main()
