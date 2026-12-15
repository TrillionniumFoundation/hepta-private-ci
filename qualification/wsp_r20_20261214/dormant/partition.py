"""Cover every binary32 gain using directed decimal bounds on exponential sums."""
from decimal import Decimal as D, Context, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as Q
from functools import lru_cache
import json
import struct
import sys
from pathlib import Path

from program import Circuit, compile_edits, gelu, np, law, replay
from exact_pay import totals
from path_search import score_actions,calc

NEAR=Context(prec=42)
DOWN=Context(prec=42,rounding=ROUND_FLOOR)
UP=Context(prec=42,rounding=ROUND_CEILING)
# A product of an exact binary64 and an exact binary32 plus a binary64.
EXACT=Context(prec=1800)
END=0x41000000
def real(i):
    return (-1 if i<0 else 1)*struct.unpack('<f',struct.pack('<I',abs(i)))[0]

def bounds(q):
    return (DOWN.divide(D(q.numerator),D(q.denominator)),
            UP.divide(D(q.numerator),D(q.denominator)))

def partition(z,t,coef):
    # Each row encodes Call - WAIT, Put - WAIT, Call - Put.
    x=list(map(D.from_float,z))
    median=np.sort(t)[3]
    h=[EXACT.subtract(D.from_float(float(v)),D.from_float(float(median))) for v in t]
    boxes=[[bounds(q) for q in term] for term in coef]
    constant=[1 if min(row)>0 else -1 if max(row)<0 else 0 for row in coef]
    @lru_cache(None)
    def exps(i):
        f=D.from_float(real(i))
        values=[]
        for a,b in zip(x,h):
            y=EXACT.add(a,EXACT.multiply(b,f))
            # Decimal exp is correctly rounded to nearest. Use one neighbour each way.
            e=NEAR.exp(y)
            values.append((NEAR.next_minus(e),NEAR.next_plus(e)))
        return values
    def sign(j,start,end):
        if constant[j]: return constant[j]
        a=exps(start)
        b=exps(end)
        lower=upper=D(0)
        for (cl,ch),left,right in zip(boxes[j],a,b):
            if cl==ch==0: continue
            lo=min(left[0],right[0])
            hi=max(left[1],right[1])
            lower=DOWN.add(lower,DOWN.multiply(cl,lo if cl>=0 else hi))
            upper=UP.add(upper,UP.multiply(ch,hi if ch>=0 else lo))
        if lower>0: return 1
        if upper<0: return -1
        if lower==upper==0:return -1 if j<2 else 1
        return 0
    todo=[(-END,END)]
    nodes=0
    steps=[]
    while todo:
        l,r=todo.pop()
        nodes+=1
        c=sign(0,l,r)
        p=sign(1,l,r)
        if c<0 and p<0: a=0
        elif c>0 and (p<0 or sign(2,l,r)>0): a=1
        elif p>0 and (c<0 or sign(2,l,r)<0): a=-1
        else:
            if l==r:raise ArithmeticError('undecided scalar')
            m=(l+r)//2
            todo.extend([(m+1,r),(l,m)])
            continue
        if steps and steps[-1][1]+1!=l: raise AssertionError('coverage')
        if steps and steps[-1][2]==a: steps[-1][1]=r
        else: steps.append([l,r,a])
    assert steps[0][0]==-END and steps[-1][1]==END
    return steps,nodes,exps.cache_info().currsize

def criterion(d,i,b):
    v=d['V'][d['Y_ix'][i]%4]*law.G
    coef=[]
    for action in (1,-1):
        u=(action*d['M']-(d['Y_cost'][i]+.1)+v[b-1]).clip(-4,4)
        c=sum(Q(float(p))*Q(float(r)) for p,r in zip(d['beta'],u))-Q(float(v[b]))
        coef.append([c+Q(float(d['alpha']))*Q(float(r)) for r in u])
    return coef+[[c-p for c,p in zip(*coef)]]

def evaluate(c,d,k,rows):
    a=c.a
    w=rows[0].astype('<f4').astype(float)
    h=gelu(a.Z@w[:-2]+w[-2])
    assert np.all(a.Hcur[:,:,k]==0) and np.all(np.isfinite(h))
    changes={}
    total=nodes=lookups=0
    for i,s in enumerate(d['Y_ix']):
        if s<120: continue
        for b in (1,2):
            steps,n,size=partition(a.z0[i],h[i],criterion(d,i,b))
            nodes+=n
            lookups+=size
            for start,end,action in steps:
                changes.setdefault(start,[]).append((s-120,b,action))
            total+=1
    cuts=sorted(changes)
    tab=np.zeros((240,3),int)
    paths=[]
    support=[]
    for start,end in zip(cuts,cuts[1:]+[END+1]):
        for s,b,act in changes[start]:
            tab[s,b]=act
        pick=[]
        for s in range(240):
            if s%4==0: b=2
            a1=tab[s,b]
            b-=abs(a1)
            pick.append(a1)
        paths.append(pick)
        support.append(end-start)
    assert sum(support)==2*END+1 and total==464
    paths=np.array(paths)
    probes=np.unique(np.r_[cuts,np.array(cuts[1:])-1,END])
    q=np.array([real(i) for i in probes])
    mismatch=0
    for first in range(0,len(q),64):
        pred=score_actions(d,a.z0[None]+q[first:first+64,None,None]*h[None])
        idx=np.searchsorted(cuts,probes[first:first+64],side='right')-1
        mismatch+=int((pred.reshape(len(idx),-1)[:,120:]!=paths[idx]).sum())
    pairs,idx=np.unique(paths,axis=0,return_inverse=True)
    idx=idx.ravel()
    old=calc(pairs[:,:120].reshape(-1,30,4),d['Y_pay'][120:240])
    late=calc(pairs[:,120:].reshape(-1,30,4),d['Y_pay'][240:])
    for s,y,mask in [(old,d["Y_pay"][120:240],slice(0,120)),(late,d["Y_pay"][240:],slice(120,None))]:
        assert np.array_equal(totals(pairs[:,mask],y),s[:,0])
    n=np.minimum(old[:,0],late[:,0])
    count=np.bincount(idx,weights=np.array(support),minlength=len(n))
    assert count.sum()==2*END+1
    return dict(rows=total,real_gains=2*END+1,interval_nodes=nodes,exp_vectors=lookups,
           intervals=len(paths),unique_paths=len(pairs),boundary_probes=len(probes),binary64_slot_disagreements=mismatch,
           phases=[dict(max_pass=int(y[:,0].max()),all_pass=int((y[:,0]==12).sum())) for y in (old,late)],
           best_minimum=int(n.max()),both_paths=int((n==12).sum()),both_gains=int(count[n==12].sum()),
           joint_delete_one=int(((old[:,1]==12)&(late[:,1]==12)).sum()))

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    path=Path(sys.argv[1])
    c=Circuit(path)
    db=law.load(path/'R13/control/sample.npz')
    out={}
    for name,k,rows in compile_edits(c):
        if name in ('unit','linear_negative','linear_positive'):
            out[name]=evaluate(c,db,k,rows)
            print(name,out[name],file=sys.stderr,flush=True)
    print(json.dumps(out,indent=2,allow_nan=False))
