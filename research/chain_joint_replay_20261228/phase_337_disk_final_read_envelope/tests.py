"""In-memory evidence consistency checks. Runs no product code."""
from pathlib import Path
from copy import deepcopy
from runpy import run_path
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
d=v['load']()
v['render'](d)

def fails(fn,msg):
    q=deepcopy(d)
    fn(q)
    try:
        v['render'](q)
    except ValueError as e:
        if msg not in str(e): raise
        print('rejected',msg)
        return
    raise RuntimeError(msg)

def change_marks(q):
    x=q['cases'][1]
    x['log']=x['log'].replace('P2 sequence=2','P1 sequence=2')
    x['normalized_sha256']=v['sha'](x['log'])
def change_sql(q):
    x=q['local']
    x['receipts.csv']=x['receipts.csv'][:-20]
def change_clock(q):
    x=next(v for v in q['instrumented']['services']if not v['client_deadline_ns'])
    x['client_deadline_ns']='1'

fails(lambda q:q.update(tree='unlinked'),'fixed source')
fails(lambda q:q['cases'][1]['argv'].pop(),'args')
fails(lambda q:q['cases'][-1].update(rc=0),'record')
fails(lambda q:q['frames']['210-rog/tcp-2'].pop(),'archived frame')
fails(change_marks,'retained identities')
fails(lambda q:q['syncs'][0].update(main_ns='0'),'exact sync')
fails(lambda q:q['services'][0].update(readback_ok='True'),'223 transaction')
fails(change_clock,'child clock')
fails(change_sql,'331 input')
print('OK 9 checks on copies, original data unchanged.')
