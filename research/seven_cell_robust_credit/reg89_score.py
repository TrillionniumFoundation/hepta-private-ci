"""Re-score the frozen decisions against C, keeping direct and restricted actions separate."""
from collections import Counter
from fractions import Fraction as F
import sys
from lineage_source import check,wire,digest
from reg84_cases import CAL,Q,WEIGHTS,PROJECTS,data
from reg84_calendar import read
from reg88_core import stats
from reg89_core import propose


def direct(batch,values):
    return sum((values[str(g)][sum(t[:3])]-t[3]*Q)**2 for g,t in batch)


def summarize(rows):
    paths={}
    by_stage=[]
    changes=Counter()
    replay=Counter()
    for i,cases,tr,raw,paths88 in rows:
        paths[i]=[]
        stages=[]
        for step,row in enumerate(tr,1):
            active,reset,full=row["win"]
            paths[i].append([WEIGHTS[z] for z in row["win"]])
            scores=raw["totals"][step]
            bank=scores[-5:]
            j=row["old"]
            check(paths88[step-1][0]==16)
            prev=WEIGHTS.index(paths88[step-1][1])
            stages.append(dict(carry=bank[active],reset=bank[reset],full=bank[full],
                               keep=bank[j],fixed16=bank[2],fixed64=bank[3],registered=scores[0],
                               logistic=scores[11],uniform=bank[prev],direct=direct(cases[step],row["prediction"])))
            delta=bank[j]-bank[active]
            changes.update(dict(switch=int(active!=j),gain=int(delta>0),harm=int(delta<0),
                                reset_diff=int(active!=reset),full_diff=int(active!=full)))
        by_stage.append(stages)
        # Historical replay uses the prefix entering the last stage, same as REG84.
        values=propose(stats(cases[:3]),[1]*len(PROJECTS))[1]
        initial=propose(stats([]),[1]*len(PROJECTS))[1]
        old=raw["totals"][0]
        repeat=raw["totals"][4]
        replay.update(dict(carry=repeat[-5+active]-old[-3],fixed64=repeat[-2]-old[-2],
                           logistic=repeat[11]-old[11],
                           direct=direct(cases[0],{str(k):v for k,v in values.items()})-
                           direct(cases[0],{str(k):v for k,v in initial.items()})))
    size=len(rows)
    block=98*Q**2
    means={}
    parts={}
    for name in by_stage[0][0]:
        v=[sum(r[j][name] for r in by_stage) for j in range(3)]
        means[name]=str(F(sum(v),3*size*block))
        parts[name]=[str(F(x,size*block)) for x in v]
    def contrast(new,other):
        diff=[[s[other]-s[new] for s in r] for r in by_stage]
        total=sum(sum(r) for r in diff)
        check(F(total,3*size*block)==F(means[other])-F(means[new]))
        rm=[F(total-sum(r),3*(size-1)*block) for r in diff]
        drop=[F(total-sum(r),2*size*block) for r in zip(*diff,strict=True)]
        return dict(delta=str(F(total,3*size*block)),positive=sum(sum(r)>0 for r in diff),
                    omit_dir=[str(min(rm)),str(max(rm))],omit_stage=[str(min(drop)),str(max(drop))])
    effects={m:{a:contrast(m,a) for a in means if a!=m} for m in ("carry","direct")}
    return dict(n=size,transitions=dict(changes),scores=means,stages=parts,paths=paths,effects=effects,
                replay_change={k:str(F(v,size*block)) for k,v in replay.items()})


def evaluate():
    forecast=read("89_step")
    old=read("88_match")
    run=read("84_run")
    check(run["labels"]==digest(read("84_labels")) and run["methods"][11]=="logistic")
    check(list(WEIGHTS)==forecast["levels"])
    entries={i:(i,cases,forecast["records"][str(i)],run["records"][str(i)],old["paths"][str(i)])
             for i,cases in data()}
    check(len(entries)==len(forecast["records"])==23)
    return dict(sources=list(map(digest,(forecast,old,run))),
                parts={k:summarize([entries[i] for i in CAL[k] if i in entries]) for k in ("new","reused")})


if __name__=="__main__":
    sys.stdout.buffer.write(wire(evaluate()))
