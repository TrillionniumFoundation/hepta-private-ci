"""Verify stream identity, deletion records, posteriors and all four methods."""
import json
from collections import Counter
from math import log,isfinite,fsum

from chapter_replication import HERE,SEEDS,digest,check
from heads_check import FILES,read,WEIGHTS,ALL,REFS,audit as prior
from confirm_panel import PLAN
from confirm_predict import PANEL,TRAIN,EXPERTS
from byte_prior import METHODS

PAIRS = "838ea47c943d887bd7afe4ab9247de12e8be3aa0f2ae9c74e3af6f8741d43ec0"


def bucket(rows):
    out = dict(cells=len(rows),refs=Counter(REFS[z[2]] for k,r,z in rows),
            minimum=min([z[4],k] for k,r,z in rows),
            vs_u=sum(z[6]>0 for k,r,z in rows),robust_u=sum(z[7]>0 for k,r,z in rows),
            robust=sum(z[4]>0 for k,r,z in rows),
            score_wins=[sum(z[-i] for k,r,z in rows) for i in (3,2,1)],
            cases_majority=sum(z[-3]>z[-1] for k,r,z in rows),
            max_regret=max(r["bound"][1] for k,r,z in rows),
            marginal_error=max(r["bound"][2] for k,r,z in rows))
    for i,m in enumerate(METHODS):
        out[m] = dict(count=sum(r["wins"][i] for k,r,z in rows),
                gap=fsum(min(r["per"][4:])-r["per"][i] for k,r,z in rows)/len(rows),
                micro=fsum(r["targets"]*r["per"][i] for k,r,z in rows)/
                      sum(r["targets"] for k,r,z in rows))
    return out


def audit():
    older = prior()
    p = read("byte_pairs.json",PAIRS)
    info = read("confirm_panel.json",PANEL)
    ids = info["selection"]
    keys = info["locales"]
    last = set(keys)
    check(p["source"]==digest(HERE/"byte_pairs.py") and info["plan"]==PLAN and
          info["source"]==digest(HERE/"confirm_panel.py") and len(keys)==len(last)==51 and
          ids["n"]==2048<=ids["candidates"] and
          ids["all"]==sum(ids[k] for k in ("prior","text","short","candidates")),"panel")
    units = {(x["seed"],x["tag"]):x for x in p["units"]}
    check(len(units)==len(p["units"])==8,"units")
    data = {}
    for s in SEEDS:
        name = "route_"+str(s)+".json"
        base = read(name,FILES[name])
        for tag in ("additional","existing"):
            info2 = units[s,tag]
            result = read(tag+"_"+str(s)+".json",info2["file"])
            check(result["kind"]==tag and result["seed"]==s and result["plan"]==PLAN and
                  result["models"]==WEIGHTS and result["methods"]==list(METHODS) and
                  result["refs"]==list(REFS) and result["elapsed"]>0 and
                  not result["production"] and not result["settlement"],"identity")
            for k,h in result["scripts"].items():
                check(digest(HERE/k)==h,"script")
            new = tag=="additional"
            if new:
                packet = read("confirm_"+str(s)+".json", result["receipt"])
                check(packet["seed"]==s and packet["script"]==digest(HERE/"confirm_predict.py")
                      and packet["panel"]==PANEL and packet["plan"]==PLAN and
                      packet["train"]==TRAIN and packet["experts"]==list(EXPERTS),"inputs")
                sources = packet["rows"]
                check([r["key"] for r in sources]==keys,"locales")
            else:
                check(result["receipt"]==FILES["heads_"+str(s)+".json"],"old")
                sources = base["rows"]
            check(len(info2["cells"])==len(sources),"coverage")
            for x,y in zip(result["rows"],sources,strict=True):
                k = x["key"]
                z = info2["cells"][k]
                v = x["per"]
                check(k==y["key"] and x["targets"]==y["targets"]==z[1] and
                      len(v)==8 and all(isfinite(a) and a>0 for a in v) and
                      x["wins"]==[a<min(v[4:]) for a in v[:4]],"loss")
                if new:
                    check(x["source"]==y["values"] and y["targets"]==info["groups"][k]["targets"]
                          and y["seed"]==s and y["panel"]==PANEL and len(y["ns"])==5 and
                          min(y["ns"])>0 and y["script"]==packet["script"] and z[0]==2048,"new")
                else:
                    check(z[0]==y["sequences"] and x["source"]==y["source"] and
                          max(abs(a-b) for a,b in zip(v[4:],y["ref"],strict=True))<1.e-10 and
                          abs(v[3]-y["losses"][2][0])<1.e-10,"repeat")
                check(x["bound"][1]<=log(9)+2.e-7 and x["bound"][2]<2.e-7 and
                      z[2]==v[4:].index(min(v[4:])) and abs(z[3]-min(v[4:])+v[0])<1.e-10 and
                      abs(z[6]-v[2]+v[0])<1.e-10 and z[4]<=z[3]+1.e-10 and
                      z[5]>=z[3]-1.e-10 and z[7]<=z[6]+1.e-10 and z[8]>=z[6]-1.e-10 and
                      sum(z[-3:])==z[0] and min(z[-3:])>=0,"paired")
                check((s,tag,k) not in data,"unique")
                data[s,tag,k] = ([s,k],x,z)
    groups = {}
    for old in (True,False):
        for part in ("languages","reset","carry","additional"):
            tag = "additional" if part=="additional" else "existing"
            rows = [v for (s,t,k),v in data.items() if (s==2931)==old and t==tag and
                    (part=="additional" or (part=="languages" and k.startswith("test_")) or k==part)]
            check(len(rows)==(1 if old else 3)*(51 if part in ("languages","additional") else 1),
                  "groups")
            groups[("original_" if old else "new_")+part] = bucket(rows)
    targets = sum(g["targets"] for g in info["groups"].values())
    check(p["joint"][:2]==[ids["n"],3*targets] and sum(p["joint"][-3:])==ids["n"],"joint")
    return dict(plan=PLAN,pairs=PAIRS,panel=PANEL,groups=groups,prior_cases=older["cases"],
           cells=len(data),targets=targets,duplicates=sum(x["duplicates"] for x in info["groups"].values()),
           joint=p["joint"],settlement=False,production=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
