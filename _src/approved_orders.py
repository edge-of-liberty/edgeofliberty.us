"""Approved online orders enter the existing DOWNLOAD orders import plan."""
from datetime import datetime
from zoneinfo import ZoneInfo
from import_gmail_orders import merged_plan
import paypal_orders
from order_lock import sheets_order_lock

def invoice(order):
    mode=order.get('mode','sandbox')
    if mode not in ('sandbox','live'):raise RuntimeError('Unknown PayPal environment')
    return 'EOL-'+mode.upper()+'-'+order['id']

def import_plan(order,before,skus):
    if order.get('kind')=='page_change':return before,{},[],[]
    if not order.get('captureId') or order.get('state')!='paid':raise RuntimeError('Verified paid order required')
    oid=invoice(order);customer=order['customer'];q=order['quote']
    if any(len(r)>52 and r[52]==order['captureId'] and r[2]!=oid for r in before[1:]):raise RuntimeError('Capture already imported under another order; reconciliation required')
    existing=[r for r in before[1:] if len(r)>2 and r[2]==oid]
    event_skus={v for k,v in skus.items() if k!='annual'}
    if q['annual'] and (skus.get('annual')!='27SEASON' or len(event_skus)!=13 or set(q['dates'])!=set(skus)-{'annual'}):raise RuntimeError('Season pass must cover all 13 configured dates with the 27SEASON SKU')
    expected={skus['annual']} if q['annual'] else {skus[d] for d in q['dates']}
    if existing:
        if len(existing)!=len(expected) or {r[41] for r in existing}!=expected:raise RuntimeError('Existing EOL order lines disagree; no duplicate import attempted')
        if any(r[3]!=customer['email'] or len(r)<=52 or r[52]!=order['captureId'] for r in existing):raise RuntimeError('Existing EOL payment identity conflicts')
        # Existing transaction rows are authoritative, including manual refunds.
        return before,{},[],[]
    for row in before[1:]:
        if len(row)<=41 or row[2]==oid or str(row[3]).strip().casefold()!=customer['email'].strip().casefold() or str(row[6]).strip().casefold() not in ('paid','shared','double'):continue
        sku=str(row[41]).split('-')[0]
        if sku==skus.get('annual') or sku in (event_skus if q['annual'] else expected):raise RuntimeError('Purchase already occupied by an existing order; no duplicate import attempted')
    label=order.get('mode','sandbox').upper()
    primary=[];items=[]
    when=datetime.fromtimestamp(order['createdAt']/1000,ZoneInfo('America/Chicago'))
    total=f"{q['amountMinor']/100:.2f}"
    for item in ([{'amountMinor':q['amountMinor']}] if q['annual'] else q['items']):
        sku=skus['annual'] if q['annual'] else skus[item['date']];amount=f"{item['amountMinor']/100:.2f}"
        title='Edge of Liberty 2027 Season Pass' if q['annual'] else 'Edge of Liberty Craft Fair '+datetime.strptime(item['date'],'%Y-%m-%d').strftime('%b %d, %Y')
        primary.append([oid,customer['email'],when.date().isoformat(),'Double' if q.get('double') is True else 'Paid',customer.get('contactName',''),customer.get('phone',''),title,sku,'1',amount,amount,total,total,'Approved EOL '+label+' registration '+order['id'],'PayPal '+label,'', '', ''])
        items.append(dict(sku=sku,title=title,item_id=sku,unit=amount,qty='1',total=amount))
    # Same exact invoice/SKU matching, preservation and payment enrichment logic
    # as GoDaddy imports; only the authenticated source of the input differs.
    payment=dict(email=customer['email'],name=customer.get('contactName',''),order_date=when.date().isoformat(),date=when.strftime('%b %d, %Y'),transaction=order['captureId'],total=total,currency='USD',items=items,instructions='Approved EOL '+label+' registration',message='',source='DynamoDB '+order['id'])
    planned,updates,new,warnings=merged_plan(before,primary,{oid:payment})
    for i,row in enumerate(planned):
        if row[2]==oid:
            source='DynamoDB EOL '+label+' '+order['id']
            row[61]=source
            if len(before)<=i or len(before[i])<=61 or before[i][61]!=source:updates[i,61]=source
            else:updates.pop((i,61),None)
    return planned,updates,new,warnings

