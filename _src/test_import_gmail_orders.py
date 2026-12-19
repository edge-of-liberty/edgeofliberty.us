import unittest
from unittest.mock import patch, MagicMock
import import_gmail_orders as imp

class ImportTests(unittest.TestCase):
 def row(self,sku='261004',message='m'):
  r=['']*24
  for i,v in {0:'R123',1:'a@example.invalid',2:'2026-09-11',3:'Paid',4:'Example',5:'+15555555555',7:sku,8:'1',17:message}.items():r[i]=v
  return r
 def test_us_order_date_passes_import_validation(self):
  from test_order_email_review import BODY, raw
  from order_email_review import parse_message
  rows=parse_message('m','1000',raw(BODY.replace('2026-09-18','10-17-2026')))
  with patch.object(imp,'fetch_rows',return_value=([],rows)):
   prepared=imp.prepare(None,set())
  self.assertEqual(len(prepared),2)
  self.assertEqual(prepared[0][2],'2026-10-17')
 def test_parser_reason_in_import_error(self):
  r=self.row();r[16]='Invalid order date'
  with patch.object(imp,'fetch_rows',return_value=([],[r])):
   with self.assertRaisesRegex(RuntimeError,'R123: Invalid order date'):
    imp.prepare(None,set())
 def test_order_dedupe_keeps_multi_item(self):
  rows=[self.row(),self.row('261018'),self.row('261101')]
  with patch.object(imp,'fetch_rows',return_value=([],rows)):
   self.assertEqual(len(imp.prepare(None,set())),3)
   self.assertEqual(imp.prepare(None,{'R123'}),[])
 def test_duplicate_messages_collapse(self):
  with patch.object(imp,'fetch_rows',return_value=([],[self.row(),self.row(message='m2')])):
   self.assertEqual(len(imp.prepare(None,set())),1)
 def test_conflicting_duplicates_stop(self):
  with patch.object(imp,'fetch_rows',return_value=([],[self.row(),self.row('261101','m2')])):
   with self.assertRaises(RuntimeError):imp.prepare(None,set())
 def test_write_boundary_and_color_order(self):
  rr=imp.requests_for([self.row()],123,217,233)
  self.assertEqual(rr[0]['copyPaste']['pasteType'],'PASTE_FORMULA')
  self.assertEqual(rr[0]['copyPaste']['destination']['startRowIndex'],217)
  self.assertEqual([x['updateCells']['start']['columnIndex'] for x in rr if 'updateCells' in x],[2,26,41])
  self.assertEqual(rr[-1]['repeatCell']['cell']['userEnteredFormat']['backgroundColor'],imp.COLOR)
  self.assertEqual(rr[-1]['repeatCell']['range']['endColumnIndex'],42)

if __name__=='__main__':unittest.main()

