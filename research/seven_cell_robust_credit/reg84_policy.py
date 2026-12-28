"""Execute the registered learner with HIA artifacts. No C labels are inputs to any rule."""
from collections import Counter
from itertools import chain
from pathlib import Path
import json,sys
from lineage_source import check,wire,digest
from reg84_cases import data,counts,history,required,Q,PROJECTS,WEIGHTS,CAL
from reg84_calendar import read
from reg84_kernel import load,bank,choose

NAMES=("carry","reset_rule","full_table","empty","direct","prior","fixed_direct",
       "project_direct","project_prior","global_direct","global_prior","logistic",
       *("w"+str(w) for w in WEIGHTS))


def decisions(fn,hist,g,j):
    n,u=hist[g]
    total=sum(x[0] for x in hist)
    hits=sum(x[1] for x in hist)
    size=WEIGHTS[j]
    other=fn["transfercount"](total-n,hits-u,size)
    check(other<=size)
    return n+size,u+other


def update(fn,previous,batch):
    # Freeze all competing predictions from past observations and this stage's A only.
    table=counts(previous+[(g,t[0]) for g,t in batch])
    frozen=[[fn["priorpoint"](*decisions(fn,table,g,i)) for g in range(len(table))]
            for i in range(len(WEIGHTS))]
    losses=[sum((row[g]-Q*y)**2 for g,t in batch for y in t[1:3]) for row in frozen]
    return losses,digest(frozen)


def neighbor(current,loss):
    options=[i for i in (current,current-1,current+1) if 0<=i<len(loss)]
    return min(options,key=loss.__getitem__)


def step(old,loss):
    current,_,full=old
    return (neighbor(current,loss),neighbor(2,loss),
            min([full,*range(len(WEIGHTS))],key=loss.__getitem__))


def predict(fn,table,weights,g,a,b,d,external):
    def prior(n,z):
        result=fn["priorpoint"](n,z)
        check(result<=Q)
        return result
    count=a+b+d
    def direct(n,z):
        return prior(n+3,z+count)
    def chosen(n,z):
        p=prior(n,z)
        return choose(fn,p,bank(fn,n,z,a,p),b+d)
    states=[decisions(fn,table,g,j) for j in range(len(WEIGHTS))]
    fixed=[chosen(*z) for z in states]
    current=states[weights[0]]
    global_state=[sum(x) for x in zip(*table,strict=True)]
    return [*(fixed[j] for j in weights),chosen(16,8),direct(*current),prior(*current),
            direct(*states[2]),direct(*table[g]),prior(*table[g]),direct(*global_state),
            prior(*global_state),external,*fixed]


def replay(fn,cases,logit):
    active=(2,2,2)
    movement=[]
    totals=[]
    groups={g:Counter() for g in PROJECTS}
    sequences=[]
    for j,batch in enumerate(cases):
        obs=history(cases,j)
        table=counts(obs)
        check(sum(n for n,u in table)==294*j)
        reference=dict(zip(required(cases,j),logit[j],strict=True))
        def losses(items,save):
            sums=Counter()
            for g,(a,b,d,c) in items:
                pred=predict(fn,table,active,g,a,b,d,reference[g,a+b+d])
                check(len(pred)==len(NAMES) and all(0<=z<=Q for z in pred))
                if j==0:
                    check(pred[0]==pred[1]==pred[2]==pred[3]==pred[NAMES.index("w16")])
                cost={key:(x-c*Q)**2 for key,x in zip(NAMES,pred,strict=True)}
                sums.update(cost)
                if save:
                    groups[PROJECTS[g]].update(cost)
                    groups[PROJECTS[g]]["rows"]+=1
                sequences.append([j,g,a,b,d,c,*active,*pred])
            return [sums[k] for k in NAMES]
        totals.append(losses(batch,j>0))
        if j<3:
            loss,pin=update(fn,obs,batch)
            future=step(active,loss)
            movement.append([list(active),list(future),loss,pin])
            active=future
        else:
            totals.append(losses(cases[0],False))
    check(sum(x["rows"] for x in groups.values())==294)
    return dict(totals=totals,moves=movement,trace=digest(sequences)),groups


def run(fn):
    external=read("84_logit")
    records={}
    sums={name:{g:Counter() for g in PROJECTS} for name in ("new","reused")}
    for i,batches in data():
        result,groups=replay(fn,batches,external["values"][str(i)])
        records[i]=result
        family="new" if i in CAL["new"] else "reused"
        for g,z in groups.items():
            sums[family][g].update(z)
    projects={group:{g:[row["rows"],*(row[k] for k in NAMES)] for g,row in costs.items()}
              for group,costs in sums.items()}
    return dict(methods=NAMES,records=records,projects=projects,logistic=digest(external),
                labels=digest(read("84_labels")))


if __name__=="__main__":
    handles=[]
    fn=load(Path(sys.argv[1]),handles)
    sys.stdout.buffer.write(wire(run(fn)))
