"""Recalculate selected PERC, CTRL, and verification aggregates from 20 pinned objects."""
from collections import Counter
from hashlib import sha256
import json
from statistics import median
import subprocess

from room_data import check
from refresh_inventory import rebuild


def main():
    refs={k:s for line in rebuild(asof2045=True)[0].decode().splitlines()
          for s,k in [line.split("\t",1)]}
    pins={}
    def load(branch,path):
        name=refs["research/"+branch]+":"+path+".json"
        raw=subprocess.check_output(["git","--no-lazy-fetch","show",name])
        pins[name]=sha256(raw).hexdigest()
        return json.loads(raw)
    def hx(name):
        return load("hcsn-hx-encoder-20261224","tools/hcsn/hx_strip_20261224/"+name)
    def policy(name):
        return load("ndu-hcsn-factorial-20261224-ab77a",
                    "experiments/multimodal_output_portfolio/joint_feedback_20261224/"+name)

    checks=[]
    for folder in ("affine_f7_loop_caller_20261222/revision_04/actual_partial_v1",
                   "e96_reference_projection_20261222/grid_qualification_v1/actual"):
        data,report,index=[load("ndu-completion-control-20261219-ec2b",
             f"research/ndu_completion_20261219/{folder}/{k}") for k in ("H_STDOUT","ROOT_REVIEW","ZIP_INDEX")]
        items=index["files"]
        check(data["files"]==report["all_original_files"]==len({t["name"] for t in items})==len(items)
              and report["all_original_bytes"]==sum(t["bytes"] for t in items),"archive scope")
        if "affine" in folder:
            q=report["real_solver_calls"]
            m=report["terminal_memory_check"]
            check(not data["passed"] and not m["guard_bijection_complete"] and not report["sixth_query_started"]
                  and m["all_Store8_structurally_equal"] and m["machine_rows"]==m["reference_rows"]
                  and q["started"]==q["returned"]==q["sat"]+q["unsat"]+q["unknown"]
                  and data["bytes"]==report["all_original_bytes"],"failed correspondence")
            checks.append(dict(files=len(items),terminal_rows=m["machine_rows"]+m["reference_rows"],calls=q))
        else:
            check(data["complete"] and data["qualification_attempted"]==report["cases"]
                  ==report["intersect_calls"]+report["direct_Work_calls"]
                  ==report["normal_returns"]+report["specified_rejections"]
                  and data["qualification_returned"]==report["normal_returns"]
                  and data["output_bytes_returned"]==report["all_original_bytes"]
                  and not data["original_science_status_modified"],"conditional solver")
            checks.append(dict(files=len(items),returned=report["normal_returns"],
                               specified_rejections=report["specified_rejections"]))

    aggregate={i:Counter() for i in (8,12,16)}
    for v in ("A","V"):
        z=hx("compact_"+v)
        for row in z["rows"]:
            for level in row["levels"]:
                for t in level["tests"]:
                    check(0<=t["basic"]<=t["range"]<=t["contrast"]<=t["exact"],"margin order")
                    aggregate[level["bits"]].update({k:t[k] for k in ("basic","range","contrast","exact")})
    b=hx("rest_filter")
    check(0<b["ranges"]["integer_max"]<2**63 and b["count"]%b["steps"]==0,"reported numerical bounds")
    changes=Counter()
    pairs=[]
    right=0
    for seed in range(5):
        run=hx("roll_rest_"+str(seed))
        for k,v in run["runs"].items():
            pairs.extend(v["seconds"])
            right+=v["right"]
            for row in v["rows"]:
                check(v["right"]+row["gain"]-row["loss"]==row["right"]==sum(row["speaker"])
                      and row["gain"]+row["loss"]<=row["flips"],"classification arithmetic")
                changes[row["bits"]]+=row["flips"]
    check(len(pairs)==105 and changes[27]==0,"precision and trials")
    times=[median(x[j] for x in pairs)*1000 for j in range(2)]

    av=policy("av-results")["groups"]
    counts={k:[v["actors"],v["check"]["rows"]] for k,v in av.items()}
    guard=policy("guard-results")
    check(all(sum(c)==28 for c in guard["counts"].values()),"whole decisions")
    e=policy("endo-results")
    native=policy("endo-native")
    check(8*native["rows"]==native["calls"] and not native["mismatch"],"paths")
    primary=e["primary"]
    models=e["models"]
    for variant,levels in e["comparisons"].items():
        for level,c in levels.items():
            delta=models[primary][level]["ce"]-models[variant][level]["ce"]
            check(abs(delta-c["delta"])<2e-14 and c["win"]+c["loss"]<=7,"policy difference")
    deltas={k:e["comparisons"][k]["32"] for k in ("residual_forward_direct_action","phase_forward_balanced_zero")}
    fill=policy("fill-results")
    spent=policy("fill-trace")
    check(spent["settled"]==spent["training"]+spent["evaluation"] and spent["freeze"]==fill["freeze"]
          and 2*fill["native"]["nodes"]==fill["native"]["native"],"two-period account")
    check(len(pins)==20,"originals")
    print(json.dumps(dict(pins=pins,checks=checks,margins=aggregate,flips=changes,correct=right,
                          median_ms=times,ratios=times[1]/times[0],panel=counts,guard=len(guard["counts"]),
                          paths=native["rows"],payments=native["calls"],deltas=deltas,
                          settled=spent["settled"],swapped=spent["swapped_invalid"]),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
