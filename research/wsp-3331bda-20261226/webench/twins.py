"""Symmetry repair. Inputs are only the six public arrays."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from dataclasses import dataclass
from hashlib import sha256
import math,io,json,numpy as np
@dataclass(frozen=True)
class Opt:
    keep:int
    count:int
    used:tuple
    mask:int
def prefer(x,y):
    if x is None or y.keep>x.keep:return y
    if x.keep>y.keep:return x
    return Opt(x.keep,x.count+y.count,min(x.used,y.used),x.mask|y.mask)
def select(items,nplus,nminus):
    table={(0,0):Opt(0,1,(),0)}
    for j,(size,counts) in enumerate(items):
        new=table.copy()
        for (p,m),label in table.items():
            for sign,(count,ways,indices) in counts.items():
                key=(p+size*(sign==1),m+size*(sign==-1))
                if key[0]>nplus or key[1]>nminus:continue
                q=Opt(label.keep+count,label.count*ways,label.used+((j,sign),),label.mask|indices)
                new[key]=prefer(new.get(key),q)
        table=new
    best=None
    for label in table.values():best=prefer(best,label)
    return best,table.get((nplus,nminus))
def orbit(row,actions):
    work=[row]
    seen={row}
    for word in work:
        for ix in actions:
            q=tuple(word[i] for i in ix)+(word[-1],)
            if q not in seen:
                seen.add(q);work.append(q)
                assert len(seen)<=10000
    return tuple(sorted(seen))
def info(a,scaled=True):
    assert set(a)=={'W1','b1','W2','b2','gens','num_damaged'}
    rows=np.column_stack((a['W1'],a['b1']))
    n,d=a['W1'].shape
    assert all(v.dtype==np.float64 and np.isfinite(v).all() for v in a.values())
    assert a['W2'].shape==(1,n) and a['gens'].shape[1:]==(d,d)
    actions=[]
    for x in a['gens']:
        ix=tuple(map(int,np.argmax(x,axis=0)))
        assert sorted(ix)==list(range(d)) and np.array_equal(x,np.eye(d)[:,ix])
        actions.append(ix)
    v=a['W2'][0]
    assert not (v==0).any()
    sign=np.sign(v).astype(int)
    orbits=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    for i,w in enumerate(rows):
        z=abs(F(float(v[i]))) if scaled else F(1)
        y=tuple(float(x*z) for x in map(F,w))
        assert all(F(e)==F(c)*z for c,e in zip(w,y,strict=True))
        if any(y[:-1]):orbits[orbit(y,actions)][int(sign[i])][y].append(i)
    items=[];keys=sorted(orbits)
    sizes=np.zeros(n,int)
    for g in keys:
        counts={}
        for s,tab in orbits[g].items():
            ids=sum(tab.values(),[])
            counts[s]=(len(tab),math.prod(map(len,tab.values())),sum(1<<i for i in ids))
            sizes[ids]=len(ids)
        items.append((len(g),counts))
    best,full=select(items,int(sum(sign==1)),int(sum(sign==-1)))
    k=int(a['num_damaged'].item())
    assert 0<k<n and k==a['num_damaged'].item()
    trace=dict(n=n,d=d,k=k,keep=best.keep,ways=best.count,full=full.keep if full else None,
               outside_union=n-best.mask.bit_count())
    unique=best.count==1 and full is not None and full.keep==best.keep and best.keep==n-k
    trace.update(unique=unique)
    small=np.argsort(np.linalg.norm(rows,axis=1),kind='stable')[:k]
    few=np.argsort(sizes,kind='stable')[:k]
    collection={}
    if full is None or full.keep<n-k:return trace,collection,[small,few]
    missing={1:[],-1:[]};preserved=set()
    for j,s in full.used:
        g=keys[j]
        seen=orbits[g][s]
        for y in g:
            if y in seen:preserved.add(seen[y][0])
            else:missing[s].append(y)
    target=rows.copy()
    for s in (1,-1):
        dst=[i for i in range(n) if sign[i]==s and i not in preserved]
        for i,goal in zip(dst,sorted(missing[s]),strict=True):
            target[i]=np.array(goal)/(abs(v[i]) if scaled else 1.)
            assert all(F(q)*F(abs(v[i]) if scaled else 1.)==F(t) for q,t in zip(target[i],goal,strict=True))
    assert len(preserved)==full.keep
    changed=np.flatnonzero(np.any(target!=rows,axis=1))
    assert len(changed)==n-full.keep and np.isfinite(target).all() and abs(target).max()<=1.e6
    if unique:assert set(changed)=={i for i in range(n) if not(best.mask>>i)&1}
    collection['direct']=target
    zero=rows.copy();zero[changed]=0
    collection['zero']=zero
    if scaled:
        cur=rows.copy()
        for it in range(1,65):
            cur[changed]-=.5*(cur[changed]-target[changed])
            if it in (1,8,64):collection['step'+str(it)]=cur.copy()
    return trace,collection,[small,few]
def digest(a):
    h=sha256()
    for k,v in sorted(a.items()):
        h.update(json.dumps([k,v.shape,v.dtype.str]).encode()+b'\0'+v.tobytes())
    return h.hexdigest()
def arrays(raw):
    with np.load(io.BytesIO(raw),allow_pickle=False) as s:return dict(s)
def compile_inputs(raw):
    a=arrays(raw)
    report,program,controls=info(a)
    stripped,extra,_=info(a,False)
    if 'direct' in extra:program['unscaled']=extra['direct']
    metadata=dict(inputs=digest(a),signature=report,unscaled=stripped,
                 controls=[sorted(map(int,x)) for x in controls],answer={})
    payload={}
    src=np.column_stack((a['W1'],a['b1']))
    for mode,y in program.items():
        f=io.BytesIO()
        np.savez(f,W1=y[:,:-1],b1=y[:,-1])
        restored=arrays(f.getvalue())
        assert np.array_equal(np.column_stack((restored['W1'],restored['b1'])),y)
        changed=np.flatnonzero(np.any(src!=y,axis=1))
        item=src.copy()
        try:
            item[changed]=y[changed]
            assert np.array_equal(y,item)
            metadata['answer'][mode]=dict(digest=digest(restored),rows=changed.tolist(),
              words=int((item!=src).sum()),residual=float(abs(y-program['direct']).max()))
            payload[mode]=restored
        finally:
            item[changed]=src[changed]
            assert item.tobytes()==src.tobytes()
    return metadata,payload
