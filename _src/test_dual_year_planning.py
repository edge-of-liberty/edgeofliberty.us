"""Offline dual-season acquisition, identity and rendered-page regressions."""
import copy
import csv
from datetime import date, datetime
import io
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import dual_year_planning as dual
from google_sheets import SheetsError

ROOT = Path(__file__).resolve().parent.parent
DATES27 = ['May-16','May-30','Jun-13','Jun-27','Jul-11','Jul-25','Aug-8','Aug-22','Sep-5','Sep-19','Oct-3','Oct-17','Oct-31']


def parse(year, entries, dates=None):
    dates = dates or (DATES27 if year == 2027 else ['Nov-1', 'Oct-18'])
    # The inserted year column and reordered metadata exercise header independence.
    headers = ['Company', '2026'] + (['2027'] if year == 2027 else []) + ['Type','slug','Short Description'] + dates
    rows = [[] for _ in range(8)] + [headers]
    rows[1] = ['4' if h in dates else '' for h in headers]
    for fields in entries:
        rows.append([fields.get(h, '') for h in headers])
    buf = io.StringIO(); csv.writer(buf).writerows(rows)
    result = subprocess.run([sys.executable,'-B',str(ROOT/'_src/parse_csv.py'),'/dev/stdin',str(year),'--identities'],input=buf.getvalue(),text=True,capture_output=True,check=True)
    return json.loads(result.stdout)


def entry(name, year, active='1', **extra):
    return dict({'Company':name,'slug':name.lower().replace(' ','-'),str(year):active}, **extra)


class IdentityTests(unittest.TestCase):
    def test_unicode_names_preserve_display_and_normalize_paths(self):
        for name,slug in [('Froggy Sculptures R Us 🐸','froggy-sculptures-r-us'),('Café Noël','cafe-noel'),('🌸 Crème & Co','creme-co')]:
            v=parse(2027,[entry(name,2027)])['vendors'][0]
            self.assertEqual((v['name'],v['slug']),(name,slug))

    def test_header_shift_identity_and_independent_years(self):
        a=parse(2026,[entry('Both',2026,**{'Nov-1':'Paid','Oct-18':'Absent'}),entry('Old',2026,**{'Nov-1':'Paid'}),entry('Neither',2026,'0',**{'Nov-1':'Paid'})])
        b=parse(2027,[entry('Both',2027,**{'May-16':'Paid'}),entry('New',2027,**{'May-16':'Paid'}),entry('Neither',2027,'0',**{'May-16':'Paid'})])
        d=dual.merge([(2026,a),(2027,b)]);v={v['slug']:v for v in d['vendors']}
        self.assertEqual(len(v),4)
        self.assertEqual(v['both']['participation'],{'2026':True,'2027':True})
        self.assertEqual(len(v['both']['dates']),3)
        self.assertEqual(v['neither']['dates'],[])
        self.assertEqual([x['slug'] for x in d['dates']['may-16-2027']['vendors']],['both','new'])
        self.assertEqual(v['old']['dates'][0]['slug'],'november-01-2026')
    def test_conflicts_and_duplicate_slug_stop(self):
        a=parse(2026,[entry('Both',2026,Type='Sponsor')]);b=parse(2027,[entry('Both',2027,Type='')])
        self.assertEqual(dual.merge([(2026,a),(2027,b)])['vendors'][0]['type'],'')
        a['vendors'].append(copy.deepcopy(a['vendors'][0]))
        with self.assertRaisesRegex(SheetsError,'duplicate'):dual.merge([(2026,a)])
        a['vendors'].pop();b['vendors'][0]['type']='Sponsor';b['vendors'][0]['name']='Different'
        self.assertEqual(dual.merge([(2026,a),(2027,b)])['vendors'][0]['name'],'Different')
    def test_established_metadata_wins_and_empty_fields_fill(self):
        a=parse(2026,[entry('Both',2026,**{'Short Description':'Established'})]);b=parse(2027,[entry('Both',2027,**{'Short Description':'Changed'})])
        a['vendors'][0]['website']='';b['vendors'][0]['website']='https://example.com'
        v=dual.merge([(2026,a),(2027,b)])['vendors'][0]
        self.assertEqual(v['short_description'],'Changed');self.assertEqual(v['website'],'https://example.com')
    def test_real_participant_examples(self):
        names=['Batshit Crazy Farms','The Edge of Liberty']
        a=parse(2026,[entry(n,2026,**{'Nov-1':'Paid'}) for n in names])
        b=parse(2027,[entry(n,2027,**{h:'Paid' for h in DATES27}) for n in names])
        data=dual.merge([(2026,a),(2027,b)])
        self.assertEqual([v['name'] for v in data['vendors']],names)
        self.assertTrue(all(len(v['dates'])==14 for v in data['vendors']))
    def test_hidden_and_blank_company_excluded(self):
        self.assertEqual(parse(2027,[entry('zzCOMPANY NAME',2027),entry('',2027)])['vendors'],[])


