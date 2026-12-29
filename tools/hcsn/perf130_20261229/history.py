"""Offline, exact-byte replay against a checked out robust branch."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE / "pins.json").read_bytes())
PREFIX = "research/seven_cell_robust_credit/"
HELPER = "codex-rs/hepta-agentd/src/objective_empty_schema_tests.rs"
MODE = [0, 1, 1, 0, 1, 0, 0, 1]
DEADLINE_NS = 4_000_000_000
IDEAL_CPU_US = 41 * 25_000


def check(ok, why):
    if not ok:
        raise ValueError(why)


def raw(root, name):
    data = (root / name).read_bytes()
    check(sha256(data).hexdigest() == PINS["sha256"][name], name)
    return data


def copy_core(root, dest):
    manifest = json.loads(raw(root, PREFIX + "reg96_validate.json"))
    for name in [*manifest["files"], "delay_sites.json"]:
        (dest / name).write_bytes(raw(root, PREFIX + name))


def trace(root):
    # Use a fresh isolated directory. The upstream 15-program manifest hashes
    # every local .py, including any unrelated files accidentally placed there.
    verified = {}
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        copy_core(root, out)
        for stem in ("reg96_validate", "reg96_paired", "reg96_tickcheck"):
            if stem == "reg96_paired":
                for name in PINS["sha256"]:
                    if name.startswith(PREFIX + "reg96_"):
                        (out / Path(name).name).write_bytes(raw(root, name))
            expected = raw(root, PREFIX + stem + ".json")
            got = subprocess.check_output([sys.executable, "-BS", stem + ".py"], cwd=out)
            check(got == expected, stem)
            verified[stem] = sha256(got).hexdigest()
    return verified


def audit(root):
    verified = trace(root)
    data = json.loads(raw(root, PREFIX + "reg96_paired.json"))
    ticks = json.loads(raw(root, PREFIX + "reg96_tickcheck.json"))
    check(ticks["hz"] == 100, "tick rate")
    clocks = [q for side in ("a", "b")
              for q in json.loads(raw(root, PREFIX + "reg96_clocks_" + side + ".json"))]
    marks = [name for name, *_ in clocks[0]["groups"][0][2]]
    stages = {v: [0] * len(marks) for v in "RT"}
    totals = [0, 0, 0]
    batches = []
    for i, (r, tick, mode) in enumerate(zip(data["formal"], ticks["each"], MODE, strict=True)):
        check(r["variant"] == mode and r["count"] == 16 and r["ix"] == 8, "batch")
        check(r["cpu_us"] == tick["cgroup_us"] and len(set(r["refused"])) == 23, "proof")
        check(r["measured_ns"] == sum(r["parts_ns"]), "window")
        check(r["within"] == (r["measured_ns"] <= DEADLINE_NS), "deadline")
        sampled = clocks[i]["groups"]
        check(len(sampled) == r["count"], "all trajectories")
        for _, _, values in sampled:
            check([name for name, *_ in values] == marks, "stage order")
            previous = 0
            for j, (_, *state) in enumerate(values):
                stages["RT"[mode]][j] += (sum(state) - previous) * 10_000
                previous = sum(state)
            totals[2] += len(values)
        totals[0] += len(sampled)
        totals[1] += len(set(r["refused"]))
        cpu = tick["ticks"]
        prepared = cpu["prepared"] * 10_000
        post = r["cpu_us"] - prepared
        # This is accounting arithmetic, not a bound on another implementation.
        batches.append(dict(index=i, variant="RT"[mode], main_ns=r["measured_ns"],
                            first_B_relay_ns=r["stages"][1], cpu_us=r["cpu_us"],
                            prepared_ticks_us=prepared, without_prepared_us=post,
                            gap_without_prepared_us=post - IDEAL_CPU_US,
                            residual_us=tick["residual_us"], pass_4s=r["within"]))
    groups = {}
    for v in "RT":
        rows = [r for r in batches if r["variant"] == v]
        groups[v] = {
            "means": {k: sum(r[k] for r in rows) / 4 for k in rows[0]
                      if k not in ("index", "variant", "pass_4s")},
            "worst_main_ns": max(r["main_ns"] for r in rows),
            "within_4s": sum(r["pass_4s"] for r in rows),
            "first_B_within_4s": sum(r["first_B_relay_ns"] <= DEADLINE_NS for r in rows),
        }
    for k, v in enumerate("RT"):
        check(sum(stages[v]) == ticks["combined_ticks"][k]["workers"] * 10000, "ticks")
    stage_means = [dict(at=j, name=name, R_us=stages["R"][j] / 4, T_us=stages["T"][j] / 4)
                   for j, name in enumerate(marks)]
    m = groups["T"]["means"]
    counts = ticks["combined_ticks"][1]
    grouped = {k: counts[k] * 2500 for k in ("fixture", "memory", "decision", "observed",
                                             "prepared", "attached", "start", "recovered")}
    return {"source": PINS["commit"], "reg96_byte_matches": verified, "formal_lanes": totals[0],
            "formal_rejected_record_mutations": totals[1], "formal_counter_points": totals[2],
            "mean_worker_counter_intervals": stage_means,
            "pilots": 2, "groups": groups, "batches": batches, "ideal_41_periods_us": IDEAL_CPU_US,
            "T_mean_worker_components_us": grouped,
            "T_mean_if_remove_prepared_fixture_memory_us":
                m["without_prepared_us"] - grouped["fixture"] - grouped["memory"],
            "reg96_deadline_met": data["deadline_met"], "reg130_measured": False}


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1]).resolve()), indent=2, sort_keys=True))
