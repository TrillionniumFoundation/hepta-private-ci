"""Read pinned E6 and the prior operating point. Never write predecessor files."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
REF=ROOT/'e6_contingent_inverse'
sys.path.insert(0,str(REF))
from inverse import (F,np,check,BASE,MODEL,CLEAN,encoded,CTX,serial,tag,singleton,
                     RADIUS,clock,Counter,json,search,retry,digest,worlds,orbit,UNIT,
                     addition)
from plan import source,version
from arms import attempt,run
from sparse import Graph,D,HEAD,W,ALL,GAP,FEE,NEXT,U,layers,topk,dual
from guard import verify
from splice import measure,shortlist
from joint import Game,direct_bound,WIDE,retime
from functools import lru_cache

def record(name,obj,mode):
    raw=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    assert len(raw)<85000,(name,len(raw))
    if mode=='verify':
        assert (HERE/name).read_bytes()==raw,name
    elif mode!='dev':
        with (HERE/name).open('xb') as f:
            f.write(raw)
    return tag(obj)

def memory():
    assert version()==json.loads((REF/'freeze.json').read_text())
    assert digest(REF/'plans.json')=='e15cb0d102627b948edc23c2334ac016e61dfd74b5721c5bcf6682fd01e677c3'
    return json.loads((REF/'plans.json').read_text())['studies']

@lru_cache(maxsize=1)
def known():
    data=source(False)
    saved=memory()
    for kind,panel in data.items():
        assert saved[kind]['worlds']==tag(panel)
    return data

def incidents():
    ids=json.loads((HERE/'selection.json').read_text())
    for group,rows in ids.items():
        for elt in rows:
            i=elt['i']
            p=known()[group][i]
            old,batch,goal=search(p,'full' if group=='near' else 'quick')
            assert tag(serial(batch))==elt['batch']
            yield group,i,p,old,batch,goal,elt

def scan(mode):
    expected=memory()
    events={}
    for group,name in (('iid','quick'),('near','full')):
        actions=[]
        data=[]
        for i,p in enumerate(known()[group]):
            old,batch,goal=search(p,name)
            stages,count,report=run(p,old,batch,goal,'edit')
            proposal,b,ns=stages[-1]
            actions.append(serial(proposal))
            if b>=goal:
                continue
            bad=[]
            for j,(w,t) in enumerate(batch):
                if t==old:
                    continue
                hit,=[item for item in report['entries'] if item['tree']==tag(serial(singleton(t)))]
                if not hit['rows'][-1]['ok']:
                    bad.append(j)
            data.append(dict(i=i,bad=bad,batch=tag(serial(batch)),goal=str(goal),before=str(b)))
            print(group,i,len(batch),bad,'mass',float(sum(batch[j][0] for j in bad)),
                  float(goal),float(b),flush=True)
        assert tag(actions)==expected[group]['plans']['edit_flow']
        assert len(data)==expected[group]['summary']['edit_flow_lower_lost']
        events[group]=data
    print(record('selection.json',events,mode))

if __name__=='__main__':
    scan(sys.argv[1])
