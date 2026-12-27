"""Read all objects of the revised main, then recheck the posted E6 rational enclosures."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from dec26_audit import HERE,digest,inspect,require,tree

AREA = "research/wsp_continuation_20261226_29b5/"
PREVIOUS = "26eb2d635916be55600fdd1c47cc4d07d24e2805"
MID = "d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4"
PIN = "8308c4311be34fd59997d52ecc6ed3e7db662fb5"


def read(root,oid):
    return subprocess.check_output(["git","-C",root,"--no-lazy-fetch","cat-file","blob",oid])


def parent_of(root,sha):
    return subprocess.check_output(["git","-C",root,"--no-lazy-fetch","rev-parse",sha+"^"]).decode().strip()


def proof(raw):
    data,review = [json.loads(x) for x in raw]
    require(sha256(raw[0]).hexdigest()==review["empirical_source_sha256"])
    require(not data["production_eligible"] and data["pairs"]==128 and
            review["independent_paired_units"]==128 and review["pooled_worlds"]==256 and
            review["joint_gate_rows"]==18 and review["finite_sample_joint_passes"]==0)
    rows = {(v["cohort"],v["law"],v["label"]):v for v in data["rows"]}
    require(len(rows)==len(data["rows"])==18)
    answers = []
    comparisons = set()
    for r in data["differences"]:
        cohort,law,candidate,parent = [r[k] for k in ("cohort","law","candidate","parent")]
        a,b = [rows[cohort,law,name] for name in (candidate,parent)]
        require(not a["population_confidence_interval"] and not b["population_confidence_interval"])
        comparisons.add((cohort,law,candidate,parent))
        delta = {}
        for k in ("mean","risk","calls","J"):
            ab,cd = [list(map(F,row[k])) for row in (a,b)]
            if k in ("risk","calls"):
                ab,cd = cd,ab
            lo,hi = ab[0]-cd[1],ab[1]-cd[0]
            require(lo<=hi and [lo,hi]==list(map(F,r["improvement_intervals"][k])))
            delta[k] = (lo,hi)
        mean,risk,calls,value = [delta[k] for k in ("mean","risk","calls","J")]
        joint = all(v[0]>=0 for v in delta.values()) and value[0]>0
        require(joint==r["empirical_joint_pass"])
        pair = [mean[i]+risk[i]/4+calls[i]/100 for i in range(2)]
        require(pair[0]<=value[0]<=value[1]<=pair[1])
        before = [mean[i]+risk[i]/4 for i in range(2)]
        # At fixed risk coefficient, find the zero of gain as a function of call price.
        price = None
        if calls[0]>0:
            corners = [-v/c for v in before for c in calls]
            price = [min(corners),max(corners)]
            require(price[1]-price[0]<F(1,10**20))
        answers.append(dict(panel=cohort,law=law,child=candidate,parent=parent,
                            joint=joint,mean=float(mean[0]),risk_quarter=float(risk[0]/4),
                            calls_cent=float(calls[0]/100),net=float(value[0]),
                            before_charge=float(before[0]),zero_price=float(price[1]) if price else None))
    require(len(comparisons)==len(answers)==18 and sum(r["joint"] for r in answers)==2)
    bound = {}
    for law in ("learned","independent"):
        old = rows["pooled",law,"e6"]
        floors = {}
        for child in ("direct","adam"):
            new = rows["pooled",law,child]
            floor = F(old["mean"][0])-F(new["mean"][1])
            require(floor>0)
            floors[child] = floor
        bound[law] = {k:str(v) for k,v in floors.items()}
    return dict(checks=72,contributions=answers,mean_drop_floor=bound)


def main(root):
    prior = json.loads((HERE/"dec26_joint.json").read_bytes())["revisions"][-1]
    old,h = tree(root,PREVIOUS)
    require(prior["main"]==PREVIOUS and prior["manifest"]==h)
    extra = []
    revised = []
    before = PREVIOUS
    for rev in (MID,PIN):
        require(parent_of(root,rev)==before)
        new,seal = tree(root,rev)
        diff = {k.decode():[v[1].decode()] for k,v in new.items() if old.get(k)!=v}
        require(old.keys()<=new.keys() and all(k.startswith(AREA) for k in diff))
        revised.extend(k for k in diff if k.encode() in old)
        extra.append(dict(commit=rev,changed=inspect(root,diff),tree=seal))
        old,before = new,rev
    summary = inspect(root,{k.decode():[v[1].decode()] for k,v in new.items()},True)
    require(revised==[AREA+"README.zh.md"])
    initial,_ = tree(root,PREVIOUS)
    require(initial.items()<=new.items())
    delta = inspect(root,{k.decode():[v[1].decode()] for k,v in new.items() if k not in initial})
    require(summary["paths"]==20626 and summary["path_bytes"]==prior["all_main"]["path_bytes"]+
            delta["path_bytes"])
    payload = [read(root,new[(AREA+"holdout/"+n+".json").encode()][1]) for n in
               ("EMPIRICAL_POOLED_ENCLOSURES","INDEPENDENT_SUMMARY_REVIEW")]
    return dict(earlier=PREVIOUS,changes=extra,revised=revised,delta=delta,full=summary,manifest=seal,source=digest(Path(__file__)),
                rust=sum(k.endswith(b".rs") for k in new),
                hia=sum(k.endswith((b".hepta",b".hia")) for k in new),tested=proof(payload))


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2))
