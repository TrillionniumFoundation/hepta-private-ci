"""Offline independent directional adjoint, exact ratios and per-value reassessment."""
from pathlib import Path
from fractions import Fraction as Q
import json,hashlib,re,math
DIR=Path(__file__).resolve().parent
def need(t,name):
    if not t:raise ValueError(name)
def digest(x):return hashlib.sha256(x).hexdigest()
def objsha(v):return digest(json.dumps(v,sort_keys=True,separators=(',',':')).encode())
def reference(n):
    # Forward differential carried alongside each scalar. Backward sweep differentiates the adjoints.
    m=5*n+2
    w=[(Q((19*i+7)%23-11,32)+(Q(5,8) if i<5*n and i%5==0 else Q(1,2) if i<5*n and i%5==3 else 0),Q((11*i+3)%13-6,32)) for i in range(m)]
    def plus(*args):return tuple(map(sum,zip(*args)))
    def mul(x,y):return (x[0]*y[0],x[0]*y[1]+x[1]*y[0])
    z=(Q(0),Q(0));total=cost=z
    states=[tuple(w[-2:])]
    for i in range(n):
        b,a=states[-1]
        c,r,k,s,f=w[5*i:5*i+5]
        b,a=plus(mul(c,b),mul(r,a),k),plus(mul(s,a),f)
        states.append((b,a))
        total=plus(total,b,a)
        cost=plus(cost,mul(b,b),mul(a,a))
    cost=plus(cost,mul(total,total))
    g=[None]*m
    db=da=z
    for i in reversed(range(n)):
        b,a=states[i+1]
        db=plus(db,b,b,total,total)
        da=plus(da,a,a,total,total)
        b,a=states[i]
        g[5*i:5*i+5]=mul(db,b),mul(db,a),db,mul(da,a),da
        c,r,k,s,f=w[5*i:5*i+5]
        db,da=mul(db,c),plus(mul(db,r),mul(da,s))
    g[-2:]=db,da
    ans=[cost[0]]+[x for x,y in g]+[y for x,y in g]
    need(cost[1]==sum(x*y for (x,_),(_,y)in zip(g,w)),'directional identity')
    return ans
def check(exact,actual):
    c=exact['records']
    need([z['steps'] for z in c]==[1,3,8,17]and actual['exact_sha']==exact['exact_sha']==objsha([r['integer_ratios']for r in c]),'ratios')
    types={'torch.float32':4e-5,'torch.float64':2e-12}
    rows=actual['rows']
    expected={}
    refs={}
    for r in c:
        n=r['steps']; m=5*n+2
        ref=reference(n);refs[n]=ref
        need(len(ref)==2*m+1 and [[x.numerator,x.denominator]for x in ref]==r['integer_ratios'],'adjoint')
        need([(i[0],i[1])for i in r['tests']]==[(d,t)for d in types for t in range(n)],'colab coverage')
        for d,t,l,g,h,s in r['tests']:
            need(all(0<=e<=types[d]for e in (l,g,h)),'colab tolerance')
            expected[n,d,t]=s
    need([(r['n'],r['dtype'],r['split'])for r in rows]==list(expected)and len(rows)==58,'ordering')
    out={}
    for d,tol in types.items():
        ties=entries=cases=0
        worst=[0]*3
        for r in rows:
            if r['dtype']!=d:continue
            n=r['n'];m=5*n+2
            y=r['values']
            need(len(y)==len(refs[n])and all(math.isfinite(a) for a in y),'width')
            err=[abs(Q.from_float(a)-q)for a,q in zip(y,refs[n])]
            e=[float(x)for x in (err[0],max(err[1:m+1]),max(err[m+1:]))]
            need(e==r['exact_errors']and max(err)<=Q.from_float(tol),'independent errors')
            same=objsha(y)==expected[n,d,r['split']]
            need(same is r['same_as_sequential'],'sequential comparison')
            worst=list(map(max,zip(worst,e)))
            ties+=same;entries+=len(y);cases+=1
        out[d]=dict(tolerance=tol,maximum_abs_loss_gradient_hvp=worst,scalar_checks=entries,cases=cases,identical_arrays=ties)
    return out
def verify():
    def read(n):return json.loads((DIR/n).read_bytes())
    logs=[read(p)['output']for p in ('dispatch.json','collect.json','local.json')]
    for name,idx in [('colab.json',1),('hvp186.py',1),('reference.py',2),('actual186.json',2)]:
        need(digest((DIR/name).read_bytes()) in logs[idx],name)
    need('kaggle plan False NO_READY_ACCOUNT' in logs[0] and 'COLLECTED succeeded'in logs[1],'dispatch')
    need('Ran 3 tests' in logs[2]and 'result tests 0 974 'in logs[2]and 'result reference 0 423 'in logs[2],'tests')
    for f,v in read('inputs.json').items():
        b=(DIR/f).read_bytes()
        need(v['sha256']==digest(b) and f+' '+digest(b) in logs[2],'local source')
        need(v['blob']==hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest(),'git blob')
    col=read('colab.json');actual=read('actual186.json')
    need(col['training_steps']==actual['training_updates']==0 and actual['device']==col['device']=='cpu','scope')
    return dict(versions=[col['torch'],actual['torch']],original_tests=3,metrics=check(col,actual),training_updates=0,production=False,held_out_tasks=0)
if __name__=='__main__':print(json.dumps(verify(),indent=2,sort_keys=True))
