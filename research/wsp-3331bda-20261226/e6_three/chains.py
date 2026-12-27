"""Longer task-transfer attempts from the strongest short packing."""
from escape import *
def run(tasks):
    best=None
    value=None
    for seed in (501,328,890):
        opt=Escape(tasks,seed)
        X=opt.optimize(vectors('escape'),64)
        metric=(int(np.sum(opt.note(X)[1]==0)),max(float(x@x) for x in X))
        if value is None or metric<value:
            best=X
            value=metric
        print('route',seed,metric,flush=True)
    return best
if __name__=='__main__':
    tasks,_=data()
    mode=sys.argv[1]
    t=clock()
    X=run(tasks) if mode=='run' else vectors('chains')
    result=evidence(tasks,X)
    report(result)
    print('left',[(j,tasks[j].key,len(tasks[j].states)) for j,m in enumerate(result['masks']) if not m],flush=True)
    write3('chains.json',result,mode)
    print('cpu',(clock()-t)*1.e-9)
