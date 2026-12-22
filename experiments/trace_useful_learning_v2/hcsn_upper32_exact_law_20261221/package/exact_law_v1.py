#!/usr/bin/env python3
"""Exact, path-conditional population algebra. Never imports or calls a model."""
import argparse
import csv
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
OBS = ROOT.parent / "upper32-population-observation-round0-v1"
ID = "upper32-exact-law-round0-sample0-d01ae8c518bc-v1"
H, DT, MU, SIGMA, RESET = F(0.05), F(0.1) / 8, F(-0.5), F(0.25), F(0.2)
D, ZERO = SIGMA * SIGMA / 2, F(0)
DEP_L = F(3, 2) / H
COUNTS = {k: 0 for k in ("exact_depositions", "exact_operator_actions", "reference_cell_steps",
                         "candidate_cell_steps", "completed_candidate_cell_paths", "exact_checks")}


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def pin(path, root):
    return {"path": str(path.relative_to(root)), "bytes": path.stat().st_size, "sha256": sha(path)}


def check(okay, label):
    COUNTS["exact_checks"] += 1
    if not okay:
        raise AssertionError(label)


def qs(value):
    return f"{value.numerator}/{value.denominator}"


def sq(value):
    return {"exact": qs(value), "display_float": float(value)}


def norm(vector):
    return sum(map(abs, vector), ZERO)


def sub(left, right):
    return [a - b for a, b in zip(left, right, strict=True)]


def vector_sha(vector):
    return hashlib.sha256(("\n".join(map(qs, vector)) + "\n").encode()).hexdigest()


def freeze(obs):
    names = ["FREEZE.json", "INPUT_MANIFEST.json", "execution-v1/RESULT.json",
        "execution-v1/OUTPUT_MANIFEST.json", "execution-v1/OBSERVATION_PARITY.json",
        "REFERENCE_POPULATION_FORCING_20261221_ZH.md", "native_observer.rs", "inputs/derived/samples.u32le",
        "inputs/original/provenance/source/codex-rs/hepta-neuron/src/hcsn_qvi.rs",
        "inputs/original/provenance/source/tools/hcsn/reflected_boundary_20261221/reflected_ops.rs"]
    for stem in ["reference"] + [f"candidate-{i:02d}" for i in range(8)]:
        for kind in ("state", "step"):
            names.append(f"execution-v1/native/{stem}-upper-{kind}.f64le")
    document = {"schema": "hepta.upper32.exact-law.freeze.v1", "experiment_id": ID, "analysis_started": False,
        "selection": {"round": 0, "sample_index": 0, "candidates": list(range(8)), "upper_cells": list(range(4)), "steps": 80},
        "program_files": [pin(ROOT / name, ROOT) for name in ("PROTOCOL.md", "exact_law_v1.py")],
        "observation_directory_at_freeze": str(obs), "inputs": [pin(obs / name, obs) for name in names],
        "excludes": ["FREEZE.json", "execution-v1/**"]}
    write_json(ROOT / "FREEZE.json", document)
    print(json.dumps({"freeze_sha256": sha(ROOT / "FREEZE.json"), "input_files": len(names), "analysis_started": False}))


def verify_manifest(entries, root):
    for entry in entries:
        path = root / entry["path"]
        check(path.is_file() and not path.is_symlink(), f"regular input {path}")
        check(path.stat().st_size == entry["bytes"] and sha(path) == entry["sha256"], f"input identity {path}")


def verify_inputs(obs, frozen):
    verify_manifest(frozen["program_files"], ROOT)
    verify_manifest(frozen["inputs"], obs)
    verify_manifest(json.loads((obs / "FREEZE.json").read_text())["files"], obs)
    verify_manifest(json.loads((obs / "execution-v1/OUTPUT_MANIFEST.json").read_text())["files"], obs / "execution-v1")
    result = json.loads((obs / "execution-v1/RESULT.json").read_text())
    check(result["status"] == "observed_and_parity_passed", "native observation qualified")
    check(result["actual_output_manifest_sha256"] == sha(obs / "execution-v1/OUTPUT_MANIFEST.json"), "native output manifest pinned")
    parity = json.loads((obs / "execution-v1/OBSERVATION_PARITY.json").read_text())
    check(parity["check_count"] == 304 and not parity["failures"] and all(x["okay"] for x in parity["checks"]), "304 saved parity checks")


