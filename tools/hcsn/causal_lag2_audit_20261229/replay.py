"""Independent confirmation scoring. No imports of the main trial or confirmation scorers."""
import hashlib
import sys
import json
import math
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
SECOND=HERE.parent/'causal_lag2_20261229'
FIRST=HERE.parent/'causal_lag_20261229'
PREV=HERE.parent/'causal_lag_audit_20261229'
sys.path.insert(0,str(PREV))
from replica import make_parent,sha,digest,need
from scalar import prefix,index_stream

PIN='96c59c51308a33e35e7c44ec7890ba125042a05465a0f9b1dfad9237440844dc'
FILES={'books':'dc05281c6ef3c33aded5e420e4027f2815df407b7ca57a3190a49f26cc5b26cf',
       'reserve':'8d5b508dede99432bfcb7d464df2ca7247bafe4a8cc9cdc1b24d9555e71cc72e',
       'newbooks':'6bfbcd052fb4190e32652ace0e59e615b9c614b18c3e0f1efbb5d8e059599dfa'}
METHODS=('edited','wrong','absent','frozen','initial_mix','initial_unit',
         'root','direct','conservative','near_curve')
TARGETS=((0,64),(32,96),(128,192),(256,320),(0,320))
RATES=(256.,64.,8.,4.,2.)
OLD=(16.,8.,4.,2.,1.)
NEAR=(64.,32.,16.,8.,4.)


def check_files():
    manifest=(SECOND/'FREEZE.sha256').read_bytes()
    need(sha(manifest)==PIN,'protocol pin')
    for line in manifest.decode().splitlines():
        ident,name=line.split('  ')
        need(sha((SECOND/name).read_bytes())==ident,'protocol entry')
    need(sha((PREV/'replica.py').read_bytes())==
         '4b7e212c8d5ffe39170215e84ed70b83f1cfce7e2212e353db4c7aae36b5667f','replica')
    need(sha((PREV/'scalar.py').read_bytes())==
         'd9c0351b149ca026b62e338a3839676c18baba3007ab50437e44f4a1cb313b76','encoder')


def books(group):
    raw=(HERE.parent/f'causal_{group}_20261229'/'SOURCES.json').read_bytes()
    need(sha(raw)==FILES[group],'source manifest')
    docs=json.loads(raw)['books']
    need(len(docs)==len(set(d['id'] for d in docs))==21,'source count')
    return docs


def order(d,third):
    lo=d['body_start']
    n=d['body_end']-lo
    nblocks=(n-2048)//385
    forbidden=[] if third else [lo+n*p//100 for p in (16,25,35,45,55,65,75,85)]
    origin='hepta-lag2' if third else 'hepta-lag1'
    candidates=[]
    for j in range(nblocks):
        start=lo+1024+385*j
        if any(start-4610<u<start+385 for u in forbidden):
            continue
        checksum=hashlib.sha256(('/'.join([origin,d['id'],str(start)])).encode('ascii')).digest()
        candidates.append((checksum,start))
    rank=[k for _,k in sorted(candidates)]
    need(len(rank)>=(128 if third else 176),'candidate count')
    return rank


def selected(directory,d,third):
    raw=(directory/d['file']).read_bytes()
    need(len(raw)==d['bytes'] and sha(raw)==d['sha256'],'text identity')
    rank=order(d,third)
    starts=rank[:128] if third else rank[128:176]
    return [raw[k:k+385] for k in starts]


def predict(index,tables,block,left,right):
    phy,hand=tables
    raw=block[64:]
    keys=index_stream(index,raw)
    ordinary={}
    wc=wa=.5
    steps=[]
    for j in range(320):
        i=next(keys)
        root=raw[j]
        end=j+1
        # Capture only contexts with observed followers in the common history or a prefix.
        address=[]
        for depth in range(min(end,5)):
            k=raw[j-depth:end]
            address.append((ordinary.setdefault(k,[0,{}]),left.get(k),right.get(k)))
        target=raw[end]
        e=w=a=parent=m=base=u=c=v=phy[i][target]
        r=phy[root][target]
        d=hand[i][target]
        for depth,(record,pos,neg) in enumerate(address):
            total,counts=record
            count=counts.get(target,0)
            x=pos[0] if pos else 0
            y=pos[1].get(target,0) if pos else 0
            z=neg[0] if neg else 0
            h=neg[1].get(target,0) if neg else 0
            strength=RATES[depth]
            old=OLD[depth]
            near=NEAR[depth]
            n=total+x
            t=count+y
            denom=strength+n
            e=(strength*e+t)/denom
            w=(strength*w+(count+h))/(strength+total+z)
            a=(strength*a+count)/(strength+total)
            m=(old*m+count+y/old)/(old+total+x/old)
            base=(old*base+count)/(old+total)
            u=(old*u+t)/(old+n)
            r=(strength*r+t)/denom
            d=(strength*d+t)/denom
            c=(strength*c+count+y/old)/(strength+total+x/old)
            v=(near*v+t)/(near+n)
        mix=wc*m+wa*base
        steps.append(tuple(-math.log(p) for p in (e,w,a,parent,mix,u,r,d,c,v)))
        # Update only after all ten predictions of the current target are complete.
        wc,wa=wc*m/mix,wa*base/mix
        for record,_,_ in address:
            record[0]+=1
            record[1][target]=record[1].get(target,0)+1
    return np.array(steps)


def score(directory,third,lex,tables):
    roster=books('newbooks' if third else 'reserve')
    fresh=np.empty((21,128 if third else 48,5,10))
    for j,doc in enumerate(roster):
        blocks=selected(directory,doc,third)
        edits=[prefix(b[:64]) for b in blocks]
        for k,b in enumerate(blocks):
            values=predict(lex.index,tables,b,edits[k],edits[(k+len(blocks)-1)%len(blocks)])
            for i,(start,stop) in enumerate(TARGETS):
                fresh[j,k,i]=[math.fsum(row)/(stop-start) for row in values[start:stop].T]
    need(np.isfinite(fresh).all() and np.all(fresh>0),'loss range')
    return fresh
