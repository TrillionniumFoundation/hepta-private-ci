"""Compare nine tip changes. Reconcile published measurements without importing peer branches."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from .milestone19 import need

HERE = Path(__file__).parent
SUFFIX = (".md",".rs",".toml",".json",".py",".diff",".patch",".hia",".txt")


def run(repo):
    def git(*cmd):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*cmd])
    snapshots = json.loads((HERE/"changes0900_refs.json").read_bytes())
    summary = {}
    data,hashes = {},{}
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
            if k in ("5f995823","cca7e89d") or not path.decode().endswith(SUFFIX):
                continue
            content = git("cat-file","blob",end)
            spans["read"] += 1
            spans["bytes"] += len(content)
            digest.update(rec+b"\0"+sha256(content).digest())
            if path.endswith(b".json"):
                try:
                    data[k,path.decode()] = json.loads(content)
                    hashes[k,path.decode()] = sha256(content).hexdigest()
                    spans["json"] += 1
                except ValueError:
                    spans["nonstandard_json"] += 1
        summary[k] = dict(spans,tree_diff=sha256(raw).hexdigest(),selected_digest=digest.hexdigest())
    def get(k,suffix):
        item, = [x for (group,name),x in data.items() if k==group and name.endswith("/"+suffix)]
        return item
    def verify(k,suffix,digest):
        need([x for (branch,name),x in hashes.items() if branch==k and name.endswith("/"+suffix)]==[digest])
    k = "e8265ff7"
    fleet = get(k,"fleet_receipts.json")
    verify(k,"fleet_score.json",fleet["model_checks"])
    scores = get(k,"fleet_score.json")
    need(not fleet["independent_owners"] and len(fleet["jobs"])==8)
    charges = {}
    for stage in ("leaf","root"):
        rows = [r for r in fleet["jobs"] if r["stage"]==stage]
        need(len(rows)==4 and all(x["code"]==0 and x["output_complete"] and
                                    x["terminal"]=="succeeded" for x in rows))
        charges[stage] = {f:sum(x[f] for x in rows) for f in ("bytes","script_bytes","cpu_ns")}
    cases = [row[key] for row in scores["cases"].values() for key in ("full","removed")]
    need(len(cases)==16)
    for key,count in scores["counts"].items():
        need(sum(x[key] for x in cases)==count)
    need(scores["counts"]["action_diff"]==scores["counts"]["q24_diff"]==0)
    thresholds = get(k,"curve_gates.json")
    curves = {}
    for m,h in thresholds["paths"].items():
        name = "curve_"+m+".json"
        verify(k,name,h)
        curves[m] = get(k,name)
    starts = {}
    for m,conditions in thresholds["thresholds"].items():
        starts[m] = {}
        for goal,expected in conditions.items():
            ref = curves["adam"][96] if goal=="adam96" else curves["direct"][int(goal[-1])]
            ok = [i for i,x in enumerate(curves[m]) if all(F(x[j])>=F(ref[j]) for j in ("old_full","new_full"))]
            stable = [i for i in ok if i+1 in ok and i+2 in ok]
            first = (ok or [None])[0]
            three = (stable or [None])[0]
            need(expected==dict(first=first,three=three,qualifying=ok))
            starts[m][goal] = [first,three]
    times = get(k,"curve_times.json")
    timings = {}
    for method,step in times["steps"]:
        label = method+"/"+str(step)
        need(all(len(block)==8 for block in times["repeats"]))
        timings[label] = [median(sum(fold[label][i] for fold in block.values())
                                 for block in times["repeats"]) for i in (0,1)]
    effects = get("53a9ec87","panel_effect_B.json")["groups"]
    checks = 0
    for v in effects.values():
        for x in v["paths"]:
            need(x["net"]==x["early"]+x["late"])
            checks += 1
    natural = get("e49795a6","natural400_direct_head_pilot_20261226/first_actual_v2/science/RESULT.json")
    need(natural["passed"] and not natural["accepted"] and natural["original_owner_retained_on_rejection"])
    return dict(summary=summary,reported_worker_charges=charges,recomputed_counts=scores["counts"],
                earliest_and_first_three=starts,median_wall_cpu_ns=timings,
                removal_rows=checks,natural_candidate_accepted=natural["accepted"],
                devices_rerun=False,independent_owners=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
