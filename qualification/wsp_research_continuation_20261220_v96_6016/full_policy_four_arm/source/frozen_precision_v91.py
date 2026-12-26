"""One fixed development-only storage-rounding diagnostic; never fits a model.

Uses the original Actor and complete PMF implementation, pinned before import.
RN32 parameters are read by the original F64 Actor, not a native F32 engine.
"""
import os

THREAD_KEYS = (
    "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS",
)
for key in THREAD_KEYS:
    os.environ[key] = "1"

import copy
import gzip
import hashlib
import importlib.metadata
import importlib.util
import json
import resource
import signal
import stat
import struct
import sys
import time
import traceback
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

START, CPU = time.monotonic(), time.process_time()
MIB = 1024 ** 2
OUT = None
READS, OUTPUTS = {}, {}
COUNTS = Counter()
LAYOUT = (("w1", (48, 85)), ("b1", (48,)), ("w2", (4, 48)), ("b2", (4,)))
NAMES = ("target012_original_f64", "target012_q147_RN32_read_f64", "target012_network4324_RN32_read_f64")


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def token(st):
    return tuple(getattr(st, k) for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))


def read(path, expected):
    path = Path(path)
    need(path.is_absolute(), "absolute input")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 4 * MIB,
         "bounded unique regular input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        need(token(os.fstat(stream.fileno())) == token(before), "opened input identity")
        raw = stream.read(4 * MIB + 1)
    need(token(path.lstat()) == token(before), "input changed during read")
    need(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "input SHA: " + str(path))
    entry = {**pin(raw), "stat_token": list(token(before))}
    need(str(path) not in READS or READS[str(path)] == entry, "input changed between reads")
    READS[str(path)] = entry
    COUNTS["input_read_calls"] += 1
    COUNTS["input_bytes_hashed"] += len(raw)
    return raw


def load(path, expected):
    raw = read(path, expected)
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
        need(len(raw) <= 8 * MIB, "decompressed input bound")
    return json.loads(raw)


def save(name, value, binary=False):
    relative = Path(name)
    need(not relative.is_absolute() and ".." not in relative.parts, "relative output")
    raw = value if binary else encoded(value)
    if name.endswith(".gz") and not raw.startswith(b"\x1f\x8b"):
        raw = gzip.compress(raw, mtime=0)
    need(len(raw) <= 4 * MIB, "single output bound")
    need(sum(p["bytes"] for p in OUTPUTS.values()) + len(raw) <= 16 * MIB, "aggregate prewrite bound")
    target = OUT / relative
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    OUTPUTS[name] = pin(raw)
    return {"file": name, **OUTPUTS[name]}


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def limits():
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (180, 181))
    resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * MIB, 4 * MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

    def expired(*unused):
        raise TimeoutError("fixed 240-second wall budget")

    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(240)


def check():
    need(time.monotonic() - START < 240, "wall budget")
    need(COUNTS["actual_full_Actor_predict_calls"] <= 230952, "Actor count")
    need(COUNTS["new_complete_PMFs"] <= 708, "PMF count")


def RN32(x):
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def network_values(model, np):
    need(set(model["network"]) == {name for name, _ in LAYOUT}, "exact network fields")
    rows = []
    for name, shape in LAYOUT:
        a = np.asarray(model["network"][name], dtype="<f8")
        need(a.shape == shape and np.isfinite(a).all(), "network shape and finiteness")
        rows.extend((name, i, float(x)) for i, x in enumerate(a.flat))
    need(len(rows) == 4324, "full network extent")
    return rows


