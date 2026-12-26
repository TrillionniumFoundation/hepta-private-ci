"""Compare nine tip changes. Reconcile published measurements without importing peer branches."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from .milestone19 import need

HERE = Path(__file__).parent
SUFFIX = (".md",".rs",".toml",".json",".py",".diff",".patch",".hia",".txt")


def transport(tree,graph):
    results = tree["cases"]
    for key in ("actions","frames","wire_bytes","entries","q24_differences","action_differences"):
        need(sum(row[key] for row in results.values())==tree["summary"][key])
    for key in ("hottest","residual","drift"):
        need(max(row[key] for row in results.values())==tree["summary"][key])
    stats = {}
    for panel in ("old","shifted"):
        r = graph[panel]
        need(sum(r["observed_calls"])==r["calls"] and 0<=r["correct"]<=r["cases"])
        need(r["native_invocations"]==2*r["calls"]+r["cases"])
        need(r["net"]==10*r["correct"]-r["calls"])
        stats[panel]=r
    q = graph["qualification"]
    need(q["accepted"]+q["invalid"]==1<<16)
    return dict(jobs=len(results),summary=tree["summary"],panels=stats,word_checks=q)


def prune(native,gpu):
    need(native=={k:gpu[k] for k in native})
    need(sum(r[2] for r in native["rows"])==native["cases"])
    return dict(cases=native["cases"],summaries=len(native["rows"]),tables=native["tables"],
                digest=native["digest"],raw_device_runs=0)


def delivery(log):
    draws = Counter()
    for row in log["cases"].values():
        ordinary = row["ordinary"]
        need(sum(ordinary["draws"].values())==ordinary["requests"]==2714)
        need(not ordinary["bits"] and row["max_err"]==0)
        draws.update(ordinary["draws"])
    return dict(groups=len(log["cases"]),requests=sum(draws.values()),models=draws)


def speech(write,gradient):
    paired = []
    for r in gradient["rows"]:
        z, = [x for x in write["rows"] if x["target"]==r["target"] and x["seed"]==r["seed"]]
        need((z["n"],z["t"],z["bits"])==(64,16,None) and z["fits"]["slope"]["violations"]==0)
        need(len(z["fits"]["slope"]["rank"])==24 and min(z["fits"]["slope"]["rank"])==71)
        paired.append(dict(seed=z["seed"],target=r["target"],fit=r["seconds"]["fit"]["cpu"],
                           recover=z["seconds"]["recover"]["cpu"],slope=z["seconds"]["slope"]["cpu"],
                           optimizer_end=r["end"],reconstruction_rms=z["fits"]["slope"]["rms"]))
    return dict(writes=len(write["rows"]),matched=paired,same_metric_proved=False)


def run(repo):
    def git(*cmd):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*cmd])
    snapshots = json.loads((HERE/"changes0737_refs.json").read_bytes())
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
            if k in ("6676030d","0126cb31") or not path.decode().endswith(SUFFIX):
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
    failed = [get("ed647943",k+"/RESULT.json") for k in ("failed_actual_v1","build_failed_v2")]
    need(all(not x["passed"] and x["first_error"] for x in failed))
    sample = get("ed647943","DATA_RESULT.json")
    need(sample["passed"] and sample["work"]["complete"] and sample["first_error"] is None)
    static = get("2b19580b","first_actual_v1/RESULT.json")
    need(static["passed"] and not static["generalization_claim"])
    return dict(changes=summary,transport=transport(get("97c479a5","tree_wire.json"),
                                                   get("97c479a5","graph_native.json")),
                speech=speech(get("26cec04b","renewal_write.json"),get("26cec04b","renewal_lbfgs.json")),
                dispatch=delivery(get("fa34b3e2","rollout_N_v1.json")),
                shared=prune(get("43e6112c","prune_native.json"),get("43e6112c","prune_gpu.json")),
                prior_failures=len(failed),data_receipt=sample["work"],
                same_generator_static=static["final_same_generator_static_ce"]-static["baseline_ce"],
                new_independent_runs=0,adoptions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
