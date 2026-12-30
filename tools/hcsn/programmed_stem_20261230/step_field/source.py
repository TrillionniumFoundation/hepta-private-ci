"""Fetch fixed public StepGame data only. Never import or run external code."""
from pathlib import Path
import json,hashlib,re,sys
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
INDEX=json.loads((HERE/'SOURCE.json').read_bytes())
ROOT=HERE.parents[1]/'data/stepgame'
DEV=('clean/qa1_valid.json','clean/qa2_valid.json','noise/qa2_valid.json')
TEST=tuple(f'{c}/qa{i}_test.json' for c in ('clean','noise') for i in range(1,11))


def need(condition):
    if not condition:raise ValueError('spatial panel invariant')


def verify(k,b):
    h,n=INDEX['files'][k]
    need(len(b)==n and hashlib.sha1(b'blob '+str(n).encode()+b'\0'+b).hexdigest()==h)
    return b


def fetch(k):
    need(k in DEV+TEST)
    path=ROOT/k
    if path.exists():verify(k,path.read_bytes())
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        url='https://raw.githubusercontent.com/'+INDEX['repo']+'/'+INDEX['commit']+'/Dataset/CompleteVersion/'+k
        with urlopen(url,timeout=90) as f:
            b=verify(k,f.read(INDEX['files'][k][1]+1))
        with path.open('xb') as f:f.write(b)
    return k


def read(k):
    need(k in DEV+TEST)
    raw=verify(k,(ROOT/k).read_bytes())
    rows=json.loads(raw)
    return list(rows.values()),hashlib.sha256(raw).hexdigest()


if __name__=='__main__':
    group={'dev':DEV,'test':TEST}[sys.argv[1]]
    with ThreadPoolExecutor(3) as pool:
        for k in pool.map(fetch,group):print(k,INDEX['files'][k][1],flush=True)
