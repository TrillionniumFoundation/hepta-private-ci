"""Fixed-prefix test of the three-expert update, including full-string likelihood."""
from math import fsum
from pathlib import Path
import sys

from byte_cell import PAIRS,choose,merge,train
from byte_decompose import PIN
from byte_mix import Head,evaluate,generate
from byte_trial import GROUPS,ROOT,SIZES,cells,groups,read
from massive_data import checked
from massive_panel import LANG,body,require

MODES=("all","clean")


def summary(rows,names=None):
    count=sum(r[4]["symbols"] for r in rows)
    names=names or tuple(rows[0][4]["bits"])
    rates={a:fsum(r[4]["bits"][a] for r in rows)/count for a in names}
    return dict(rows=len(rows),symbols=count,rate=rates)


def paired(results,columns=None,langs=False):
    answer={}
    for key in MODES:
        rows=results if key=="all" else [r for r in results if not r[3]]
        answer[key]={g:summary(batch,columns) for g,batch in groups(rows)}
        if langs:
            answer[key]["languages"]={name:summary([r for r in rows if r[1]==j],columns)
                                      for j,name in enumerate(LANG)}
    return answer


def measure(head,test,router=None):
    observed=[(*r[:4],evaluate(r[-1],head,router)) for r in test]
    return observed,max(item[4]["gap"] for item in observed)


def domains(data,names):
    held=[]
    results={}
    gaps=[]
    for i,name in enumerate(names):
        head=Head(train([r[4] for r in data["train"] if r[2]!=i]))
        rows,gap=measure(head,[r for r in data["test"] if r[2]==i])
        gaps.append(gap)
        held.extend(rows)
        results[name]=paired(rows,("mix","z","u"))
    require(len(held)==2320,"domains")
    return dict(overall=paired(held,langs=True),by_domain=results),max(gaps)


def gates(base,scales,route,hold):
    results={}
    for mode in MODES:
        parts={}
        for g in GROUPS:
            r=base[mode][g]["rate"]
            two=route["routed"][mode][g]["rate"]["mix"]
            fixed=route["fixed"][mode][g]["rate"]["mix"]
            curve=[scales[str(n)][mode][g]["rate"]["mix"] for n in SIZES]
            held=hold["overall"][mode][g]["rate"]
            by_domain=[v[mode][g]["rate"] for v in hold["by_domain"].values()]
            ok=sum(u["mix"]<=min(u["z"],u["u"]) for u in by_domain)
            parts[g]=dict(quality=r["mix"]<=r["raw"] and r["mix"]<r["u"],
                          routing=two<fixed and two<=r["mix"]+.05,
                          decreasing=all(a>b for a,b in zip(curve,curve[1:])),
                          held_count=ok,transfer=held["mix"]<min(held["u"],held["z"]) and ok>=14)
        results[mode]=dict(panels=parts,joint={k:all(p[k] for p in parts.values())
                            for k in ("quality","routing","decreasing","transfer")})
    return results


def run(path):
    base=checked(ROOT/"byte_report.json",PIN)
    names,data=read(path)
    sizes={}
    gaps=[]
    for n in SIZES:
        shards=cells(data["train"],n)
        head=Head(merge(shards))
        observed,gap=measure(head,data["test"])
        gaps.append(gap)
        sizes[str(n)]=paired(observed,("raw","mix"))
        for m in MODES:
            for g in GROUPS:
                ref=base["scales"][str(n)][m][g]["bits_per_symbol"]["full"]
                require(ref==sizes[str(n)][m][g]["rate"]["raw"],"anchor")
    all_four=paired(observed,langs=True)
    selected=tuple(base["fixed"])
    require(selected==(0,3),"fixed pair")
    tables={p:Head(merge([shards[j] for j in p])) for p in PAIRS}
    route={}
    for name,select in (("routed",lambda keys:tables[choose(shards,keys)]),
                        ("fixed",lambda keys:tables[selected])):
        rows,gap=measure(None,data["test"],select)
        gaps.append(gap)
        route[name]=paired(rows,("raw","mix"),True)
        for m in MODES:
            for g in GROUPS:
                require(base["routing"][m][g]["bits_per_symbol"][name]==route[name][m][g]["rate"]["raw"],
                        "routing identity")
    held,gap=domains(data,names)
    gaps.append(gap)
    for mode in MODES:
        for g in GROUPS:
            expect=base["domains"]["overall"][mode][g]["bits_per_symbol"]["full"]
            require(held["overall"][mode][g]["rate"]["raw"]==expect,"same leave-domain test")
    draws=generate(head,[r[4] for r in data["train"]])
    return dict(anchor=PIN,four=all_four,scales=sizes,route=route,domains=held,
                maximum_gap=max(gaps),strings=7*len(data["test"]),draws=draws,
                gates=gates(all_four,sizes,route,held))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