def make_models(original, np):
    models = {name: copy.deepcopy(original) for name in NAMES}
    rows = network_values(original, np)
    q_indices = {(name, i) for name, i, x in rows if (name == "w2" and i < 144) or (name == "b2" and i < 3)}
    need(len(q_indices) == 147, "Q support")
    records = {}
    for name in NAMES:
        model = models[name]
        edits = []
        for field, shape in LAYOUT:
            old = np.asarray(original["network"][field], dtype="<f8")
            values = []
            for i, x in enumerate(old.flat):
                active = name == NAMES[2] or (name == NAMES[1] and (field, i) in q_indices)
                y = RN32(x) if active else float(x)
                need(y == y and abs(y) != float("inf"), "finite rounded value")
                values.append(y)
                before, after = struct.pack("<d", float(x)), struct.pack("<d", y)
                if before != after:
                    edits.append({"field": field, "flat_index": i, "before_f64le": before.hex(),
                                  "after_f64le": after.hex(), "after_f32le": struct.pack("<f", y).hex()})
            model["network"][field] = np.asarray(values, dtype="<f8").reshape(shape).tolist()
        need({k: v for k, v in model.items() if k != "network"} ==
             {k: v for k, v in original.items() if k != "network"}, "analytic core and metadata unchanged")
        inverse = copy.deepcopy(model)
        for edit in edits:
            field = edit["field"]
            array = np.asarray(inverse["network"][field], dtype="<f8")
            array.flat[edit["flat_index"]] = struct.unpack("<d", bytes.fromhex(edit["before_f64le"]))[0]
            inverse["network"][field] = array.tolist()
        need(encoded(inverse) == encoded(original), "complete canonical inverse")
        if name == NAMES[1]:
            need(all((e["field"], e["flat_index"]) in q_indices for e in edits), "protected body and belief")
        vals = network_values(model, np)
        all64 = b"".join(struct.pack("<d", x) for _, _, x in vals)
        all32 = b"".join(struct.pack("<f", x) for _, _, x in vals)
        records[name] = {"model": save("checkpoints/" + name + ".json.gz", model),
            "network_f64": save("checkpoints/" + name + ".f64le", all64, True),
            "network_f32_projection": save("checkpoints/" + name + ".f32le", all32, True),
            "changed_parameter_count": len(edits),
            "edits_and_inverse": save("checkpoints/" + name + "_edits.json.gz", edits),
            "inverse_canonical_equals_original": True,
            "all_non_network_fields_unchanged": True,
            "protected_body_and_belief_unchanged": name != NAMES[2]}
    need(records[NAMES[0]]["changed_parameter_count"] == 0, "unchanged baseline")
    return models, records


def summary_pmf(value, core):
    pmf = {F(a["payoff"]): F(a["mass"]) for a in value["pmf"]}
    need(len(pmf) == len(value["pmf"]) and sum(pmf.values(), F(0)) == 1, "unique unit original PMF")
    need(all(p >= 0 and -3 <= r <= 1 for r, p in pmf.items()), "payoff support and mass")
    need(sum((r * p for r, p in pmf.items()), F(0)) == F(value["value"]), "original PMF mean")
    need(core.cvar_loss(pmf, F(95, 100)) == F(value["cvar95"]), "original PMF CVaR")
    need(1 <= F(value["calls"]) <= 7, "original calls bound")
    return {k: value[k] for k in ("value", "calls", "cvar95", "pmf")}


def scalar(x):
    return {"exact": str(x), "display": float(x)}


