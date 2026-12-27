"""Classwise oracle with fixed per-order quota, model, legal permissions and full billing."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys
from .bridge import prepare
from .commit import pins,elapsed
from .family import GATES,extra_pins
from .family_report import tables,baselines
from .family_limits import MODES,COUNT,enumerate_all
from .judge import restore,Independently
from .native import native,executable,scored
from .orders import seed_for,draws,FRESH
from .routes import HERE,CASES,valid,encode


def verify_scope(answers,earlier,actual):
    for scope in ("bound","basic"):
        # Maxima always include the independent option of free silence.
        for m,original in enumerate(earlier[scope]):
            floor=0 if original[3] is None else max(0,original[3][1])
            for kind in MODES:
                free,paid=answers[kind][scope][m]
                current=max(0,free[1])
                valid(current>=floor and current>=max(0,paid[1]))
                if kind=="original":
                    valid(current==floor)
                floor=current
        # Every legal real gate with no actual harm gives a feasible lower witness
        # for the free table of the corresponding information tier.
        for group in actual:
            for gate,entry in zip(GATES,group,strict=True):
                code,_,harm,_,_,net=map(int,entry[:6])
                if harm or scope=="basic" and code%12>=4:
                    continue
                mode="original" if gate=="original" else "split" if gate in ("any","each") else "pooled"
                free,_=answers[mode][scope][int(COUNT[code//12])-1]
                valid(net<=max(0,free[1]))


def summarize(entries,baseline,scale):
    def avg(items):
        return str(F(sum(items),scale*len(items)))
    def compare(a,b):
        diff=[i-j for i,j in zip(a,b,strict=True)]
        return dict(mean=avg(diff),wins=sum(v>0 for v in diff),ties=sum(v==0 for v in diff),
                    losses=sum(v<0 for v in diff))
    details={}
    for mode in MODES:
        for scope in ("bound","basic"):
            for paid,name in enumerate(("free","paid")):
                three=[]
                fewer=[]
                ids=[]
                for trial in entries:
                    candidates=trial[mode][scope]
                    three.append(max(0,candidates[2][paid][1]))
                    ids.append(candidates[2][paid][0])
                    fewer.append(max(0,*(arm[paid][1] for arm in candidates[:2])))
                details[mode+"/"+scope+"/"+name]=dict(
                    mean=avg(three),positive=sum(v>0 for v in three),
                    against_original=compare(three,baseline[0]),against_enlarged=compare(three,baseline[1]),
                    against_fewer=compare(three,fewer),distinct_heads=len(set(ids)))
    return details


def run(repo,out):
    names=("fresh_actions.json","fresh_protected.json","family_actions.json","family_scores.json")
    files={name:(HERE/name).read_bytes() for name in names}
    sealed={k:sha256(v).hexdigest() for k,v in files.items()}
    prior,limited,lock,scored_panel=(json.loads(files[k]) for k in names)
    valid(lock["parent"]==sealed[names[0]] and lock["scripts"]==extra_pins())
    valid(prior["programs"]==pins() and scored_panel["prior"]==limited["scores"])
    seed=seed_for("fresh")
    valid(prior["seed"]==sha256(seed).hexdigest())
    actual=dict(tables())
    base={case:[row.tolist() for row in baselines(v)[:2]] for case,v in actual.items()}
    binary=out/"family_solver"
    executable(binary)
    all_cases={name:[] for name in CASES}
    checked=0
    for topic,archive in sorted(restore(repo).items()):
        n,records=prior["cases"][topic]
        valid(n==len(archive) and len(records)==FRESH)
        selected={k:c for k,c in CASES.items() if c[0]==topic}
        for j,((order,retry),notice) in enumerate(zip(draws(n,topic,"fresh",seed),records,strict=True)):
            valid(notice[:2]==[sha256(bytes(order)).hexdigest(),retry])
            blocks=[archive[i] for i in order]
            token,table=native(binary,blocks)
            valid(token==notice[2])
            stream=prepare(blocks)
            judge=Independently(blocks,stream,table,scored(blocks,table))
            proposals,count=enumerate_all(blocks,table,stream,judge,selected)
            checked+=count
            for name,answer in proposals.items():
                ref,previous=limited["details"][name][j]
                valid(base[name][0][j]==ref)
                verify_scope(answer,previous,actual[name][j])
                all_cases[name].append(answer)
            if j%8==7:
                print(topic,j+1,checked,flush=True)
    summary={k:summarize(v,base[k],CASES[k][4]) for k,v in all_cases.items()}
    return dict(sources=sealed,summary=summary,checked=checked,results=all_cases)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    dest=Path(sys.argv[2])
    data=run(Path(sys.argv[1]),dest)
    with (dest/"family_limits.json").open("xb") as f:
        f.write(encode(data))
    with (dest/"limits_runtime.json").open("xb") as f:
        f.write(encode(elapsed(start,cpu)))
