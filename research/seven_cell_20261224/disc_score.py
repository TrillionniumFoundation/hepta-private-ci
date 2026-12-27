"""Recompute the complete prediction lock before using the held C outcomes."""
from math import comb
from pathlib import Path
from collections import Counter
import sys

import numpy as np

from disc_data import HERE,BASES,NAMES,check,h,js,load,labels,CUT,FINAL
from disc_rule import index,edit,Update
from disc_fit import design,observe
from disc_freeze import transfer


def random_law(parent,scores):
    # Rank individual operations by support, retaining only those strictly
    # above the parent. Every tied score uses the original operation order.
    keep=index(parent)
    rank=sorted(range(6),key=lambda j:(-scores[index(edit(parent,j))],j))
    mass=Counter()
    count=0
    for j,op in enumerate(rank):
        child=index(edit(parent,op))
        if scores[child]>scores[keep]:
            mass[child]+=comb(5-j,2)
            count+=1
    mass[keep]+=comb(6-count,3)
    return +mass


def aggregate(rows,choice,parents,scores,changed,bound):
    # Main evidence retains all program totals and every selected task's
    # action counts, including all 20 equi-budget combinations.
    totals=rows.sum(axis=0)
    selected=set(range(4))|{choice["exhaustive"]}
    random=[]
    for parent,result in zip(parents,choice["rows"],strict=True):
        law=random_law(parent,scores)
        menu=result["exact_random"]
        check(sum(law.values())==20 and law==Counter(menu),"twenty triplets")
        total=totals[menu].sum(axis=0)
        check(np.array_equal(total,sum(n*totals[i] for i,n in law.items())),"weighted mean")
        random.append(total.tolist())
        selected.update((result["hold"],result["all_six"],*result["cross"],*menu))
    return dict(totals=totals.tolist(),per_task={str(i):rows[:,i].tolist() for i in sorted(selected)},
                accepted=changed.sum(axis=0).tolist(),random_sum=random,clairvoyant=bound)


def run(folder,lib):
    frozen=load(HERE/"disc_freeze.json")
    check(js(transfer(folder,lib))==js(frozen),"all frozen predictions")
    api=Update(lib)
    result={}
    for name in NAMES[3:]:
        item=frozen["panels"][name]
        data,metadata=design(api,folder,name)
        check(metadata==item["meta"],"features and masks")
        records,col,order,tasks,actions,updates=data
        split=item["support"]
        n=len(tasks)
        scores=observe(data,split,n)
        out={}
        for b,key in enumerate(BASES):
            perfect=[0,0,0]
            for i in range(split,n):
                y=labels(records,col,order[i,CUT:])
                task=tasks[i][b]
                a=task.cheap==y
                z=task.full==y
                paid=int(np.count_nonzero(z & ~a))
                both=int(np.count_nonzero(z|a))
                for j,value in enumerate((both,paid,16*both-paid)):
                    perfect[j]+=value
            out[key]=aggregate(scores[:,b],item["choice"],frozen["parents"],item["scores"],
                               updates[split:,b],perfect)
        result[name]=dict(rows=(n-split)*FINAL,reference=128,bases=out)
    check(api.report()==frozen["calls"],"same updates")
    return dict(predictions=h((HERE/"disc_freeze.json").read_bytes()),panels=result)


if __name__=="__main__":
    sys.stdout.buffer.write(js(run(*map(Path,sys.argv[1:]))))