class AcquisitionTests(unittest.TestCase):
    def test_native_date_year_validation(self):
        cell={'effectiveValue':{'numberValue':46523},'effectiveFormat':{'numberFormat':{'type':'DATE'}}}
        dual.validate_date_cells(['May-16'],[cell],2027,'2027 Craft Fair Planning')
        with self.assertRaisesRegex(SheetsError,'underlying date'):dual.validate_date_cells(['May-16'],[cell],2026,'wrong')
        with self.assertRaises(SheetsError):dual.validate_date_cells(['May-16'],[{}],2027,'missing')
    def test_exact_sources_and_year_pairing(self):
        service=MagicMock();props=[{'properties':{'sheetId':sid,'title':"Renamed O'Brien "+str(year)}} for year,sid in dual.SOURCES]
        native={'sheets':[{'data':[{'rowData':[{'values':[]}]}]}]}
        service.spreadsheets().get().execute.side_effect=[{'sheets':props},native,native]
        rows=[[] for _ in range(8)]+[['Company','slug']]
        empty={'vendors':[],'dates':{}}
        with patch.object(dual,'planning_values',return_value=rows) as fetch,patch.object(dual,'validate_date_cells') as validate,patch.object(dual.subprocess,'run',return_value=type('Result',(),{'returncode':0,'stdout':json.dumps(empty)})()):
            dual.fetch_website(service,{'spreadsheet_id':'test','planning_sheet_id':1777984672,'year':2026})
        self.assertEqual([(c.args[1]['planning_sheet_id'],c.args[1]['year']) for c in fetch.call_args_list],[(1777984672,2026),(514124464,2027)])
        self.assertEqual([c.args[2] for c in validate.call_args_list],[2026,2027])
    def test_missing_numeric_tab_stops(self):
        s=MagicMock();s.spreadsheets().get().execute.return_value={'sheets':[{'properties':{'sheetId':123,'title':'2026 Craft Fair Planning'}}]}
        with self.assertRaisesRegex(SheetsError,'Expected Planning sheet ID'):dual.fetch_website(s,{'spreadsheet_id':'test'})


