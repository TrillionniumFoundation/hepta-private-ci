"""Check the two independent components, quantization arithmetic and staged overlay."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import cold
from overlay import OLD, stage
import meter

ORDER = "RTTRTRRT"


def verify(ok):
    if not ok:
        raise ValueError("check failed")


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def data(file):
    return json.loads(file.read_bytes())


def describe(runs, columns):
    verify("".join(r["arm"] for r in runs) == ORDER)
    result = {}
    for key in columns:
        verify(all(type(r[key]) is int and r[key] > 0 for r in runs))
        r = [v[key] for v in runs if v["arm"] == "R"]
        t = [v[key] for v in runs if v["arm"] == "T"]
        delta = [b - a for a, b in zip(r, t, strict=True)]
        result[key] = dict(R_mean=sum(r)/4, T_mean=sum(t)/4, T_minus_R=delta,
                           mean_saving=-sum(delta)/4)
    return result


def check_meter(work):
    """One new process and the real Linux live and reap counters. No synthetic receipts."""
    seq = [meter.snapshot()]
    seq.append(meter.snapshot())
    seq.append(meter.snapshot())
    phases = {}
    code = """import sys
for n in range(3):
    sum(i*i for i in range(18000))
    print("ok", flush=True)
    if sys.stdin.readline() != "next\\n":
        raise RuntimeError("protocol")
"""
    with subprocess.Popen([sys.executable, "-BS", "-c", code], text=True,
                          stdout=subprocess.PIPE, stdin=subprocess.PIPE, cwd=work) as p:
        for name in ("B", "B2", "C"):
            verify(p.stdout.readline().strip() == "ok")
            t = meter.time.process_time_ns()
            live = meter.cpu_ns(p.pid)
            phases[name] = [[live], meter.time.process_time_ns()-t]
            p.stdin.write("next\n")
            p.stdin.flush()
        verify(p.wait(timeout=30) == 0)
    seq.append(meter.snapshot())
    values = meter.measure(*seq, phases, 1, "R")
    verify(values["live_B_ns"] < values["live_B2_ns"] < values["live_C_ns"])
    rejected = []
    for label, test in (
        ("missing_C", lambda: meter.measure(*seq, dict(list(phases.items())[:2]), 1, "R")),
        ("wrong_count", lambda: meter.measure(*seq, phases, 2, "R")),
        ("false_builder", lambda: meter.measure(*seq, phases, 1, "T")),
        ("reordered", lambda: meter.measure(*seq, dict(phases, B=phases["C"]), 1, "R")),
        ("missing_reap", lambda: meter.measure(*seq[:3], seq[2], phases, 1, "R")),
        ("scale", lambda: meter.verify(dict(readings=seq, phases=phases, hz=100),
                                        1, "R", 0, 99, 0)),
    ):
        try:
            test()
        except ValueError:
            rejected.append(label)
        else:
            raise AssertionError(label)
    return rejected


def history(root, previous):
    sys.path.insert(0, str(previous))
    from history import audit, PREFIX, raw
    old = audit(root)
    clocks = [item for group in ("a", "b")
              for item in json.loads(raw(root, PREFIX + f"reg96_clocks_{group}.json"))]
    verify(len(clocks) == 8)
    marks = []
    totals = []
    for record, historic in zip(clocks, old["batches"], strict=True):
        verify(record["hz"] == 100 and len(record["groups"]) == 16)
        trajectory = [points[-1] for _, _, points in record["groups"]]
        verify(all(v[0] == "recovered" and len(v) == 5 for v in trajectory))
        marks.extend(trajectory)
        ticks = sum(sum(row[1:]) for row in trajectory)
        verify(historic["cpu_us"] - ticks*10000 == historic["residual_us"])
        totals.append(dict(arm=historic["variant"], residual_us=historic["residual_us"],
                           last_ticks=ticks, child_ticks=sum(sum(row[3:]) for row in trajectory)))
    verify(len(marks) == 128)
    subtotal = old["T_mean_if_remove_prepared_fixture_memory_us"]
    return dict(groups=totals, children_zero_ticks=sum(r[3:] == [0,0] for r in marks),
                ideal_rounddown_limit_us_exclusive=16*4*10000,
                ideal_budget_us=old["ideal_41_periods_us"], accounting_subtotal_us=subtotal,
                gap_at_subtotal_us=subtotal-old["ideal_41_periods_us"],
                cost_to_remove_without_changes_us=old["groups"]["T"]["means"]["cpu_us"]
                    -old["ideal_41_periods_us"])


def review(root, report, previous):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    c = data(report / "cold.json")
    verify(c["source"] == digest(cold.SOURCE) and c["manifest"] == digest(cold.CARGO))
    verify(c["changed_file_rejected"] == 2 and c["owner_runtime_checks"] == 2
           and not c["agentd"] and not c["qualification"] and c["serial"] and c["hz"] == 100)
    verify([(r["arm"], r["lane_reads"]) for r in c["pilots"]] == [("R", 2), ("T", 2)])
    verify(all(x["lane_reads"] == 16 and 0 <= x["zero_tick_children"] <= 16 for x in c["pairs"]))
    physical = describe(c["pairs"], ["child_us", "driver_ns", "elapsed_ns"])
    p = data(report / "profiles.json")
    verify(p["no_qualification"] and p["repetitions"] == 3 and p["fixture_threads"] == 200)
    profiles = {k:describe(p[k], ["cpu_ns", "elapsed_ns"])
                for k in ("fixture_16_lanes", "live_single_process")}
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        plan = stage(root, work / "trial", previous)
        subprocess.run([sys.executable, "-BS", "-c",
                        "import peer130, review130, prepare130, controller130, meter"],
                       cwd=work/"trial/package", check=True)
        rejected = check_meter(work)
    return dict(old_accounting=history(root, previous), cold_libtest=physical,
                cold_zero_ticks=sum(x["zero_tick_children"] for x in c["pairs"]),
                profile_measurement=profiles, clock_negatives=rejected, staged=plan,
                agentd_reg130_complete=False)


if __name__ == "__main__":
    print(json.dumps(review(Path(sys.argv[1]), Path(sys.argv[2]),
                            Path(sys.argv[3]) if len(sys.argv)>3 else OLD),
                     indent=2, sort_keys=True))
