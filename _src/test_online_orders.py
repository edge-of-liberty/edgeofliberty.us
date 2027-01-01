import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,MagicMock
import online_orders as orders
from vendor_identity import rename,redirects,load,canonical
from dual_year_planning import merge
HEADERS=list(dict.fromkeys(['Company','order email','Season Pass','slug','Type',*orders.FIELDS.values(),'May-16','May-30']))
def fixture():
    order={'id':'a'*48,'customer':{'name':'Original','email':'vendor@example.com','description':'New\n\nParagraph','products':'Goods'},'review':'good','returning':True,'quote':{'annual':False,'dates':['2027-05-30'],'amountMinor':2500}}
    row=['']*len(HEADERS)
    for key,value in {'Company':'Original','order email':'vendor@example.com','slug':'original','May-16':'Paid'}.items():row[HEADERS.index(key)]=value
    return order,row
class ReviewTests(unittest.TestCase):
    def test_new_page_waits_for_live_gallery_once(self):
        order,_=fixture()
        order['returning']=False
        review=dict(state='applied',plan=dict(new=True,oldSlug=None,slug='original'),pageUrl='https://example.org/')
        sent=[]
        def bridge(action,**kw):
            if action=='list':return [dict(order=order,review=copy.deepcopy(review))]
            if action=='save':
                review.update(kw['value'])
                review['version']=kw['version']+1
            else:
                self.assertEqual(action,'send')
                sent.append(action)
                review['notices']={'publication':dict(state='accepted',messageId='test')}
            return copy.deepcopy(review)
        with tempfile.TemporaryDirectory() as tmp,patch.object(orders,'bridge',side_effect=bridge),patch.object(orders,'record_history'),patch.object(orders.subprocess,'run') as curl:
            page=Path(tmp)/'original/index.html'
            page.parent.mkdir()
            page.write_text('no gallery')
            orders.stage_publication(tmp)
            curl.return_value=MagicMock(returncode=0,stdout=page.read_text())
            self.assertTrue(orders.publication_requested('a'*64))
            self.assertEqual(review['state'],'published')
            orders.finish_publication()
            self.assertFalse(sent)
            page.write_text('<img class="vendor-photo" src="photo.jpg">')
            orders.stage_publication(tmp)
            self.assertFalse(orders.publication_requested('b'*64))
            self.assertFalse(sent)
            curl.return_value.stdout=page.read_text()
            orders.publication_requested('b'*64)
            orders.finish_publication()
            self.assertEqual(sent,['send'])

    def test_zero_images_does_not_hold_existing_or_reused_pages(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(orders,'save'),patch.object(orders,'bridge') as bridge:
            page=Path(tmp)/'original/index.html'
            page.parent.mkdir()
            page.write_text('no gallery')
            for new in (True,False):
                review=dict(state='applied',plan=dict(new=new,oldSlug='original',slug='original'))
                bridge.return_value=[dict(order=fixture()[0],review=review)]
                orders.stage_publication(tmp)
                self.assertNotIn('photoHold',review)

    def test_unicode_formula_slug_and_approval_retry(self):
        order,row=fixture()
        name='Froggy Sculptures R Us 🐸'
        order['customer']['name']=row[0]=name
        row[HEADERS.index('slug')]='froggy-sculptures-r-us-🐸'
        raw=row.copy();raw[HEADERS.index('slug')]='=formula()'
        plan=orders.make_plan(order,HEADERS,[row],[raw])
        self.assertEqual(plan['slug'],orders.slugify(name))
        self.assertEqual(plan['slug'],'froggy-sculptures-r-us')
        self.assertEqual(orders.protect_profile_plan(plan,HEADERS,row,raw),plan)
        self.assertFalse(plan['updates'])
        self.assertFalse(plan['new'])

    def test_normalized_sheet_updates_new_and_returning(self):
        order,row=fixture()
        order['customer'].update(youtube='@Maker',facebook='horsedog',instagram='@horsedog',tiktok='@horsedog')
        for new in (True,False):
            order.update(returning=not new,participated='no' if new else 'yes',review='new' if new else 'edit')
            rows=[] if new else [row]
            with tempfile.TemporaryDirectory() as root:
                plan=orders.make_plan(order,HEADERS,rows,rows,root=root)
            updates={item['header']:item['after'] for item in plan['updates']}
            self.assertEqual(updates['Facebook'],'https://www.facebook.com/horsedog')
            self.assertEqual(updates['Instagram'],'https://www.instagram.com/horsedog/')
            self.assertEqual(updates['Youtube'],'https://www.youtube.com/@Maker')
            self.assertEqual(updates['TikTok'],'https://www.tiktok.com/@horsedog')
            self.assertNotIn('May-30',updates)
        order['customer']['instagram']='bad handle'
        with self.assertRaisesRegex(RuntimeError,'Invalid vendor link'):orders.make_plan(order,HEADERS,[row],[row])

    def test_confirmed_archive_edits_keep_slug_and_detect_stale_text(self):
        order,_=fixture()
        order.update(mode='sandbox',returning=False,participated='no',historicalSlug='original',review='edit',
                     previousProfile={'description':'Old','products':'Goods'})
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root)/'original';folder.mkdir()
            (folder/'index.html').write_text('Published')
            (folder/'description.txt').write_text('Old')
            (folder/'products.txt').write_text('Goods')
            plan=orders.make_plan(order,HEADERS,[],[],root=root)
            self.assertEqual((plan['slug'],plan['oldSlug']),('original','original'))
            self.assertEqual([x['filename'] for x in plan['files']],['description.txt'])
            (folder/'description.txt').write_text('Organizer edit')
            with self.assertRaisesRegex(RuntimeError,'Page text changed'):
                orders.make_plan(order,HEADERS,[],[],root=root)

    def test_historical_page_reuse_preserves_files_and_rejects_duplicate_row(self):
        order,row=fixture()
        order.update(mode='sandbox',returning=False,participated='no',historicalSlug='original')
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root)/'original';folder.mkdir()
            for name in ('index.html','description.txt','products.txt'):
                (folder/name).write_text('Existing')
            plan=orders.make_plan(order,HEADERS,[],[],root=root)
            self.assertEqual(plan['oldSlug'],plan['slug'])
            self.assertEqual(plan['files'],[])
            self.assertEqual({u['header']:u['after'] for u in plan['updates']}['Company'],'Original')
            for _ in range(2):orders.apply_files(plan,root)
            self.assertTrue(all(f.read_text()=='Existing' for f in folder.iterdir()))
            with self.assertRaises(RuntimeError):orders.make_plan(order,HEADERS,[row],[row],root=root)
            row[HEADERS.index('order email')]='different@example.org'
            with self.assertRaises(RuntimeError):orders.make_plan(order,HEADERS,[row],[row],root=root)

    def test_new_vendor_plan_uses_verified_email_and_no_legacy_records(self):
        order,_=fixture();order.update(returning=False,review='new',participated='no')
        plan=orders.make_plan(order,HEADERS,[],[])
        self.assertTrue(plan['new']);self.assertEqual(plan['row'],10)
        values={u['header']:u['after'] for u in plan['updates']}
        self.assertEqual(values['order email'],'vendor@example.com');self.assertNotIn('May-30',values)
        self.assertNotIn('May-16',values)
    def test_failed_application_blocks_publication(self):
        order,_=fixture()
        with patch.object(orders,'bridge',return_value=[{'order':order,'review':{'state':'approved'}}]):
            with self.assertRaisesRegex(RuntimeError,'incomplete'):orders.stage_publication()
    def test_individual_preserves_existing_dates_and_good_profile(self):
        order,row=fixture();plan=orders.make_plan(order,HEADERS,[row],[row])
        self.assertEqual(plan['updates'],[]);self.assertEqual(plan['files'],[])
        row[HEADERS.index('May-30')]='Shared'
        with self.assertRaisesRegex(RuntimeError,'already occupied'):orders.make_plan(order,HEADERS,[row],[row])
    def test_season_pass_uses_authoritative_column_and_preserves_formulas(self):
        order,row=fixture();order['quote']['annual']=True;raw=row.copy();raw[HEADERS.index('Season Pass')]='=lookup()'
        with self.assertRaisesRegex(RuntimeError,'ineligible'):orders.make_plan(order,HEADERS,[row],[raw])
        row[HEADERS.index('May-16')]=''
        plan=orders.make_plan(order,HEADERS,[row],[raw]);self.assertEqual(plan['updates'],[])
        row[HEADERS.index('Season Pass')]='Paid'
        with self.assertRaisesRegex(RuntimeError,'already occupied'):orders.make_plan(order,HEADERS,[row],[raw])
        row[HEADERS.index('Season Pass')]=''
        with self.assertRaisesRegex(RuntimeError,'formula missing'):orders.make_plan(order,HEADERS,[row],[row])
    def test_annual_application_requires_all_thirteen_date_results_before_success(self):
        from datetime import date,timedelta
        order,_=fixture();dates=[(date(2027,5,16)+timedelta(days=14*i)).isoformat() for i in range(13)]
        order['quote'].update(annual=True,dates=dates)
        headers=['Season Pass']+[(date.fromisoformat(d).strftime('%b-')+str(int(d[-2:]))) for d in dates]
        raw=['=lookup()']*14;review={'state':'approved','version':1,'plan':{'schemaVersion':2,'row':10,'new':True}}
        for missing in [False,True]:
            values=['Paid']*14
            if missing:values[-1]=''
            planning=MagicMock();planning.read.side_effect=[[headers,raw],[headers,raw],[headers,values]]
            with patch.object(orders,'apply_files'),patch('approved_orders.apply'),patch.object(orders,'save') as save:
                if missing:
                    with self.assertRaisesRegex(RuntimeError,'formula result'):orders.apply_approval(order,review,planning)
                    save.assert_not_called()
                else:
                    orders.apply_approval(order,review,planning);self.assertEqual(save.call_args.args[1]['state'],'applied')
    def test_routine_processing_does_not_execute_pending_refunds(self):
        order,_=fixture();review={'state':'rejected','refundStatus':'PENDING','notices':{'rejection':{'state':'accepted'}}}
        with patch.object(orders,'finish_publication'),patch.object(orders,'bridge',return_value=[{'order':order,'review':review}]) as bridge:
            orders.review_orders();self.assertEqual([c.args[0] for c in bridge.call_args_list],['list'])
    def test_page_only_changes_have_no_booking_updates_and_preserve_paragraphs(self):
        order,row=fixture();order.update(kind='page_change',review='edit')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'_data').mkdir()
            plan=orders.make_plan(order,HEADERS,[row],[row],root)
            self.assertFalse(any(u['header'].startswith('May-') for u in plan['updates']))
            orders.apply_files(plan,root);orders.apply_files(plan,root)
            self.assertEqual((root/'original/description.txt').read_text(),'New\n\nParagraph')
    def test_failed_sheet_write_is_resumable_and_never_marks_applied(self):
        order,row=fixture();order.update(kind='page_change',review='edit');order['customer']['shortDescription']='Changed';plan=orders.make_plan(order,HEADERS,[row],[row]);planning=orders.Planning.__new__(orders.Planning)
        planning.book='mock';planning.client=MagicMock();planning.read=lambda mode:[HEADERS,row]
        planning.client.spreadsheets().batchUpdate().execute.side_effect=RuntimeError('write failed')
        with self.assertRaisesRegex(RuntimeError,'write failed'):planning.apply(plan)
        after=row.copy();
        for u in plan['updates']:after[u['column']]=u['after']
        planning.read=lambda mode:[HEADERS,after]
        planning.client.reset_mock();planning.apply(plan);planning.client.spreadsheets().batchUpdate.assert_not_called()
    def test_save_requires_verified_persistence(self):
        order,_=fixture();review={'state':'approved','plan':{'schemaVersion':2}}
        for response in [None,{},dict(state='approved',version=1,plan={})]:
            with patch.object(orders,'bridge',return_value=response):
                with self.assertRaisesRegex(RuntimeError,'persistence not verified'):orders.save(order,review)
        with patch.object(orders,'bridge',side_effect=RuntimeError('write failed')):
            with self.assertRaisesRegex(RuntimeError,'write failed'):orders.save(order,review)
    def test_remote_automatic_approval_persists_before_application(self):
        order,row=fixture();planning=MagicMock();planning.read.return_value=[HEADERS,row]
        calls=[]
        def saved(order,review):calls.append('saved');return dict(review,version=1)
        with patch.object(orders,'finish_publication'),patch.object(orders,'bridge',return_value=[{'order':order,'review':None}]),patch.object(orders.sys.stdin,'isatty',return_value=True),patch.object(orders,'Planning',return_value=planning),patch('builtins.input',return_value='a') as prompt,patch.object(orders,'save',side_effect=saved),patch.object(orders,'apply_approval',side_effect=lambda *a:calls.append('applied')):
            orders.review_orders();prompt.assert_not_called();self.assertEqual(calls,['saved','applied'])
    def test_failed_approval_never_applies_or_reports_success(self):
        order,row=fixture();planning=MagicMock();planning.read.return_value=[HEADERS,row]
        with patch.object(orders,'finish_publication'),patch.object(orders,'bridge',return_value=[{'order':order,'review':None}]),patch.object(orders.sys.stdin,'isatty',return_value=True),patch.object(orders,'Planning',return_value=planning),patch('builtins.input',return_value='a'),patch.object(orders,'save',side_effect=RuntimeError('write failed')),patch.object(orders,'apply_approval') as apply:
            with self.assertRaisesRegex(RuntimeError,'write failed'):orders.review_orders()
            apply.assert_not_called()
    def test_planning_rejects_legacy_paid_cell_writes(self):
        planning=orders.Planning.__new__(orders.Planning)
        with self.assertRaisesRegex(RuntimeError,'Unsafe legacy'):planning.apply({'updates':[{'header':'Oct-3','after':'Paid'}]})
    def test_profile_formulas_are_not_overwritten(self):
        order,row=fixture();order.update(kind='page_change',review='edit');order['customer']['contactName']='Changed'
        raw=row.copy();raw[HEADERS.index('order name')]='=lookup()'
        plan=orders.make_plan(order,HEADERS,[row],[raw]);self.assertFalse(any(u['header']=='order name' for u in plan['updates']))
        plan['updates'].append({'column':HEADERS.index('order name'),'header':'order name','before':'=lookup()','after':'Changed'})
        planning=orders.Planning.__new__(orders.Planning);planning.read=lambda mode:[HEADERS,raw]
        with self.assertRaisesRegex(RuntimeError,'overwrite a Planning formula'):planning.apply(plan)
    def test_batshit_crazy_farms_saved_page_update_preserves_identity_and_content(self):
        order,row=fixture();order.update(id='8c5316e6d0dd102cf2947d2f7955af1076b9d723ad1edbbf',kind='page_change',review='edit')
        order['quote'].update(amountMinor=0,dates=[])
        order['customer'].update(name='Batshit Crazy Farms',contactName='Requested contact',phone='555-0100')
        row[HEADERS.index('Company')]='Batshit Crazy Farms';row[HEADERS.index('slug')]='batshit-crazy-farms'
        raw=row.copy()
        for h in ['order name','order phone','slug']:raw[HEADERS.index(h)]='=lookup_'+h+'()'
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'_data').mkdir()
            plan=orders.make_plan(order,HEADERS,[row],[raw],root)
            self.assertEqual(plan['updates'],[]);self.assertFalse(plan['new'])
            legacy=copy.deepcopy(plan)
            for h in ['order name','order phone','slug']:legacy['updates'].append({'header':h,'column':HEADERS.index(h),'before':raw[HEADERS.index(h)],'after':'requested value'})
            safe=orders.protect_profile_plan(legacy,HEADERS,row,raw)
            self.assertEqual(safe['updates'],[]);self.assertEqual(safe['slug'],'batshit-crazy-farms')
            self.assertEqual(safe['files'],plan['files']);self.assertEqual(len(legacy['updates']),3)
            orders.apply_files(safe,root);orders.apply_files(safe,root)
            self.assertEqual((root/'batshit-crazy-farms/description.txt').read_text(),order['customer']['description'])
            self.assertEqual((root/'batshit-crazy-farms/products.txt').read_text(),order['customer']['products'])
    def test_paid_update_also_preserves_formula_owned_identity_and_contact(self):
        order,row=fixture();order['review']='edit';order['customer'].update(name='Requested rename',contactName='Changed',phone='Changed',shortDescription='Editable content')
        raw=row.copy()
        for h in ['Company','order name','order phone','slug']:raw[HEADERS.index(h)]='=lookup()'
        plan=orders.make_plan(order,HEADERS,[row],[raw])
        self.assertEqual(plan['slug'],'original');self.assertEqual(plan['businessName'],'Original')
        self.assertEqual([u['header'] for u in plan['updates']],['Short Description'])
        self.assertEqual(row[HEADERS.index('May-16')],'Paid')
    def test_repaired_saved_plan_is_persisted_before_application(self):
        order,row=fixture();order.update(kind='page_change',review='edit')
        raw=row.copy();raw[HEADERS.index('order phone')]='=lookup()'
        plan=orders.make_plan(order,HEADERS,[row],[raw]);plan['updates'].append({'header':'order phone','column':HEADERS.index('order phone'),'before':'=lookup()','after':'555'})
        review={'state':'approved','version':1,'plan':plan};planning=MagicMock()
        planning.read.side_effect=[[HEADERS,raw],[HEADERS,row],[HEADERS,raw]]
        calls=[]
        def save(order,value):calls.append(value['state']);return {**value,'version':value['version']+1}
        planning.apply.side_effect=lambda plan:calls.append('apply')
        with patch.object(orders,'save',side_effect=save),patch.object(orders,'apply_files'),patch('approved_orders.apply'):
            orders.apply_approval(order,review,planning)
        self.assertEqual(calls,['approved','apply','applied'])
        self.assertEqual(planning.apply.call_args.args[0]['updates'],[])
    def test_delayed_publication_retains_email_without_polling(self):
        order,_=fixture();review={'state':'awaiting_publication','historyFrom':'Approved','marker':'abc','pageUrl':'https://www.edgeofliberty.us/original/'}
        with patch.object(orders,'bridge',return_value=[{'order':order,'review':review}]) as bridge,patch.object(orders.subprocess,'run',return_value=MagicMock(returncode=0,stdout='old content')) as request:
            orders.finish_publication();self.assertEqual(bridge.call_count,1);request.assert_called_once()
    def test_publication_marker_required_before_final_mail(self):
        order,_=fixture();review={'state':'awaiting_publication','version':2,'marker':'abc','pageUrl':'https://www.edgeofliberty.us/original/'}
        with patch.object(orders,'bridge',side_effect=[[{'order':order,'review':review}],{**review,'state':'published','version':3},{'state':'published','notices':{'publication':{'state':'accepted','messageId':'mock'}}}]) as bridge,patch.object(orders.subprocess,'run',return_value=MagicMock(returncode=0,stdout='<!-- eol-approved:abc -->')):
            orders.finish_publication();self.assertEqual([c.args[0] for c in bridge.call_args_list],['list','save','send'])
