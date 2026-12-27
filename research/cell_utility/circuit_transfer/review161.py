"""Check eight pinned aggregate readbacks, including interleaved worker timings."""
from fractions import Fraction as F
from pathlib import Path
import json
import sys
from scan_steps import material, check
from review155 import collective


def cells(m):
    src = m["cell_routing_20261226/span_cluster.json"]
    trans = collective({"cell_routing_20261226/collect_report.json":src})
    sdk = m["cell_routing_20261226/span_sdk.json"]["observations"]
    check(sdk=={str(k)+"_"+label:v["counts"][:3] for k,b in src["results"].items() for label,v in b.items()})
    check(len(sdk)==18 and sum(x[0] for x in sdk.values())==9216)
    w = m["recheck/wide_verified.json"]
    check(len(w["directed"])==8 and sum(w["directed"])==w["application_bytes"])
    check(w["stdin"]+w["stdout"]==w["total_io"] and w["action_sets"]==4*512*9 and w["all_match"])
    check(not w["settlement"] and not w["private_transfer_permitted"])
    return dict(stages=trans,with_bootstrap=w["bootstrap_dictionary_once"]+sum(w["directed"]),
                io=w["total_io"],sdk=list(map(sum,zip(*sdk.values(),strict=True))))


def sync(m):
    a = m["student_teacher_crosssync/audit.json"]
    check(a["writers"]==3 and a["jobs"]==2808 and len(a["stages"])==8)
    total = {}
    for k,v in a["bills"].items():
        check(len(v["per_cycle"])==8 and sum(v["per_cycle"])*a["jobs"]==v["total"])
        total[k] = v["total"]
    off = [r for r in a["stages"] if "withheld" in r]
    on = [r for r in a["stages"] if "queries" in r]
    check(len(off)==2 and len(on)==6 and all(r["unsafe_queries"]<=r["withheld"] for r in off))
    check({r["queries"] for r in on}=={r["withheld"] for r in off}=={3764592})
    return dict(bill=total,open=sum(r["queries"] for r in on),closed=sum(r["withheld"] for r in off),
                disagreement=sum(r["unsafe_queries"] for r in off))


def interface(m):
    r = m["evidence/coefficient_bridge_summary.json"]
    a = r["admission_counts"]
    check(sum(a.values())==r["cases"] and r["grid_points_per_case"]==17)
    check(r["exact_hjb_identity_comparisons"]==17*r["cases"])
    check(r["admitted_scaled_grid_comparisons"]==17*a["admitted"])
    counts = r["native_argmax_histogram"]
    check(set(counts)==set(map(str,range(17))) and min(counts.values())>0)
    check(sum(counts.values())==r["native_calls"]==a["admitted"]==r["native_matches_independent_direct_hjb_oracle"])
    check(r["cases"]-a["admitted"]==len(r["rejected_before_native_call"]) and not r["psd_projection_or_rounding_used"])
    q = m["qwen_counter/counter.json"]
    off = q["analysis"]["off"]["arms"]
    on = q["analysis"]["on"]["arms"]
    for budget in ("16","64","128"):
        for arm,t in q["first"].items():
            x,y = off[budget][arm],on[budget][arm]
            check(t["cached_start_agrees"]==x["stop"]==40 and t["top1"]==x["correct"])
            check(y["stop"]==y["exit_think"]==0 and y["tokens"]==40*int(budget))
    return dict(accepted=a,exact_grid=r["exact_hjb_identity_comparisons"],histogram=counts,
                off={k:d["correct"] for k,d in off["128"].items()},on_stop=0)


def transfer(m):
    g = m["v10b_transfer_guard/evidence.json"]
    o = m["v10b_single_checkpoints/observations.json"]
    check(g["inputs"]==o["fixture"] and not (g["blind"] or g["authority"] or g["release"]))
    z = g["panels"]["transfer"]
    check(z["files"]==sum(n for n,_ in z["cells"])==29)
    check(z["raw"]==z["broader"]["matched"] and z["run"]==z["broader"]["average_single"])
    raw,run = F(*z["raw"]),F(*z["run"])
    check(run-raw==F(*z["gain"])==sum(F(*x) for _,x in z["cells"]))
    trial = z["policies"][0]
    guard = F(*trial["value"])
    check(guard-raw==F(*trial["gain"]) and guard-run==F(*trial["avoided"])-F(*trial["missed"]))
    result = [raw,run,guard,F(*z["best_file"]),F(*z["broader"]["average_reference"])]
    return list(map(str,result))


def checkpoints(m):
    o = m["v10b_single_checkpoints/observations.json"]
    check(len(o["samples"])==60)
    result = {}
    for index,rule in enumerate(("fixed","variable")):
        costs = o["reference"][rule]["cost"]
        check(sum(r["accepted"] for r in costs)==1962 and len(costs)==5)
        times = []
        for turn in range(2):
            total = []
            for method in range(3):
                lane = method if turn==index else 5-method
                rows = o["samples"][30*turn+lane:30*(turn+1):6]
                for obs,c in zip(rows,costs,strict=True):
                    t = obs["counts"]
                    check(obs["elapsed"]>0 and obs["cpu_ns"]>0 and t["duplicates"]==c["duplicates"])
                    for k in ("accepted","progress_hits","switches","audit_receipts","audit_progress"):
                        check(t.get(k,0)==c[k])
                    check(t.get("migration_reads",0)==c["suffix" if method==2 else "full"])
                    check(t.get("migration_projections",0)==c["full" if method==0 else "switches"])
                total.append(sum(x["elapsed"] for x in rows))
            times.append(total)
        result[rule] = dict(elapsed_ns=times,reads=[sum(x[k] for x in costs) for k in ("full","suffix")])
    return result


def summary(m):
    return {f.__name__:f(m) for f in (cells,sync,interface,transfer,checkpoints)}


if __name__=="__main__":
    print(json.dumps(summary(material(Path(sys.argv[1]),"161")),sort_keys=True,separators=(",",":")))
