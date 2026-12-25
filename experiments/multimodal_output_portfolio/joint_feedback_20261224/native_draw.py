"""Native inverse CDF over up to 125 actions using at most three HIA calls per rank."""
from bisect import bisect_right
import ctypes as C
import hashlib
from itertools import product
import json
from pathlib import Path
import numpy as np
from draw import TOTAL,workload,select

ROOT=Path(__file__).resolve().parent
ELF='c4884b6639012b6f5afbc3259a9dfebeab36754ef53bb45b8c0d98e89044fcfd'


def require(cond,tag):
    if not cond:
        raise ValueError(tag)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bind(source):
    b=json.loads((ROOT/'draw-build.json').read_bytes())
    require(digest(source)==b['shared']==ELF and b['source']==digest(ROOT/'draw.hia'),'binary')
    w=(json.dumps(workload(),separators=(',',':'))+'\n').encode()
    require(b['workload']==hashlib.sha256(w).hexdigest() and b['core_admitted'] and not b['adopted'],
            'workload')
    require(b['backend']=='hia-direct' and not b['llvm'] and not b['external_assembler']
          and [v['claim'] for v in b['checks'] if v['status']=='proved']==
              ['core_admission','encoding_check','lowering_refinement'],'backend')
    lib=C.CDLL(str(source.resolve()))
    fn=lib.draw
    fn.argtypes=[C.c_uint32]*5
    fn.restype=C.c_uint32
    require(digest(source)==ELF,'changed')
    return fn


def inverse(fn,cdf,t):
    require(isinstance(t,(int,np.integer)) and 0<=t<TOTAL and 1<=len(cdf)<=125
           and all(isinstance(x,(int,np.integer)) for x in cdf) and cdf[-1]==TOTAL and
           0<=cdf[0] and all(a<=b for a,b in zip(cdf,cdf[1:])),'domain')
    start,end,calls=0,len(cdf),0
    while end-start>1:
        size=(end-start+4)//5
        cuts=[cdf[j-1] if j<end else TOTAL for j in (start+i*size for i in range(1,5))]
        action=fn(t,*cuts)
        require(action<5,'native rejection')
        start+=action*size
        end=min(end,start+size)
        calls+=1
        require(calls<=3 and start<end and (start==0 or cdf[start-1]<=t) and t<cdf[end-1],'rank interval')
    return start,calls


def check(source,fixture=None):
    fn=bind(source)
    for t in workload()['cases']:
        require(fn(*t['arguments'])==t['expected']['values'][0],'example')
    rng=np.random.default_rng(799)
    edges=(0,1,2,3,TOTAL-2,TOTAL-1,TOTAL,TOTAL+1,2**32-1)
    rejected=count=0
    for x in product(edges,repeat=5):
        k=fn(*x)
        require(k==select(*x),'edge')
        rejected+=int(k==5)
        count+=1
    n=random_trials=0
    for size in range(1,126):
        for _ in range(3):
            c=sorted(rng.choice([0,1,2,3,TOTAL//2,TOTAL-1,TOTAL],size=size-1).tolist())+[TOTAL]
            for v in set(c+[0]):
                for j in (v,v-1):
                    if 0<=j<TOTAL:
                        k,_=inverse(fn,c,j)
                        require(k==bisect_right(c,j),'equality')
                        n+=1
        for _ in range(32):
            c=sorted(rng.integers(0,TOTAL+1,size=size-1).tolist())+[TOTAL]
            t=int(rng.integers(TOTAL))
            require(inverse(fn,c,t)[0]==bisect_right(c,t),'random')
            random_trials+=1
    result=dict(edge=count,expected_rejections=rejected,discrete=n,random=random_trials,
          cases=len(workload()['cases']),shared=ELF)
    if fixture is not None:
        data=json.loads((ROOT/'quantized-results.json').read_bytes())
        require(digest(fixture)==data['fixture'],'fixture')
        x=np.fromfile(fixture,dtype='<u4').reshape(-1,43)
        require(len(x)==data['rows'],'size')
        calls=0
        for row in x.tolist():
            size,t,j,*v=row
            k,c=inverse(fn,v[:size],t)
            require(k==j==bisect_right(v[:size],t),'selection')
            calls+=c
        result.update(rows=len(x),calls=calls,mismatch=0,fixture=data['fixture'])
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=='__main__':
    import sys
    check(*(Path(x) for x in sys.argv[1:]))