class RenameTests(unittest.TestCase):
    def test_multiple_renames_preserve_content_and_redirects_across_rebuilds(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'_data').mkdir();(root/'first').mkdir();(root/'first/description.txt').write_text('Paragraph\n\nTwo')
            rename(root,'first','second');rename(root,'second','third');redirects(root);redirects(root)
            self.assertEqual(canonical('first',load(root)),'third')
            for old in ['first','second']:
                text=(root/old/'index.html').read_text();self.assertIn('window.location.replace("https://www.edgeofliberty.us/third/")',text);self.assertFalse((root/old/'description.txt').exists())
            self.assertEqual((root/'third/description.txt').read_text(),'Paragraph\n\nTwo')
    def test_historical_event_associations_use_current_name_and_url(self):
        def season(name,slug,year):return {'vendors':[dict(name=name,slug=slug,type='',short_description=name,dates=[{'slug':str(year)}],participation={str(year):True})],'dates':{str(year):{'vendors':[dict(name=name,slug=slug,status='Paid')]}}}
        a=season('Old','old',2026);b=season('New','new',2027)
        data=merge([(2026,a),(2027,b)],{'old':'new'})
        self.assertEqual(len(data['vendors']),1);self.assertEqual(len(data['vendors'][0]['dates']),2)
        self.assertEqual(data['dates']['2026']['vendors'][0]['slug'],'new');self.assertEqual(data['vendors'][0]['name'],'New')
