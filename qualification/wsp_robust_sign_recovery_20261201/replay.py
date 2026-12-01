"""Exact coupled-gain certificates on disclosed graphs, with no learned updates."""
from fractions import Fraction as F
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).parent
CONFIRM = Path("/tmp/hepta-wsp-3fa/neuron/advantage_confirmation_v1")
SOURCE = Path("/tmp/hepta-wsp-3fa/neuron/analytic_belief_v1")
REPO = Path("/workspace/scratch/3fa9601a2db2/neuron_audit_repo/qualification")
sys.path.insert(0, str(REPO / "wsp_robust_actual_replay_20261201"))
from validate import exact_values


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_min(probability, values, radius):
    """Exact TV-ball minimum, retaining original successor support."""
    if not values:
        raise ValueError("empty continuation support")
    total = sum(probability, F(0))
    if total <= 0 or any(x < 0 for x in probability):
        raise ValueError("invalid center")
    q = [x / total for x in probability]
    order = sorted(range(len(values)), key=lambda k: (values[k], k))
    left, right, budget = 0, len(order) - 1, radius
    while left < right and budget > 0:
        target, donor = order[left], order[right]
        if values[target] == values[donor]:
            break
        change = min(budget, q[donor], 1 - q[target])
        q[target] += change
        q[donor] -= change
        budget -= change
        if q[target] == 1:
            left += 1
        if q[donor] == 0:
            right -= 1
    assert sum(q, F(0)) == 1 and min(q) >= 0
    normalized = [x / total for x in probability]
    assert sum((abs(a - b) for a, b in zip(q, normalized)), F(0)) <= 2 * radius
    return sum((a * b for a, b in zip(q, values)), F(0))


def independent_row_checks():
    """For three successors, enumerate all rational simplex/TV vertices."""
    checks = 0
    for p in ((F(1, 2), F(1, 4), F(1, 4)), (F(0), F(1, 3), F(2, 3)),
              (F(1), F(0), F(0)), (F(2, 7), F(3, 7), F(2, 7))):
        for radius in (F(0), F(1, 64), F(1, 4), F(1, 2), F(1)):
            lo = [max(F(0), v - radius) for v in p]
            hi = [min(F(1), v + radius) for v in p]
            vertices = []
            for a, b in itertools.combinations(range(3), 2):
                c = 3 - a - b
                for x, y in itertools.product((lo[a], hi[a]), (lo[b], hi[b])):
                    q = [F(0)] * 3
                    q[a], q[b], q[c] = x, y, 1 - x - y
                    if all(lo[i] <= q[i] <= hi[i] for i in range(3)):
                        vertices.append(q)
            for values in itertools.permutations((F(-2), F(1, 7), F(3))):
                exact = min(sum((a * b for a, b in zip(q, values)), F(0)) for q in vertices)
                assert row_min(p, values, radius) == exact
                checks += 1
    return checks


def prepare():
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    radii = protocol["posterior_absolute_error_radii"]
    native = memoryview((SOURCE / "NATIVE_OUTPUT.private.bin").read_bytes())
    assert native[:8].tobytes() == b"HBELIFO1" and struct.unpack_from("<I", native, 8)[0] == 128
    offset, rows, worlds, pins = 12, bytearray(), [], []
    for ordinal in range(128):
        folder = CONFIRM / f"world_{ordinal:03}"
        with np.load(folder / "arrays.private.npz", allow_pickle=False) as d:
            old = d["KEEP_scores"].copy()
        n = struct.unpack_from("<I", native, offset)[0]
        offset += 4
        assert n == len(old)
        for i in range(n):
            lo, hi = struct.unpack_from("<dd", native, offset)
            rows.extend(struct.pack("<8d", lo, hi, *old[i]))
            offset += 65
        worlds.append({"ordinal": ordinal, "states": n})
        pins.append({"ordinal": ordinal, "graph_sha256": digest(folder / "graph.private.json.gz"),
                     "arrays_sha256": digest(folder / "arrays.private.npz")})
    assert offset == len(native)
    count = sum(w["states"] for w in worlds)
    data = b"RSGATE01" + struct.pack("<II", count, len(radii)) + struct.pack("<7d", *radii) + rows
    (HERE / "INPUT.private.bin").write_bytes(data)
    seal = {"protocol_sha256": digest(HERE / "PROTOCOL.json"),
            "source_sha256": digest(HERE / "robust_terminal.rs"),
            "analysis_sha256": digest(HERE / "replay.py"), "worlds": worlds,
            "input_sha256": digest(HERE / "INPUT.private.bin"),
            "source_native_output_sha256": digest(SOURCE / "NATIVE_OUTPUT.private.bin"),
            "disclosed_input_pins": pins, "new_random_worlds": 0}
    (HERE / "PRE_EXECUTION_SEAL.private.json").write_text(json.dumps(seal, indent=2) + "\n")
    print(json.dumps({"prepared_rows": count, "input_bytes": len(data), "input_sha256": seal["input_sha256"]}))


