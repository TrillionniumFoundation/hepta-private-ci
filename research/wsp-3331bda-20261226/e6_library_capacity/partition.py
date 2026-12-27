"""Find readout witnesses on whole groups, with groups chosen on development only."""
from source import *
from native import solve as classical

def summarize(tasks,x):
    d=np.zeros((4,49))
    d[:3]=x.reshape(3,49)
    actor,cert=reload_actor(d)
    allgaps=[physical(t.p,actor,t.tree) for t in tasks]
    bad=[t.key for t,g in zip(tasks,allgaps,strict=True) if g is None]
    return dict(passed=not bad,mismatches=bad,
         smallest=min([g for g in allgaps if g is not None],default=0.),
         norm=cert['l2'],words=cert['words'],digest=cert['archive'])

def polish(A,b,iterations=200):
    # Minimum-norm projection on a growing restricted active set.
    x=np.zeros(A.shape[1])
    active=[]
    target=b+GAP*2
    dic={}
    for i in range(iterations):
        v=target-A@x
        f=float(v.max())
        if f<GAP*.5:
            return x,dict(rounds=i,size=len(active),gap=f)
        j=int(v.argmax())
        if j in dic:
            return None,dict(reason='repeat',gap=f,rounds=i)
        dic[j]=1
        active.append(j)
        rows=A[active]
        z=target[active]
        norms=np.linalg.norm(rows,axis=1)
        if min(norms)<=0:
            return None,dict(reason='zero',rounds=i)
        try:
            x,meta=classical(rows/norms[:,None],z/norms,'direct')
        except (RuntimeError,np.linalg.LinAlgError,ValueError) as exc:
            return None,dict(reason='solve',rounds=i)
        if np.linalg.norm(x)>R:
            return None,dict(reason='norm',rounds=i)
    return None,dict(reason='budget')


def groups(data):
    return [system(t,'Q') for t in data]

def block(rows,cl):
    return tuple(np.concatenate([rows[j][q] for j in cl],axis=0) for q in range(2))

def build(rows,ranking):
    groups=[]
    solutions=[]
    for j in ranking:
        for i,g in enumerate(groups):
            A,b=rows[j]
            if np.min(A@solutions[i]-b)<GAP:
                x,info=polish(*block(rows,g+[j]))
                if x is None:
                    continue
                solutions[i]=x
            g.append(j)
            break
        else:
            x,info=polish(*rows[j])
            if x is None:
                raise ValueError((j,info))
            solutions.append(x)
            groups.append([j])
    return groups,solutions

def initial(tasks,rows):
    bad=[]
    x=[]
    for i,t in enumerate(tasks):
        y,info=polish(*rows[i])
        if y is None:
            bad.append([i,t.key,info])
        else:
            x.append((np.linalg.norm(y),i))
    return bad,[k for n,k in sorted(x,reverse=True)]

if __name__=='__main__':
    tasks,_=data()
    rows=groups(tasks)
    bad,ids=initial(tasks,rows)
    print('individual exclusions',bad,flush=True)
    for order in (ids,sorted(ids)):
        t=clock()
        pieces,sol=build(rows,order)
        print('pieces',[len(g) for g in pieces],(clock()-t)*1e-9,flush=True)
        for g,y in zip(pieces,sol,strict=True):
            print(len(g),summarize([tasks[i] for i in g],y),flush=True)
