"""Check published aggregates and common-subset witnesses on the 17:39 UTC delta."""
from fractions import Fraction as F
from hashlib import sha256
from importlib.util import spec_from_file_location,module_from_spec
import json
from pathlib import Path
import sys
from .changes1115 import changes,need,git

HERE=Path(__file__).resolve().parent
PIN="fdf49a666f885b08b427961a081bbede9def0e8b17652c22db8e44da5cb7545f"


def program(folder):
    file=folder/"common_omission.py"
    need(sha256(file.read_bytes()).hexdigest()==PIN)
    spec=spec_from_file_location("common_omission",file)
    out=module_from_spec(spec)
    spec.loader.exec_module(out)
    return out


def price(doc,game,fn):
    rows=doc["counts"]
    need(len(rows)==128 and game["methods"]==doc["methods"])
    loss=[[sum(r[i][j] for r in rows) for j in range(3)] for i in range(5)]
    need(loss==game["loss"])
    # Verify primal and dual for the alternative order of quantifiers.
    D=[[[r[0][j]-r[i][j] for i in range(1,5)] for r in rows] for j in range(3)]
    margins=[]
    for k,sol in enumerate(game["robust_by_omissions"]):
        p=list(map(F,sol["mix"]))
        need(len(p)==4 and min(p)>=0 and sum(p)==1)
        worst=[]
        for matrix in D:
            gains=sorted(sum(a*b for a,b in zip(r,p)) for r in matrix)
            worst.append(sum(gains)-sum(max(0,g) for g in gains[len(rows)-k:]))
        value=min(worst)
        need(value==F(sol["margin"]))
        cost=[F(0)]*4
        weight=F(0)
        for atom in sol["dual"]:
            skip=set(atom["omitted"])
            need(len(skip)<=k and skip<=set(range(len(rows))))
            w=F(atom["weight"])
            need(w>=0)
            weight+=w
            for n,r in enumerate(D[atom["axis"]]):
                if n not in skip:
                    cost=[x+w*y for x,y in zip(cost,r)]
        need(weight==1 and max(cost)==value)
        margins.append(str(value))
    proof=fn(doc,6)
    need(proof["first_supported"]==6)
    witness=proof["steps"][-1]["witness"]
    missed=set(witness["removed"])
    # A smaller integer price than the constructor uses.
    charge=(332,100,1)
    diff=[sum(charge[j]*D[j][n][i] for j in range(3)
              for n in range(128) if n not in missed) for i in range(4)]
    need(max(diff)<0 and len(missed)==6)
    return dict(robust=margins,common=proof,charge=charge,comparison=diff)


def words(raw):
    out={}
    for mode,d in raw["report"].items():
        need(len(d["position"])==32)
        for i,name in enumerate(("subtract","propagate")):
            main=d["all"]["methods"][name]
            for key in ("flips","hold_flips","words"):
                need(main[key]["n"]==4096)
                need(sum(x[key][i] for x in d["position"].values())==main[key]["total"])
            need(main["words"]["positive"]<=main["words"]["total"])
            out[mode+"/"+name]=dict(words=main["words"]["total"],
                                       changed=main["words"]["positive"],
                                       flips=main["flips"]["total"],
                                       unseen=main["hold_flips"]["total"])
    return out


def names(doc):
    out={}
    for tag in ("first","second"):
        p=doc[tag]
        need(p["rows"]==2304)
        correct=0
        for part,v in p["candidate"].items():
            need(v["any_comment_change"]==0)
            for row in v["shifts"].values():
                need(list(map(sum,zip(*row["by_class"])))==row["all"])
            need(list(map(sum,zip(*(r["all"] for r in v["shifts"].values()))))==v["all"])
            correct+=v["all"][0]
        need(sum(a[0] for a in p["totals"]["coordinate"])==correct)
        out[tag]=dict(correct=correct,literal=sum(a[0] for a in p["totals"]["literal"]))
    return out


def delivery(doc):
    paths=list(doc["paths"].values())
    s=doc["summary"]
    need(s["paths"]==len(paths)==39)
    out={name:sum(r["accounting"][name] for r in paths)
         for name in paths[0]["accounting"]}
    out["bytes"]=sum(sum(r["bytes"]) for r in paths)
    for name in ("files","failed","cold_reused","words","choice_CPU_ns"):
        out[name]=sum(r[name] for r in paths)
    need(all(v==s[k] for k,v in out.items()))
    need(out["files"]==4*out["account"]==4*out["cold_reused"])
    return out

def drift(raw):
    service=raw["service"]
    def value(p):
        return float((F(p)-F(service["break_even"]))*F(service["slope"]))
    size=raw["runs"]*raw["horizon"]
    verified=0
    cases=[]
    for r in raw["simulation"]:
        a=value(r["base"])
        b=value(r["change"] or r["base"])
        need(abs(b-r["net_after"])<1e-13)
        base=b+(a-b)*r["stable"]/raw["horizon"]
        need(abs(base-r["comparison"]["always"])<1e-13)
        for key in ("first","scan"):
            for e in r["comparison"][key]:
                pre=e["active_batches"]-e["post_batches"]
                v=(pre*a+e["post_batches"]*b)/size
                need(abs(v-e["net"])<1e-13)
                need(e["post_batches"]*raw["block"]==e["post_requests"]*raw["runs"])
                verified+=1
        if r["stable"]*2==raw["horizon"]:
            cases.append(dict(p=r["change"],always=base,
                              scan=[e["net"] for e in r["comparison"]["scan"]]))
    return dict(repriced=verified,cases=cases)


def run(h,c,solver):
    refs=json.loads((HERE/"changes1739_refs.json").read_bytes())
    left,docs=changes(h,refs["hepta"],"feb69729")
    right,more=changes(c,refs["chain"],"e8cb6b5c")
    docs.update(more)
    def take(tag,end):
        item,=[v for (k,name),v in docs.items() if k==tag and name.endswith("/"+end)]
        return item
    m=take("02fe3ee4","edit_counts.json")
    g=take("25137272","edit_game.json")
    money=price(m,g,program(solver).certify)
    e=take("02fe3ee4","propagate_results.json")
    x=take("9216eef9","model_invariant_edit/measurements.json")
    cache=take("260f388b","cache_owner.json")
    need(len(cache["slots"])==cache["restarts"]==8)
    measured=dict(selected=sum(z["selected"] for z in cache["slots"]),
                  correct=cache["correct"],calls=sum(cache["calls"]),reads=sum(cache["reads"]))
    malformed="research/ndu_completion_20261219/pen_dynamic_portfolio_20261222/saved_training_v1/materialization_v1/SOURCE_MAP.json"
    broken=git(h,"show",refs["hepta"]["c39cfddb"][1]+":"+malformed)
    try:
        json.loads(broken)
    except json.JSONDecodeError as err:
        bad=dict(file=malformed,line=err.lineno,bytes=len(broken),sha256=sha256(broken).hexdigest())
    else:
        raise ValueError("changed source map")
    return dict(hepta=left,chain=right,invalid=bad,cache=measured,prices=money,
                propagate=words(e),retention=names(x),
                service=delivery(take("232c0ff6","delivery_v1.json")),
                drift=drift(take("03a8ca14","drift.json")))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
