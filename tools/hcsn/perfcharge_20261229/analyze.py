"""Aggregate the redacted post-check. Every service result remains diagnostic."""
from itertools import pairwise
import json
from pathlib import Path
import re
import sys

import capture as cap
from capture import check
from envelope import extrema, Infeasible

MARKS = """preparing prepared start fixture attached decision label dispatched memory observed
start fixture attached decision start fixture attached decision B label dispatched memory observed
B2 label dispatched memory observed start fixture attached decision C label dispatched memory
observed closed recovered""".split()
BARRIERS = (18,23,32)
CATEGORIES = {
    **{name:(name,) for name in ("prepared","fixture","memory","decision","observed","recovered")},
    "three":("prepared","fixture","memory"),
}
TICK = 10_000_000
TARGET = 1_025_000_000


def natural(v):
    return type(v) is int and 0 <= v <= 10**15


def phase_envelope(clocks,live,mask):
    out = []
    inconsistent = []
    for i,(traj,sums) in enumerate(zip(clocks,zip(*live,strict=True),strict=True)):
        paths = list(zip(*traj,strict=True))[:2]
        try:
            out.append(extrema(paths,mask,BARRIERS,sums))
        except Infeasible:
            inconsistent.append(i)
    if inconsistent:
        return dict(incompatible_lane_numbers=inconsistent)
    lo,hi,lo_other,hi_other = map(sum,zip(*out,strict=True))
    return dict(parent_selected_min_ns=lo,parent_selected_max_ns=hi,
                parent_other_min_ns=lo_other,parent_other_max_ns=hi_other)


def stages(row):
    metrics = row["costs"]
    check(set(metrics)==set(cap.NUMBERS) and all(natural(x) for x in metrics.values()), "counter")
    n = metrics["lanes"]
    check(n==(2 if row["slot"]<2 else 16), "lane count")
    live = row["live_ns"]
    check(len(live)==3 and all(len(v)==n and all(natural(x) for x in v) for v in live), "live")
    check(all(list(col)==sorted(col) for col in zip(*live,strict=True)), "live order")
    l1,l2,l3 = [sum(v) for v in live]
    check((l1,l2,l3)==tuple(metrics[k] for k in ("live_B_ns","live_B2_ns","live_C_ns")), "aggregate")
    clocks = row["clocks"]
    check(len(clocks)==n and all(len(v)==len(MARKS)==39 for v in clocks), "trajectory")
    for t in clocks:
        check(all(len(frame)==4 and all(natural(v) for v in frame) for frame in t),"tick scale")
        check(all(list(x)==sorted(x) for x in zip(*t,strict=True)), "ticks")
    is_t = row["arm"]=="T"
    check((metrics["template_builder_us"]>0)==is_t and (metrics["builder_process_us"]>0)==is_t,
          "template identity")
    check(metrics["window_ns"]==metrics["to_B_ns"]+metrics["after_B_ns"]<=metrics["total_ns"],
          "wall time")
    check(metrics["actor_us"]==metrics["actor_pre_B_us"]+metrics["actor_post_B_us"], "cgroup")
    check(metrics["memory_peak"]<=2**31 and metrics["task_peak"]<=256
          and metrics["scorer_mem_peak"]<=2**31 and metrics["scorer_task_peak"]<=256,"caps")
    used,pre,post,wait,builder = [1000*metrics[k] for k in
        ("actor_us","actor_pre_B_us","actor_post_B_us","collected_lane_us","builder_process_us")]
    driver = metrics["driver_ns"]
    res = dict(worker_B_ns=l1, worker_B_to_B2_ns=l2-l1, worker_B2_to_C_ns=l3-l2,
               lane_reap_less_C_ns=wait-l3, driver_ns=driver, builder_process_ns=builder,
               cgroup_less_wait_driver_ns=used-wait-driver-builder,
               pre_B_less_workers_builder_ns=pre-l1-builder,
               post_B_less_remaining_wait_ns=post-(wait-l1),
               actor_less_ideal_ns=used-TARGET)
    check(sum(list(res.values())[:7])==used,"CPU conservation")
    per_mark = [sum(sum(t[k])-(sum(t[k-1]) if k else 0) for t in clocks)*TICK
                for k in range(len(MARKS))]
    check(sum(per_mark)==sum(sum(t[-1]) for t in clocks)*TICK, "tick identity")
    categories = {}
    for label,names in CATEGORIES.items():
        mask = [name in names for name in MARKS]
        band = phase_envelope(clocks,live,mask)
        band["raw_four_clock_ticks_ns"] = sum(x for x,b in zip(per_mark,mask,strict=True) if b)
        if "parent_selected_min_ns" in band:
            # No forced consistency across clock APIs. This is a separate,
            # conditional cap, allowing 4 us for two rounded getrusage sums.
            lo,hi = band["parent_selected_min_ns"], band["parent_selected_max_ns"]
            limit = wait+4000 - band["parent_other_min_ns"]
            band.update(parent_only_arithmetic_low_ns=used-hi, parent_only_arithmetic_high_ns=used-lo,
                        wait_relaxation_upper_ns=limit,
                        wait_consistent_necessary=lo<=limit)
        categories[label] = band
    return dict(slot=row["slot"], arm=row["arm"], counters=metrics, decomposition=res,
                bands=categories, clock_digest=cap.sha(cap.wire([clocks,live])),
                replay_digest=row["replay_sha"], mutation_rejections=row["mutations"],
                early_child_nonzero=sum(any(a+b for _,_,a,b in traj[:-1]) for traj in clocks),
                final_child_nonzero=sum(sum(t[-1][2:])>0 for t in clocks),
                last_four_clocks_ns=sum(per_mark))


def audit(data):
    check(data["qualification"] is False and data["mode"] in ("local","link"),"transport")
    check((data["driver"],data["trial"],data["protocol"],data["build"]["profile"])==
          (cap.DRIVER,cap.TRIAL,cap.PROTOCOL,cap.PROFILE),"identity")
    check(all(re.fullmatch("[a-f0-9]{64}",x) for x in [data["pin"],*data["build"].values()]),"digest")
    check(0<len(data["rows"])<=10, "length")
    trials = []
    for i,row in enumerate(data["rows"]):
        check(row["slot"]==i and row["arm"]==cap.ORDER[i] and row["mutations"]==23, "sequence")
        check(re.fullmatch("[a-f0-9]{64}",row["replay_sha"]),"receipt")
        trials.append(stages(row))
    output = dict(qualification=False, mode=data["mode"], input_digest=cap.sha(cap.wire(data)),
                  trial=data["trial"], protocol=data["protocol"], driver=data["driver"],
                  pin=data["pin"], build=data["build"], trials=trials)
    if len(trials)==10:
        z = trials[2:]
        delta = []
        keys = ["window_ns","to_B_ns","after_B_ns","actor_us","actor_pre_B_us",
                "actor_post_B_us","template_builder_us","collected_lane_us","driver_ns"]
        for j in range(0,8,2):
            r,t = sorted(z[j:j+2],key=lambda x:x["arm"])
            v = {k:t["counters"][k]-r["counters"][k] for k in keys}
            v.update({k:t["decomposition"][k]-r["decomposition"][k] for k in r["decomposition"]})
            delta.append(v)
        output["four_pairs"] = dict(T_minus_R=delta,
            worst_main_ns={arm:max(r["counters"]["window_ns"] for r in z if r["arm"]==arm)
                           for arm in "RT"})
    return output


if __name__ == "__main__":
    record = cap.unpack(Path(sys.argv[1]).read_bytes())
    print(json.dumps(audit(record),indent=2,sort_keys=True))