class DailyCommandTests(unittest.TestCase):
 row = ImportTests.row
 def test_missing_vendor_message(self):
  r=self.row();r[13]='Hazy Blaze Tie-Dye';r[1]='hazyblazetiedye@gmail.com';r[0]='R839479769658'
  self.assertEqual(imp.missing_vendor_messages([r], [['key','#N/A']]),[
   'NEW VENDOR NEEDS SETUP: Hazy Blaze Tie-Dye — hazyblazetiedye@gmail.com — R839479769658 — 261004 — Paid'])
  self.assertEqual(imp.missing_vendor_messages([r], [['key',25]]),[])
 def test_summary_counts_no_fixed_september_cutoff(self):
  old=self.row();old[2]='2026-08-31';old[0]='R9'
  new=self.row();new[0]='R456'
  stats={}
  with patch.object(imp,'fetch_rows',return_value=([],[self.row(),old,new])):
   rows=imp.prepare(None,{'R123'},stats=stats)
  self.assertEqual(stats,{'checked':3,'skipped':1,'order_ids':['R123','R456','R9']})
  self.assertEqual([r[0] for r in rows],['R9','R456'])
 def test_cli_dry_run(self):
  with patch('sys.argv',['import_gmail_orders.py','--dry-run']),patch.object(imp,'process') as process:
   imp.main()
  process.assert_called_once_with(True)

 def test_dynamic_45_day_query(self):
  from datetime import datetime, timedelta
  from zoneinfo import ZoneInfo
  now=datetime(2026,9,26,12,0,tzinfo=ZoneInfo('America/Chicago'))
  query,start,end=imp.lookback(now)
  self.assertEqual(start,now-timedelta(days=45))
  self.assertEqual(end,now)
  self.assertEqual(query,f'subject:"New Order" after:{int(start.timestamp())-1} before:{int(now.timestamp())+1}')
  later=imp.lookback(now+timedelta(days=2))
  self.assertEqual(later[1],start+timedelta(days=2))

 def test_optional_phone_and_numeric_date(self):
  r=self.row();r[5]=''
  with patch.object(imp,'fetch_rows',return_value=([],[r])):
   self.assertEqual(len(imp.prepare(None,set())),1)
  requests=imp.requests_for([r],123,227,240,'m/d/yyyy')
  updates=[x['updateCells'] for x in requests if 'updateCells' in x]
  value=updates[0]['rows'][0]['values'][2]['userEnteredValue']
  self.assertEqual(value,{'numberValue':46276})
  self.assertEqual(updates[1]['rows'][0]['values'][0]['userEnteredValue'],{'stringValue':''})
  fmt=requests[-2]['repeatCell']
  self.assertEqual(fmt['range']['startRowIndex'],227)
  self.assertEqual(fmt['cell']['userEnteredFormat']['numberFormat'],{'type':'DATE','pattern':'m/d/yyyy'})
 def test_invalid_date_blocks_before_write(self):
  r=self.row();r[2]='2026-02-30'
  with patch.object(imp,'fetch_rows',return_value=([],[r])):
   with self.assertRaises(ValueError):imp.prepare(None,set())

class AttentionTests(unittest.TestCase):
 def planning(self, name='Example', sitemap='', year=1, email='a@example.invalid'):
  row=['']*44
  for i,v in {0:name,5:sitemap,10:year,13:email}.items():row[i]=v
  return [['headers']]*8+[['']*13+['order email'],row]
 def test_existing_order_error_and_setup_warn_without_mutation(self):
  orders=[['key','#N/A (lookup failed)','R123','a@example.invalid']]
  warnings=imp.attention_messages(orders,self.planning(),{'R123'})
  self.assertEqual(warnings[0],'⚠ Order R123 has an unresolved Column B lookup (#N/A)')
  self.assertIn('Example: Planning Column F',warnings[1])
  self.assertEqual(orders[0][1],'#N/A (lookup failed)')
 def test_no_warning_cases(self):
  orders=[['key',25,'R123','a@example.invalid']]
  for planning in [self.planning(sitemap='X'),self.planning(year=0),self.planning(email='other'),self.planning(name='zzCOMPANY NAME')]:
   self.assertEqual(imp.attention_messages(orders,planning,{'R123'}),[])
  self.assertEqual(imp.attention_messages([['key','#REF!','R9','a@example.invalid']],self.planning(),{'R123'}),[])
 def test_alternate_email_duplicate_errors_and_other_error(self):
  planning=self.planning(email='A@example.invalid')
  row=['key','#REF!','R123','a@example.invalid']
  warnings=imp.attention_messages([row,row],planning,{'R123'})
  self.assertEqual(len(warnings),2)
  self.assertIn('(#REF!)',warnings[0])
 def test_attention_read_failure_is_only_warning(self):
  with patch('builtins.print'):
   self.assertIn('unavailable',imp.read_attention(lambda *a: (_ for _ in ()).throw(OSError()),['R123'])[0])

class CleanupTests(unittest.TestCase):
 def test_manual_cleanup_excludes_prior_messages(self):
  from datetime import datetime
  from zoneinfo import ZoneInfo
  now=datetime(2026,12,20,tzinfo=ZoneInfo('America/Chicago'))
  self.assertEqual(imp.lookback(now)[1].date().isoformat(),'2026-12-19')
