"""Probe pair synchronization. Metadata is a local delimiter, never an authenticity proof."""
import sys,itertools,json
from pathlib import Path
from collections import Counter
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from carry import check,scan,bank,sigmoid,inputs
def frame(messages):
    read=[];refused=0;current=None;latest=-1
    for t,role,value in messages:
        if not (type(t)==int and type(value)==int and 0<=t<2**31 and role in ('src','ask')):
            current=None;refused+=1;continue
        if role=='src' and 0<=value<8 and t>latest:
            if current!=None:refused+=1
            current=t,value;latest=t
        elif role=='ask' and current!=None and t==current[0] and 0<=value<24*128:
            read.append((t,current[1],value));current=None
        else:
            current=None;refused+=1
            latest=max(latest,t)
    if current!=None:refused+=1
    return read,refused
def test():
    check()
    pairs=[(i,i%8,128*(i%24)+(i*71)%128) for i in range(48)]
    original=[event for t,x,y in pairs for event in ((t,'src',x),(t,'ask',y))]
    assert frame(original)==(pairs,0)
    cases=Counter();fail=Counter()
    for operation in ['delete','duplicate','swap','stale','invalid','replacement']:
        for j,(t,k,x) in enumerate(original):
            z=original.copy()
            if operation=='delete':z.pop(j)
            if operation=='duplicate':z.insert(j,original[j])
            if operation=='swap':
                if j+1==len(z):continue
                z[j],z[j+1]=z[j+1],z[j]
            if operation=='stale':z[j]=(t-1,k,x)
            if operation=='invalid':z[j]=(t,k,8 if k=='src' else 24*128)
            if operation=='replacement':z[j]=(t,k,x^1)
            data,n=frame(z)
            cases[operation]+=1
            if any(r!=pairs[r[0]] for r in data) or len(set(data))!=len(data):fail[operation]+=1
            assert (n==0)==(operation=='replacement')
    assert dict(fail)=={'replacement':96}
    # Under the unframed pair assumption a dropped source can create an apparently valid adjacent pair.
    old=[(k,x) for _,k,x in original]
    # Delete question 0 and source 1. The next source and question span two different requests.
    cut=old[:1]+old[3:]
    assert len(cut)==94 and all(k==('src' if i%2==0 else 'ask') for i,(k,x) in enumerate(cut))
    (k,a),(_,q)=cut[:2];tag,j=divmod(q,128)
    assert (a,q) not in {(x,y) for _,x,y in pairs}
    out,n=frame(original[:1]+original[3:])
    assert out==pairs[2:] and n>=1
    # Cost for a fixed eight-way previous-source test.
    src=np.arange(8)
    x,y=np.meshgrid(src,src,indexing='ij')
    from memory import branch
    import json
    receipt=json.loads((Path(__file__).parent/'MEMORY.json').read_bytes())['certificate']
    dt=np.float32(receipt['dt'])
    basis=np.eye(8,dtype='<f4')*np.float32(receipt['stimulus'])
    b0=a0=np.full((8,8,8),.5,'<f4')
    b1,a1=branch(b0,a0,basis[x],dt)
    b2,a2=branch(b1,a1,basis[y],dt)
    c,d=branch(b0,a0,basis[y],dt)
    def classify(u):
        picked=u.argmax(-1)
        unique=(u==u.max(-1,keepdims=True)).sum(-1)==1
        margins=np.diff(np.sort(u,axis=-1)[...,-2:],axis=-1)
        return dict(previous=int(((picked==x)&unique).sum()),current=int(((picked==y)&unique).sum()),
                    gap=float(margins.min()))
    report={name:classify(u) for name,u in [('uncorrected',b2),('current',c),('history',b2-c),
        ('ready',d-a2),('previous_register',np.eye(8)[x&7])]}
    assert report['history']['previous']==report['ready']['previous']==report['previous_register']['previous']==64
    assert report['current']['current']==64 and report['current']['previous']==8
    return dict(singles=dict(cases),accepted_wrong=dict(fail),unframed=[tag,a,j],real_next=[tag,pairs[1][1],j],
          dropped_detected=n,history=dict(uniform=64,current_only_ceiling=sum(1 for _ in src),
              three_bit_register=int(np.count_nonzero((x&7)==x)),measured=report))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(test(),indent=1,sort_keys=True))
