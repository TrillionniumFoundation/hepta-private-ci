"""Every triple is jointly realizable, or this certificate fails."""
from atlas import *
from covercheck import count
from math import comb

def route(tasks):
    B=[system4(t) for t in tasks]
    groups=cluster(B,.33)
    n=len(tasks)
    assert sorted(j for g in groups for j in g)==list(range(n))
    solver=Boxes(tasks,B,0,True)
    for g in combinations_with_replacement(groups,3):
        solver.search(g,0)
    answer=solver.report()
    assert answer['bad_n']==0 and solver.verified==solver.tried['jobs']
    assert answer['min_gap']>=GAP and answer['maxnorm']<=R
    for k in (2,3):
        missing=count(solver.passed,n,k)
        assert missing==0
        answer[str(k)]=dict(all=comb(n,k),missed=missing)
    answer.update(groups=groups,masks=tag([str(v) for v in solver.passed]),
                 world=tag([t.key for t in tasks]))
    return answer

if __name__=='__main__':
    now=clock()
    tasks,_=data()
    ans=route(tasks)
    print('done',dict((k,v) for k,v in ans.items() if k!='groups'),(clock()-now)*1.e-9,flush=True)
    save('triples.json',ans,sys.argv[1])