if __name__=='__main__':unittest.main()

class PreimportTests(unittest.TestCase):
    def test_matching_automatic_import_only(self):
        import approved_orders as importer
        order,row=fixture()
        order.update(state='paid',captureId='fixture-capture')
        row[HEADERS.index('May-30')]='Paid'
        line=['']*63
        line[2]='EOL-SANDBOX-'+order['id'];line[3]=order['customer']['email']
        line[6]='Paid';line[41]='270530';line[52]=order['captureId']
        source=(None,None,None,None,[[],line],{'annual':'27SEASON','2027-05-30':'270530'})
        with patch.object(importer,'order_source',return_value=source):
            self.assertTrue(importer.already_paid(None,order))
            self.assertEqual(orders.make_plan(order,HEADERS,[row],[row],imported=True)['updates'],[])
            with self.assertRaises(RuntimeError):orders.make_plan(order,HEADERS,[row],[row])
            for col in [6,41,52,3]:
                old=line[col];line[col]='different'
                with self.assertRaises(RuntimeError):importer.already_paid(None,order)
                line[col]=old
            source[4].append(line.copy());source[4][-1][2]='manual';source[4][-1][52]='other';source[4][-1][41]=270530
            with self.assertRaisesRegex(RuntimeError,'Another order'):importer.already_paid(None,order)

