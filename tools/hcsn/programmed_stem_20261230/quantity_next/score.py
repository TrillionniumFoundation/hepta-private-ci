"""Exact post-registration scoring. Refuse any uncommitted arm and emit aggregates only."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
import json
import re
import runpy
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from seal import verify,verify_list,encode,need,MODEL,P
from release import panel,PANEL
PHASE2="56fa04d5bf292a4948ffa199538b8a71dc12317b14361e9e7826700f22c2e13d"
JUDGE=runpy.run_path(str(D.parent/"quantity_fresh"/"judge.py"))
LANGS=("en","zh")
STATUS=("right","wrong","abstain")


def canonical(doc):
    need(type(doc) is list)
    return [JUDGE["number"](s) for s in doc]


def safe_read(path,digest):
    need(type(digest) is str and re.fullmatch(r"[0-9a-f]{64}",digest) is not None)
    need(not path.is_symlink() and path.is_file())
    return verify(path,digest)


def submitted(directory,expected,meta):
    raw=safe_read(directory/"SEALED.json",expected)
    record=json.loads(raw.decode("utf8"))
    need(encode(record)==raw)
    need(record["model"]==meta["model"]==MODEL and record["count"]==meta["rows"])
    need(record["source"]==record["canonical_source"]==meta["projection"]["questions.json"])
    need(record["primary"]==meta["primary"]==P["primary"])
    need(set(record["runs"])==set(meta["arms"])==set(P["arms"]))
    values={}
    for arm in P["arms"]:
        item=record["runs"][arm]
        raw=safe_read(directory/(arm+".json"),item["answer"])
        doc=json.loads(raw.decode("utf8"))
        need(raw==encode(doc) and type(doc) is list and len(doc)==item["count"]==meta["rows"])
        values[arm]=canonical(doc)
        need(item["issued"]==sum(x is not None for x in values[arm]))
    return values


def verdict(y,x):
    if x is None:return "abstain"
    if x.numerator*y.denominator==y.numerator*x.denominator:return "right"
    return "wrong"


def check(values,indices):
    rows=[values[i] for i in indices]
    score=JUDGE["segment"](rows)
    c=Counter(verdict(*r) for r in rows)
    n=len(rows)
    attempted=n-c["abstain"]
    net=5*c["right"]-4*attempted
    need((n,attempted,c["right"],c["wrong"],net)==tuple(score[k] for k in ("n","issued","right","wrong","net")))
    need((n>=30 and attempted>=(3*n+19)//20 and net>0)==score["passed"])
    return score


def counts(values,indices):
    score=check(values,indices)
    return {k:score[k] for k in ("n","issued","right","wrong","abstentions","net")}


def transitions(a,b,indices):
    table=Counter((verdict(*a[i]),verdict(*b[i])) for i in indices)
    delta=sum(({"right":1,"wrong":-4,"abstain":0}[v]-{"right":1,"wrong":-4,"abstain":0}[u])*n
              for (u,v),n in table.items())
    need(sum(table.values())==len(indices))
    need(delta==counts(b,indices)["net"]-counts(a,indices)["net"])
    return dict(changed_values=sum(a[i][1]!=b[i][1] for i in indices),delta=delta,
                from_to={u:{v:table[u,v] for v in STATUS} for u in STATUS})


def oracle(pairs,indices):
    # Exact hindsight maximum over questionwise arm switches with optional abstention.
    n=len(indices)
    issued=right=0
    for i in indices:
        states={verdict(*p[i]) for p in pairs.values()}
        issued+=bool(states-{"abstain"})
        right+="right" in states
    m=(3*n+19)//20
    # A minimal extension may add a correct candidate to each previously missed row.
    needed=max(m-issued,4*m//5+1-right,0)
    best=right-4*max(m-right,0) if issued>=m else None
    need(n>=30)
    need((needed==0)==(best is not None and best>0))
    return dict(n=n,minimum=m,any_issued=issued,any_correct=right,all_abstain=n-issued,
                issued_never_correct=issued-right,upper_net_unconstrained=right,
                upper_net_at_coverage=best,can_pass=(needed==0),
                minimum_new_rows_with_correct_candidate=needed)


def score(folder,directory,expected):
    verify_list(D/"PANEL.sha256",PHASE2)
    meta=panel()
    answers=submitted(directory,expected,meta)
    # No references or row labels are opened before every arm verifies.
    labels=json.loads(safe_read(folder/"labels.json",meta["projection"]["labels.json"]))
    need(len(labels)==meta["rows"])
    targets=canonical([x["target"] for x in labels])
    need(None not in targets)
    langs={s:[i for i,r in enumerate(labels) if r["lang"]==s] for s in LANGS}
    need({k:len(v) for k,v in langs.items()}==meta["counts"])
    groups={s:[i for i,r in enumerate(labels) if r["kind"]==s] for s in meta["sources"]}
    need({k:len(v) for k,v in groups.items()}==meta["sources"])
    for lang,ids in langs.items():
        active=[i for i in ids if labels[i]["everyday"]]
        need(len(active)==meta["contextual"][lang])
        groups[lang+"_contextual"]=active
        groups[lang+"_other"]=[i for i in ids if not labels[i]["everyday"]]
    pairs={k:list(zip(targets,x,strict=True)) for k,x in answers.items()}
    primary=P["primary"]
    reports={}
    for name,data in pairs.items():
        r={s:check(data,ids) for s,ids in langs.items()}
        reports[name]=dict(by_language=r,total=counts(data,range(meta["rows"])),
                           both=all(x["passed"] for x in r.values()),
                           by_subset={s:counts(data,ids) for s,ids in groups.items()})
    changes={a:{s:transitions(pairs[a],pairs[primary],ids) for s,ids in langs.items()}
             for a in P["arms"] if a!=primary}
    ceilings={k:oracle(pairs,v) for k,v in langs.items()}
    return dict(primary=primary,pass_registered=reports[primary]["both"],model=MODEL,
                panel=PANEL,sealed=expected,scores=reports,arm_to_primary=changes,
                hindsight_bounds_only=ceilings)


def smoke():
    JUDGE["smoke"]()
    y=Fraction(1)
    right,wrong,none=(y,y),(y,-y),(y,None)
    for n in (30,39,40,41,124,148):
        m=(3*n+19)//20
        for r in range(m+1):
            for t in range(r,m+1):
                session=[right]*r+[wrong]*(t-r)+[none]*(n-t)
                original=oracle({"x":session},range(n))
                k=original["minimum_new_rows_with_correct_candidate"]
                # Exhaust all numbers of extra rights, working on abstentions first.
                for i in range(k+1):
                    available=min(n,t+i)
                    gain=max((5*(r+i)-4*j for j in range(max(m,r+i),available+1)),default=0)
                    need((gain>0)==(i==k))
    need(canonical(["0.1","1/10",None])==[Fraction(1,10),Fraction(1,10),None])
    need(transitions([none,right,wrong],[right,right,none],range(3))["delta"]==5)
    return dict(self_test=True)


if __name__=="__main__":
    if len(sys.argv)==1:
        output=smoke()
    else:
        _,folder,directory,record=sys.argv
        output=score(Path(folder),Path(directory),record)
    print(json.dumps(output,sort_keys=True,indent=2))