def apply(planning,order):
    if order.get('kind')=='page_change':return
    with sheets_order_lock() as check:
        return _apply(planning,order,check)

def order_source(planning):
    sheets=planning.client.spreadsheets();book=planning.book
    read=lambda area:sheets.values().get(spreadsheetId=book,range=area,valueRenderOption='FORMULA').execute(num_retries=0).get('values',[])
    from google_sheets import sheet_a1
    keys=sheets.values().get(spreadsheetId=book,range=sheet_a1(sheets,book,514124464,'R8:AE9'),valueRenderOption='FORMATTED_VALUE').execute(num_retries=0)['values']
    skus={('annual' if h=='Season Pass' else datetime.strptime(h+'-2027','%b-%d-%Y').date().isoformat()):str(k) for k,h in zip(keys[0],keys[1])}
    area=sheet_a1(sheets,book,1345923496,'A1:BK');before=read(area)
    if before[0][49:63]!=paypal_orders.HEADERS:raise RuntimeError('DOWNLOAD orders payment schema changed')
    return sheets,book,read,area,before,skus

def already_paid(planning,order):
    if order.get('kind')=='page_change' or not order.get('captureId'):return False
    _,_,_,_,before,skus=order_source(planning)
    oid=invoice(order)
    lines=[r for r in before[1:] if len(r)>2 and r[2]==oid]
    if not lines:return False
    # Reuse the importer checks for capture, verified email and exact SKU set.
    import_plan(order,before,skus)
    if any(r[6]!=('Double' if order['quote'].get('double') is True else 'Paid') for r in lines):
        raise RuntimeError('Imported payment status changed in DOWNLOAD orders; review before publishing')
    occupied=set(skus.values()) if order['quote']['annual'] else {skus['annual'],*(r[41] for r in lines)}
    for r in before[1:]:
        if len(r)>41 and r[2]!=oid and str(r[3]).strip().casefold()==order['customer']['email'].casefold() and str(r[6]).strip().casefold() in ('paid','shared','double') and str(r[41]).split('-')[0] in occupied:
            raise RuntimeError('Another order already occupies the requested space')
    return True

def _apply(planning,order,check):
    sheets,book,read,area,before,skus=order_source(planning)
    planned,updates,new,_=import_plan(order,before,skus)
    if not updates:return
    props=sheets.get(spreadsheetId=book,fields='sheets(properties)').execute(num_retries=0)['sheets']
    prop=next(t['properties'] for t in props if t['properties']['sheetId']==planning.config['orders_sheet_id'])
    if read(area)!=before:raise RuntimeError('Orders changed during approval; no write attempted')
    sid=prop['sheetId'];requests=[]
    end=max(new,default=0)+1
    if end>prop['gridProperties']['rowCount']:requests.append({'appendDimension':{'sheetId':sid,'dimension':'ROWS','length':end-prop['gridProperties']['rowCount']}})
    template=max(i for i,r in enumerate(before) if len(r)>1 and all(str(v).startswith('=') for v in r[:2]))
    for row in new:
        requests.append({'copyPaste':{'source':{'sheetId':sid,'startRowIndex':template,'endRowIndex':template+1,'startColumnIndex':0,'endColumnIndex':2},'destination':{'sheetId':sid,'startRowIndex':row,'endRowIndex':row+1,'startColumnIndex':0,'endColumnIndex':2},'pasteType':'PASTE_FORMULA'}})
    for (row,column),value in sorted(updates.items()):
        requests.append({'updateCells':{'start':{'sheetId':sid,'rowIndex':row,'columnIndex':column},'rows':[{'values':[{'userEnteredValue':{'numberValue':value} if isinstance(value,(int,float)) else {'stringValue':str(value)}}]}],'fields':'userEnteredValue'}})
    check()
    sheets.batchUpdate(spreadsheetId=book,body={'requests':requests}).execute(num_retries=0)
    after=read(area)
    if any(after[r][c]!=value for (r,c),value in updates.items()):raise RuntimeError('Order write unconfirmed; resume safely before publishing')
    if any(not all(str(v).startswith('=') for v in after[r][:2]) for r in new):raise RuntimeError('Order lookup formulas not verified')