class TemplateTests(unittest.TestCase):
    def test_template_and_email_gate(self):
        self.assertEqual(orders.template_row([HEADERS,['Some vendor'],['zzCOMPANY NAME']]),10)
        with self.assertRaises(RuntimeError):orders.template_row([HEADERS,['Some vendor']])
        order,row=fixture();order.update(returning=False,review='new',participated='yes')
        with self.assertRaises(RuntimeError):orders.make_plan(order,HEADERS,[],[])
        order['participated']='no'
        self.assertFalse(orders.make_plan(order,HEADERS,[row],[row])['new'])

class HistoryTests(unittest.TestCase):
    def test_no_backfill_and_separate_publication_receipt(self):
        order,_=fixture()
        review={'state':'published','pageUrl':'https://www.edgeofliberty.us/example/','notices':{'publication':{'state':'accepted','messageId':'mock'}}}
        with patch.object(orders,'Planning') as factory:
            orders.record_history(order,review)
            factory.assert_not_called()
            order['historyVersion']=1
            api=factory.return_value.client.spreadsheets.return_value
            data=[['Event ID'],[order['id']+'/Approved']]
            after=data+[[order['id']+'/'+event] for event in ['Published','Publication email accepted']]
            api.values.return_value.batchGetByDataFilter.return_value.execute.side_effect=[
                {'valueRanges':[{'valueRange':{'values':rows}}]} for rows in (data,after)]
            orders.append_history(order,review,['Approved','Published','Publication email accepted'],lambda:None)
            request=api.batchUpdate.call_args.kwargs['body']['requests'][0]['appendCells']
            self.assertEqual(request['sheetId'],1970271219)
            self.assertEqual([r['values'][5]['userEnteredValue']['stringValue'] for r in request['rows']],['Published','Publication email accepted'])

    def test_interrupted_transition_backfills_once_and_does_not_resend(self):
        order,_=fixture();order['historyVersion']=1
        review={'state':'awaiting_publication','historyFrom':'Approved','marker':'abc','pageUrl':'https://www.edgeofliberty.us/original/'}
        rows=[['Event ID'],[order['id']+'/Approved']]
        sends=[]
        def bridge(action,**kwargs):
            if action=='list':return [{'order':order,'review':copy.deepcopy(review)}]
            self.assertEqual(action,'send');self.assertEqual(kwargs['kind'],'publication')
            sends.append(action)
            review['notices']={'publication':{'state':'accepted','messageId':'mock'}}
            return copy.deepcopy(review)
        def append(**kwargs):
            for row in kwargs['body']['requests'][0]['appendCells']['rows']:
                rows.append([row['values'][0]['userEnteredValue']['stringValue']])
            return MagicMock()
        live=MagicMock(returncode=0,stdout='<!-- eol-approved:abc -->')
        with patch.object(orders,'bridge',side_effect=bridge),patch.object(orders,'Planning') as factory,patch('order_lock.sheets_order_lock'),patch.object(orders.subprocess,'run',return_value=live):
            api=factory.return_value.client.spreadsheets.return_value
            api.values.return_value.batchGetByDataFilter.return_value.execute.return_value={'valueRanges':[{'valueRange':{'values':rows}}]}
            api.batchUpdate.side_effect=append
            live.stdout='pending'
            orders.publication_requested('b'*64)
            self.assertFalse(sends)
            # Simulate a successful persisted save followed by a process crash.
            review['state']='published'
            orders.finish_publication()
            self.assertFalse(sends)
            live.stdout='<!-- eol-approved:abc -->'
            orders.finish_publication();orders.finish_publication()
            self.assertEqual(sends,['send'])
            self.assertEqual([r[0].split('/')[-1] for r in rows[1:]],['Approved','Published','Publication email accepted'])

    def test_ambiguous_ses_state_never_retries(self):
        order,_=fixture()
        for notice in [{'state':'sending'},{'state':'accepted'}]:
            review={'state':'published','notices':{'publication':notice}}
            with patch.object(orders,'bridge',return_value=[{'order':order,'review':review}]) as bridge:
                with self.assertRaisesRegex(RuntimeError,'uncertain'):orders.finish_publication()
                bridge.assert_called_once_with('list')

    def test_pages_completion_and_retry_reconcile_after_accepted_email(self):
        order,_=fixture();order['historyVersion']=1
        review={'state':'awaiting_publication','marker':'abc','pageUrl':'https://www.edgeofliberty.us/original/','version':2}
        rows=[['Event ID'],[order['id']+'/Approved']]
        sends=[]
        def bridge(action,**kwargs):
            if action=='list':return [{'order':order,'review':copy.deepcopy(review)}]
            if action=='save':
                review.update(kwargs['value']);review['version']+=1
            else:
                self.assertEqual((action,kwargs['kind']),('send','publication'))
                self.assertEqual(review['state'],'published')
                sends.append(action)
                review['notices']={'publication':{'state':'accepted','messageId':'mock'}}
            return copy.deepcopy(review)
        with patch.object(orders,'bridge',side_effect=bridge),patch.object(orders,'Planning') as factory,patch('order_lock.sheets_order_lock'),patch.object(orders,'marker_is_live',return_value=True):
            api=factory.return_value.client.spreadsheets.return_value
            api.values.return_value.batchGetByDataFilter.return_value.execute.return_value={'valueRanges':[{'valueRange':{'values':rows}}]}
            def append(**kwargs):
                for row in kwargs['body']['requests'][0]['appendCells']['rows']:
                    key=row['values'][0]['userEnteredValue']['stringValue']
                    if key.endswith('email accepted') and api.batchUpdate.call_count==2:continue
                    rows.append([key])
                return MagicMock()
            api.batchUpdate.side_effect=append
            with self.assertRaisesRegex(RuntimeError,'write not verified'):orders.finish_publication()
            orders.finish_publication()
            orders.finish_publication()
            self.assertEqual(sends,['send'])
            self.assertEqual([row[0].split('/')[-1] for row in rows[1:]],['Approved','Published','Publication email accepted'])

