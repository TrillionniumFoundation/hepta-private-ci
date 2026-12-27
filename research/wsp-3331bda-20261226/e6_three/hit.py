"""Lower bound task reassignments by exact hitting sets of strict support cores."""
from blockers import *

def transversal(edges,budget):
    if not edges:return ()
    if budget==0:return None
    selected=min(edges,key=len)
    freq=Counter(i for e in edges for i in e)
    for v in sorted(selected,key=lambda q:(-freq[q],q)):
        r=transversal([a for a in edges if v not in a],budget-1)
        if r is not None:return (v,)+r
    return None

def obstruction_chain(tab,k,j,cap,rounds=200):
    old=[]
    avoid=[]
    limit=0
    while limit<=cap and len(old)<rounds:
        u=transversal(old,limit)
        if u is None:
            limit+=1
            continue
        proof=tab.obstruction(k,j,u)
        if proof is None:
            return limit,old,avoid,u
        pointers,stages,negative=proof
        assert not set(u)&set(pointers)
        old.append(pointers)
        avoid.append(tuple(sorted(u)))
    return limit,old,avoid,None

def survey(tab,js,cap):
    for j in js:
        now=clock()
        for k in range(3):
            n,edges,avoid,u=obstruction_chain(tab,k,j,cap)
            print('bound',j,k,n,len(edges),u,(clock()-now)*1.e-9,flush=True)
if __name__=='__main__':
    tasks,_=data()
    tab=Locks(tasks,'escape')
    survey(tab,list(map(int,sys.argv[2:])),int(sys.argv[1]))
