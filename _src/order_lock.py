"""Short-lived lease shared by remote and local DOWNLOAD orders writers."""
from contextlib import contextmanager
import json
import subprocess
import time
import uuid

KEY={'pk':{'S':'EOL#2027#sandbox'},'sk':{'S':'SHEETS_IMPORT_LOCK'}}

def aws(operation,*args):
    p=subprocess.run(['aws','dynamodb',operation,'--table-name','bcf-reservations','--region','us-east-2','--no-cli-pager',*args],capture_output=True,text=True)
    if p.returncode:raise RuntimeError('Sheets import lock unavailable. Another import may be running; retry after it finishes.')
    return json.loads(p.stdout or '{}')

@contextmanager
def sheets_order_lock():
    owner=uuid.uuid4().hex;expires=int(time.time())+900
    item={**KEY,'owner':{'S':owner},'expires':{'N':str(expires)}}
    aws('put-item','--item',json.dumps(item),'--condition-expression','attribute_not_exists(pk) OR expires < :now','--expression-attribute-values',json.dumps({':now':{'N':str(int(time.time()))}}))
    def check():
        row=aws('get-item','--key',json.dumps(KEY),'--consistent-read').get('Item',{})
        if row.get('owner',{}).get('S')!=owner or time.time()>expires-120:raise RuntimeError('Sheets import lease expired before write. No write attempted.')
    try:yield check
    finally:
        aws('put-item','--item',json.dumps({**item,'expires':{'N':'0'}}),'--condition-expression','#owner = :owner','--expression-attribute-names','{"#owner":"owner"}','--expression-attribute-values',json.dumps({':owner':{'S':owner}}))
