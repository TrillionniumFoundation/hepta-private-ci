"""The compiler input has exactly two kinds of facts. No updated path enters it."""
from collections import defaultdict
from hashlib import sha1,sha256
from pathlib import Path
import json
import numpy as np

PINS={
 'CF-3k-v2':('6cf0904341e9910ce702641c5a24547ce23ff1e2','f82091cbb668cef8f2537f79f1768af1840184450b347ff8c344336090ddc71e',3000),
 'T':('afd89d0c8fe5e304f771bad88cc0ced611278fe0','58500a1d4aaf9e036c23a1d9dd6be2d73d693e35a695614842f211ea5aff59f2',1868)}
D=1024
L=24
HOPS=4
PAGES=L//HOPS
CAPACITY=D*PAGES
START=65
USED=START+(HOPS+1)*32


def check(condition,reason):
    if not condition:
        raise ValueError(reason)


def records(folder,key):
    b=(Path(folder)/('MQuAKE-'+key+'.json')).read_bytes()
    git,digest,n=PINS[key]
    check(sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==git and
          sha256(b).hexdigest()==digest,key)
    rows=json.loads(b)
    check(len(rows)==n,key)
    return rows


def number(x,tag):
    check(isinstance(x,str) and x[0:1]==tag and x[1:].isascii() and
          x[1:].isdigit(),'identifier')
    k=int(x[1:])
    check(0<k<(1<<(32 if tag=='Q' else 16)) and str(k)==x[1:],'range')
    return k


def facts(rows,field):
    check(field in ('triples','edit_triples'),'compiler source')
    result=defaultdict(set)
    for row in rows:
        for subject,relation,obj in row['orig'][field]:
            result[number(subject,'Q'),number(relation,'P')].add(number(obj,'Q'))
    return {k:next(iter(v)) if len(v)==1 else 0 for k,v in result.items()}


def questions(rows):
    out=[]
    for item in rows:
        path=item['orig']['triples']
        check(1<=len(path)<=4,'steps')
        out.append((number(path[0][0],'Q'),tuple(number(r[1],'P') for r in path)))
    return out


def codes(values,n):
    x=np.asarray(values,dtype=np.uint64).reshape(-1,1)
    bits=(x>>np.arange(n,dtype=np.uint64))&1
    return 2*bits.astype('<f4')-1


def encode(paths):
    z=np.zeros((len(paths),1,D),dtype='<f4')
    z[:,0,0]=np.sqrt(512.)
    for i,(s,ps) in enumerate(paths):
        check(0<s<2**32 and 0<len(ps)<=4 and all(0<r<65536 for r in ps),'query')
        z[i,0,1:65]=codes(list(ps)+[0]*(4-len(ps)),16).ravel()
        z[i,0,START:START+32]=codes([s],32)[0]
    return z


def decode(h,paths):
    result=[]
    for i,(_,ps) in enumerate(paths):
        ids=[]
        for step in range(1,len(ps)+1):
            row=h[i,0,START+step*32:START+(step+1)*32]
            if not np.isfinite(row).all() or np.max(abs(abs(row)-1))>.03:
                break
            entity=sum(int(x>0)<<k for k,x in enumerate(row))
            if entity==0: break
            ids.append(entity)
        result.append(tuple(ids))
    return result


def direct(db,queries):
    result=[]
    for s,rs in queries:
        out=[]
        for r in rs:
            s=db.get((s,r),0)
            if not s: break
            out.append(s)
        result.append(tuple(out))
    return result


def tables(rows):
    old,changes=facts(rows,'triples'),facts(rows,'edit_triples')
    keys=sorted(old.keys()|changes.keys())
    check(len(keys)<=CAPACITY,'memory capacity')
    return keys,old,changes
