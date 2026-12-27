"""Can fixed schedule assignments be rebuilt from the zero delta alone?"""
from access import *
from finish import settle
def check(tasks):
    B=[system4(t) for t in tasks]
    ids=[list(r['ids']) for r in get('four.json')]
    full=[]
    for i,g in enumerate(ids):
        q,it=solve4(concat(B,g))
        print('tangent',i,it,None if q is None else np.linalg.norm(q),flush=True)
        if q is None:
            q=settle(B,g,np.zeros(196))
        if q is None:
            print('failed',i,flush=True)
        full.append(q)
    if all(q is not None for q in full):
        return certificate(tasks,ids,full)
if __name__=='__main__':
    tasks,_=data()
    start=clock()
    if sys.argv[1]=='verify':
        result=assemble(tasks,get('rebuilt.json'))
    else:
        result=check(tasks)
    if result:
        print('closed',min(r['fp'] for r in result),max(r['archive']['l2'] for r in result))
        save('rebuilt.json',result,sys.argv[1])
    print('cpu',(clock()-start)*1.e-9)
