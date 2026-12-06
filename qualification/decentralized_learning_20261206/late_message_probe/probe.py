"""Causal qualification of a late source event; no fitting or score selection."""

from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "ingress_edit"
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_schedule(model, params, x, event_flush):
    p = {k: v.astype(np.float32) for k, v in params.items()}
    x = x.astype(np.float32)
    state = model.initial(len(x))
    packets = np.zeros(len(x), dtype=np.int64)
    maximum_mass_error, minimum = 0.0, 0.0
    for t in range(40):
        messages = (state @ model.features).reshape(len(x), 24)
        if t % 8 == 0:
            cached = messages[:, :6].copy()
            packets += 2
        elif event_flush and t > 0:
            for sender in (0, 1):
                marker = 2 * sender + 1
                preceding = x[:, t - 1, marker] != 0
                older = np.zeros(len(x), dtype=bool) if t == 1 else x[:, t - 2, marker] != 0
                changed = preceding & ~older
                cached[changed, 3 * sender:3 * sender + 3] = messages[changed, 3 * sender:3 * sender + 3]
                packets += changed
        recurrent = messages @ p["recurrent"].T
        incoming = messages.copy()
        incoming[:, :6] = cached
        recurrent[:, 7] = incoming @ p["recurrent"][7]
        raw = x[:, t] @ p["input"].T + p["bias"] + recurrent
        state = model.step32(state, np.float32(30) * np.tanh(raw / np.float32(30)))
        maximum_mass_error = max(maximum_mass_error, float(np.max(abs(state.sum(-1) - np.float32(1)))))
        minimum = min(minimum, float(state.min()))
    if not np.all(np.isfinite(state)) or maximum_mass_error > 1e-4 or minimum < -1e-7:
        raise ArithmeticError("physical state gate failed")
    return {"state": state, "features": state[:, 7] @ model.features, "packets": packets,
            "maximum_mass_error": maximum_mass_error, "minimum_state": minimum}


def variation(x):
    return float(np.max(abs(x - x[:1])))


def bitwise_equal(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def main():
    output, upstream, source_commit = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    spec = importlib.util.spec_from_file_location("pinned_probe_engine", SOURCE / "engine.py")
    E = importlib.util.module_from_spec(spec)
    if sha(SOURCE / "engine.py") != "02f9f4eb69e9320325087f6af39b449c4790f86a7bdea836ff68d8ba8bcf19cb":
        raise ValueError("engine changed")
    if sha(SOURCE / "UPSTREAM.json") != "5e769f0994f15592509ec7e97762c8f2bd0af1761fb0f2d70429522be1e29912":
        raise ValueError("upstream manifest changed")
    spec.loader.exec_module(E)
    _, model, _, _ = E.load_upstream(upstream, SOURCE / "UPSTREAM.json")
    fit = ROOT / "ingress_edit_results/fit_attempt_01"
    if sha(fit / "CANDIDATES.json") != "69a6526c0616442a11f01ecf8e311919a1c9fc56c58922b65c9a59b2c1a6c0ed":
        raise ValueError("parent seal changed")
    seal = json.loads((fit / "CANDIDATES.json").read_text())
    for name, expected in seal.items():
        if sha(fit / name) != expected:
            raise ValueError("parent candidate changed")
    a = np.r_[-np.arange(1, 9) / 8, np.arange(1, 9) / 8]
    x = np.zeros((len(a), 40, 5))
    x[:, 35:39, 0], x[:, 35:39, 1] = a[:, None], 1.
    x[:, 16:20, 2], x[:, 16:20, 3] = .25, 1.
    x[:, 30:, 4] = -1.
    np.savez_compressed(output / "INPUTS.npz", x=x, source_a=a)
    rows = []
    for seed in SEEDS:
        for family, suffix in (("frozen", "frozen"), ("predeclared_program", "program16_11")):
            parent = fit / f"{seed}_{suffix}.npz"
            with np.load(parent, allow_pickle=False) as z:
                params = {k[6:]: z[k] for k in z.files if k.startswith("param_")}
            periodic = E.forward32(model, params, x, stride=8)
            dense = E.forward32(model, params, x, stride=1)
            duplicate = run_schedule(model, params, x, False)
            events = run_schedule(model, params, x, True)
            identical = bitwise_equal(periodic["state"], duplicate["state"])
            invisible = bitwise_equal(periodic["state"][:, 7], np.repeat(periodic["state"][:1, 7], len(a), axis=0))
            row = {"seed": seed, "family": family, "parent_sha256": sha(parent),
                "canonical_periodic_bitwise_match": identical,
                "late_a_invisible_to_sink": invisible,
                "source_a_state_variation": variation(periodic["state"][:, 0]),
                "dense_sink_state_variation": variation(dense["state"][:, 7]),
                "dense_sink_feature_variation": variation(dense["features"]),
                "event_sink_state_variation": variation(events["state"][:, 7]),
                "event_sink_feature_variation": variation(events["features"]),
                "periodic_payload_bytes_each": (duplicate["packets"] * 12).tolist(),
                "event_payload_bytes_each": (events["packets"] * 12).tolist(),
                "state_invariants": {
                    "canonical_periodic": {k: periodic[k] for k in ("mass_error", "minimum_state")},
                    "canonical_dense": {k: dense[k] for k in ("mass_error", "minimum_state")},
                    "duplicate_periodic": {k: duplicate[k] for k in ("maximum_mass_error", "minimum_state")},
                    "event_schedule": {k: events[k] for k in ("maximum_mass_error", "minimum_state")}}}
            rows.append(row)
            np.savez_compressed(output / f"{seed}_{family}.npz", periodic_state32=periodic["state"],
                duplicate_periodic_state32=duplicate["state"],
                dense_state32=dense["state"], event_state32=events["state"],
                event_features32=events["features"], dense_features32=dense["features"])
            E.write_json(output / "OBSERVATIONS.json", {"rows": rows, "complete": False})
            if not identical or not invisible or row["source_a_state_variation"] == 0:
                raise ArithmeticError("counterfactual/source/bridge qualification failed")
    E.write_json(output / "OBSERVATIONS.json", {"rows": rows, "complete": True,
        "source_commit": source_commit, "source_files": {n: sha(HERE / n) for n in ("probe.py", "PROTOCOL.md")},
        "parent_fit_commit": "5b6aec2971b1a75e3132296e32867f23453e79c4",
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "canonical_forward32_calls": E.COUNTS["forward32"], "custom_schedule_forward32_calls": 24,
        "episodes_each_forward": len(a), "head_fits": E.COUNTS["head_fits"], "backward": E.COUNTS["backward"],
        "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
        "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope": "Causal path qualification only. Event sensitivity is not an accuracy or training claim."})
    print(json.dumps({"complete": True, "cases": len(rows), "event_state_sensitive_cases": sum(r["event_sink_state_variation"] > 0 for r in rows)}))


if __name__ == "__main__":
    main()
