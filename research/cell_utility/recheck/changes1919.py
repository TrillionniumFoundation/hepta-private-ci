"""Rebuild coalition values, verify dual prices and compare independent bounds."""
from fractions import Fraction as F
from hashlib import sha256
from math import comb
from pathlib import Path
import json
import sys
from .changes1115 import changes,need

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"budget159/service/collect/unreliable"


def verify_value(v,entry):
    need(len(v)==32 and v[0]==0 and v==entry["values"] and v[31]==entry["full"])
    def has(s,i):
        return bool(s & (1<<i))
    shapley=[]
    for i in range(5):
        value=sum(F(v[s|1<<i]-v[s],5*comb(4,s.bit_count())) for s in range(32) if not has(s,i))
        shapley.append(value)
    need(shapley==list(map(F,entry["shapley"])) and sum(shapley)==v[31])
    opt=entry["optimum"]
    x=list(map(F,opt["allocation"]))
    need(len(x)==5 and min(x)>=0 and sum(x)==v[31])
    deficit=[a-sum(x[i] for i in range(5) if has(s,i)) for s,a in enumerate(v)]
    eps=max(deficit)
    need(eps>0 and eps==F(opt["epsilon"]))
    need([s for s,d in enumerate(deficit) if d==eps]==opt["tight"])
    weights={int(s):F(p) for s,p in opt["dual"].items()}
    need(min(weights.values())>=0 and sum(weights.values())==1 and set(weights)<=set(opt["tight"]))
    loads=[sum(p for s,p in weights.items() if has(s,i)) for i in range(5)]
    avg=sum(p*v[s] for s,p in weights.items())
    need(avg==F(opt["average"]) and max(loads)*v[31]+eps==avg)
    return str(eps)


def fusion(h,c):
    rows=h["rows"]
    need(len(rows)==63 and len(c["games"])==8)
    out={}
    for key,game in c["games"].items():
        method,metric=key.split("/")
        j=("exact","perfect").index(metric)
        ref=rows["1"][method][j]
        need(game["reference"]==ref)
        v=[rows[str(2*s+1)][method][j]-ref for s in range(32)]
        envelope=[max(v[t] for t in range(32) if t&s==t) for s in range(32)]
        out[key]=dict(gain=v[31],peak=envelope[31],forced=verify_value(v,game["forced"]),
                      optional=verify_value(envelope,game["optional"]))
    return out


def independent(overlap,record):
    prior={}
    for name,digest in record["inputs"].items():
        need(name in ("twenty","history","future"))
        data=(BASE/(name+".json")).read_bytes()
        need(sha256(data).hexdigest()==digest)
        prior[name]=json.loads(data)
    miss=F(overlap["beta"])
    need(miss==F(overlap["bound"])-F(31,1000) and miss>F(1,20))
    z={k:F(v) for k,v in record["bound"].items()}
    need(0<z["false_floor"]<=z["false_upper"]<F(1,1000))
    need(F(19,20)<z["power_lower"]<=z["power_upper"]<=1)
    s=prior["twenty"]["sufficient"]
    unit=prior["twenty"]["unit"]
    need(z["power_lower"]>F(s["power_lower"],unit))
    need(z["false_upper"]<F(s["false_upper"],unit))
    observed={}
    for row in record["audit"]:
        name=row["name"]
        h=prior["history"][name]
        f=prior["future"][name]["distinct"][str(row["choice"])]
        need(row["choice"]==h["arms"]["primary"] and row["stress"]==h["sensitivity"])
        need(h["meter"]["arrivals"]==row["arrivals"])
        need(row["rows"]==h["meter"]["attempts"]-h["meter"]["failed"])
        need(row["panel"]==f["panel"]["gain"] and row["realized"]==f["realized"]["gain"])
        observed[name]=sum(x["max_total"]<0 for x in h["members"])
        need(observed[name]==row["losing"])
    return dict(rank_miss=float(miss),old_miss=float(F(prior["twenty"]["necessary"]["miss"])),
                size=float(z["false_upper"]),power=float(z["power_lower"]),losing=observed)