def selected_path(obs, stem):
    paths = []
    for kind, steps, width in (("state", 81, 56), ("step", 80, 6)):
        path = obs / f"execution-v1/native/{stem}-upper-{kind}.f64le"
        count = steps * 4 * width
        check(path.stat().st_size == 32 * count * 8, f"full shape {stem}/{kind}")
        with path.open("rb") as stream:
            values = struct.unpack(f"<{count}d", stream.read(count * 8))
        check(all(math.isfinite(v) for v in values), f"finite {stem}/{kind}")
        rows = [[list(map(F, values[(t * 4 + u) * width:(t * 4 + u + 1) * width])) for u in range(4)] for t in range(steps)]
        if kind == "state":
            check(all(row[49] == 0 for time_rows in rows for row in time_rows), f"escape zero {stem}")
            check(all(min(row[1:49]) >= 0 for time_rows in rows for row in time_rows), f"population nonnegative {stem}")
        paths.append(rows)
    return paths


def deposition(boundary):
    coordinate = (RESET - boundary) / H - F(1, 2)
    base = coordinate.numerator // coordinate.denominator
    u = coordinate - base
    weights = [(1 - u)**3 / 6, (3*u**3 - 6*u**2 + 4) / 6,
               (-3*u**3 + 3*u**2 + 3*u + 1) / 6, u**3 / 6]
    check(0 <= u < 1 and 1 <= base <= 37, "B3 coordinate/support")
    check(sum(weights, ZERO) == 1 and min(weights) >= 0, "B3 exact partition")
    out = [ZERO] * 40
    out[base - 1:base + 3] = weights
    COUNTS["exact_depositions"] += 1
    return out


def transition(velocity, boundary):
    right, left = D / (H*H) + (MU-velocity) / (2*H), D / (H*H) - (MU-velocity) / (2*H)
    kill = 2*D / (H*H)
    check(min(right, left, kill) >= 0, "nonnegative rates")
    for j in range(40):
        r, l = (right if j < 39 else kill), (left if j > 0 else kill)
        stay = 1 - DT*(r+l)
        check(stay >= 0 and stay + DT*r + DT*l == 1, "active stochastic column")
    return right, left, kill, deposition(boundary)


def apply_transition(operator, p):
    right, left, kill, dep = operator
    out = [ZERO] * 48
    for j in range(40):
        r, l = (right if j < 39 else kill), (left if j > 0 else kill)
        out[j] += p[j] * (1 - DT*(r+l))
        out[j+1 if j < 39 else 39] += DT*r*p[j]
        out[j-1 if j > 0 else 47] += DT*l*p[j]
        out[j] += p[40]*dep[j]
    for j in range(7):
        out[40+j] = p[41+j]
    COUNTS["exact_operator_actions"] += 1
    return out


def h_action(p):
    return [p[0]+p[1]] + [p[j+1]-p[j-1] for j in range(1, 39)] + [-p[38]-p[39]] + [ZERO]*8


def cap_resources():
    selected = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {selected})
    limits = []
    for option, requested in ((resource.RLIMIT_CPU, 180), (resource.RLIMIT_AS, 512 << 20), (resource.RLIMIT_FSIZE, 64 << 20)):
        soft, hard = resource.getrlimit(option)
        cap = requested if hard == resource.RLIM_INFINITY else min(requested, hard)
        resource.setrlimit(option, (cap, hard))
        limits.append({"option": option, "applied_soft_cap": cap, "inherited": [soft, hard]})
    return selected, limits


