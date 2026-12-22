"""Exact finite-DAG action-support ceilings, with independent policy witnesses."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import resource
import signal
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
COUNTS = defaultdict(int)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_pin(path):
    h, n = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for raw in iter(lambda: stream.read(1048576), b""):
            n += len(raw)
            h.update(raw)
    return {"bytes": n, "sha256": h.hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def checked(raw, identity):
    need(pin(raw) == identity, "bound input bytes")
    return raw


def deadline(signum, frame):
    raise TimeoutError("frozen 120-second ceiling")


def maximize(core, law, parent, support):
    """Tie order is first legal action; no neural realizability is presumed."""
    value, policy = [F(0)] * law["n"], bytearray(law["n"])
    for i in range(law["n"] - 1, -1, -1):
        allowed = sorted({parent[i]} | {a for a in support if law["masks"][i][a]})
        best_value, best_action = None, None
        for a in allowed:
            if a in core.TERMINAL:
                q = law["rewards"][i][a]
            else:
                q = core.bounded(sum((p * (value[j] - fee)
                                      for p, j, fee in law["edges"][i][a]), F(0)))
                COUNTS["maximization_edges"] += len(law["edges"][i][a])
            COUNTS["state_action_scores"] += 1
            if best_value is None or q > best_value:
                best_value, best_action = q, a
        value[i], policy[i] = best_value, best_action
        COUNTS["maximization_states"] += 1
    COUNTS["maximization_passes"] += 1
    witness, _, _, _ = core.evaluate_policy(law, policy, set())
    need(witness == value, "independent complete policy witness")
    COUNTS["independent_policy_witnesses"] += 1
    return value, bytes(policy)


def main():
    started_wall, started_cpu = time.monotonic(), time.process_time()
    sys.set_int_max_str_digits(50000)
    raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(raw)
    out = Path(protocol["output"])
    out.mkdir(parents=True, exist_ok=False)
    result = {"completed": False, "protocol": pin(raw), "new_Actor_calls": 0,
              "new_training": 0, "fresh_worlds": 0,
              "scope": protocol["scope"]}
    outputs = []
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(120)
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024 * 1024,) * 2)
    def save(name, data):
        with (out / name).open("xb") as stream:
            stream.write(data)
        outputs.append({"name": name, **pin(data)})
    try:
        for path, identity in protocol["inputs"].items():
            need(file_pin(path) == identity, "input pin: " + path)
        spec = importlib.util.spec_from_file_location("ceiling_value_core", protocol["core"])
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        index = json.loads(Path(protocol["index"]).read_bytes())["cases"]
        development = json.loads(Path(protocol["development"]).read_bytes())
        chosen = [row["ordinal"] for row in development if any(
            F(row["arms"]["lp_linf"]["laws"][law]["comparisons"]["r3"]["root_delta_exact"]) < 0
            for law in ("independent", "learned"))]
        need(chosen == protocol["fixed_ordinals"], "remaining development roots")
        families = protocol["families"]
        rows = []
        with zipfile.ZipFile(protocol["world_archive"]) as worlds, zipfile.ZipFile(protocol["e6_archive"]) as parents:
            for ordinal in chosen:
                c = index[ordinal]
                world = json.loads(gzip.decompress(checked(worlds.read(c["world_entry"]), c["world_pin"])))
                parent = checked(parents.read(c["e6_actions_entry"]), c["e6_actions_pin"])
                need(len(parent) == c["states"], "parent length")
                rp = c["r3_actions_pin"]
                r3 = checked(Path(protocol["resolved"][rp["sha256"]]).read_bytes(), rp)
                row = {"ordinal": ordinal, "case_id": c["case_id"], "states": c["states"], "laws": {}}
                for lawname in ("independent", "learned"):
                    law = core.parse_law(world["raw_laws"][lawname], world["states"], world["masks"])
                    ep = c["e6_values"][lawname]
                    ev = list(map(F, json.loads(gzip.decompress(checked(parents.read(ep["entry"]), ep["pin"])))['values_exact']))
                    rp = c["r3_values"][lawname]["pin"]
                    rv = list(map(F, json.loads(gzip.decompress(checked(Path(protocol["resolved"][rp["sha256"]]).read_bytes(), rp)))['values_exact']))
                    for label, policy, stored in (("e6", parent, ev), ("r3", r3, rv)):
                        actual, _, _, _ = core.evaluate_policy(law, policy, set())
                        need(actual == stored, "stored baseline value identity: " + label)
                        COUNTS["baseline_policy_identity_passes"] += 1
                    values, reports = {}, {}
                    for family, support in families.items():
                        upper, policy = maximize(core, law, parent, support)
                        need(all(v >= b for v, b in zip(upper, ev)), "contains parent policy")
                        delta = upper[0] - rv[0]
                        deficits = [i for i, (v, b) in enumerate(zip(upper, rv)) if v < b]
                        reports[family] = {"root_upper_exact": str(upper[0]), "root_upper_display": float(upper[0]),
                            "R3_root_exact": str(rv[0]), "ceiling_minus_R3_exact": str(delta),
                            "ceiling_minus_R3_display": float(delta), "excluded_for_R3_root_floor": delta < 0,
                            "excluded_for_R3_all_state_floor": bool(deficits), "R3_deficit_state_indices": deficits,
                            "relaxed_root_action": policy[0], "relaxed_changed_actions": sum(a != b for a, b in zip(policy, parent))}
                        values[family] = upper
                        save(str(ordinal) + "_" + lawname + "_" + family + ".json.gz", gzip.compress(encoded({
                            "values_exact": list(map(str, upper)), "relaxed_policy": list(policy),
                            "scope": "law-specific action-set oracle upper bound; not an executable learned candidate"}), mtime=0))
                    for lo, hi in protocol["nested_families"]:
                        need(all(a <= b for a, b in zip(values[lo], values[hi])), "nested action sets")
                        COUNTS["nested_all_state_checks"] += len(parent)
                    need(all(a >= b for a, b in zip(values["all_legal"], rv)), "full legal dominates R3")
                    row["laws"][lawname] = reports
                rows.append(row)
        result.update(completed=True, cases=rows, counts=dict(COUNTS), core_counts=dict(core.COUNTS),
            excluded_world_laws={f: {"root_floor": sum(r["laws"][l][f]["excluded_for_R3_root_floor"] for r in rows for l in r["laws"]),
                                    "all_state_floor": sum(r["laws"][l][f]["excluded_for_R3_all_state_floor"] for r in rows for l in r["laws"])} for f in families})
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
    result.update(cpu_seconds=time.process_time()-started_cpu, wall_seconds=time.monotonic()-started_wall,
                  max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save("OUTPUT_MANIFEST.json", encoded(outputs))
    data = encoded(result)
    save("RESULT.json", data)
    print(json.dumps({"completed": result["completed"], "result": pin(data), "path": str(out / "RESULT.json"),
                      "excluded_world_laws": result.get("excluded_world_laws"), "error": result.get("error"),
                      "cpu_seconds": result["cpu_seconds"], "wall_seconds": result["wall_seconds"]}))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
