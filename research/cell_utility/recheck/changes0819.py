"""Compare nine tip changes. Reconcile published measurements without importing peer branches."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from .milestone19 import need

HERE = Path(__file__).parent
SUFFIX = (".md",".rs",".toml",".json",".py",".diff",".patch",".hia",".txt")


def run(repo):
    def git(*cmd):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*cmd])
    snapshots = json.loads((HERE/"changes0819_refs.json").read_bytes())
    summary = {}
    data = {}
    for k,(a,b) in snapshots.items():
        need(b.startswith(k))
        raw = git("diff-tree","-r","--no-renames",a,b)
        spans = Counter()
        digest = sha256()
        for rec in raw.splitlines():
            meta,path = rec.split(b"\t",1)
            end = meta.split()[3].decode()
            need(meta.split()[4] in (b"M",b"A"))
            spans["paths"] += 1
            spans["rust"] += int(path.endswith(b".rs"))
            if k in ("36b599a2","c3ffc5ac") or not path.decode().endswith(SUFFIX):
                continue
            content = git("cat-file","blob",end)
            spans["read"] += 1
            spans["bytes"] += len(content)
            digest.update(rec+b"\0"+sha256(content).digest())
            if path.endswith(b".json"):
                try:
                    data[k,path.decode()] = json.loads(content)
                    spans["json"] += 1
                except ValueError:
                    spans["nonstandard_json"] += 1
        summary[k] = dict(spans,tree_diff=sha256(raw).hexdigest(),selected_digest=digest.hexdigest())
    def get(k,suffix):
        item, = [x for (group,name),x in data.items() if k==group and name.endswith("/"+suffix)]
        return item
    controls = get("e83d0992","grow_score.json")
    live = get("e83d0992","host_live.json")
    billing = get("e83d0992","gather_counts.json")
    rate = get("7ead0e2c","cause_value_known.json")
    upper = get("7ead0e2c","cause_ceiling.json")
    transfer = get("0c1c06bf","final_transfer_v1.json")["comparison"]
    edit = get("f62df3da","natural400_direct_head_edit_20261225/first_actual_v1/science/RESULT.json")
    previous = get("0910df05","build_failed_v3/RESULT.json")
    generated = get("0910df05","materialization_v4/RESULT.json")
    need(not previous["passed"] and not previous["models_executed"])
    need(generated["complete"] and not generated["Cargo_calls"] and not generated["model_calls"])
    need(edit["passed"] and not edit["training_updates"] and not edit["real_data_reads"])
    x = edit["calls"]
    need(x["attempted"]==x["returned"]+x["raised"] and x["returned"]==x["retained"])
    need(all(sum(a["values"])==a["net"] for a in rate["results"]))
    need(all(a["benefit"]==0 for a in upper["rows"]))
    need(sum(x["upper"] for x in upper["rows"])==upper["total"]==rate["results"][0]["net"])
    need(all(abs(v["gain"]-sum(v["seeds"])/len(v["seeds"]))<1e-12 for v in transfer.values()))
    need(len(live["trials"])==8)
    for key,target in live["total"].items():
        need(sum(t[key] for t in live["trials"].values())==target)
    for mode,r in billing["summary"].items():
        rows = list(billing["details"][mode].values())
        need(len(rows)==56)
        for field in ("actions","before","bytes","changed","missing","q24_diff"):
            need(sum(t[field] for t in rows)==r[field])
        need(sum(r["stages"])==r["bytes"] and max(t["peak"] for t in rows)==r["peak"])
    return dict(changes=summary,capacity=growth(controls),host=live["total"],
                billing=billing["summary"],cause=dict(ceiling=upper["benefit"],checks=upper["checks"],
                      nets=[a["net"] for a in rate["results"]]),
                transfer={k:v["gain"] for k,v in transfer.items()},fixture_edits=x,
                real_data_reads_for_fixture=edit["real_data_reads"],failed_build=True,
                later_source_ready=True,reran_peer_code=False)


def growth(controls):
    folds = list(controls["folds"].values())
    need(len(folds)==8)
    mean = {}
    for key in folds[0]["scores"]:
        group = [r["scores"][key] for r in folds]
        mean[key] = {p:float(sum(F(s[p]["full"]) for s in group)/len(group)) for p in group[0]}
    wins = Counter()
    monotone = Counter()
    complete = 0
    for row in folds:
        r = row["scores"]["fixed_8"]
        now = {m:F(r["selected"]["full"])>F(r[m]["full"]) for m in row["wins"]}
        need(row["wins"]==now)
        wins.update(now)
        complete += all(now.values())
        for mode,n in (("fixed",4),("more",3)):
            curve = [F(row["scores"][mode+"_"+str(1<<k)]["selected"]["full"]) for k in range(n)]
            if mode=="more":
                curve.append(F(r["selected"]["full"]))
            monotone[mode] += all(x<=y for x,y in zip(curve,curve[1:]))
    need(monotone==controls["monotone"] and complete==controls["all_controls"])
    return dict(mean=mean,monotone=monotone,complete=complete,wins=wins)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
