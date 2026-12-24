"""Exercise the budgeted branch via original HIA bytes. No changes to a live service."""
import ctypes as c
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import sys
import zlib

import numpy as np

from advance import advance,workload,REFUSE
from window_control import FEE,BITS,require,schedule,execute
from semantic_eval import baselines

HERE=Path(__file__).resolve().parent
ELF='088a3a91276912dae9d5b46a0fe7077906008d2fa1d40db37fa1d08fed976bf2'


def bind(file):
    metadata=json.loads((HERE/'advance-build.json').read_bytes())
    require(hashlib.sha256(file.read_bytes()).hexdigest()==ELF==metadata['shared'],"ELF")
    require(metadata['backend']=='hia-direct' and metadata['core_admitted'] and not metadata['adopted']
           and not (metadata['llvm'] or metadata['external_assembler']),"backend")
    require(hashlib.sha256((HERE/'advance.hia').read_bytes()).hexdigest()==metadata['source'],"source")
    examples=(json.dumps(workload(),separators=(',',':'))+'\n').encode()
    require(hashlib.sha256(examples).hexdigest()==metadata['workload'],"workload")
    require([(q['claim'],q['status']) for q in metadata['checks']]==[(n,'proved') for n in
            ('core_admission','encoding_check','lowering_refinement')],"checks")
    lib=c.CDLL(str(file.resolve()))
    fn=lib.advance
    fn.argtypes=[c.c_uint32]*5
    fn.restype=c.c_uint32
    require(hashlib.sha256(file.read_bytes()).hexdigest()==ELF,"unchanged")
    return fn


def rollout(plan,x,read,fn,budget=64):
    require(isinstance(budget,(int,np.integer)) and 0<=budget<=2**32-1,"budget")
    def event(i):
        b=read(i)
        require(isinstance(b,(int,np.integer)) and 0<=b<=2**32-1,"observation")
        return int(b)
    first=int(plan['first'][x])
    if first==0:
        require(budget>=33,"initial")
        return (int(plan['decode'][0,0][x]),33,0)
    i=first-1
    cost=40+FEE[i]
    require(0<=i<4 and budget>=cost+1,"reserve")
    r=1<<i
    def successor(s):
        code=int(plan['second'][x,i,s])
        return 15+code if code else int(plan['decode'][r,r*s][x])
    a=event(i)
    token=fn(a,16+i,successor(0),successor(1),budget-cost)
    require(token!=REFUSE,"rejected")
    if token<16:
        return token,cost+1,r
    j=token-16
    b=event(j)
    require(b in (0,1) and i!=j,"event")
    return int(plan['decode'][r|(1<<j),a*r+(b<<j)][x]),cost+FEE[j],r|(1<<j)


def check(source,file):
    fn=bind(file)
    for row in workload()['cases']:
        require(fn(*row['arguments'])==row['expected']['values'][0],"example")
    ends=(0,1,2,3,4,7,8,15,16,17,18,19,20,21,2**32-1)
    n=refused=0
    for v in itertools.product((0,1,2,2**32-1),(0,15,16,17,18,19,20,2**32-1),
                               ends,ends,ends):
        a=fn(*v)
        require(advance(*v)==a,"boundary")
        n+=1
        refused+=int(a==REFUSE)
    rng=np.random.default_rng(2210)
    for v in rng.integers(2**32,size=(32768,5)).tolist():
        require(advance(*v)==fn(*v),"u32")
    raw=source.read_bytes()
    manifest=json.loads((HERE/'semantic-inputs.json').read_bytes())['groups']['train']
    require(hashlib.sha256(raw).hexdigest()==manifest['sha'],"data")
    hist=np.frombuffer(zlib.decompress(raw),dtype='<i4').reshape(15,256,16,16)
    bank=baselines(int(hist.sum()),(hist/hist.sum((1,2,3),keepdims=True)).mean(0))
    bank['stress']=rng.dirichlet(np.full(256,.03),size=256).reshape(256,16,16)
    evidence={}
    rejection=Counter()
    for name,p in bank.items():
        plan=schedule(p)
        counts=Counter()
        for x,s in itertools.product(range(256),range(16)):
            stream=[]
            def buy(j):
                require(j not in stream and len(stream)<2,"purchase")
                stream.append(j)
                return int(BITS[s,j])
            got=rollout(plan,x,buy,fn)
            expected=execute(plan,x,lambda j:int(BITS[s,j]))
            require(got==expected and got[1]<=64 and sum(1<<j for j in stream)==got[2],"full path")
            counts[len(stream)]+=1
            if stream:
                for label,cap,value in [('event',64,2),('width',64,2**32),
                                        ('reserve',40+FEE[stream[0]],0),
                                        ('short',got[1]-1,int(BITS[s,stream[0]]))]:
                    charged=[]
                    def probe(j):
                        charged.append(j)
                        return value
                    try:
                        rollout(plan,x,probe,fn,cap)
                    except ValueError as e:
                        reason={'event':'rejected','width':'observation','reserve':'reserve',
                                'short':'reserve' if len(stream)==1 else 'rejected'}[label]
                        require(str(e)==reason and charged==([] if reason=='reserve' else stream[:1]),
                                "invalid refusal side effects")
                        rejection[label]+=1
                    else:
                        raise AssertionError("false acceptance")
        evidence[name]=[counts[k] for k in range(3)]
    require(sum(r[2] for r in evidence.values())>0,"second purchases")
    return dict(shared=ELF,cases=len(workload()['cases']),boundary=n,expected_refusals=refused,
                random=32768,requests=256*16*len(bank),mismatches=0,purchases=evidence,rejections=dict(rejection))


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