class DeletedHistoryTests(unittest.TestCase):
    def test_removed_planning_row_cannot_be_recreated_by_approval_retry(self):
        order,_=fixture();order.update(participated='no',returning=False,review='new')
        with tempfile.TemporaryDirectory() as root:
            plan=orders.make_plan(order,HEADERS,[],[],root)
        planning=orders.Planning.__new__(orders.Planning)
        planning.client=MagicMock();planning.book='test';planning.read=lambda mode:[HEADERS]
        api=planning.client.spreadsheets.return_value
        api.developerMetadata.return_value.search.return_value.execute.return_value={'matchedDeveloperMetadata':[{}]}
        with self.assertRaisesRegex(RuntimeError,'no vendor restored'):planning.apply(plan)
        api.batchUpdate.assert_not_called()


    def setUp(self):
        self.order,_=fixture()
        self.order.update(historyVersion=1,id='c4b5c702cfd3fbfbfe83bd63541e910f26d2985af16eb617')
        self.review={'state':'published','notices':{'publication':{'state':'accepted','messageId':'fixture'}}}

    def test_completed_legacy_booking_is_never_reconstructed_or_resent(self):
        with patch.object(orders,'bridge',return_value=[{'order':self.order,'review':self.review}]) as bridge,patch.object(orders,'Planning') as planning:
            for _ in range(3):orders.finish_publication()
            self.assertEqual([c.args for c in bridge.call_args_list],[('list',)]*3)
            planning.assert_not_called()

    def test_atomic_receipts_survive_partial_then_complete_deletion_and_failed_retry(self):
        self.review['historyFrom']='Approved'
        rows=[['Event ID']]
        receipts=[]
        def append(**kwargs):
            batch=kwargs['body']['requests']
            additions=batch[0]['appendCells']['rows']
            self.assertEqual(len(batch)-1,len(additions))
            for item in batch[1:]:
                metadata=item['createDeveloperMetadata']['developerMetadata']
                self.assertEqual(metadata['location'],{'sheetId':1970271219})
                receipts.append({'developerMetadata':metadata})
            rows.extend([[r['values'][0]['userEnteredValue']['stringValue']] for r in additions])
            return MagicMock()
        with patch.object(orders,'bridge',return_value=[{'order':self.order,'review':self.review}]) as bridge,patch.object(orders,'Planning') as factory,patch('order_lock.sheets_order_lock'):
            api=factory.return_value.client.spreadsheets.return_value
            api.values.return_value.batchGetByDataFilter.return_value.execute.return_value={'valueRanges':[{'valueRange':{'values':rows}}]}
            api.developerMetadata.return_value.search.return_value.execute.return_value={'matchedDeveloperMetadata':receipts}
            api.batchUpdate.side_effect=RuntimeError('interrupted before commit')
            with self.assertRaisesRegex(RuntimeError,'interrupted'):orders.finish_publication()
            api.batchUpdate.side_effect=append
            orders.finish_publication()
            self.assertEqual(len(rows),4)
            del rows[1]
            orders.finish_publication()
            self.assertEqual(len(rows),3)
            del rows[1:]
            for _ in range(3):orders.finish_publication()
            self.assertEqual(rows,[['Event ID']])
            self.assertEqual(api.batchUpdate.call_count,2)
            self.assertTrue(all(c.args==('list',) for c in bridge.call_args_list))

