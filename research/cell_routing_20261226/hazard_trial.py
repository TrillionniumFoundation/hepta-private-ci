"""Source-paired analysis of the fixed stopping rule. No task, language or length labels at prediction."""
from collections import defaultdict
from math import fsum
from pathlib import Path
import sys

from byte_local_trial import DIFFICULT,sixth
from byte_mix_trial import MODES,paired
from byte_trial import GROUPS,ROOT,SIZES,groups,read
from hazard import combine,content,draw,readout,remove,score,train
from massive_capture import PANEL
from massive_data import checked
from massive_panel import LANG,body,digest,require

EIGHTH="1c46743534eb0c056ab715580c3c4f24203e5361c9643b1f1c019f37d1c82bab"
HISTORY="d52c8f14840fa7f56f539f401374fa50f4266a2a5c8bb60d9e6944d1fb638760"


def eighth(path):
    panel=checked(ROOT/"massive_panel.json",PANEL)
    sample=checked(ROOT/"hazard_eighth.json",EIGHTH)
    words=checked(path,"07b8fac90d9539b83956f6f43563595ccc0a64109ae642adae970db43da3ac06")
    require(len(words)==sample["count"]==1600 and digest(words)==sample["text"],"eighth input")
    labels=[(str(i),j,panel["owners"][k]) for i,k in sample["selection"] for j in range(len(LANG))]
    return [(*r,flag=="1",s) for r,flag,s in zip(labels,sample["normalized"],words,strict=True)]


def partition(data,n):
    words=[[] for _ in range(4)]
    for _,language,_,_,s in data:
        if len(words[language])<n:
            words[language].append(s)
    require(all(len(w)==n for w in words),"partition")
    return words


def train_cells(parts):
    state=list(map(train,parts))
    table=combine(state)
    all_words=sum(parts,[])
    require(table==train(all_words),"additive")
    for i,delta in enumerate(state):
        require(remove(table,delta)==train(sum(parts[:i]+parts[i+1:],[])),"withdrawal")
    return readout(table),dict(digest=digest(table),events=sum(table[:128:2]),
                               strings=sum(table[1:128:2]),withdrawals=len(parts))


def details(rows):
    votes=defaultdict(lambda:[[],[]])
    for src,_,_,_,e in rows:
        a,l,q=e["hazard"]
        for out,diff in zip(votes[src],(a-l,q-l),strict=True):
            out.append(diff)
    def signs(j):
        nets=[fsum(x[j]) for x in votes.values()]
        return [sum(v>0 for v in nets),sum(v==0 for v in nets),sum(v<0 for v in nets)]
    return dict(sources=len(votes),vs_a=signs(0),vs_q=signs(1),
                stop_bits=[fsum(r[4]["hazard"][j] for r in rows) for j in range(3)])


def full(rows):
    base=paired(rows,langs=True)
    for mode in MODES:
        use=rows if mode=="all" else [r for r in rows if not r[3]]
        sections=dict(groups(use))
        sections.update({lang:[r for r in use if r[1]==j] for j,lang in enumerate(LANG)})
        for key,subset in sections.items():
            stats=base[mode] if key in GROUPS else base[mode]["languages"]
            stats[key].update(details(subset))
    return base


def gates(scales):
    result={}
    for mode in MODES:
        final=scales[str(SIZES[-1])][mode]["languages"]
        tests={}
        for control in "aq":
            tests[control]={name:final[name]["rate"]["l"]<final[name]["rate"][control]
                            for name in DIFFICULT}
        trends={}
        for group in GROUPS:
            seq=[scales[str(n)][mode][group]["rate"]["l"] for n in SIZES]
            trends[group]=all(x>y for x,y in zip(seq,seq[1:]))
        result[mode]=dict(beats=tests,decreasing=trends)
    return result


def run(first,six,eight):
    history=checked(ROOT/"byte_local_report.json",HISTORY)
    _,data=read(first)
    samples=dict(first=data["test"],sixth=sixth(six),eighth=eighth(eight))
    require(len({str(r[0]) for sample in samples.values() for r in sample})==682,"separate sources")
    baselines={k:[content(r[4]) for r in v] for k,v in samples.items()}
    panels={k:{} for k in samples}
    tables={}
    gaps=[]
    for n in SIZES:
        parts=partition(data["train"],n)
        head,tables[str(n)]=train_cells(parts)
        for k,examples in samples.items():
            rows=[(*r[:4],score(r[4],head,a)) for r,a in zip(examples,baselines[k],strict=True)]
            gaps.extend(r[4]["gap"] for r in rows)
            obs=full(rows) if n==SIZES[-1] else paired(rows)
            for mode in MODES:
                for group in GROUPS:
                    if k!="eighth":
                        prior=history["by_size"][k][str(n)][mode][group]["rate"]
                        require(obs[mode][group]["rate"]["a"]==prior["a"],"fixed local losses")
            panels[k][str(n)]=obs
        print("per cell",n,file=sys.stderr,flush=True)
    draws=draw(head,sum(parts,[]))
    checks={k:gates(scales) for k,scales in panels.items()}
    strata=[s for res in checks.values() for s in res.values()]
    decision={"beats_"+c:all(all(s["beats"][c].values()) for s in strata) for c in "aq"}
    decision["primary"]=all(decision.values())
    decision["decreasing"]=all(all(s["decreasing"].values()) for s in strata)
    decision["draws"]=draws["decoded"]>=462 and draws["distinct_novel"]>=440
    return dict(history=HISTORY,eighth=EIGHTH,panels=panels,checks=checks,tables=tables,decision=decision,
                draws=draws,max_gap=max(gaps),observations=len(gaps),conditional_content_gain=0)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