class RenderingTests(unittest.TestCase):
    def test_absent_dates_do_not_create_columns_or_empty_sections(self):
        a=parse(2026,[entry('Only Absent',2026,**{'Nov-1':'Absent'}),
                      entry('Single',2026,**{'Nov-1':'Paid'})])
        b=parse(2027,[entry('Only Absent',2027,**{'May-16':'Absent'}),
                      entry('Single',2027,**{'May-16':' aBsEnT '})])
        data=dual.merge([(2026,a),(2027,b)])
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'build.json';p.write_text(json.dumps(data))
            result=subprocess.run([sys.executable,'-B',str(ROOT/'_src/build_vendors.py'),str(root),str(p)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            absent=(root/'only-absent/index.html').read_text()
            self.assertNotIn('vendor-dates',absent)
            single=(root/'single/index.html').read_text()
            self.assertIn('November 01, 2026',single)
            self.assertNotIn('May 16, 2027',single)
            self.assertNotIn('vendor-year-columns',single)
            self.assertNotIn('2027 Craft Fairs',single)
        self.assertEqual(data['dates']['may-16-2027']['vendors'][0]['status'],'Absent')

    def test_two_year_pages_directory_history_and_no_2027_checkout(self):
        a=parse(2026,[entry('Both',2026,**{'Nov-1':'Paid','Oct-18':'Absent'}),entry('Old',2026,**{'Nov-1':'Paid'}),entry('Neither',2026,'0'),entry('Archived',2026,'0')])
        b=parse(2027,[entry('Both',2027,**{h:'Paid' for h in DATES27}),entry('New',2027,**{'May-16':'Paid'}),entry('Neither',2027,'0'),entry('Archived',2027,'0')])
        data=dual.merge([(2026,a),(2027,b)])
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'_includes').mkdir();(root/'_data').mkdir()
            (root/'_includes/date_intro.html').write_text('<p>Welcome</p><p>Be a <a href="/book/">vendor</a></p>')
            (root/'archived').mkdir();(root/'archived/index.html').write_text('Existing page')
            path=root/'_data/build.json';path.write_text(json.dumps(data))
            for builder in ['build_vendors.py','build_dates.py']:
                # Freeze only the builder clock; no production data is touched.
                class Clock(date):
                    @classmethod
                    def today(cls):return cls(2026,10,29)
                with patch('sys.argv',[builder,str(root),str(path)]),patch('datetime.date',Clock),patch('sys.stderr',io.StringIO()),patch('sys.stdout',io.StringIO()):
                    runpy.run_path(str(ROOT/'_src'/builder),run_name='__main__')
            for slug in ['both','old','new','archived']:self.assertTrue((root/slug/'index.html').exists())
            self.assertFalse((root/'neither/index.html').exists())
            body=(root/'both/index.html').read_text()
            self.assertLess(body.index('2027 Craft Fairs'),body.index('2026 Craft Fairs'))
            oldcol=body.split('2026 Craft Fairs')[1]
            self.assertNotIn('October 18',oldcol)
            self.assertIn('November 01',oldcol)
            self.assertEqual(body.count('<h4>2027 Craft Fairs'),1)
            # Single-year vendors retain the original list, without empty columns.
            for slug, label in [('old','November 01, 2026'),('new','May 16, 2027')]:
                single=(root/slug/'index.html').read_text()
                self.assertIn('Find us at these craft fair dates',single)
                self.assertIn(label,single)
                self.assertNotIn('vendor-year-columns',single)
                self.assertNotIn('2027 Craft Fairs',single)
                self.assertNotIn('2026 Craft Fairs',single)
                self.assertNotIn('No dates listed',single)
            empty=(root/'archived/index.html').read_text()
            self.assertNotIn('vendor-dates',empty)
            self.assertNotIn('Find us at these craft fair dates',empty)
            self.assertNotIn('No dates listed',empty)
            self.assertIn('vendor-year-columns',body)
            self.assertNotIn('No dates listed',body)
            listing=(root/'_includes/home_vendors.html').read_text()
            first, other = listing.split('<h2>Other Craft Fair Vendors</h2>')
            self.assertIn('<h2>Our 2027 Craft Fair Vendors</h2>',first)
            self.assertIn('href="/both/"',first)
            self.assertIn('href="/new/"',first)
            self.assertNotIn('href="/old/"',first)
            self.assertIn('href="/old/"',other)
            self.assertNotIn('href="/both/"',other)
            self.assertNotIn('href="/new/"',other)
            self.assertLess(first.index('href="/both/"'),first.index('href="/new/"'))
            for slug in ['both','old','new']:self.assertEqual(listing.count(f'href="/{slug}/"'),1)
            self.assertNotIn('href="/neither/"',listing);self.assertNotIn('href="/archived/"',listing)
            upcoming=(root/'_includes/home_dates.html').read_text().split('Market Memories')[0]
            self.assertLess(upcoming.index('November 01, 2026'),upcoming.index('May 16, 2027'))
            self.assertNotIn('October 18, 2026',upcoming)
            for slug in data['dates']:
                p=root/slug/'index.html';self.assertTrue(p.exists())
                if slug.endswith('2027'):
                    text=p.read_text();self.assertNotIn('/ols/',text);self.assertNotIn('/checkout',text);self.assertNotIn('Book a Vendor Booth',text)
                    self.assertIn('class="date-booking-button" href="/book/"',text)
                    self.assertIn('/images/event-default.jpg',text)
            self.assertEqual(len(list(root.glob('*-2027/index.html'))),13)
            self.assertIn('unable to attend',(root/'october-18-2026/index.html').read_text())
            self.assertIn('href="/book/"',(root/'november-01-2026/index.html').read_text())
            self.assertNotIn('/ols/',(root/'november-01-2026/index.html').read_text())
            self.assertIn('href="/book/"',upcoming)
            self.assertNotIn('/ols/',upcoming)
            menu=(root/'_includes/dates_dropdown.html').read_text()
            self.assertNotIn('/book/',menu)
            self.assertNotIn('-2026/',menu)
            self.assertEqual(menu.count('<li>'),13)
            for slug in data['dates']:
                if slug.endswith('2027'):self.assertIn(f'href="/{slug}/"',menu)
            self.assertNotIn('/book/',body)
        css=(ROOT/'css/site.css').read_text()
        self.assertIn('grid-template-columns: repeat(2, minmax(0, 1fr))',css)
        self.assertIn('.vendor-year-columns { grid-template-columns: 1fr; }',css)


class BookingInfoTests(unittest.TestCase):
    def test_exact_information_and_no_ordering_controls(self):
        production=(ROOT/'book/index.html').read_text()
        shared=(ROOT/'_includes/booking-options.html').read_text()
        text=production+shared
        self.assertIn('{% include booking-options.html %}',production)
        self.assertIn('{% include booking-options.html registration=true %}',(ROOT/'booktest/index.html').read_text())
        self.assertIn('Reserve Individual Fair Dates',shared)
        self.assertIn('href="/craft-fairs/#account-email"',shared)
        self.assertIn('comingSoon.showModal()',production)
        self.assertIn('comingSoon.close()',production)
        for phrase in ['2027 Vendor Spaces','Season Pass — All 13 Fairs: $250','Get 3 events FREE!','Individual Fair: $25 when booked in advance']:
            self.assertIn(phrase,text)
        for forbidden in ['early-bird','december 31','january 1','<form', '<input', 'paypal', 'checkout', '/booktest/', 'fetch(', 'april 1', 'online season pass sales begin in january', 'available in person']:
            self.assertNotIn(forbidden,text.lower())
        self.assertIn('layout: default',text)
        url='https://batshitcrazyfarms.com/off-season-market/ols/products/the-edge-of-liberty-craft-fair-space/v/27SEASON'
        self.assertEqual(text.count(url),1)
        self.assertIn('href="'+url+'"',shared)
        self.assertIn('{% if include.registration %}\n  {% include registration-options.html %}\n  {% else %}',shared)
        self.assertNotIn(url,(ROOT/'_includes/registration-options.html').read_text())
        self.assertIn('Get Your 2027 Season Pass</a>',text)


if __name__=='__main__':unittest.main()