def verify():
    start = time.process_time()
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    seal = json.loads((HERE / "PRE_EXECUTION_SEAL.private.json").read_text())
    for key, name in (("protocol_sha256", "PROTOCOL.json"), ("source_sha256", "robust_terminal.rs"),
                      ("analysis_sha256", "replay.py"), ("input_sha256", "INPUT.private.bin")):
        assert seal[key] == digest(HERE / name)
    row_checks = independent_row_checks()
    data = memoryview((HERE / "OUTPUT.private.bin").read_bytes())
    assert data[:8].tobytes() == b"RSGOUT01"
    n_total, nr = struct.unpack_from("<II", data, 8)
    radii = struct.unpack_from("<" + "d" * nr, data, 16)
    assert list(radii) == protocol["posterior_absolute_error_radii"]
    assert n_total == sum(w["states"] for w in seal["worlds"])
    assert len(data) == 16 + 8 * nr + nr * n_total * 65
    incoming = memoryview((HERE / "INPUT.private.bin").read_bytes())
    transition_radii = [F(x) for x in protocol["transition_total_variation_radii"]]
    rounding = F(protocol["terminal_reward_rounding_allowance"])
    results, original_exact_passes, robust_exact_passes, verified_rows = [], 0, 0, 0
    base_at = 16 + 8 * nr
    global_row = 0
    maximum_center_normalization_change = F(0)
    for ordinal, info in enumerate(seal["worlds"]):
        folder = CONFIRM / f"world_{ordinal:03}"
        assert digest(folder / "graph.private.json.gz") == seal["disclosed_input_pins"][ordinal]["graph_sha256"]
        g = json.loads(gzip.decompress((folder / "graph.private.json.gz").read_bytes()))
        with np.load(folder / "arrays.private.npz", allow_pickle=False) as saved:
            old = saved["KEEP_scores"].copy()
            old_actions = saved["KEEP_actions"].copy()
        n = len(old)
        masks = np.asarray(g["masks"], dtype=bool)
        assert np.array_equal(np.where(masks, old, -np.inf).argmax(1), old_actions)
        base_value = exact_values(g, old_actions)
        original_exact_passes += 1
        order = sorted(range(n), key=lambda i: (g["states"][i]["tick"], i), reverse=True)
        edges = {}
        for i, action in enumerate(old_actions):
            if action in (1, 2, 3):
                entries = g["edges"][i][action - 1]
                ps = [F(e[0]) for e in entries]
                total = sum(ps, F(0))
                assert total > 0 and all(p >= 0 for p in ps)
                maximum_center_normalization_change = max(
                    maximum_center_normalization_change, *(abs(p - p / total) for p in ps))
                edges[i] = (ps, [int(e[1]) for e in entries])
        for ridx, radius in enumerate(radii):
            native_scores = np.empty_like(old)
            intervals, flags = [], []
            for i in range(n):
                out_at = base_at + 65 * (ridx * n_total + global_row + i)
                lo, hi, *scores, flag = struct.unpack_from("<8dB", data, out_at)
                p_lo, p_hi = struct.unpack_from("<dd", incoming, base_at + 64 * (global_row + i))
                exact_lo = max(F(0), F(p_lo) - F(radius))
                exact_hi = min(F(1), F(p_hi) + F(radius))
                assert F(lo) <= exact_lo <= exact_hi <= F(hi)
                original = old[i].tobytes()
                expected = old[i].copy()
                if flag:
                    assert (F(lo) > F(1, 2) and old[i, 4] > old[i, 5]) or (
                        F(hi) < F(1, 2) and old[i, 5] > old[i, 4])
                    expected[4], expected[5] = expected[5], expected[4]
                native_scores[i] = scores
                assert native_scores[i].tobytes() == expected.tobytes()
                assert original[:32] == native_scores[i].tobytes()[:32]
                intervals.append((F(lo), F(hi)))
                flags.append(flag)
            actions = np.where(masks, native_scores, -np.inf).argmax(1)
            assert all(int(a) == int(b) if b in (0, 1, 2, 3) else int(a) in (4, 5)
                       for a, b in zip(actions, old_actions))
            values = exact_values(g, actions)
            original_exact_passes += 1
            assert all(a >= b for a, b in zip(values, base_value))
            verified_rows += n
            terminal_lower = [F(0)] * n
            changed_actions = 0
            for i, (action, old_action) in enumerate(zip(actions, old_actions)):
                if action != old_action:
                    changed_actions += 1
                    lo, hi = intervals[i]
                    lower = 4 * lo - 2 if action == 5 else 2 - 4 * hi
                    assert lower > 0
                    terminal_lower[i] = max(F(0), lower - rounding)
                    if radius == 0:
                        actual_gain = F(g["terminal"][i][int(action)]) - F(g["terminal"][i][int(old_action)])
                        assert terminal_lower[i] <= actual_gain
            certificates = []
            for tv in transition_radii:
                gain = terminal_lower.copy()
                for i in order:
                    if i in edges:
                        ps, successors = edges[i]
                        gain[i] = row_min(ps, [gain[j] for j in successors], tv)
                    assert gain[i] >= 0
                robust_exact_passes += 1
                root_gain = gain[g["initial"]]
                certificates.append({"transition_tv_radius": float(tv), "lower_gain": float(root_gain),
                    "lower_gain_fraction": [str(root_gain.numerator), str(root_gain.denominator)]})
            actual = values[g["initial"]] - base_value[g["initial"]]
            results.append({"ordinal": ordinal, "domain": "IID" if ordinal < 64 else "OOD",
                "posterior_error_radius": radius, "states": n, "swapped_score_rows": sum(flags),
                "changed_terminal_actions": changed_actions, "nominal_original_graph_gain": float(actual),
                "robust_certificates": certificates})
        global_row += n
        if time.process_time() - start > protocol["budgets"]["max_cpu_seconds"]:
            raise RuntimeError("frozen CPU budget exhausted")
    assert global_row == n_total
    summary = {}
    for domain in ("IID", "OOD"):
        summary[domain] = []
        for radius in radii:
            pop = [x for x in results if x["domain"] == domain and x["posterior_error_radius"] == radius]
            summary[domain].append({"posterior_error_radius": radius,
                "nominal_mean_gain": math.fsum(x["nominal_original_graph_gain"] for x in pop) / 64,
                "nominal_wins": sum(x["nominal_original_graph_gain"] > 0 for x in pop),
                "swapped_score_rows": sum(x["swapped_score_rows"] for x in pop),
                "changed_terminal_actions": sum(x["changed_terminal_actions"] for x in pop),
                "robust": [{"transition_tv_radius": float(tv),
                    "mean_lower_gain": math.fsum(x["robust_certificates"][j]["lower_gain"] for x in pop) / 64,
                    "strict_positive_world_certificates": sum(x["robust_certificates"][j]["lower_gain"] > 0 for x in pop)}
                    for j, tv in enumerate(transition_radii)]})
    out = {"status": "DISCLOSED_SENSITIVITY_CERTIFICATES_VERIFIED", "worlds": 128, "states": n_total,
        "posterior_radii": list(radii), "transition_radii": [float(x) for x in transition_radii],
        "verified_state_radius_cases": verified_rows, "independent_TV_polytope_vertex_checks": row_checks,
        "exact_original_policy_passes": original_exact_passes, "exact_robust_gain_passes": robust_exact_passes,
        "maximum_transition_center_normalization_absolute_change": float(maximum_center_normalization_change),
        "summary": summary, "cpu_seconds": time.process_time() - start,
        "maximum_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "source_sha256": seal["source_sha256"], "input_sha256": seal["input_sha256"],
        "output_sha256": digest(HERE / "OUTPUT.private.bin"),
        "new_neural_forwards": 0, "new_training": 0, "new_independent_quality_claim": False,
        "calibrated_market_uncertainty": False, "base_checkpoint_weight_edits": 0,
        "production_adoption": False}
    (HERE / "OBSERVATIONS.private.json").write_text(json.dumps(results, indent=2) + "\n")
    (HERE / "RESULT.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out))


if __name__ == "__main__":
    {"prepare": prepare, "verify": verify}[sys.argv[1]]()
