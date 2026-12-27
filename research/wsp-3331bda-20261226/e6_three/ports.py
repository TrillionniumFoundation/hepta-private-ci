"""Generate a deterministic short-list and retain the maximum-union triple."""
from trade import *
from itertools import combinations

def propose(tasks):
    arms=[('four',0),('four',1),('four',2),('four',3),('partial',0),('rebuilt',0),
         ('supported',1),('partial',1),('rebuilt',2)]
    pool=[]
    rows=[]
    for j,(name,k) in enumerate(arms):
        short=vectors(name)
        del short[k]
        t=Trade(tasks,3011+j)
        X=t.run(short,18,75)
        d,count=t.note(X)
        pool.extend(X)
        rows.append(int(sum(count>0)))
        print('initial',j,rows[-1],flush=True)
    pool.extend(vectors('trade1'))
    d=np.stack([t.costs(x) for x in pool])
    masks=[sum(1<<int(q) for q in np.flatnonzero(r< -1.e-8)) for r in d]
    best=max(combinations(range(len(masks)),3),
           key=lambda g:(masks[g[0]]|masks[g[1]]|masks[g[2]]).bit_count())
    X=[pool[j] for j in best]
    print('joined',list(best),int(sum(t.note(X)[1]>0)),flush=True)
    return t.run(X,20,150)
if __name__=='__main__':
    tasks,_=data()
    mode=sys.argv[1]
    t=clock()
    X=propose(tasks) if mode=='run' else vectors('ports')
    obj=evidence(tasks,X)
    report(obj)
    write3('ports.json',obj,mode)
    print('cpu',(clock()-t)/1.e9,flush=True)
