"""Private organizer review integrated with process_orders.sh and build.sh.
No public admin endpoint. Normal processing approves eligible orders without prompts.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime
from vendor_links import DOMAINS, vendor_link
from vendor_identity import load as aliases_load, canonical, rename, PATTERN, slugify, planning_slug
ROOT=Path(__file__).resolve().parents[1]
from google_sheets import sheet_a1
SID=514124464
FIELDS={'name':'Company','contactName':'order name','phone':'order phone','shortDescription':'Short Description','website':'Website','store':'Store','facebook':'Facebook','instagram':'Instagram','youtube':'Youtube','tiktok':'TikTok','publicEmail':'Public email','publicPhone':'Public phone'}

def bridge(action,**values):
    if action=='send':
        values['published']=published_vendor(values.pop('pageUrl'))
    repo=Path(os.environ.get('BCF_PLATFORM_REPO',str(Path.home()/'BCF/bcf-platform')))
    result=subprocess.run(['node',str(repo/'services/booking/organizer-cli.js')],input=json.dumps(dict(action=action,**values)),capture_output=True,text=True)
    if result.returncode:raise RuntimeError('Organizer operation stopped: '+result.stderr.strip())
    return json.loads(result.stdout)

def save(order,review):
    result=bridge('save',id=order['id'],version=review.get('version',0),value=review)
    if not isinstance(result,dict) or result.get('state')!=review['state'] or result.get('version')!=review.get('version',0)+1 or result.get('plan')!=review.get('plan'):
        raise RuntimeError('Approval persistence not verified; processing and publication stopped. Resume this order before building.')
    record_history(order,result)
    return result

def record_history(order,review):
    if order.get('historyVersion')!=1:return
    # Legacy rows have no durable receipt. Absence is not evidence of a failed write.
    start=review.get('historyFrom')
    if start not in ('Approved','Published','Notice'):return
    events=[]
    if start=='Approved' and review.get('state') in ('approved','applied','awaiting_publication','published'):
        events.append('Approved')
    if review.get('state')=='published':
        if start!='Notice':events.append('Published')
        notice=review.get('notices',{}).get('publication',{})
        if notice.get('state')=='accepted' and notice.get('messageId'):events.append('Publication email accepted')
        elif notice:events.append('Publication email unconfirmed')
    if not events:return
    from order_lock import sheets_order_lock
    with sheets_order_lock() as check:
        append_history(order,review,events,check)

def append_history(order,review,events,check):
    p=Planning();api=p.client.spreadsheets()
    sheet=1970271219
    def event_ids():
        ranges=api.values().batchGetByDataFilter(spreadsheetId=p.book,body={'dataFilters':[{'gridRange':{'sheetId':sheet,'endColumnIndex':1}}]}).execute(num_retries=0)
        rows=ranges['valueRanges'][0]['valueRange']['values']
        if rows[0]!=['Event ID']:raise RuntimeError('Incorrect submission history tab')
        return [r[0] for r in rows[1:] if r]
    expected={order['id']+'/'+event for event in events}
    seen=event_ids()
    if any(seen.count(key)>1 for key in expected):
        raise RuntimeError('Duplicate submission history events for '+order['id']+'. Review before continuing.')
    if expected.issubset(seen):return
    # Sheet-level metadata survives deletion of individual rows. Store only a
    # digest, atomically with the append, under the existing Sheets writer lock.
    def receipt(key):return hashlib.sha256(key.encode()).hexdigest()[:32]
    metadata_key='eol.history'
    lookup={'metadataKey':metadata_key,'metadataLocation':{'sheetId':sheet},'locationMatchingStrategy':'EXACT_LOCATION'}
    result=api.developerMetadata().search(spreadsheetId=p.book,body={'dataFilters':[{'developerMetadataLookup':lookup}]}).execute(num_retries=0)
    written={item['developerMetadata']['metadataValue'] for item in result.get('matchedDeveloperMetadata',[])}
    from datetime import timezone
    pending=[]
    receipts=[]
    appended=set()
    for event in events:
        key=order['id']+'/'+event
        if key in seen or receipt(key) in written:continue
        appended.add(key)
        receipts.append({'createDeveloperMetadata':{'developerMetadata':{
            'metadataKey':metadata_key,'metadataValue':receipt(key),
            'location':{'sheetId':sheet},'visibility':'DOCUMENT'}}})
        values=[key,datetime.now(timezone.utc).isoformat(),order['id'],order['customer']['name'],order.get('mode','sandbox').upper()+' '+order.get('kind','booking'),event,
                ', '.join(order['quote']['dates']),str(order['quote']['amountMinor']/100),review.get('pageUrl','') if event!='Approved' else '',
                'vendor' if event.startswith('Publication email') else '']
        pending.append({'values':[{'userEnteredValue':{'stringValue':v}} for v in values]})
    if not pending:return
    check()
    api.batchUpdate(spreadsheetId=p.book,body={'requests':[{'appendCells':{'sheetId':sheet,'rows':pending,'fields':'userEnteredValue'}},*receipts]}).execute(num_retries=0)
    recorded=event_ids()
    if any(recorded.count(key)!=1 for key in appended):
        raise RuntimeError('Submission history write not verified for '+order['id']+'. Retry publication reconciliation without resending.')

def col(index):
    result=''
    while index:index,rem=divmod(index-1,26);result=chr(65+rem)+result
    return result

def cell(row,index):return row[index] if index<len(row) else ''

def make_plan(order,headers,rows,formulas,root=ROOT,*,imported=False):
    """Only selected cells change. Private identity is verified Order Email."""
    customer=order['customer'];email=customer['email'].casefold();idx={h:i for i,h in enumerate(headers)}
    for h in ['Company','order email','Season Pass','slug','Type',*FIELDS.values()]:
        if h not in idx:raise RuntimeError('Missing Planning header: '+h)
    matches=[i for i,r in enumerate(rows) if str(cell(r,idx['order email'])).strip().casefold()==email]
    if len(matches)>1:raise RuntimeError('Order Email matches multiple vendors; resolve identity before approval')
    new=not matches
    if new and order.get('participated')!='no':raise RuntimeError('New vendor confirmation required before creating a Planning record')
    if new and order.get('returning'):raise RuntimeError('Established vendor record missing; do not create a duplicate')
    row_index=matches[0] if matches else len(rows)
    row=rows[row_index] if not new else []
    raw=formulas[row_index] if not new and row_index<len(formulas) else []
    old_slug=planning_slug(str(cell(row,idx['slug']))) if not new else None
    if old_slug and not PATTERN.fullmatch(old_slug):raise RuntimeError('Existing slug is invalid')
    identity_readonly=not new and any(str(cell(raw,idx[h])).startswith('=') for h in ('Company','slug'))
    reuse=order.get('historicalSlug')
    if reuse:
        if not new or order.get('mode') not in ('sandbox','live') or order['review'] not in ('good','edit') or not PATTERN.fullmatch(reuse) or not (Path(root)/reuse/'index.html').is_file() or reuse in aliases_load(root):
            raise RuntimeError('Historical vendor page changed; review identity before publication')
        old_slug=reuse
    proposed=customer['name'] if new or order['review']!='good' and not identity_readonly else str(cell(row,idx['Company']))
    previous_name=(order.get('previousProfile') or {}).get('name')
    if not new and previous_name and proposed!=cell(row,idx['Company']) and previous_name!=cell(row,idx['Company']):
        raise RuntimeError('Organizer changed Company after submission; review before applying')
    new_slug=reuse or (slugify(proposed) if new or proposed!=cell(row,idx['Company']) else old_slug)
    if new and any(str(cell(r,idx['Company'])).strip().casefold()==proposed.strip().casefold() for r in rows):raise RuntimeError('Business already exists; verify identity before creating a row')
    if not new_slug or (new_slug!=old_slug and ((Path(root)/new_slug).exists() or new_slug in aliases_load(root))):raise RuntimeError('Proposed vendor URL conflicts with an existing page')
    other=[planning_slug(str(cell(r,idx['slug']))) for i,r in enumerate(rows) if i!=row_index]
    if new_slug in other:raise RuntimeError('Proposed vendor URL already belongs to another vendor')
    updates=[]
    def put(header,value):
        column=idx[header];before=cell(raw,column)
        if str(before).startswith('=') or (identity_readonly and header in ('Company','slug')):return
        if before!=value:updates.append({'column':column,'header':header,'before':before,'after':value})
    if new:put('order email',customer['email'])
    if reuse and slugify(proposed)!=reuse:put('slug',reuse)
    if reuse or order['review']!='good':
        for key,header in FIELDS.items():
            value=customer.get(key,'')
            previous=order.get('previousProfile') or {}
            if not new and key in previous:
                if value==previous[key]:continue
                if str(cell(row,idx[header])).strip() not in (str(previous[key]).strip(),str(value).strip()):
                    raise RuntimeError('Organizer changed '+header+' after submission; review before applying')
            if key in DOMAINS and value:
                value=vendor_link(key,value)
                if not value:raise RuntimeError('Invalid vendor link: '+header)
            put(header,value)
        if not new:put('slug',new_slug)
    if order.get('kind')!='page_change':
        own_pass=imported and order['quote']['annual'] and cell(row,idx['Season Pass'])=='Paid'
        if cell(row,idx['Season Pass']) and not own_pass:raise RuntimeError('Season pass already occupied; no duplicate purchase')
        if order['quote']['annual']:
            source=raw if not new else formulas[template_row([headers,*formulas])-9]
            if not str(cell(source,idx['Season Pass'])).startswith('='):raise RuntimeError('Season Pass lookup formula missing; no Planning cells will be overwritten')
            if not own_pass and any(cell(row,i) for h,i in idx.items() if re.fullmatch('[A-Za-z]{3}-[0-9]{1,2}',h)):raise RuntimeError('Existing dates make vendor ineligible for a season pass')
    if order.get('kind')!='page_change':
        for date in order['quote']['dates']:
            header=datetime.strptime(date,'%Y-%m-%d').strftime('%b-')+str(int(date[-2:]))
            if header not in idx or (cell(row,idx[header]) and not (imported and cell(row,idx[header])=='Paid')):raise RuntimeError('Requested date is missing or already occupied; review existing orders')
    files=[]
    if order['review']!='good':
        for key,filename in [('description','description.txt'),('products','products.txt')]:
            source=Path(root)/(old_slug or new_slug)/filename
            before=source.read_text() if source.exists() else None
            after=customer.get(key,'')
            previous=order.get('previousProfile') or {}
            if reuse and key not in previous:raise RuntimeError('Missing historical page text; review before applying')
            if (not new or reuse) and key in previous:
                if previous[key]==after:continue
                if (before or '') not in (previous[key],after):raise RuntimeError('Page text changed since submission; review before applying')
            if before!=after:files.append({'filename':filename,'before':before,'after':after})
    return dict(schemaVersion=2,creationId=order['id'] if new else None,row=row_index+10,orderEmail=customer['email'],emailColumn=idx['order email'],new=new,oldSlug=old_slug,slug=new_slug,businessName=proposed,updates=updates,files=files)

def protect_profile_plan(plan,headers,row,raw):
    """Resume old approvals by excluding formula-owned fields, not disabling guards."""
    result=copy.deepcopy(plan)
    if any(u['header'] not in {*FIELDS.values(),'slug','order email'} for u in plan['updates']):raise RuntimeError('Non-profile update in approval plan; no write attempted')
    if plan['new']:return result
    if str(cell(row,plan['emailColumn'])).strip().casefold()!=plan['orderEmail'].strip().casefold():
        raise RuntimeError('Planning row identity changed; no write attempted')
    idx={h:i for i,h in enumerate(headers)}
    protected={i for i,v in enumerate(raw) if str(v).startswith('=')}
    # A formula that changed to a literal after approval needs investigation, not repair here.
    for u in plan['updates']:
        if str(u['before']).startswith('=') and not str(cell(raw,u['column'])).startswith('='):
            raise RuntimeError('Approved formula is no longer present; inspect Planning before continuing')
    if any(idx[h] in protected for h in ('Company','slug')):
        protected.update(idx[h] for h in ('Company','slug'))
        result['slug']=planning_slug(str(cell(row,idx['slug'])))
        if result['slug']!=plan['oldSlug']:raise RuntimeError('Formula-driven vendor URL changed; review identity before continuing')
        result['businessName']=str(cell(row,idx['Company']))
    removed=[u['header'] for u in plan['updates'] if u['column'] in protected]
    result['updates']=[u for u in plan['updates'] if u['column'] not in protected]
    if removed:result['readOnlyFields']=sorted(set(plan.get('readOnlyFields',[])+removed))
    return result

def template_row(data):
    found=[i+8 for i,r in enumerate(data) if str(cell(r,0)).strip().casefold()=='zzcompany name']
    if len(found)!=1:raise RuntimeError('Expected exactly one zzCOMPANY NAME formula template')
    return found[0]

class Planning:
    def __init__(self):
        from order_email_review import clients
        from google_sheets import load_config
        self.config=load_config();_,self.client=clients(self.config);self.book=self.config['spreadsheet_id']
        tabs=self.client.spreadsheets().get(spreadsheetId=self.book,fields='sheets(properties(sheetId,title))').execute(num_retries=0)['sheets']
        names={t['properties']['sheetId']:t['properties']['title'] for t in tabs}
        if SID not in names or 1345923496 not in names or self.config['orders_sheet_id']!=1345923496:
            raise RuntimeError('Planning or Orders identity changed; no write attempted')
    def read(self,mode='FORMATTED_VALUE'):
        return self.client.spreadsheets().values().get(spreadsheetId=self.book,range=sheet_a1(self.client.spreadsheets(),self.book,SID,'A9:AQ'),valueRenderOption=mode).execute(num_retries=0).get('values',[])
    def verify_archive(self,order):
        slug=order.get('historicalSlug')
        if not slug:return
        rows=self.client.spreadsheets().values().get(spreadsheetId=self.book,range=sheet_a1(self.client.spreadsheets(),self.book,1777984672,'A9:AQ')).execute(num_retries=0)['values']
        headers=rows[0]
        matches=[r for r in rows[1:] if planning_slug(cell(r,headers.index('slug')))==slug]
        if len(matches)!=1 or cell(matches[0],headers.index('order email')).strip().casefold()!=order['customer']['email'].casefold() or cell(matches[0],0).strip()!=order['customer']['name']:
            raise RuntimeError('Historical identity changed; review before publication')
    def apply(self,plan):
        if any(u['header']=='Season Pass' or re.fullmatch('[A-Za-z]{3}-[0-9]{1,2}',u['header']) for u in plan['updates']):raise RuntimeError('Unsafe legacy approval plan blocked; migrate before processing')
        data=self.read('FORMULA');row=plan['row'];existing=data[row-9] if len(data)>row-9 else []
        if existing and str(cell(existing,plan['emailColumn'])).strip().casefold()!=plan['orderEmail'].casefold():raise RuntimeError('Planning row identity changed; no write attempted')
        # Every cell must still equal its approved preimage or intended result.
        for item in plan['updates']:
            if cell(existing,item['column']) not in (item['before'],item['after']):raise RuntimeError('Planning changed after approval: '+item['header'])
        if any(str(cell(existing,u['column'])).startswith('=') and cell(existing,u['column'])!=u['after'] for u in plan['updates']):raise RuntimeError('Profile update would overwrite a Planning formula; no write attempted')
        requests=[]
        if plan['new'] and not existing:
            # A crashed approval can have written a row that was subsequently removed.
            # The receipt is in the same atomic request as the initial row.
            if not plan.get('creationId'):
                raise RuntimeError('Unreceipted legacy creation; review before restoring a missing vendor')
            receipt={'metadataKey':'eol.vendorCreation','metadataValue':hashlib.sha256(plan['creationId'].encode()).hexdigest()[:32]}
            lookup={**receipt,'metadataLocation':{'sheetId':SID},'locationMatchingStrategy':'EXACT_LOCATION'}
            prior=self.client.spreadsheets().developerMetadata().search(spreadsheetId=self.book,
                body={'dataFilters':[{'developerMetadataLookup':lookup}]}).execute(num_retries=0)
            if prior.get('matchedDeveloperMetadata'):
                raise RuntimeError('Previously created Planning row removed; no vendor restored')
            requests.append({'createDeveloperMetadata':{'developerMetadata':{**receipt,'location':{'sheetId':SID},'visibility':'DOCUMENT'}}})
            props=self.client.spreadsheets().get(spreadsheetId=self.book,fields='sheets(properties)').execute(num_retries=0)['sheets']
            prop=next(x['properties'] for x in props if x['properties']['sheetId']==SID)
            if row>prop['gridProperties']['rowCount']:requests.append({'appendDimension':{'sheetId':SID,'dimension':'ROWS','length':row-prop['gridProperties']['rowCount']}})
            source=template_row(data)
            if any(str(cell(r,plan['emailColumn'])).strip().casefold()==plan['orderEmail'].casefold() for r in self.read()[1:]):
                raise RuntimeError('Vendor already present; refresh before creating a row')
            requests.append({'copyPaste':{'source':{'sheetId':SID,'startRowIndex':source,'endRowIndex':source+1,'startColumnIndex':0,'endColumnIndex':len(data[0])},'destination':{'sheetId':SID,'startRowIndex':row-1,'endRowIndex':row,'startColumnIndex':0,'endColumnIndex':len(data[0])},'pasteType':'PASTE_FORMAT'}})
            for i,value in enumerate(data[source-8]):
                if isinstance(value,str) and value.startswith('=') and i not in {u['column'] for u in plan['updates']}:
                    requests.append({'copyPaste':{'source':{'sheetId':SID,'startRowIndex':source,'endRowIndex':source+1,'startColumnIndex':i,'endColumnIndex':i+1},'destination':{'sheetId':SID,'startRowIndex':row-1,'endRowIndex':row,'startColumnIndex':i,'endColumnIndex':i+1},'pasteType':'PASTE_FORMULA'}})
        for item in plan['updates']:
            if cell(existing,item['column'])==item['after']:continue
            requests.append({'updateCells':{'start':{'sheetId':SID,'rowIndex':row-1,'columnIndex':item['column']},'rows':[{'values':[{'userEnteredValue':{'stringValue':item['after']}}]}],'fields':'userEnteredValue'}})
        if requests and self.read('FORMULA')!=data:raise RuntimeError('Planning changed during review; refresh before writing')
        if requests:self.client.spreadsheets().batchUpdate(spreadsheetId=self.book,body={'requests':requests}).execute(num_retries=0)
        after=self.read('FORMULA');actual=after[row-9]
        if any(cell(actual,u['column'])!=u['after'] for u in plan['updates']):raise RuntimeError('Spreadsheet write not verified; resume review before building')

def apply_files(plan,root=ROOT):
    root=Path(root);old=plan['oldSlug'];new=plan['slug']
    if old and old!=new and canonical(old,aliases_load(root))!=new:rename(root,old,new)
    (root/new).mkdir(exist_ok=True)
    for item in plan['files']:
        path=root/new/item['filename'];current=path.read_text() if path.exists() else None
        if current not in (item['before'],item['after']):raise RuntimeError('Page content changed after approval: '+item['filename'])
        if current!=item['after']:
            temp=path.with_suffix('.tmp');temp.write_text(item['after']);temp.replace(path)

def review_orders(dry_run=False,interactive=False):
    # Publication and notices run only after the Pages and snapshot checks.
    print('[ORDERS] Checking captured orders and pending profile submissions',flush=True)
    pending=bridge('list');planning=None
    applied=0
    for item in pending:
        order=item['order'];review=item['review'] or {}
        if review.get('state')=='rejected':
            if review.get('refundStatus') not in ('COMPLETED','PENDING','NOT_REQUIRED'):print('Refund needs manual review:',order['id'],review.get('refundStatus'));continue
            if review.get('refundStatus')=='PENDING' and not dry_run and interactive:
                bridge('refund',id=order['id'],confirmation='REFUND '+order['id']+' '+f"{order['quote']['amountMinor']/100:.2f}")
            if not review.get('notices',{}).get('rejection'):print('Rejected submission. Contact the vendor directly if needed.')
            continue
        if review.get('state') in ('applied','published','rejected','awaiting_publication'):continue
        if dry_run or review:
            print(bridge('summary',order=order,plan=review.get('plan')))
        if dry_run:print('Pending automatic approval; dry run made no changes.');continue
        if review.get('state')=='refund_requested':
            if not interactive:raise RuntimeError('Unresolved refund requires explicit reconciliation; build stopped')
            print('Refund response uncertain. Re-enter explicit refund confirmation to reconcile; no approval permitted.')
            confirmation=input('Type REFUND '+order['id']+' '+f"{order['quote']['amountMinor']/100:.2f}"+' or Enter to leave pending: ')
            if confirmation:bridge('refund',id=order['id'],confirmation=confirmation);print('Contact the vendor directly about this decision.')
            continue
        if not review:
            planning=planning or Planning();formatted=planning.read();raw=planning.read('FORMULA')
            from approved_orders import already_paid
            imported=already_paid(planning,order)
            if order.get('captureId') and not imported:raise RuntimeError('Payment absent from DOWNLOAD orders; no historical order will be recreated')
            plan=make_plan(order,formatted[0],formatted[1:],raw[1:],imported=imported)
            print(bridge('summary',order=order,plan=plan))
            choice=input('[a] APPROVE and record these changes, [r] Reject & refund, [Enter] Leave pending: ').strip().lower() if interactive else 'a'
            if choice=='r':
                if order.get('kind')=='page_change':
                    confirmation=input('Type REJECT '+order['id']+' to decline page changes: ')
                    if confirmation:bridge('refund',id=order['id'],confirmation=confirmation);print('Contact the vendor directly about this decision.')
                    continue
                confirmation=input('Confirm vendor, amount, capture and dates above. Type REFUND '+order['id']+' '+f"{order['quote']['amountMinor']/100:.2f}"+': ')
                if confirmation:bridge('refund',id=order['id'],confirmation=confirmation);print('Contact the vendor directly about this decision.')
                continue
            if choice=='':
                print('NOT APPROVED: order remains pending; no order or profile changes were written.')
                continue
            if choice!='a':raise RuntimeError('Unrecognized review choice; nothing approved. Build stopped.')
            review=save(order,dict(state='approved',historyFrom='Approved',plan=plan,businessName=plan['businessName'],pageUrl='https://www.edgeofliberty.us/'+plan['slug']+'/'))
        if review.get('state')!='approved':raise RuntimeError('Unrecognized approval state; publication stopped')
        apply_approval(order,review,planning or Planning())
        applied+=1
    if not dry_run:
        from run_summary import count
        count('online',applied)

def apply_approval(order,review,planning):
        if review['plan'].get('schemaVersion')!=2:raise RuntimeError('Legacy approval plan requires explicit recovery; no spreadsheet writes attempted')
        if order.get('captureId'):
            from approved_orders import already_paid
            if not already_paid(planning,order):raise RuntimeError('Order missing from live sheet; publication stopped')
        before_formulas=planning.read('FORMULA')
        if not review['plan']['new']:
            formatted=planning.read();row=review['plan']['row']-9
            safe_plan=protect_profile_plan(review['plan'],formatted[0],formatted[row],before_formulas[row])
            if safe_plan!=review['plan']:
                review=save(order,{**review,'plan':safe_plan,'businessName':safe_plan['businessName'],'pageUrl':'https://www.edgeofliberty.us/'+safe_plan['slug']+'/'})
        if order.get('historicalSlug'):planning.verify_archive(order)
        planning.apply(review['plan']);apply_files(review['plan'])

        after_formulas=planning.read('FORMULA')
        for i,row in enumerate(before_formulas):
            for c,value in enumerate(row):
                if str(value).startswith('=') and cell(after_formulas[i],c)!=value:raise RuntimeError('Planning booking formula changed; stop publication')
        if order.get('kind')!='page_change':
            effective=planning.read();headers=effective[0];vendor=effective[review['plan']['row']-9]
            if order['quote']['annual'] and not cell(vendor,headers.index('Season Pass')):raise RuntimeError('Season pass imported; formula result not visible yet. Resume next run.')
            for date in order['quote']['dates']:
                header=datetime.strptime(date,'%Y-%m-%d').strftime('%b-')+str(int(date[-2:]))
                if not cell(vendor,headers.index(header)):raise RuntimeError('Order imported; Planning formula result not visible yet. Resume next run; do not re-pay.')
        review=copy.deepcopy(review);review['state']='applied';save(order,review)
        print('Approved changes applied. Run the normal build to publish and verify before final email.')

def stage_publication(root=ROOT):
    for item in bridge('list'):
        review=item['review'];order=item['order']
        if review and review.get('state')=='approved':raise RuntimeError('Approved order application incomplete; resume process_orders.sh before publishing')
        if not review:continue
        plan=review.get('plan',{})
        first_page=plan.get('new') and not plan.get('oldSlug') and order.get('kind')!='page_change'
        # Re-stage the marker when a later build adds photos to a published page.
        outstanding=first_page and review.get('state')=='published' and 'photoHold' in review and not review.get('notices',{}).get('publication')
        if not outstanding and review.get('state') not in ('applied','awaiting_publication'):continue
        path=Path(root)/plan['slug']/'index.html'
        if not path.is_file():raise RuntimeError('Approved vendor page not generated')
        content=path.read_text()
        seed=order['id']+json.dumps(plan,sort_keys=True)
        if first_page:
            # Use the generator's actual gallery, excluding unsupported files and site logos.
            photos=re.findall(r'<img class="vendor-photo" src="([^"]+)"',content)
            review['photoHold']=not photos
            # The old live page without photos must never satisfy the new marker.
            seed+=json.dumps(photos)
        marker=hashlib.sha256(seed.encode()).hexdigest()
        tag='<!-- eol-approved:'+marker+' -->'
        if tag not in content:path.write_text(content+'\n'+tag+'\n')
        if review.get('marker')!=marker:review['marker']=marker;save(order,review)

def publication_requested(snapshot_version):
    for item in bridge('list'):
        review=item['review']
        if review and review.get('state')=='applied' and review.get('marker'):
            review.update(state='awaiting_publication',snapshotVersion=snapshot_version);save(item['order'],review)
    return finish_publication()

def marker_is_live(review):
    response=subprocess.run(['curl','--max-time','15','-fsS',review['pageUrl']],capture_output=True,text=True)
    return response.returncode==0 and '<!-- eol-approved:'+review['marker']+' -->' in response.stdout

def finish_publication():
    pending=False
    for item in bridge('list'):
        review=item['review'];order=item['order']
        if not review:continue
        awaiting=review.get('state')=='awaiting_publication'
        if awaiting:
            if not marker_is_live(review):
                record_history(order,review)
                pending=True
                print('Page publication pending; final email retained for the next normal run.');continue
            # For pre-upgrade in-flight reviews only record transitions from here on.
            review.setdefault('historyFrom','Published')
            review['state']='published';review=save(order,review)
        if review.get('state')!='published':continue
        # A prior interruption may have persisted publication without its history.
        notice=review.get('notices',{}).get('publication')
        if notice is None:
            if review.get('photoHold'):
                if not awaiting:record_history(order,review)
                print('[NOTICES] '+review['plan']['slug']+': page live, email held until photos are published.')
                continue
            if not awaiting:
                record_history(order,review)
                # An interrupted run may have marked publication before sending.
                if not review.get('marker'):raise RuntimeError('Missing publication marker; email withheld')
                if not marker_is_live(review):
                    pending=True
                    print('Publication marker unavailable; final email retained.')
                    continue
            if order.get('historyVersion')==1 and not review.get('historyFrom'):
                review['historyFrom']='Notice'
                review=save(order,review)
            try:
                review=bridge('send',id=order['id'],kind='publication',pageUrl=review['pageUrl'])
            except RuntimeError as exc:
                raise RuntimeError('Publication email outcome uncertain for '+order['id']+'. Inspect the saved notice and SES before retrying.') from exc
            notice=review.get('notices',{}).get('publication') or {}
        record_history(order,review)
        if notice.get('state')!='accepted' or not notice.get('messageId'):
            raise RuntimeError('Publication email outcome uncertain for '+order['id']+'. Check SES before any resend. No automatic resend.')

    return not pending

def published_vendor(url):
    """Read only. A public contact address is never an order recipient."""
    match=re.fullmatch(r'https://www\.edgeofliberty\.us/([a-z0-9]+(?:-[a-z0-9]+)*)/',url)
    if not match:raise RuntimeError('Invalid vendor URL')
    slug=match[1]
    response=subprocess.run(['curl','--max-time','15','-fsS',url],capture_output=True,text=True,check=True)
    org=None
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>',response.stdout,re.S):
        data=json.loads(raw)
        if isinstance(data,dict):
            org=next((v for v in data.get('@graph',[]) if v.get('@type')=='Organization' and v.get('url')==url),None)
            if org:break
    if not org:raise RuntimeError('Published vendor page not verified')
    planning=Planning()
    aliases=aliases_load()
    for year in (2027,2026):
        rows=planning.client.spreadsheets().values().get(spreadsheetId=planning.book,range=sheet_a1(planning.client.spreadsheets(),planning.book,{2026:1777984672,2027:514124464}[year],'A1:AQ'),valueRenderOption='FORMATTED_VALUE').execute(num_retries=0)['values']
        h=rows[8]
        matches=[row for row in rows[9:] if canonical(planning_slug(cell(row,h.index('slug'))),aliases)==slug]
        if not matches:continue
        if len(matches)!=1:raise RuntimeError('Ambiguous vendor identity')
        row=matches[0]
        address=cell(row,h.index('order email')).strip()
        if not address or cell(row,0).strip()!=org['name'].strip():raise RuntimeError('Verify published name and private order email before sending')
        dates=[]
        if year==2027:
            if rows[7][30]!='27SEASON' or h[30]!='Season Pass':raise RuntimeError('Planning columns changed')
            for i in range(17,30):
                status=cell(row,i).strip().lower()
                if status.startswith('#'):raise RuntimeError('Unresolved booking formula')
                if status=='paid' or (not status and cell(row,30).strip().lower()=='paid'):
                    day=datetime.strptime(rows[7][i],'%y%m%d')
                    if day.year!=2027:raise RuntimeError('Unexpected date SKU')
                    dates.append(day.date().isoformat())
        return dict(name=org['name'],contactName=cell(row,h.index('order name')),email=address,pageUrl=url,
                    paidDates=sorted(set(dates)),links=org.get('sameAs',[]))
    raise RuntimeError('No verified Planning identity for this vendor page')

def main():
    import argparse
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--result-file',help=argparse.SUPPRESS)  # Gmail wrapper owns this file
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--stage-publication',action='store_true')
    mode.add_argument('--publication-requested')
    mode.add_argument('--dry-run',action='store_true')
    mode.add_argument('--interactive',action='store_true')
    mode.add_argument('--resend-vendor-page-email',metavar='SLUG',help='Resend Vendor Page Email (preview by default)')
    delivery=parser.add_mutually_exclusive_group()
    delivery.add_argument('--send-test-to-organizer',metavar='PREVIEW',help='Send Test to Organizer')
    delivery.add_argument('--send-to-vendor',metavar='PREVIEW')
    args=parser.parse_args()
    if args.resend_vendor_page_email is not None:
        slug=canonical(args.resend_vendor_page_email,aliases_load())
        current=published_vendor('https://www.edgeofliberty.us/'+slug+'/')
        target='test' if args.send_test_to_organizer is not None else 'vendor' if args.send_to_vendor is not None else 'preview'
        result=bridge('resend',published=current,target=target,confirmation=args.send_test_to_organizer or args.send_to_vendor)
        if target=='preview':
            print(result['subject'],result['text'],sep='\n\n')
            print('Send Test to Organizer: --send-test-to-organizer',result['test'])
            print('Resend Vendor Page Email to',current['email'],'with --send-to-vendor',result['vendor'])
        else:print(result['state'],result['recipient'],result['timestamp'])
        return
    if args.send_test_to_organizer is not None or args.send_to_vendor is not None:parser.error('Select a vendor for resend')
    if args.stage_publication:return stage_publication()
    if args.publication_requested is not None:
        if not re.fullmatch('[0-9a-f]{64}',args.publication_requested):parser.error('Invalid snapshot version')
        if not publication_requested(args.publication_requested):
            raise SystemExit(75)
        return
    review_orders(args.dry_run,interactive=args.interactive)

if __name__=='__main__':
    try:main()
    except Exception as error:print('Online order processing stopped: '+str(error),file=sys.stderr);raise SystemExit(1)
