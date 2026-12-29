"""Checks modify copies of the report only."""
from copy import deepcopy
from pathlib import Path
from runpy import run_path
import re,json
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
d=v['load']()
v['review'](d)
def changed(f,label):
    temp=deepcopy(d)
    f(temp)
    try:v['review'](temp)
    except ValueError as e:
        if label not in str(e):raise
    else:raise RuntimeError(label)
def row(d,**values):
    marker=re.search(r'RS46_LOOPBACK (\{[^\n]+\})',d['log'])[1]
    sub=json.loads(marker)
    sub.update(values)
    d['log']=d['log'].replace(marker,json.dumps(sub),1)
    d['receipt']['clean']=v['sha'](d['log'])
def text(d):
    d['log']=d['log'].replace('left: 5','left: 3')
    d['receipt']['clean']=v['sha'](d['log'])
def terminal(d):
    d['old']['calls'][1]['code']=0
changed(lambda d:d['after'].update(device='other'),'fixed volume')
changed(lambda d:d.update(source=d['source']+' '),'matrix blob')
changed(lambda d:d['freeze'].update(timeout=1000),'original selector')
changed(lambda d:d['build']['execution']['command'].remove('--all-features'),'compile')
changed(terminal,'native result')
changed(lambda d:row(d,missing=[0,3]),'ordered missing')
changed(lambda d:row(d,values_read=256),'tensor')
changed(lambda d:row(d,tcv2_reopened=False),'reopen')
changed(lambda d:row(d,replacement_slot=3),'replacement')
changed(lambda d:row(d,connections=8),'listeners')
changed(lambda d:row(d,crs1_bytes=1427),'repair')
changed(lambda d:row(d,cached_mask=2),'cold input')
changed(lambda d:row(d,application_bytes_calculated=6563),'byte accounting')
changed(text,'failed calls')
print('OK 14 offline evidence checks.')
