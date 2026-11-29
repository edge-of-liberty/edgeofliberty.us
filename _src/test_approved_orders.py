import unittest
from unittest.mock import MagicMock,patch
import approved_orders
import paypal_orders
from approved_orders import import_plan
class ApprovedOrdersTests(unittest.TestCase):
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
  planning=MagicMock();planning.book='book';planning.config={'orders_sheet_id':42}
  sheets=planning.client.spreadsheets()
  keys=[list(skus.values()),['Jul-11','Aug-22','Oct-3']]
  sheets.values().get().execute.side_effect=[{'values':keys},{'values':before},{'values':before},{'values':planned}]
  sheets.get().execute.return_value={'sheets':[{'properties':{'sheetId':42,'title':'DOWNLOAD orders','gridProperties':{'rowCount':1000}}}]}
  approved_orders.apply(planning,order)
  requests=sheets.batchUpdate.call_args.kwargs['body']['requests']
  for req in requests:
   if 'copyPaste' in req:
    self.assertEqual(req['copyPaste']['destination']['sheetId'],42)
    self.assertEqual(req['copyPaste']['source']['endColumnIndex'],2)
   else:self.assertEqual(req['updateCells']['start']['sheetId'],42)
  planning.read.assert_not_called()
 def test_unpaid_and_unsupported_annual_never_import(self):
  order,before,skus=self.fixture();order['quote']['annual']=True
  with self.assertRaisesRegex(RuntimeError,'Season Pass'):import_plan(order,before,skus)
  order['quote']['annual']=False;order['state']='awaiting_approval'
  with self.assertRaisesRegex(RuntimeError,'paid order'):import_plan(order,before,skus)
if __name__=='__main__':unittest.main()