def mean_bounds(values):
    scale, n = 10 ** 18, len(values)
    lo = sum(x.numerator * scale // x.denominator for x in values)
    hi = sum(-((-x.numerator * scale) // x.denominator) for x in values)
    return {"lower_exact": str(F(lo, scale * n)), "upper_exact": str(F(hi, scale * n)),
            "display": sum(map(float, values)) / n}


def pooled_tail(mixture):
    # Original qp_statistics_v1.py aggregation: each world is bounded, while
    # the exact uniform177 mixture may have larger combined denominators.
    remaining, loss = F(1, 20), F(0)
    for reward, mass in sorted(mixture.items()):
        take = min(remaining, mass)
        loss -= reward * take
        remaining -= take
        if not remaining:
            return loss * 20
    raise ArithmeticError("incomplete pooled PMF")


def describe(rows, core):
    answer = {}
    for law in ("learned", "independent"):
        values, exact, pools = {}, {}, {}
        for name in ("e6", *NAMES):
            vals = [r["laws"][law][name] for r in rows]
            mixture = defaultdict(F)
            for v in vals:
                for atom in v["pmf"]:
                    mixture[F(atom["payoff"])] += F(atom["mass"]) / 177
            need(sum(mixture.values(), F(0)) == 1, "pooled unit mass")
            values[name] = vals
            pools[name] = pooled_tail(mixture)
            exact[name] = {key: sum((F(v[key]) for v in vals), F(0)) / 177 for key in ("value", "calls")}
        result = {}
        for name, vals in values.items():
            comparisons = {}
            for base in ("e6", NAMES[0]):
                differences = {key: [F(v[key]) - F(b[key]) for v, b in zip(vals, values[base])]
                               for key in ("value", "calls", "cvar95")}
                comparisons[base] = {
                    "mean_delta": scalar(exact[name]["value"] - exact[base]["value"]),
                    "calls_delta": scalar(exact[name]["calls"] - exact[base]["calls"]),
                    "pooled_CVaR95_loss_delta": scalar(pools[name] - pools[base]),
                    "mean_per_world_CVaR95_loss_delta": mean_bounds(differences["cvar95"]),
                    "positive_mean_roots": sum(x > 0 for x in differences["value"]),
                    "negative_mean_roots": sum(x < 0 for x in differences["value"]),
                    "zero_mean_roots": sum(x == 0 for x in differences["value"]),
                    "worst_root_mean_delta": scalar(min(differences["value"])),
                    "roots_with_CVaR95_increase": sum(x > 0 for x in differences["cvar95"]),
                    "maximum_per_world_CVaR95_increase": scalar(max(differences["cvar95"])),
                }
            result[name] = {"mean": scalar(exact[name]["value"]), "calls": scalar(exact[name]["calls"]),
                            "pooled_CVaR95_loss": scalar(pools[name]), "comparisons": comparisons}
        answer[law] = result
    return answer


def main():
    global OUT
    need(len(sys.argv) == 3, "configuration path and SHA required")
    cfg_path = Path(sys.argv[1])
    cfg_bytes = cfg_path.read_bytes()
    need(len(cfg_bytes) <= MIB and hashlib.sha256(cfg_bytes).hexdigest() == sys.argv[2], "fixed configuration")
    cfg = json.loads(cfg_bytes)
    need(cfg["schema"] == "wsp-target012-storage-precision-v1", "configuration schema")
    OUT = Path(cfg["output_root"])
    need(OUT.parent == Path("/tmp") and OUT.name == "wsp601614-v91-target012-precision-20261220", "isolated output")
    os.umask(0o077)
    OUT.mkdir(mode=0o700)
    limits()
    sys.set_int_max_str_digits(0)
    result = {"schema": cfg["schema"], "completed": False, "baseline_replay_passed": False,
        "configuration_sha256": sys.argv[2], "new_worlds": 0, "confirmation_worlds_read": 0,
        "solver_calls": 0, "neural_gradient_calls": 0, "endpoint_selection": False,
        "production_writes": 0, "Pocket4_reads": 0,
        "scope": "Original development177; RN32 parameter storage, original F64 Actor arithmetic; no full F32 inference claim"}
    try:
        save("CONFIGURATION.json", cfg_bytes, True)
        source = read(Path(__file__).resolve(), cfg["source"])
        save("precision_diagnostic_v1.py", source, True)
        import numpy as np
        need(np.__version__ == cfg["runtime"]["numpy"] and sys.version == cfg["runtime"]["python"], "original runtime version")
        need(importlib.metadata.version("scipy") == cfg["runtime"]["scipy"], "original SciPy version; solver not imported")
        result["runtime"] = {"python": sys.version, "numpy": np.__version__, "scipy_metadata": cfg["runtime"]["scipy"],
            "affinity": sorted(os.sched_getaffinity(0)), "thread_environment": {k: os.environ[k] for k in THREAD_KEYS}}
        dr, ar, mr = map(Path, (cfg["dataset_root"], cfg["original_run_root"], cfg["materials_root"]))
        d = load(dr / cfg["dataset"]["file"], cfg["dataset"])
        need(d["worlds"] == len(d["cases"]) == 177 and d["states"] == 76984 and d["confirmation_data_used"] is False,
             "original development set")
        barrier = load(ar / cfg["evaluation_complete"]["file"], cfg["evaluation_complete"])
        need(barrier["worlds"] == 177 and barrier["all_batches_complete"] is True, "original evaluation complete")
        original_rows = {Path(e["file"]).name.removesuffix(".json.gz"): e for e in barrier["records"]}
        need(len(original_rows) == 177, "unique original evaluation rows")
        manifest = load(mr / "MATERIALS_MANIFEST.json", cfg["materials_manifest"])
        for name, identity in manifest.items():
            if name.startswith(("source_closure/", "evaluator/")) or name == "fresh_interfaces_4304.py":
                read(mr / name, identity)
        wrapper = module(mr / "fresh_interfaces_4304.py", "precision_original_interfaces")
        I = wrapper.load_interfaces(np, root=mr / "source_closure")
        result["original_context_counts"] = I.context_counts
        sys.path.insert(0, str(mr / "evaluator"))
        import value_core as core
        import exact_graph as graph
        target = cfg["target"]
        source_model = read(ar / target["model"]["file"], target["model"])
        original = json.loads(gzip.decompress(source_model))
        save("checkpoints/source_target012.original.json.gz", source_model, True)
        models, model_receipts = make_models(original, np)
        result["checkpoints"] = model_receipts
        expected = read(ar / target["actions"]["file"], target["actions"])
        need(len(expected) == 76984, "full expected original actions")
        masks = np.frombuffer(read(dr / d["global_arrays"]["masks"]["file"], d["global_arrays"]["masks"]), dtype="u1").reshape(76984, 6).astype(bool)
        bad = {law: np.frombuffer(gzip.decompress(read(dr / e["file"], e)), dtype="u1").reshape(76984, 6).astype(bool)
               for law, e in cfg["bad_masks"].items()}
        need(set(bad) == {"learned", "independent"}, "both BAD laws")
        for value in bad.values():
            need(not (value & ~masks).any(), "BAD only legal actions")
        baseline_scores = np.empty((76984, 6), dtype="<f8")
        baseline = bytearray()
        actor = I.Actor(models[NAMES[0]])
        for case in d["cases"]:
            check()
            world = load(dr / case["world"]["file"], case["world"])
            start, n = case["start"], case["states"]
            need(start == len(baseline) and len(world["states"]) == n and np.array_equal(world["masks"], masks[start:start+n]), "original state/mask order")
            for j, state in enumerate(world["states"]):
                q = np.asarray(actor.predict(world["public"], state)["q"], dtype="<f8")
                COUNTS["actual_full_Actor_predict_calls"] += 1
                need(q.shape == (6,) and np.isfinite(q).all(), "finite original scores")
                baseline_scores[start+j] = q
                baseline.append(int(np.argmax(np.where(masks[start+j], q, -np.inf))))
            need(bytes(baseline[start:start+n]) == expected[start:start+n], "original Actor replay failed: " + case["name"])
        need(bytes(baseline) == expected and len(baseline) == 76984, "complete original Actor replay")
        result["baseline_replay_passed"] = True
        save("BASELINE_REPLAY.json", {"passed": True, "states": 76984, "actions": save("actions/" + NAMES[0] + ".u8", bytes(baseline), True)})
        actions = {name: bytearray() for name in NAMES[1:]}
        actors = {name: I.Actor(models[name]) for name in NAMES[1:]}
        score_error = {name: 0.0 for name in NAMES[1:]}
        rows = []
        for case in d["cases"]:
            check()
            name, start, n = case["name"], case["start"], case["states"]
            world = load(dr / case["world"]["file"], case["world"])
            saved = load(ar / original_rows[name]["file"], original_rows[name])
            need(saved["name"] == name and saved["states"] == n, "matching saved evaluation")
            stored = saved["unique_actions"][saved["actions"][target["id"]]]
            base_action = bytes.fromhex(stored["hex"])
            need(pin(base_action) == {k: stored[k] for k in ("bytes", "sha256")} and base_action == expected[start:start+n], "saved evaluation action binding")
            local_actions = {NAMES[0]: base_action}
            gates = {}
            for variant, actor in actors.items():
                aa = bytearray()
                for j, state in enumerate(world["states"]):
                    q = np.asarray(actor.predict(world["public"], state)["q"], dtype="<f8")
                    COUNTS["actual_full_Actor_predict_calls"] += 1
                    need(q.shape == (6,) and np.isfinite(q).all(), "finite rounded scores")
                    mask = masks[start+j]
                    score_error[variant] = max(score_error[variant], float(np.max(np.abs(q[mask] - baseline_scores[start+j][mask]))))
                    aa.append(int(np.argmax(np.where(mask, q, -np.inf))))
                local_actions[variant] = bytes(aa)
                actions[variant].extend(aa)
            for variant, aa in local_actions.items():
                indexes = np.frombuffer(aa, dtype="u1")
                gates[variant] = {"changed_actions_vs_original": sum(x != y for x, y in zip(aa, base_action)),
                    "root_action": int(aa[0]), "root_action_changed": aa[0] != base_action[0],
                    "BAD_counts": {law: int(v[start:start+n][np.arange(n), indexes].sum()) for law, v in bad.items()},
                    "designated_root": name == target["name"],
                    "designated_root_matches": aa[0] == target["target"] if name == target["name"] else None}
                COUNTS["BAD_classifications"] += 2 * n
            row = {"name": name, "states": n, "split": case["split"], "gates": gates,
                   "action_pins": {k: pin(v) for k, v in local_actions.items()}, "laws": {}}
            for lawname in ("learned", "independent"):
                vals = {"e6": summary_pmf(saved["laws"][lawname]["e6"], core),
                        NAMES[0]: summary_pmf(saved["laws"][lawname][target["id"]], core)}
                COUNTS["original_PMFs_validated"] += 2
                law = posterior = None
                for variant in NAMES[1:]:
                    aa = local_actions[variant]
                    if aa == base_action:
                        vals[variant] = vals[NAMES[0]]
                        COUNTS["rounded_world_law_PMF_reuses"] += 1
                    else:
                        if law is None:
                            raw_law = world["raw_laws"][lawname]
                            posterior = [F(x) for x in raw_law["posterior"]]
                            law = graph.posterior_canonical(core.parse_law(raw_law, world["states"], world["masks"]), posterior)
                            COUNTS["original_law_parses"] += 1
                        COUNTS["new_complete_PMFs"] += 1
                        check()
                        pmf = graph.complete_pmf(law, posterior, aa, set(), bucket_cap=10000)
                        need(1 <= pmf["calls"] <= 7 and pmf["calls"] == pmf["continuation"] + 1, "new PMF call identity")
                        need(all(-3 <= value <= 1 for value in pmf["payoff"]), "new PMF payoff bounds")
                        vals[variant] = {"value": str(pmf["mean"]), "calls": str(pmf["calls"]), "cvar95": str(pmf["cvar95"]),
                            "pmf": [{"payoff": str(v), "mass": str(p)} for v, p in sorted(pmf["payoff"].items())]}
                row["laws"][lawname] = vals
            rows.append(row)
            save("worlds/" + name + ".json.gz", row)
        need(COUNTS["actual_full_Actor_predict_calls"] == 230952 and len(rows) == 177, "complete fixed evaluation")
        need(COUNTS["new_complete_PMFs"] + COUNTS["rounded_world_law_PMF_reuses"] == 708, "all rounded PMFs accounted")
        result["action_files"] = {name: save("actions/" + name + ".u8", bytes(action), True) for name, action in actions.items()}
        result["maximum_absolute_legal_score_change"] = score_error
        result["gates"] = {name: {
            "changed_actions_vs_original": sum(row["gates"][name]["changed_actions_vs_original"] for row in rows),
            "worlds_with_changed_actions": sum(row["gates"][name]["changed_actions_vs_original"] > 0 for row in rows),
            "changed_root_actions": sum(row["gates"][name]["root_action_changed"] for row in rows),
            "BAD_counts": {law: sum(row["gates"][name]["BAD_counts"][law] for row in rows) for law in bad},
            "designated_root": next(row["gates"][name] for row in rows if row["gates"][name]["designated_root"]),
        } for name in NAMES}
        statistics = describe(rows, core)
        result["statistics"] = save("ALL_COMPARISONS.json.gz", statistics)
        result["comparisons_display"] = {law: {name: {
            key: ({b: {k: v["display"] if isinstance(v, dict) and "display" in v else v for k, v in comparison.items()}
                   for b, comparison in val.items()} if key == "comparisons" else val["display"])
            for key, val in item.items()} for name, item in byname.items()} for law, byname in statistics.items()}
        result["completed"] = True
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        try:
            for path, identity in READS.items():
                need(list(token(Path(path).lstat())) == identity["stat_token"], "final input identity changed")
            result["all_observed_input_versions_unchanged"] = True
        except BaseException as error:
            result.update(completed=False, final_input_check_error=repr(error))
        result["input_receipt"] = save("INPUT_READS.json", READS)
        result.update(counts=dict(COUNTS), CPU_seconds=time.process_time()-CPU,
            wall_seconds=time.monotonic()-START, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        result["artifacts_before_result"] = OUTPUTS.copy()
        save("RESULT.json", result)
        directory = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        print(json.dumps({k: result.get(k) for k in ("completed", "baseline_replay_passed", "error_type", "error", "counts", "CPU_seconds", "wall_seconds")}, sort_keys=True), flush=True)
    return 0 if result["completed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
