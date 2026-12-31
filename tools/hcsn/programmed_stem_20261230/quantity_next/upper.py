"""Post-hoc finite candidate ceilings. No routing actions or item identities are emitted."""
from pathlib import Path
from collections import Counter,defaultdict
import json
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from score import safe_read,submitted,verify_list,PHASE2,panel,P,need,canonical,verdict


def summary(dp,minimum):
    positives=[k for k,v in dp.items() if v>0]
    at_min=max((v for k,v in dp.items() if k>=minimum),default=None)
    max_valid=max(positives,default=None)
    return dict(max_net=max(dp.values()),max_net_coverage_constrained=at_min,
                max_issued_strict_positive=max_valid,
                net_at_max_positive=dp[max_valid] if positives else None,
                next_issued_best_net=dp.get(max_valid+1) if positives else None,
                issued_with_positive_net_and_coverage=sum(k>=minimum for k in positives),
                passes_possible=bool(at_min and at_min>0))


def extend(dp,effects):
    result={}
    for (count,value) in effects:
        for k,gain in dp.items():
            key=k+count
            result[key]=max(result.get(key,-10**9),gain+value)
    return result


def equality_type(row):
    observed={}
    return tuple(0 if x is None else observed.setdefault(x,len(observed)+1) for x in row)


def gain(y,x):
    return 0 if x is None else 1 if x==y else -4


def grouped(rows,key):
    groups=defaultdict(list)
    for y,vals in rows:groups[key(vals)].append((y,vals))
    dp={0:0}
    for bucket in groups.values():
        choices={(0,0)}
        for arm in range(len(bucket[0][1])):
            g=[gain(y,vals[arm]) for y,vals in bucket]
            choices.add((sum(v!=0 for v in g),sum(g)))
        dp=extend(dp,choices)
    return len(groups),dp


def analyse(rows,arm):
    m=(3*len(rows)+19)//20
    total={0:0}
    fixed={0:0}
    ledger=Counter()
    c=a=0
    for y,row in rows:
        available={gain(y,v) for v in row}|{0}
        main=gain(y,row[arm])
        outcomes={(int(g!=0),g) for g in available}
        total=extend(total,outcomes)
        fixed=extend(fixed,[(1,main)] if main else outcomes)
        a+=available!={0}
        c+=1 in available
        ledger[verdict(y,row[arm])+"_"+("correct_available" if 1 in available else
                                      "only_wrong" if -4 in available else "empty")]+=1
    need(total=={k:5*min(k,c)-4*k for k in range(a+1)})
    has_max=min(a,(5*c-1)//4) if c else None
    need(summary(total,m)["max_issued_strict_positive"]==has_max)
    n,eq=grouped(rows,equality_type)
    n2,mask=grouped(rows,lambda z:tuple(v is not None for v in z))
    need(all(k in total and total[k]>=v for k,v in eq.items()))
    need(all(k in eq and eq[k]>=v for k,v in mask.items()))
    return dict(n=len(rows),minimum=m,minimum_correct_at_exact_minimum=4*m//5+1,
                primary_outcome_vs_union=dict(ledger),unrestricted=summary(total,m),
                freeze_all_primary_replies=summary(fixed,m),
                one_choice_per_equality_pattern=dict(patterns=n,**summary(eq,m)),
                one_choice_per_presence_pattern=dict(patterns=n2,**summary(mask,m)))


def main(folder,directory,expected):
    verify_list(D/"PANEL.sha256",PHASE2)
    meta=panel()
    answers=submitted(directory,expected,meta)
    labels=json.loads(safe_read(folder/"labels.json",meta["projection"]["labels.json"]))
    ys=canonical([r["target"] for r in labels])
    need(len(ys)==meta["rows"] and None not in ys)
    result={}
    for lang in ("en","zh"):
        rows=[(ys[i],tuple(answers[k][i] for k in P["arms"])) for i,r in enumerate(labels) if r["lang"]==lang]
        result[lang]=analyse(rows,P["arms"].index(P["primary"]))
    return dict(oracle_only=result,predictions=expected)


if __name__=="__main__":
    _,folder,directory,record=sys.argv
    print(json.dumps(main(Path(folder),Path(directory),record),indent=2,sort_keys=True))
