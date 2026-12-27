"""Finite-order envelope for one fixed code per cold branch and shared table costs."""
import numpy as np
from .routes import valid


def update(table,wins,total,record):
    if wins not in table or (total,tuple(-x for x in record))>table[wins][0]:
        table[wins]=((total,tuple(-x for x in record)),[total,wins,*record])


def frontier(block,pool,reference,cost):
    # Every model tied on local strict wins can be replaced by its best local total.
    candidates=block[:,pool]
    wins=((candidates-cost)>reference[:,None]).sum(axis=0)
    totals=candidates.sum(axis=0)-cost*len(block)
    best={}
    for w in np.unique(wins):
        matches=np.flatnonzero(wins==w)
        sel=matches[np.argmax(totals[matches])]
        best[int(w)]=int(totals[sel]),int(pool[sel])
    return best


def opt(parts,allowed,widths,unit,paid,threshold=40):
    # parts = [(pre-storage net matrix in ticks, same-order benchmark), ...].
    # The final column is silent. It is free if selected in every part.
    valid(1<=len(parts)<=2)
    matrix=[]
    pools={}
    for block,baseline in parts:
        valid(len(block)>0 and np.all(baseline>=0) and len(baseline)==len(block))
        matrix.append((np.column_stack([block,np.zeros(len(block),dtype=np.int64)]),baseline))
    ids=np.r_[-1,np.flatnonzero(allowed)]
    w=np.r_[widths,0]
    if paid and unit:
        for size in np.unique(w[ids]):
            pools[int(size)]=ids[w[ids]==size]
    else:
        pools[0]=ids
    candidates={}
    update(candidates,0,0,[-1]*len(parts)+[0])
    if len(parts)==1:
        for size,pool in pools.items():
            charge=(size+3)*unit*int(paid)
            for wins,(total,choice) in frontier(matrix[0][0],pool,matrix[0][1],charge).items():
                update(candidates,wins,total,[choice,charge])
    else:
        for left,u in pools.items():
            for right,v in pools.items():
                charge=(left+right+8)*unit*int(paid)
                f=frontier(matrix[0][0],u,matrix[0][1],charge)
                g=frontier(matrix[1][0],v,matrix[1][1],charge)
                for a,(x,k) in f.items():
                    for b,(y,j) in g.items():
                        update(candidates,a+b,x+y,[k,j,charge])
    feasible=[entry for _,entry in candidates.values()]
    top=max(feasible,key=lambda r:(r[0],r[1]))
    most=max(feasible,key=lambda r:r[1])
    joint=max((r for r in feasible if r[1]>=threshold),key=lambda r:(r[0],r[1]),default=None)
    benchmark=sum(int(v.sum()) for _,v in matrix)
    for item in (top,most,joint):
        if item is None:
            continue
        score=wins=0
        selection=item[2:-1]
        price=unit*int(paid)*(sum(int(w[k]) for k in selection)+(3 if len(matrix)==1 else 8))
        if max(selection)==-1:
            price=0
        valid(item[-1]==price)
        for (arr,b),k in zip(matrix,selection,strict=True):
            x=arr[:,k]-price
            score+=int(x.sum())
            wins+=int((x>b).sum())
        valid(item[:2]==[score,wins])
    return dict(best=top,most=most,joint=joint,benchmark=benchmark,
                passes=joint is not None and joint[0]>benchmark)
