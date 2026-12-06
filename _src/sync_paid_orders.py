"""Import verified payments only. Never approve profiles, build, publish, or email."""
from online_orders import bridge, Planning
from approved_orders import apply

def sync(items, planning, importer=apply):
    count=0
    for item in items:
        order=item['order']
        if order.get('kind')=='page_change' or order.get('state')!='paid' or not order.get('captureId') or order.get('mode')!='sandbox':continue
        importer(planning,order)
        count+=1
    return count

if __name__=='__main__':
    try:
        count=sync(bridge('list'),Planning())
        print(f'Checked {count} captured orders; existing rows and manual payment statuses preserved. No website publication.')
    except Exception:
        raise SystemExit('Order sync failed. No website publication was attempted; investigate before retrying.') from None
