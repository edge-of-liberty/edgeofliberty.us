import unittest
from contextlib import nullcontext
from unittest.mock import MagicMock,patch
import approved_orders
import paypal_orders
from approved_orders import import_plan
class ApprovedOrdersTests(unittest.TestCase):
 def setUp(self):
  self.lock=patch("approved_orders.sheets_order_lock",lambda:nullcontext(lambda:None));self.lock.start();self.addCleanup(self.lock.stop)
 def test_shared_publication_import(self):
  for mode in ('sandbox','live'):
   order,before,skus=self.fixture()
   order['mode']=mode
   rows,_,added,_=import_plan(order,before,skus)
   self.assertEqual(len(added),3)
   self.assertEqual(rows[1][2],'EOL-'+mode.upper()+'-'+order['id'])
   self.assertFalse(import_plan(order,rows,skus)[2])
 def fixture(self):
  order={'id':'a'*48,'state':'paid','captureId':'CAPTURE','createdAt':1795950409333,'customer':{'name':'Vendor','email':'verified@example.com','contactName':'Contact'},'quote':{'annual':False,'dates':['2027-07-11','2027-08-22','2027-10-03'],'amountMinor':7500,'items':[{'date':d,'amountMinor':2500} for d in ['2027-07-11','2027-08-22','2027-10-03']]}}
  before=[['=AP1&D1','=lookup']+['']*61];skus={d:d.replace('-','')[2:] for d in order['quote']['dates']};return order,before,skus
 def test_uses_existing_import_schema_matching_and_idempotency(self):
  order,before,skus=self.fixture();planned,changes,new,_=import_plan(order,before,skus)
  self.assertEqual(len(new),3)
  for i in new:
   self.assertEqual(planned[i][3],'verified@example.com');self.assertEqual(planned[i][6],'Paid');self.assertEqual(planned[i][52],'CAPTURE');self.assertIn(planned[i][41],skus.values())
   planned[i][0]='=AP&D';planned[i][1]='=lookup'
  again,updates,new,_=import_plan(order,planned,skus);self.assertEqual(updates,{});self.assertEqual(new,[])
 def test_double_individual_and_season_orders_preserve_sandbox_workflow(self):
  for annual in (False,True):
   order,before,skus=self.annual_fixture() if annual else self.fixture()
   skus['annual']='27SEASON';order['mode']='sandbox';q=order['quote'];q['double']=True
   q['amountMinor']=50000 if annual else 15000
   for item in q['items']:item['amountMinor']=50000 if annual else 5000
   rows,_,added,_=import_plan(order,before,skus)
   self.assertEqual(len(added),1 if annual else 3)
   for i in added:
    self.assertEqual(rows[i][6],'Double');self.assertIn('SANDBOX',rows[i][2]);self.assertEqual(rows[i][44],'1')
   self.assertEqual(rows[added[0]][58],'500.00' if annual else '50.00')
   self.assertFalse(import_plan(order,rows,skus)[2])
   with patch('approved_orders.order_source',return_value=(None,None,None,None,rows,skus)):
    self.assertTrue(approved_orders.already_paid(None,order))
 def test_conflicting_capture_fails_closed(self):
  order,before,skus=self.fixture();rows,_,_,_=import_plan(order,before,skus);rows[1][52]='OTHER'
  with self.assertRaisesRegex(RuntimeError,'conflicts'):import_plan(order,rows,skus)
 def test_same_capture_under_other_order_is_not_duplicated(self):
  order,before,skus=self.fixture();rows,_,_,_=import_plan(order,before,skus);rows[1][2]='LEGACY'
  with self.assertRaisesRegex(RuntimeError,'another order'):import_plan(order,rows,skus)
 def test_write_targets_only_download_orders_and_copies_lookup_formulas(self):
  order,before,skus=self.fixture();before[0][49:63]=paypal_orders.HEADERS
  before.append(['=AP2&D2','=lookup']+['OLD']+['']*60)
  planned,updates,new,_=import_plan(order,before,skus)
  for i in new:planned[i][:2]=['=AP&D','=lookup']
  planning=MagicMock();planning.book='book';planning.config={'orders_sheet_id':1345923496}
  sheets=planning.client.spreadsheets()
  keys=[list(skus.values()),['Jul-11','Aug-22','Oct-3']]
  sheets.values().get().execute.side_effect=[{'values':keys},{'values':before},{'values':before},{'values':planned}]
  sheets.get().execute.return_value={'sheets':[{'properties':{'sheetId':514124464,'title':'2027 Craft Fair Planning'}},{'properties':{'sheetId':1345923496,'title':'DOWNLOAD orders','gridProperties':{'rowCount':1000}}}]}
  approved_orders.apply(planning,order)
  requests=sheets.batchUpdate.call_args.kwargs['body']['requests']
  for req in requests:
   if 'copyPaste' in req:
    self.assertEqual(req['copyPaste']['destination']['sheetId'],1345923496)
    self.assertEqual(req['copyPaste']['source']['endColumnIndex'],2)
   else:self.assertEqual(req['updateCells']['start']['sheetId'],1345923496)
  planning.read.assert_not_called()
 def annual_fixture(self):
  from datetime import date,timedelta
  order,before,skus=self.fixture()
  dates=[(date(2027,5,16)+timedelta(days=14*i)).isoformat() for i in range(13)]
  order['quote']={'annual':True,'dates':dates,'amountMinor':20000,'items':[{'label':'2027 season pass','amountMinor':20000}]}
  skus={d:d.replace('-','')[2:] for d in dates};skus['annual']='27SEASON'
  return order,before,skus
 def test_annual_single_line_all_dates_and_idempotent_preserving_manual_orders(self):
  order,before,skus=self.annual_fixture()
  manual=['']*63;manual[2]='MANUAL';manual[3]='another@example.com';manual[6]='Paid';manual[41]='27SEASON'
  before.append(manual.copy())
  rows,updates,new,_=import_plan(order,before,skus)
  self.assertEqual(len(new),1);r=rows[new[0]]
  self.assertEqual(r[41],'27SEASON');self.assertEqual(r[6],'Paid');self.assertEqual(r[58],'200.00')
  self.assertEqual(rows[1],manual);self.assertEqual(len(order['quote']['dates']),13)
  self.assertEqual(import_plan(order,rows,skus)[1],{})
 def test_existing_manual_pass_or_date_prevents_annual_duplicate(self):
  for sku in ['27SEASON','270516','270516-vendor']:
   order,before,skus=self.annual_fixture();manual=['']*63;manual[2]='MANUAL';manual[3]=order['customer']['email'];manual[6]='Paid';manual[41]=sku;before.append(manual)
   with self.assertRaisesRegex(RuntimeError,'already occupied'):import_plan(order,before,skus)
   self.assertEqual(before[-1],manual)
 def test_existing_manual_pass_prevents_individual_purchase(self):
  order,before,skus=self.fixture();skus['annual']='27SEASON'
  manual=['']*63;manual[2]='MANUAL';manual[3]=order['customer']['email'];manual[6]='Paid';manual[41]='27SEASON';before.append(manual)
  with self.assertRaisesRegex(RuntimeError,'already occupied'):import_plan(order,before,skus)
 def test_annual_requires_full_season_and_correct_sku(self):
  order,before,skus=self.annual_fixture();skus['annual']='26SEASON'
  with self.assertRaisesRegex(RuntimeError,'13 configured'):import_plan(order,before,skus)
  skus['annual']='27SEASON';order['quote']['dates'].pop()
  with self.assertRaisesRegex(RuntimeError,'13 configured'):import_plan(order,before,skus)
 def test_unpaid_never_imports(self):
  order,before,skus=self.fixture();order['state']='awaiting_approval'
  with self.assertRaisesRegex(RuntimeError,'paid order'):import_plan(order,before,skus)
 def test_manual_refund_is_preserved_on_rerun(self):
  order,before,skus=self.fixture();rows,_,_,_=import_plan(order,before,skus)
  rows[1][6]='Refunded'
  result,updates,new,_=import_plan(order,rows,skus)
  self.assertEqual(result[1][6],'Refunded');self.assertEqual(updates,{});self.assertEqual(new,[])
 def test_sync_imports_only_captured_sandbox_without_review_or_publication(self):
  from sync_paid_orders import sync
  order,_,_=self.fixture();order['mode']='sandbox'
  calls=[]
  items=[{'order':order},{'order':{**order,'state':'awaiting_approval'}},{'order':{**order,'mode':'live'}},{'order':{**order,'kind':'page_change'}}]
  self.assertEqual(sync(items,object(),lambda p,o:calls.append(o)),1);self.assertEqual(calls,[order])
if __name__=='__main__':unittest.main()
