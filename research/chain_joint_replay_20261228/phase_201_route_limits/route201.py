"""Public synthetic upper bounds on routing improvements. No external data."""
import hashlib,json,platform,itertools
from pathlib import Path
def need(v,msg):
    if not v:raise ValueError(msg)
def pack(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
def h(obj):
    return hashlib.sha256(pack(obj)).hexdigest()
def exact(rows,r):
    """Best remaining improvement if r chosen domains contribute zero improvement."""
    need(type(r)==int and r>=0 and all(type(n)==int and type(g)==int and n>0 and 0<=g<=n for n,g in rows),'scope')
    cap=sum(n for n,g in rows)
    best=[0]*(cap+1)
    for t in sorted({g for n,g in rows}):
        if t==0:continue
        dp=[0]*(cap+1)
        for n,g in rows:
            if g:
                v=min(t,g)
                for b in range(cap,n-1,-1):
                    dp[b]=max(dp[b],dp[b-n]+v)
        best=[max(x,y-r*t) for x,y in zip(best,dp)]
    return best
def enumerate_costs(rows,r):
    out=[0]*(sum(n for n,_ in rows)+1)
    for mask in range(1<<len(rows)):
        chosen=[v for i,v in enumerate(rows)if mask>>i&1]
        n=sum(n for n,g in chosen)
        retained=sum(sorted([g for m,g in chosen],reverse=True)[r:])
        out[n]=max(out[n],retained)
    for j in range(1,len(out)):out[j]=max(out[j],out[j-1])
    return out
def examples():
    for n in range(1,5):
        for a in itertools.product([(1,0),(1,1),(2,1),(2,2),(3,2),(4,4)],repeat=n):
            yield list(a)
    for k in range(40):
        z=[]
        for i in range(6+k%6):
            n=1+((i*i+9*k+11*i*k)%17)
            z.append((n,(i*i+3*i+7*k)%(n+1)))
        yield z
def material():
    curves=[];cases=0;points=0
    for rows in examples():
        cases+=1
        for r in range(3):
            a=exact(rows,r);b=enumerate_costs(rows,r)
            need(a==b,'raw enumeration')
            if r:need(all(x<=y for x,y in zip(a,prior)), 'suppression')
            prior=a
            points+=len(a)
            curves.append((rows,r,b))
    return {'synthetic':True,'production':False,'trained':False,'cases':cases,'curves':len(curves),'points':points,'digest':h(curves),'samples':curves[-3:]}
if __name__=='__main__':
    obj=material()
    obj['python']=platform.python_version()
    with Path('route201.json').open('xb')as f:f.write(pack(obj))
    print(obj['cases'],obj['points'],obj['digest'])
