"""Exact protection of deterministic argmax for finite score tables and Q24 bias changes."""
import json,sys,hashlib
from pathlib import Path
def need(ok):
    if not ok:raise ValueError('invalid certificate')
def closure(cap):
    n=len(cap)
    a=[list(row)for row in cap]
    for k in range(n):
        for i in range(n):
            for j in range(n):a[i][j]=min(a[i][j],a[i][k]+a[k][j])
    return a
def ok(edges,b):
    return all(b[j]-b[i]<=c for i,j,c in edges)
def compress(cap):
    n=len(cap)
    need(n==10 and all(len(row)==n for row in cap))
    need(all(type(c)==int and (c==0 if i==j else c>0)for i,row in enumerate(cap)for j,c in enumerate(row)))
    d=closure(cap)
    keep=[(i,j,c)for i,row in enumerate(d)for j,c in enumerate(row)
          if i!=j and all(c<d[i][k]+d[k][j]for k in range(n)if k!=i and k!=j)]
    need(all(c==cap[i][j]for i,j,c in keep))
    high=max(map(max,d))+1
    def essential(mask):
        m=[[high*int(i!=j)for j in range(n)]for i in range(n)]
        for i,j,c in mask:m[i][j]=c
        return closure(m)
    need(essential(keep)==d)
    for i,j,c in keep:
        # Remove the edge from the *complete* distance matrix, allowing any other pairs.
        alternate=[row[:]for row in d]
        alternate[i][j]=high
        probe=[min(v,c+1)for v in closure(alternate)[i]]
        need(probe[i]==0 and probe[j]==c+1)
        need(all(probe[t]-probe[s]<=d[s][t]for s in range(n)for t in range(n)if (s,t)!=(i,j)))
    return d,keep
def project(d,b):
    need(len(b)==len(d) and all(type(x)==int for x in b))
    lb=[min(b[i]+d[i][j]for i in range(len(b)))for j in range(len(b))]
    r=(max(v-w for v,w in zip(b,lb))+1)//2
    x=[w+r for w in lb]
    need(max(abs(a-t)for a,t in zip(x,b))==r)
    need(all(x[j]-x[i]<=c for i,row in enumerate(d)for j,c in enumerate(row)))
    need(r==0 or any(b[j]-b[i]-c>2*(r-1)for i,row in enumerate(d)for j,c in enumerate(row)))
    return r,x
def run(doc,proposal=None):
    out={}
    for name,q in doc.items():
        d,edges=compress(q['limits'])
        radius=min(c for _,_,c in edges)//2
        w=q['validation']
        need(radius==w['maxRadius'] and ok(edges,w['u']) and not ok(edges,w['v']))
        need(project(d,w['v'])==(w['r'],w['fixed']))
        count=0;strict=0;later=0;losses=0
        for row in q['after']['rows']:
            i,j=map(int,row[0].split('_'))
            b=[0]*10;b[i]=-radius;b[j]=radius
            need(ok(edges,b))
            r,z=project(d,[2*x for x in b])
            need(r==row[-1]and ok(edges,z))
            strict+=row[2]==0 and row[3]>0
            later+=row[2]==0 and row[3]>0 and row[5]>0
            losses+=row[2]==0 and row[5]>0
            count+=1
        need(count==90 and strict==q['after']['first_strict']and later==q['after']['later_harm']and losses==q['after']['later_harm_neutral_or_gain'])
        record=dict(minimum_edges=len(edges),radius=radius,checks=count,first_strict=strict,later_harm=later,edges=edges)
        if proposal is not None:
            r,x=project(d,proposal)
            record.update(accepted=ok(edges,proposal),distance=r,projected=x)
        out[name]=record
    return out
if __name__=='__main__':
    b=Path(__file__).with_name('history_bias_guard.json').read_bytes()
    need(hashlib.sha256(b).hexdigest()=='cc83a5b33c3edccf97c2a13c6b5789939f5401f9347bbcf984e9a92891cd1657')
    decision=run(json.loads(b),json.loads(sys.argv[1])if len(sys.argv)==2 else None)
    print(json.dumps(decision,separators=(',',':')))
