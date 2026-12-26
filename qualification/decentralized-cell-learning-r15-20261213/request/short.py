"""Early-exit benchmark. Every policy here must preserve the exact agree-after-vote action."""
from tree import *

def exact(msg):
    t=answer(dict(enumerate(msg)),'vote')
    return t if sum(a//9==t for a in msg)>=2 else 0

def stop(u,v):
    if u//9==v//9 and (u//9==0 or 2*(u%9+v%9+1)>17):return u//9
    return None

def prove():
    for u in range(243):
        for v in range(243):
            a,b=u//9,v//9
            t=stop(u,v)
            if t is not None:
                assert a==b==t
                assert t==0 or 2*(u%9+v%9+1)>17
            else:
                if a==b:
                    assert a and exact([u,v,8])==0 and exact([u,v,u])==a
                else:
                    assert exact([u,v,9*a+8])==a and exact([u,v,9*b+8])==b

def order(rows):
    choices=[]
    for i in range(3):
        js=[j for j in range(3) if j!=i]
        best={}
        hits=0
        for v in set(z[i] for z,t in rows):
            score,j=max((sum(stop(z[i],z[j]) is not None for z,t in rows if z[i]==v),j) for j in js)
            hits+=score
            best[v]=j
        choices.append((hits,i,best))
    return max(choices)

def decide(row,selection):
    _,i,rules=selection
    v=row[i]
    j=rules.get(v,(i+1)%3)
    u=row[j]
    outcome=stop(v,u)
    if outcome is not None:return outcome,2
    return exact([v,u,row[3-i-j]]),3

def main():
    prove()
    by=np.zeros((87,4))
    replies=np.zeros(4)
    for f,te,actions,_,wire in streams():
        rows=train(f)
        tree=fit(rows,1,1)
        chosen=order(rows)
        for j,z in enumerate(np.frombuffer(wire,'u1').reshape(-1,3).astype(int).tolist()):
            v,path=check_unread(tree,z)
            u,n=decide(z,chosen)
            assert u==exact(z)
            target=int(y[te[j]])
            by[d.owner[te[j]],:]+=[reward(v,target)-reward(u,target),n-len(path),1,1/len(te)]
            for pos in range(3):replies[pos]+=2+int(stop(z[pos],z[(pos+1)%3]) is None)
            replies[-1]+=n
    a,b,n,_=by.sum(0)
    assert a==-5 and n==15607
    out={}
    for label,total in [('fixed01',replies[0]),('fixed12',replies[1]),('fixed20',replies[2]),('calibration',replies[3])]:
        out[label]=dict(messages=int(total),net=9625-total/64,delta=9189.46875-(9625-total/64))
    assert b==replies[-1]-27554
    draw=np.random.default_rng(9371).integers(0,87,(20000,87))
    u,v,n,_=by[draw].sum(1).T
    return dict(early=out,vs_calibrated_min_price=5/b,
         interval_per_1000=np.quantile(1000*(u+v/64)/n,[.025,.975]).tolist(),
         count_overlaps=[int(sum((by[:,0]+by[:,1]/64)*sign>0)) for sign in [1,-1]])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(main(),indent=2,sort_keys=True))
