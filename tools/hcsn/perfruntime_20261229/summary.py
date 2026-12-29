"""Re-audit ten isolated runtime diagnostics. Does not start a process."""
from pathlib import Path
import json
import sys
from generate import check,sha

ORDER = "RTRTTRTRRT"
FIELDS = ("window_ns","to_B_ns","after_B_ns","actor_us","actor_pre_B_us",
          "actor_post_B_us","template_builder_us","builder_process_us","driver_ns",
          "collected_lane_us","memory_peak","task_peak","scorer_us","scorer_mem_peak",
          "scorer_task_peak","throttle_us","scorer_throttle_us")


def numeric(result, i):
    run = result["runtime"]
    check(run["qualification"] is False and result["arm"]==ORDER[i]
          and run["executor"]=={"R":"two","T":"current"}[ORDER[i]],"identity")
    check(run["template_per_batch"] and run["marker_count"]==(2 if i<2 else 16)*39,"size")
    check(len(set(result["refused"]))==23,"mutations")
    costs = {key:result[key] for key in FIELDS}
    parts = run["segment_ns"]
    groups = run["merged_parent_ns"]
    check(all(type(x) is int and x>=0 for x in [*costs.values(),*parts,*groups.values()]),"cost")
    check(len(parts)==39 and sum(parts)==sum(groups.values())==run["terminal_parent_ns"],"sum")
    check(costs["actor_us"]==costs["actor_pre_B_us"]+costs["actor_post_B_us"],"B")
    check(costs["window_ns"]==costs["to_B_ns"]+costs["after_B_ns"],"window")
    before = sum(parts[:19])
    after = sum(parts[19:])
    kept = 1000*costs["actor_us"]-sum(groups[x] for x in ("prepared","fixture","memory"))
    return dict(slot=i,arm=ORDER[i], merged_parent_ns=groups,
                parent_before_B_ns=before, parent_after_B_ns=after,
                cgroup_minus_three_parent_ns=kept,
                reap_minus_terminal_ns=run["recovered_gap_ns"],
                mutation_refusals=23, **costs)


def compare(rows):
    check(len(rows)==10 and "".join(r["arm"] for r in rows)==ORDER, "sequence")
    pairs = []
    for i in range(2,10,2):
        r,t = sorted(rows[i:i+2],key=lambda row:row["arm"])
        pair = {field:t[field]-r[field] for field in FIELDS}
        pair["merged_parent_ns"] = {k:t["merged_parent_ns"][k]-v
                                    for k,v in r["merged_parent_ns"].items()}
        pairs.append(pair)
    worst = {a:max(x["window_ns"] for x in rows[2:] if x["arm"]==a) for a in "RT"}
    return dict(trials=rows, T_minus_R=pairs, worst_ns=worst, qualification=False,
                expand_diagnostic_trial=all(r["actor_us"]<0 for r in pairs) and worst["T"]<=worst["R"])


def audit(generated, assembly, root, journal, pin):
    info = json.loads(assembly.read_bytes())
    driver = generated/"diagnostic.py"
    check(sha(driver.read_bytes())==info["files"]["diagnostic.py"],"driver")
    sys.path.insert(0,str(generated))
    import diagnostic
    check(Path(diagnostic.__file__).resolve()==driver,"import path")
    receipt = (root/"protocol/pin130.json").read_bytes()
    check(sha(receipt)==pin and json.loads(receipt)["revision"]==info["trial"], "tree")
    scripts = json.loads(receipt)["scripts"]
    check(sha(diagnostic.wire(scripts))==info["scripts_sha"],"script set")
    binary = diagnostic.load(root,pin)
    from review130 import examine
    seen = set()
    trials = []
    for i,arm in enumerate(ORDER):
        name = diagnostic.label("local",i)
        def raw(suffix):
            p = journal/f"{name}.{suffix}"
            check(p.resolve()==p and p.is_file(),"journal file")
            return p.read_bytes()
        identity = dict(pin=pin, mode=arm, program=binary, slot=i,
                        driver=info["files"]["diagnostic.py"],kind="local")
        check(diagnostic.wire(identity)==raw("intent"),"intent")
        ctl = json.loads(raw("relay"))
        check(ctl["label"]==name and ctl["ix"]==(6 if i<2 else 8)
              and ctl["variant"]=="RT".index(arm) and ctl["kind"]=="local"
              and ctl["driver"]==identity["driver"],"metadata")
        rec = examine(ctl,journal/"actor"/name,journal/"scorer"/name,pin,binary)
        value = dict(rec,pin=pin,driver=identity["driver"],qualification=False,
                     transport="local",diagnostic=True)
        check(diagnostic.wire(value)==raw("checked"),"replay")
        token = rec["runtime"]["template_id"]
        check(token not in seen,"template reuse")
        seen.add(token)
        trials.append(numeric(rec,i))
    return dict(compare(trials),pin=pin,trial=info["trial"])


if __name__=="__main__":
    g,a,r,j,p = sys.argv[1:]
    print(json.dumps(audit(*(Path(x).resolve() for x in (g,a,r,j)),p),indent=2,sort_keys=True))