def compare(old,new):
    need(old["scale"]==new["scale"]==10**32)
    rows={}
    for source in (old,new):
        z={(x["m"],x["r"]):x for x in source["rows"]}
        need(len(z)==len(source["rows"]))
        rows["old" if source is old else "new"]=z
    need(rows["old"].keys()==rows["new"].keys())
    for k,x in rows["new"].items():
        for v in ("miss","false"):
            need(x["base"][v]<=rows["old"][k]["base"][v])
    before=rows["old"][512,256]
    after=rows["new"][512,256]
    need(before["full"]["count"]==512*8192 and before["full"]["windows"]==4096)
    need(not before["base"]["sufficient"] and after["accepted"]["replaced"]==3)
    need(after["accepted"]["sufficient"] and not after["first_unproven"]["sufficient"])
    return dict(entries=len(rows["old"]),old=before["base"]["false"],**after["accepted"])


def delivery(cases,timing):
    need(cases["accepted"]+cases["denied"]==cases["cases"])
    output={}
    for phase in ("cold","fresh"):
        rr=[d[phase] for d in timing["runs"].values()]
        for r in rr:
            need(r["first"]["senders"]==r["repeat"]["senders"]==16)
            need(r["repeat"]["reused"]==16 and r["launch_to_data_ms"]<4000)
            need(r["charged_reads"]==(0 if phase=="cold" else 6))
        output[phase]=max(r["launch_to_data_ms"] for r in rr)
    return dict(cases=cases["cases"],max_ms=output)


def consumption(z):
    u=z["controlled_alternatives"]
    reads=u["local_readback"]
    candidates=u["alternatives"]
    subset=sorted(set(u["historical_gain"]) & set(u["retained_A"]))
    need(subset==u["both"] and len(candidates)==6)
    passed=sorted(k for k,v in candidates.items() if v["local_gate"])
    need(passed==u["local_gate_by_height"]["190"]==["joint"])
    a=z["continuous_and_mixed"]["history"]
    n=sum(bool(e["publication_heights"]) for e in a["events"])
    need(n==a["confirmed_releases"]==2 and a["blocks"]==318)
    p=z["independent_storage"]
    need(p["complete"]+p["held_unknown"]==p["cases"] and p["crosswalk_to_confirmed_model"] is None)
    need(p["complete"]*p["claims_per_complete"]==p["distinct_confirmation_keys"]==144)
    w=z["conditional_examples"]
    need(all(w[k] is None for k in ("observed_external_payment","observed_external_use",
            "observed_independent_gain","effective_updates_per_second")))
    return dict(passed=passed,retained_intersection=subset,received=reads["child_reads"],
                confirmed=n,external_use=None,external_payment=None,rate=None)


def run(h,c):
    refs=json.loads((HERE/"changes1919_refs.json").read_bytes())
    left,docs=changes(h,refs["hepta"],"21b2b30d")
    right,more=changes(c,refs["chain"],"96e46fd3")
    docs.update(more)
    def take(end):
        item,=[v for (k,name),v in docs.items() if name.endswith("/"+end+".json")]
        return item
    experiment=take("ACTUAL_SUMMARY")
    need(experiment["calls_returned"]==experiment["accepted"]+experiment["rejected"]==19)
    need(sum(x["checks"] for x in experiment["cases"])==110)
    need(sum(x["complete"] for x in experiment["cases"])==15)
    clocks=[]
    for tail in ("_local","_other"):
        x=take("fused"+tail)
        need(x["original"]==take("ranked"+tail)["meta"]["artifact"])
        other=take("fused_local")
        need(all(x[k]==other[k] for k in ("checked","digest","simulation","fresh")))
        times=x["timing"]["ns"]
        clocks.append([times["old"]/times["fused"],times["old_full"]/times["fused_full"],
                       times["vector"]/times["fused_full"]])
    z=take("london_compare")
    ref=z["fixed"]["M0"]
    differences={}
    for k,v in z["fixed"].items():
        need(v["reads"]==198646)
        differences[k]=[ref[j]-v[j] for j in ("loss","hits")]+[z["wins"][k]["group"]]
    return dict(hepta=left,chain=right,use=consumption(take("confirmed_service_accounting/results")),
                ndu=experiment["checks"],ratios=clocks,
                games=fusion(take("fusion_results"),take("fusion_value")),
                rank=independent(take("rank_overlap"),take("twenty_check")),
                dense=compare(take("dense"),take("saturation")),
                service=delivery(take("cases_v1"),take("timings_v1")),london=differences)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