class PublishedEmailContext(unittest.TestCase):
    def test_current_paid_dates_only_and_private_recipient(self):
        import json
        from unittest.mock import MagicMock,patch
        url='https://www.edgeofliberty.us/fixture/'
        org={'@type':'Organization','name':'Fixture','url':url,'sameAs':['https://example.org/store']}
        response=MagicMock(stdout='<script type="application/ld+json">'+json.dumps({'@graph':[org]})+'</script>')
        header=['']*42
        header[13:16]=['order email','order phone','order name']
        header[30]='Season Pass';header[40]='slug'
        keys=['']*17+['270516','270530','270613']+['270627']*10+['27SEASON']
        row=['']*42
        row[0]='Fixture';row[13]='private@example.org';row[40]='fixture'
        row[17:20]=['Paid','Refunded','Paid']
        with patch.object(orders,'Planning') as planning,patch.object(orders.subprocess,'run',return_value=response):
            planning.return_value.client.spreadsheets.return_value.get.return_value.execute.return_value={'sheets':[{'properties':{'sheetId':514124464,'title':"O'Brien current"}},{'properties':{'sheetId':1777984672,'title':'Archive'}}]}
            action=planning.return_value.client.spreadsheets.return_value.values.return_value.get.return_value
            action.execute.return_value={'values':[[]]*7+[keys,header,row]}
            current=orders.published_vendor(url)
            self.assertEqual(current['paidDates'],['2027-05-16','2027-06-13'])
            self.assertEqual(current['email'],row[13])
            self.assertEqual(current['links'],org['sameAs'])
            row[30]='Paid';row[17]=''
            self.assertIn('2027-05-16',orders.published_vendor(url)['paidDates'])
            row[0]='Another vendor'
            with self.assertRaises(RuntimeError):orders.published_vendor(url)