def run(obs):
    output = ROOT / "execution-v1"
    output.mkdir(exist_ok=False)
    started, cpu_start = time.monotonic(), time.process_time()
    result = {"experiment_id": ID, "status": "running", "error": None,
        "scope": "Strict finite saved-path algebra conditioned on observed controls; not prospective feedback or CE guarantee",
        "forward_calls": 0, "native_law_calls": 0, "training_updates": 0,
        "ce_evaluations": 0, "gradient_calls": 0, "cloud_requests": 0}
    try:
        selected_cpu, limits = cap_resources()
        frozen = json.loads((ROOT / "FREEZE.json").read_text())
        write_json(output / "START.json", {"experiment_id": ID, "pid": os.getpid(), "python": sys.version,
            "platform": platform.platform(), "argv": sys.argv, "source_freeze_sha256": sha(ROOT / "FREEZE.json"),
            "selected_cpu": selected_cpu, "limits": limits,
            "wall_start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "constants": {"h": qs(H), "dt": qs(DT), "mu": qs(MU), "sigma": qs(SIGMA), "reset": qs(RESET), "deposition_lipschitz": qs(DEP_L)}})
        verify_inputs(obs, frozen)
        check(DT / H == F(1, 4), "exact dt/h")
        sample_bytes = (obs / "inputs/derived/samples.u32le").read_bytes()
        result["sample"] = {"original_position": 0, "data_index": struct.unpack_from("<I", sample_bytes, 0)[0],
                            "label": struct.unpack_from("<I", sample_bytes, 4)[0]}
        ref_states, ref_steps = selected_path(obs, "reference")
        reference = {}
        for u in range(4):
            for t in range(80):
                pref, pnref = ref_states[t][u][1:49], ref_states[t+1][u][1:49]
                op = transition(ref_steps[t][u][1], ref_states[t+1][u][0])
                mapped = apply_transition(op, pref)
                reference[u, t] = (op, mapped, sub(pnref, mapped))
                COUNTS["reference_cell_steps"] += 1
        fields = ["candidate", "upper", "t", "active_mass", "release_mass", "reference_mass", "gamma",
            "delta_v_abs", "delta_b_abs", "forcing_l1", "transport_l1", "release_l1", "sharp_bound", "mass_bound",
            "unit_mass_max_bound", "native_pair_rounding_l1", "native_candidate_rounding_l1", "native_reference_rounding_l1",
            "native_pair_mass_delta", "candidate_boundary_rounding", "reference_boundary_rounding", "observed_population_l1",
            "forcing_sum_bound", "numeric_sum_bound", "forcing_sha256", "nu_sha256"]
        completed = []
        maximum = {k: ZERO for k in ("nu_l1", "candidate_xi_l1", "reference_xi_l1", "population_mass_defect",
                                    "boundary_rounding", "final_numeric_sum_bound", "forcing_l1")}
        with (output / "EXACT_STEPS.csv").open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            for candidate in range(8):
                states, steps = selected_path(obs, f"candidate-{candidate:02d}")
                for u in range(4):
                    check(states[0][u][:49] == ref_states[0][u][:49], "common exact initial state")
                    maximum["population_mass_defect"] = max(maximum["population_mass_defect"], abs(sum(states[0][u][1:49], ZERO)-1))
                    forcing_sum = numeric_sum = weighted_sum = ZERO
                    for t in range(80):
                        result["last_started_step"] = {"candidate": candidate, "upper": u, "t": t}
                        p, pn = states[t][u][1:49], states[t+1][u][1:49]
                        pref, pnref = ref_states[t][u][1:49], ref_states[t+1][u][1:49]
                        op = transition(steps[t][u][1], states[t+1][u][0])
                        ref_op, ref_mapped, ref_xi = reference[u, t]
                        mapped = apply_transition(op, p)
                        ref_under_candidate = apply_transition(op, pref)
                        error = sub(p, pref)
                        mapped_error = apply_transition(op, error)
                        check(mapped_error == sub(mapped, ref_under_candidate), "exact linearity")
                        forcing = sub(ref_under_candidate, ref_mapped)
                        delta_v = steps[t][u][1] - ref_steps[t][u][1]
                        delta_b = states[t+1][u][0] - ref_states[t+1][u][0]
                        ha = h_action(pref)
                        transport = [DT/(2*H)*delta_v*x for x in ha]
                        release = [pref[40]*(a-b) for a, b in zip(op[3], ref_op[3], strict=True)] + [ZERO]*8
                        check(forcing == [a+b for a, b in zip(transport, release, strict=True)], "exact forcing formula")
                        check(sum(forcing, ZERO) == 0 and sum(ha, ZERO) == 0, "forcing zero mass")
                        a_mass, r_mass, mass = sum(pref[:40], ZERO), pref[40], sum(pref, ZERO)
                        gamma = DT/(2*H)*norm(ha)
                        dep_bound = min(F(2), DEP_L*abs(delta_b))
                        velocity_bound = DT/H*abs(delta_v)
                        sharp = gamma*abs(delta_v) + r_mass*dep_bound
                        weighted = a_mass*velocity_bound + r_mass*dep_bound
                        unit_bound = max(velocity_bound, dep_bound)
                        check(norm(forcing) <= sharp <= weighted <= mass*unit_bound, "exact mass-aware bound chain")
                        check(norm(sub(op[3], ref_op[3])) <= dep_bound, "exact B3 Lipschitz bound")
                        xi = sub(pn, mapped)
                        nu, next_error = sub(xi, ref_xi), sub(pn, pnref)
                        check(nu == sub(sub(next_error, mapped_error), forcing), "exact native error recurrence")
                        mass_delta = sum(next_error, ZERO) - sum(error, ZERO)
                        check(sum(nu, ZERO) == mass_delta, "exact native mass-defect increment")
                        forcing_sum += norm(forcing)
                        numeric_sum += norm(nu)
                        weighted_sum += weighted
                        check(norm(next_error) <= forcing_sum+numeric_sum, "rigorous accumulated observed error bound")
                        br = states[t+1][u][0] - states[t][u][0] - DT*steps[t][u][1]
                        rbr = ref_states[t+1][u][0] - ref_states[t][u][0] - DT*ref_steps[t][u][1]
                        values = [a_mass, r_mass, mass, gamma, abs(delta_v), abs(delta_b), norm(forcing), norm(transport),
                            norm(release), sharp, weighted, unit_bound, norm(nu), norm(xi), norm(ref_xi), mass_delta,
                            br, rbr, norm(next_error), forcing_sum, numeric_sum]
                        writer.writerow([candidate, u, t] + list(map(qs, values)) + [vector_sha(forcing), vector_sha(nu)])
                        for key, value in (("nu_l1", norm(nu)), ("candidate_xi_l1", norm(xi)), ("reference_xi_l1", norm(ref_xi)),
                            ("population_mass_defect", max(abs(sum(pn, ZERO)-1), abs(sum(pnref, ZERO)-1))),
                            ("boundary_rounding", max(abs(br), abs(rbr))), ("forcing_l1", norm(forcing))):
                            maximum[key] = max(maximum[key], value)
                        COUNTS["candidate_cell_steps"] += 1
                    maximum["final_numeric_sum_bound"] = max(maximum["final_numeric_sum_bound"], numeric_sum)
                    completed.append({"candidate": candidate, "upper": u, "steps": 80,
                        "final_observed_population_l1": sq(norm(next_error)), "sum_forcing_l1": sq(forcing_sum),
                        "sum_population_weighted_bound": sq(weighted_sum), "rigorous_native_to_ideal_error_bound": sq(numeric_sum)})
                    COUNTS["completed_candidate_cell_paths"] += 1
                    print(json.dumps({"completed_candidate": candidate, "upper": u, "candidate_steps": COUNTS["candidate_cell_steps"]}), flush=True)
        check(COUNTS["exact_depositions"] == 2880 and COUNTS["exact_operator_actions"] == 8000
              and COUNTS["candidate_cell_steps"] == 2560 and len(completed) == 32, "fixed scope counters")
        verify_inputs(obs, frozen)
        result.update(paths=completed, maxima={k: sq(v) for k, v in maximum.items()}, status="all_exact_checks_passed")
    except BaseException as error:
        result.update(status="failed", error={"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()})
    finally:
        result.update(counts=dict(COUNTS), wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu_start,
                      max_rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, max_rss_units="KiB on recorded Linux")
        write_json(output / "RESULT.json", result)
        write_json(output / "OUTPUT_MANIFEST.json", {"files": [pin(p, output) for p in sorted(output.rglob("*")) if p.is_file()],
                                                    "excludes": ["OUTPUT_MANIFEST.json"]})
    print(json.dumps({k: result[k] for k in ("status", "counts", "wall_seconds", "cpu_seconds")}), flush=True)
    return 0 if result["status"] == "all_exact_checks_passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--observation-dir", type=Path, default=OBS)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--freeze", action="store_true")
    action.add_argument("--execute-frozen-protocol", action="store_true")
    args = parser.parse_args()
    if args.freeze:
        freeze(args.observation_dir.resolve())
    else:
        sys.exit(run(args.observation_dir.resolve()))
