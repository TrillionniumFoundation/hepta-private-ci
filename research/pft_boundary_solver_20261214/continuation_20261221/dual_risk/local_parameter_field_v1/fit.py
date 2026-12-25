"""Fit one frozen local-field protocol from teacher/protection statistics only."""
import argparse
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import time
import numpy as np
from scipy.special import expit
from field import geometry, full_rival_margins, LocalParameterField, solve_boundary


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--parent-cache", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest_path = root/"SOURCE_MANIFEST.json"
    if digest(manifest_path) != args.manifest_sha256:
        raise ValueError("source manifest does not match externally pinned identity")
    manifest = json.loads(manifest_path.read_text())
    for name, expected in manifest["source_sha256"].items():
        if digest(root/name) != expected:
            raise ValueError("source changed: "+name)
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    if digest(args.parent_cache) != protocol["parent_statistics_sha256"]:
        raise ValueError("parent statistics changed")
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.monotonic(), time.process_time()
    allowed = ["teacher_hidden", "protection_hidden", "teacher_selected_logits",
               "teacher_frozen_logmass", "teacher_labels", "writable", "prompt", "targets"]
    with np.load(args.parent_cache, allow_pickle=False) as archive:
        data = {name: archive[name] for name in allowed}
    centers, protected = data["teacher_hidden"], data["protection_hidden"]
    norms2, radii2, teacher_d2, protection_d2 = geometry(centers, protected)
    margins, old_targets, positions = full_rival_margins(
        data["teacher_selected_logits"], data["teacher_frozen_logmass"],
        data["writable"], data["teacher_labels"])
    alpha = -math.log(protocol["design_path_probability"])-protocol["loss_reserve"]
    ideal, multiplier, iterations = solve_boundary(margins, norms2, alpha)
    desired = old_targets+ideal
    rounded = desired.astype(np.float32)
    rounded = np.where(rounded.astype(np.float64) < desired,
                       np.nextafter(rounded, np.float32(np.inf)), rounded)
    installed = rounded.astype(np.float64)-old_targets
    field = LocalParameterField(centers, radii2, data["teacher_labels"], installed)
    active, gates, correction, _ = field.coordinates(centers)
    p_active = field.coordinates(protected)[0]
    loss = float(np.logaddexp(0., margins-installed).sum())
    ideal_loss = float(np.logaddexp(0., margins-ideal).sum())
    energy = float(.5*np.sum(ideal*ideal/norms2))
    residual = ideal/norms2-multiplier*expit(margins-ideal)
    dual_lower = energy+multiplier*(ideal_loss-alpha)-float(.5*np.sum(norms2*residual*residual))
    gap = energy-dual_lower
    checks = {
        "teacher_one_own_cell": bool(np.array_equal(active, np.eye(len(centers), dtype=bool))),
        "center_gate_one": bool(np.array_equal(np.diag(gates), np.ones(len(centers)))),
        "center_correction_equals_stored_amplitude": bool(np.array_equal(np.diag(correction), installed)),
        "protected_gates_zero": bool(not p_active.any()),
        "cached_path_above_design": bool(loss <= -math.log(protocol["design_path_probability"])),
        "stationarity_residual_small": bool(np.max(np.abs(residual)) <= 1e-10),
        "floating_dual_gap_small": bool(-1e-12 <= gap <= 1e-10)
    }
    np.savez_compressed(output/"FIELD.npz", centers=centers, radii2=radii2,
        labels=data["teacher_labels"], amplitudes=installed, ideal_amplitudes=ideal,
        norms2=norms2, margins=margins, old_targets=old_targets, prompt=data["prompt"],
        targets=data["targets"], teacher_nearest_d2_lower=teacher_d2,
        protection_nearest_d2_lower=protection_d2)
    result = {"schema":"pft.local-field.fit.v1", "source_manifest_sha256":args.manifest_sha256,
        "parent_statistics_sha256":digest(args.parent_cache), "read_members":allowed,
        "candidate_sha256":digest(output/"FIELD.npz"), "cell_count":len(centers),
        "hidden_dimension":int(centers.shape[1]), "alpha":alpha, "multiplier":float(multiplier),
        "ideal_loss":ideal_loss, "rounded_loss":loss,
        "cached_path_probability":float(math.exp(-loss)),
        "ideal_coefficient_energy":energy,
        "rounded_coefficient_energy":float(.5*np.sum(installed*installed/norms2)),
        "floating_dual_lower":dual_lower, "floating_dual_gap":gap,
        "max_stationarity_residual":float(np.max(np.abs(residual))),
        "max_upward_logit_rounding":float(np.max(installed-ideal)),
        "radii2_min":float(radii2.min()), "radii2_max":float(radii2.max()),
        "checks":checks, "all_cached_checks":all(checks.values()), "iterations":iterations,
        "fit_wall_seconds":time.monotonic()-wall, "fit_cpu_seconds":time.process_time()-cpu,
        "backbone_evaluations":0, "automatic_differentiation_calls":0,
        "third_panel_reads":0,
        "software": {"python":platform.python_version(), "numpy":importlib.metadata.version("numpy"), "scipy":importlib.metadata.version("scipy")},
        "scope":"New state-dependent cell family; F64 coefficient cost and finite cached feasibility. No global shared-head recovery or foundation-training claim."}
    write_json(output/"RESULTS.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
