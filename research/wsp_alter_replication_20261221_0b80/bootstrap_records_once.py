"""One descriptive paired cluster bootstrap of the frozen released checkpoints."""
import datetime
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "paired_bootstrap_once"
EVENT = "wsp0b80-alter-released-paired-bootstrap-once-v1"
SOURCE_SHA = "ce58beb20ac623e7665ca40d1430e9d795a533b270991e9c3b7a46bfec26323f"
COMPACT_SHA = "86bd7396506e6d22b3da6c6551b506a5fdb5d2505a52926d1246a9fdc10f5487"
AUDIT_SHA = "d5840730b91395ce5dcb8f35a0172a2f7fece967832d01ac1ad32caf15d67b5d"

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def pin_read(path, expected, cap):
    raw = path.read_bytes()
    need(len(raw) <= cap and hashlib.sha256(raw).hexdigest() == expected, "INPUT_PIN:" + str(path))
    return raw

def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= 1024 * 1024, "OUTPUT_LIMIT")
    with (OUT / name).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))}); os.nice(15)
    signal.alarm(30)
    start, cpu = time.monotonic(), time.process_time()
    protocol_raw = (ROOT / "BOOTSTRAP_PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_raw)
    need(protocol["source_sha256"] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "SOURCE_PIN")
    need(protocol["event"] == EVENT and protocol["B"] == 10000, "PROTOCOL")
    OUT.mkdir(mode=0o700)
    save("START.json", {"event": EVENT, "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(), "python": sys.version,
        "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0)})
    try:
        pin_read(ROOT / "upstream/wsp_eval/stats.py", SOURCE_SHA, 128 * 1024)
        audit = json.loads(pin_read(ROOT / "record_audit_result/RESULT.json", AUDIT_SHA, 128 * 1024))
        compressed = pin_read(ROOT / "record_audit_result/COMPACT_RECORDS.jsonl.gz", COMPACT_SHA, 2 * 1024 * 1024)
        raw = gzip.decompress(compressed)
        need(len(raw) == 8243223 and hashlib.sha256(raw).hexdigest() ==
            "4db179df498f0755bdf2e3f14540dccf7d65bc7b05b1164857c95d368a54f944", "RAW_IDENTITY")
        records = [json.loads(line) for line in raw.splitlines()]
        need(len(records) == 15000 and audit["status"] == "PASS", "RECORD_SCOPE")
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT / "upstream"))
        from wsp_eval import stats
        import numpy as np
        import scipy
        result = {"status": "PASS", "event": EVENT, "numpy": np.__version__, "scipy": scipy.__version__,
            "B": 10000, "levels": [0.95, 0.975], "metrics": {}, "record_count": len(records),
            "new_model_forwards": 0, "new_simulator_rollouts": 0, "new_gradient_steps": 0,
            "source_sha256": SOURCE_SHA, "bootstrap_task_draws": 0,
            "scope": "Post-publication descriptive intervals conditional on these fixed released models, six tasks and recorded rendering. Not training-seed or Agent-session sampling uncertainty; not simultaneous familywise inference."}
        for field in ("success", "strict"):
            idx = stats.EpisodeIndex(records, split="heldout", field=field)
            table = idx.table(idx.arms, ref="v044", require_complete=True)
            need(not table.unpaired and len(table.arms) == 25 and len(table.tasks) == 6, "EXACT_PAIRING")
            for arm in table.arms:
                for tier, n in (("new", 300), ("a", 100), ("b1", 50), ("b2", 50), ("c", 50), ("d", 50)):
                    need(table.n_paired(arm, tier) == n, "PAIR_COUNT")
            boot = stats.joint_bootstrap(table, EVENT, B=10000)
            result["bootstrap_task_draws"] += len(table.tasks)
            rows = []
            for row, compare in zip(audit["rows"], protocol["comparisons"]):
                need(row["row"] == compare["row"] and row["arms"] == compare["arms"], "COMPARISON_IDENTITY")
                reference = compare["reference_arms"]
                output = {"row": row["row"], "arms": row["arms"], "reference_arms": reference,
                    "absolute_rates_percent": row[field], "paired_differences": {}}
                for tier in ("new", "old", "d"):
                    def part(arm):
                        return boot.retention(arm) if tier == "old" else boot.tier(arm, tier)
                    a = [part(arm) for arm in row["arms"]]
                    b = [part(arm) for arm in reference]
                    point = float(np.mean([x[0] for x in a]) - np.mean([x[0] for x in b]))
                    reps = np.mean([x[1] for x in a], axis=0) - np.mean([x[1] for x in b], axis=0)
                    def direct_rate(arm):
                        groups = ("a", "b1", "b2", "c") if tier == "old" else (tier,)
                        return sum(audit["arms"][arm]["counts"][t][field] / audit["arms"][arm]["counts"][t]["n"]
                                   for t in groups) / len(groups)
                    direct = sum(direct_rate(arm) for arm in row["arms"]) / len(row["arms"]) - sum(
                        direct_rate(arm) for arm in reference) / len(reference)
                    need(math.isclose(point, direct, rel_tol=0, abs_tol=2e-15), "INDEPENDENT_POINT_CHECK")
                    estimate = stats.summarize(point, reps, levels=(0.95, 0.975)).to_dict()
                    need(estimate["n_valid"] == 10000, "BOOTSTRAP_NONFINITE")
                    output["paired_differences"][tier] = estimate
                rows.append(output)
            result["metrics"][field] = rows
        result["points_independently_checked"] = 84
    except BaseException as error:
        result = {"status": "FAILED", "event": EVENT, "error_type": type(error).__name__, "error": str(error)}
    result.update(cpu_seconds_before_result=time.process_time() - cpu, wall_seconds_before_result=time.monotonic() - start,
        max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    identity = save("RESULT.json", result)
    total = sum(p.stat().st_size for p in OUT.iterdir())
    need(total <= 1024 * 1024, "FINAL_ARTIFACT_LIMIT")
    print(json.dumps({"status": result["status"], "event": EVENT, "result": identity, "artifact_bytes": total,
        "cpu_seconds_post_fsync": time.process_time() - cpu, "wall_seconds_post_fsync": time.monotonic() - start,
        "error": result.get("error")}, sort_keys=True), flush=True)
    if result["status"] != "PASS":
        raise SystemExit(1)

if __name__ == "__main__":
    main()
