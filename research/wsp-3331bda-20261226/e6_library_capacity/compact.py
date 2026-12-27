"""Greedy minimum increase in the sum of squared readout movement."""
from source import *
from partition import groups,block,polish,summarize,initial

def pack(rows,ids,k,restart=False):
    current=[[] for _ in range(k)]
    cached=[np.zeros(rows[0][0].shape[1]) for _ in range(k)]
    missed=[]
    for j in ids:
        A,b=rows[j]
        approx=[]
        active=[]
        for i,g in enumerate(current):
            d=cached[i]
            if min(A@d-b)>=GAP:
                approx.append((0.,i,d))
                break
            q,info=polish(*block(rows,g+[j]))
            if q is not None:
                score=q@q-d@d
                approx.append((float(score),i,q))
            if not g:
                break
        if not approx:
            missed.append(j)
            continue
        _,i,q=min(approx,key=lambda t:t[0])
        current[i].append(j)
        cached[i]=q
    return current,cached,missed

def test():
    tasks,_=data()
    rows=groups(tasks)
    bad,ids=initial(tasks,rows)
    assert not bad
    for k in (5,4,3,6,7):
        now=clock()
        sets,x,miss=pack(rows,ids,k)
        print(k,len(miss),[len(g) for g in sets],[round(float(y@y),4) for y in x],
                    (clock()-now)*1e-9,flush=True)
        if not miss and k>=6:
            break

if __name__=='__main__':
    test()
