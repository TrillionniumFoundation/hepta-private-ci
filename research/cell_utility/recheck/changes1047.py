"""Compare twelve tip changes. Reconcile published measurements without importing peer branches."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

import subprocess
from statistics import median
import sys

from .milestone19 import need

HERE = Path(__file__).parent
SUFFIX = (".md",".rs",".toml",".json",".py",".diff",".patch",".hia",".txt")


def run(repo,chain):
    def git(*cmd):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*cmd])
    snapshots = json.loads((HERE/"changes1047_refs.json").read_bytes())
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
            if k in ("b14e975d",) or not path.decode().endswith(SUFFIX):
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

    k = "24506352"
    base = "research/cell_routing_20261226/"
    head = snapshots[k][1]
    pinned = "43e334ae6c0b496b0ed9b8f181393a398e1dc893"
    obj = pinned+":qualification/cell-routing-20261226/replay.json"
    record = json.loads(subprocess.check_output(["git","--no-lazy-fetch","-C",str(chain),"show",obj]))
    for label,expected in record["verified_inputs"].items():
        need(sha256(git("show",head+":"+base+"results/"+label+".json")).hexdigest()==expected)
    need(record["status"]=="historical_simulation_only")
    reported = get(k,"results.json")
    aggregate = Counter()
    for domain in ("airline","retail"):
        folds = get(k,domain+".json")["folds"]
        for teacher,fold in folds.items():
            claim = reported[domain+"_"+teacher]
            def metric(rows):
                n = len(rows)
                return [sum(F(u,v) for u,v in col)/n for col in (
                    [(c+d,a+b) for a,b,c,d,_ in rows],
                    [(d,b) for a,b,c,d,_ in rows],
                    [(c,a) for a,b,c,d,_ in rows])]
            scores = {m:metric(rows) for m,rows in fold["held"].items()}
            need({m:list(map(str,z)) for m,z in scores.items()}==claim["new"])
            old = [sum(metric(z)[0] for z in fold["old"][i:i+3])/3 for i in (0,3)]
            need(list(map(str,old))==claim["old"])
            chosen = scores["chosen"]
            failed = [m for m in ("shared","all","uniform","single","reply") if chosen[0]<=scores[m][0]]
            failed += [m for i,m in enumerate(("tools","replies"),1) if chosen[i]<scores["shared"][i]]
            if old[0]<old[1]:
                failed.append("old")
            need(record["domains"][domain]["failure_reasons"][teacher]==failed)
            need(bool(claim["pass"])==bool(not failed))
            aggregate["passes"] += int(not failed)
            aggregate["folds"] += 1
            aggregate["positions"] += sum(a+b for a,b,*_ in fold["held"]["chosen"])
            for m in ("chosen","shared"):
                aggregate[m+"_false"] += sum(a-c for a,_,c,_,_ in fold["held"][m])
    need(record["positions"]==aggregate["positions"]==6299)
    swaps = {}
    transfer = get(k,"tele_results.json")
    for teacher,passed in transfer["passed"].items():
        gaps = {}
        for mode in ("workflow","ordinary"):
            rows = transfer[mode][teacher]
            for name,r in rows.items():
                x,y = (r["arms"][m] for m in ("shared","swap"))
                need(x["false_calls_sum"]==y["false_calls_sum"] and x["misses_sum"]==y["misses_sum"])
                need(y["tools_right_sum"]-x["tools_right_sum"]==r["newly_correct"]-r["newly_wrong"])
                need(x["rate"][2]==y["rate"][2])
            whole = rows["pooled"]
            for field in ("n","newly_correct","newly_wrong","swaps"):
                need(whole[field]==sum(r[field] for j,r in rows.items() if j!="pooled"))
            u,v = [whole["arms"][m] for m in ("shared","swap")]
            gaps[mode] = [F(b)-F(a) for a,b in zip(u["rate"],v["rate"],strict=True)]
        a,b,c = gaps["workflow"]
        need(passed==(a>0 and b>0 and c==0 and gaps["ordinary"][0]>=0))
        swaps[teacher] = dict(passed=passed,**{m:list(map(float,r)) for m,r in gaps.items()})
    timing = get(k,"times.json")
    checkpoints = get(k,"optimizers_lock.json")
    evaluation = get(k,"test.json")
    domains = {}
    for domain in ("airline","retail"):
        saved = checkpoints[domain]["methods"]
        target = saved["direct"]["dev"]["1"]
        r = timing[domain]
        info = {}
        for method,choice in saved.items():
            dev = {int(step):x for step,x in choice["dev"].items()}
            first = min(j for j,x in dev.items() if all(x[f]>=target[f] for f in ("new","old")))
            best = max(dev,key=lambda j:(dev[j]["old"]+dev[j]["new"],-j))
            need(first==choice["first_joint"] and best==choice["selected"])
            trials = r["replicates"][method]
            need(len(trials)==8)
            for clock in trials:
                need(clock["curve_ns"][str(first)]==clock["first_ns"])
                need(clock["curve_ns"][str(best)]==clock["selected_ns"])
            for field,val in r["medians"][method].items():
                need(median(t[field] for t in trials)==val)
            results = evaluation[domain][method]
            for row in [*results.values(),*dev.values()]:
                need(abs(row["old"]-(row["gpt"]+row["claude"])/2)<1e-14 and row["mini"]==row["new"])
            info[method] = dict(first=first,selected=best,first_ms=r["medians"][method]["first_ns"]/1e6,
                                full_dev_ms=r["medians"][method]["including_dev_ns"]/1e6,
                                external=results["selected"]["o4"],first_external=results["first_joint"]["o4"])
        info["direct_vs_head"] = info["head_adam"]["first_ms"]/info["direct"]["first_ms"]
        info["external_advantage_bp"] = info["full_bp"]["external"]-info["direct"]["external"]
        info["preparation_ms"] = r["data_and_features_ns"]/1e6
        info["direct_vs_head_including_features"] = ((info["preparation_ms"]+info["head_adam"]["first_ms"])/
                                                   (info["preparation_ms"]+info["direct"]["first_ms"]))
        domains[domain] = info
    return dict(summary=summary,private_tip=head,chain_tip=pinned,panel=aggregate,swaps=swaps,training=domains,
                raw_trajectories_retrained=False,real_beneficiaries=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
