"""A shared, discrete SUM residual. Each active coordinate is assigned +32 exactly."""
import numpy as np
import json,gzip
from collections import defaultdict,Counter
from pathlib import Path
from functools import lru_cache
from r2q_vote import CLASSES,attributes
from rq_judge import exact
from r2q_rank import parse,locate_slots
from rq_slots import columns
from r3q_measure import CONCEPT,context,measures,eligible,change
from r3q_audit import session,legacy
from sheet_split import check,canonical,sha,write
EXTRA=('amount','how_possess','header_hit','total_follow','amount_noun')
def address(attrs,m):
    # Input coordinates are the published boolean role vocabulary. No query identifiers.
    k=context(m)
    for label in CLASSES:k=(k<<1)|int(label in attrs)
    for label in EXTRA:k=(k<<1)|int(label in m)
    check(0<=k<1<<len(CLASSES+list(CONCEPT)+list(EXTRA)),'width')
    return k
def active(a):
    path,t,q,groups,meta,refs,conn,pin=session(a)
    conn.close()
    head,child=legacy(a)
    schema=lru_cache(512)(lambda k:columns(t[k]))
    c=defaultdict(Counter)
    with gzip.open(path,'rb')as f:
        for (k,text),z,(g,clean),line in zip(q,refs,groups,f,strict=True):
            if not clean:continue
            b=json.loads(line);pred=b['edited']
            if not eligible(pred,t[k]['types'],b['gate']):continue
            view=schema(k)
            p=locate_slots(parse(view,text),head.bank,'clock')
            attrs=attributes(p,view,head.run(p[2],'clock')[0])
            m=measures(view,p,pred)
            goal=exact([z['sel'],z['agg'],z['conds']])
            row=c[address(attrs,m)]
            row.update(n=1,pre=int(exact(pred)==goal),post=int(exact(change(pred))==goal))
    return c
def candidates(c,floor=1):
    return {k for k,r in c.items()if r['pre']==0 and r['post']>=floor}
def report(keys,c):
    return dict(parameters=len(keys),cases=sum(c[k]['n']for k in keys if k in c),
        gain=sum(c[k]['post']for k in keys if k in c),harm=sum(c[k]['pre']for k in keys if k in c),
        singleton_inputs=sum(c[k]['n']==1 for k in keys if k in c))
def digest(keys):
    raw=np.zeros(len(keys),dtype=[('address','<u8'),('delta','<f4')])
    raw['address']=[6*k+4 for k in sorted(keys)];raw['delta']=32.
    return sha(raw.tobytes())
def transact(c,d):
    initial=candidates(c)
    # Withdraw once a conflict is observed. Also permit independent safe fresh rows.
    undo={k for k in initial if k in d and d[k]['pre']}
    new={k for k in candidates(d)if k not in initial and(k not in c or not c[k]['pre'])}
    union={k:c.get(k,Counter())+d.get(k,Counter())for k in set(c)|set(d)}
    kept=(initial-undo)|new
    check(kept==candidates(union),'joint optimal face')
    inverse=(kept-new)|undo
    check(digest(inverse)==digest(initial)and digest(inverse-initial)==digest(set()),'undo')
    variants={'transfer':initial,'veto':initial-undo,'retained':kept,'support2':candidates(union,2)}
    return variants,dict(removed=len(undo),added=len(new),undo=digest(inverse),base=digest(set()),
        probes={name:dict(train=report(v,c),dev=report(v,d),sha256=digest(v))for name,v in variants.items()})
def derive(train,dev):
    check(train.split=='train'and dev.split=='dev'and train.dest==dev.dest,'folds')
    c=active(train);d=active(dev)
    groups,record=transact(c,d)
    pins=dict(train=train.pin,dev=dev.pin)
    payload=dict(source=pins,concepts=CONCEPT,classes=CLASSES,extra=EXTRA,weight=32,
                 variants={k:sorted(v)for k,v in groups.items()},record=record)
    # Private semantic addresses are recreated locally. Public file contains digests and counts.
    signature=write(train.dest/'private_r3q_facets.json',payload)
    print(write(train.dest/'r3q_facets.json',dict(record=record,signature=signature,source=pins)),record,flush=True)
    return payload
class Facets:
    def __init__(self,folder,vm):
        raw=(folder/'private_r3q_facets.json').read_bytes()
        rec=json.loads((folder/'r3q_facets.json').read_bytes())
        check(sha(raw)==rec['signature'],'facet seal')
        payload=json.loads(raw)
        check(payload['record']==rec['record']and payload['weight']==32,'facet ledger')
        self.vm=vm
        self.rows={}
        for name,keys in payload['variants'].items():
            check(digest(keys)==rec['record']['probes'][name]['sha256'],'facet bytes')
            self.rows[name]={6*k+4:96 for k in keys}
    def weights(self,attrs,m):
        k=address(attrs,m)
        a=self.vm('address',k,4)if self.vm else 6*k+4
        check(a==6*k+4,'facet address')
        values={}
        for key,row in self.rows.items():
            val=row.get(a,64)
            score=self.vm('vote',0,val)if self.vm else val
            check(score==val,'facet score')
            values[key]=score-64
        return values
