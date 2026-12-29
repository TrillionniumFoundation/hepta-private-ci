"""Regenerate the frozen V1 128-case input distribution for scalar V2 comparison."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import time
import types

import mpmath
import numpy as np
import scipy
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[3]
COMMIT = "17bc5b840e93e931f7163784ef8764cffd7c4472"
DIRECTORY = "experiments/multimodal_output_portfolio/moment_ndu_risk_20261229"
V1_SHA = "a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec"
AUDIT_SHA = "d2d04bc711da5e8e8f21a15cad7ee1d70abe2efec56b270883852cdd7eff6042"


def git_bytes(name):
    return subprocess.check_output(["git", "show", f"{COMMIT}:{DIRECTORY}/{name}"], cwd=ROOT)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)
    if not output.is_dir():
        raise ValueError("record_run must create the new evidence directory first")
    protocol = json.loads(Path(__file__).with_name("PRE_RUN_PROTOCOL.json").read_text())
    frozen = {}
    manifest = json.loads(git_bytes("ARTIFACT_MANIFEST.json"))
    for entry in manifest["entries"]:
        data = git_bytes(entry["path"])
        sha = hashlib.sha256(data).hexdigest()
        if sha != entry["sha256"] or len(data) != entry["bytes"]:
            raise ValueError("frozen V1 artifact identity mismatch")
        frozen[entry["path"]] = sha
    frozen["ARTIFACT_MANIFEST.json"] = hashlib.sha256(git_bytes("ARTIFACT_MANIFEST.json")).hexdigest()
    audit = ROOT / "research/cell_system_review_20261229/validation/LATE_MOMENT_RISK_INCREMENT.md"
    if hashlib.sha256(audit.read_bytes()).hexdigest() != AUDIT_SHA:
        raise ValueError("frozen audit identity changed")
    old_data = git_bytes("moment_risk.py")
    if hashlib.sha256(old_data).hexdigest() != V1_SHA:
        raise ValueError("V1 source mismatch")
    v1 = types.ModuleType("_moment_risk_frozen_v1_compatibility")
    sys.modules[v1.__name__] = v1
    exec(compile(old_data, f"git:{COMMIT}:{DIRECTORY}/moment_risk.py", "exec"), v1.__dict__)
    new_path = ROOT / DIRECTORY / "moment_risk_v2.py"
    spec = importlib.util.spec_from_file_location("_moment_risk_explicit_v2", new_path)
    v2 = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = v2
    spec.loader.exec_module(v2)
    rng = np.random.default_rng(protocol["compatibility"]["seed"])
    rows, input_digest = [], hashlib.sha256()
    start = time.perf_counter()
    for case in range(128):
        n = (3, 5, 8, 13)[case % 4]
        p = v1.probabilities(0.25 / n + 0.75 * rng.dirichlet(np.ones(n)))
        dt = (0.05, 0.5, 1.0)[case % 3]
        beta = 0.7 / math.sqrt(dt * float(np.max((1.0 - p) / p)))
        old_driver, new_driver = v1.Driver(dt=dt, beta=beta), v2.DriverV2(dt=dt, beta=beta)
        y = rng.uniform(-4, 0, n)
        reward = float(rng.uniform(-0.2, 0))
        old = v1.evaluate(y, p, old_driver, reward)
        new = v2.from_moments_v2(old["mean"], old["variance"], new_driver, reward)
        rhs = float(p @ y) + dt * reward - beta * dt * (
            math.sqrt(1.0 + float(p @ np.square(y - float(p @ y))) / dt) - 1.0)
        brent = brentq(
            lambda u: (1.0 + dt * 0.4) * u
            + dt * 0.15 * (float(np.logaddexp(u, -u)) - math.log(2.0)) - rhs,
            -100.0, 100.0, xtol=5e-15, rtol=1e-14)
        mean_raw = float(p @ y) + float(rng.uniform(-1e-3, 1e-3))
        second_raw = float(p @ np.square(y)) + float(rng.uniform(-3e-3, 3e-3))
        mean_hat, variance_hat = v1.estimated_moments(mean_raw, second_raw, 4.0)
        old_estimate = v1.from_moments(mean_hat, variance_hat, old_driver, reward)
        new_estimate = v2.from_moments_v2(mean_hat, variance_hat, new_driver, reward)
        inputs = {"events": n, "p": p.tolist(), "y": y.tolist(), "dt": dt, "beta": beta,
                  "reward": reward, "mean_estimate_before_projection": mean_raw,
                  "second_estimate_before_projection": second_raw}
        encoded = json.dumps(inputs, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        input_digest.update(encoded + b"\n")
        row = {
            "case": case, "inputs": inputs, "inputs_sha256": hashlib.sha256(encoded).hexdigest(),
            "legacy_value": old["value"], "v2_value": new["value"], "brent_value": brent,
            "legacy_difference": abs(new["value"] - old["value"]),
            "brent_difference": abs(new["value"] - brent),
            "perturbed_difference": abs(new_estimate["value"] - old_estimate["value"]),
            "v2_residual": new["implicit_residual"],
        }
        row["passed"] = (
            all(math.isfinite(x) for k, x in new.items() if k != "schema")
            and all(math.isfinite(x) for k, x in new_estimate.items() if k != "schema")
            and row["legacy_difference"] < protocol["compatibility"]["maximum_legacy_value_difference"]
            and row["perturbed_difference"] < protocol["compatibility"]["maximum_legacy_value_difference"]
            and row["brent_difference"] < protocol["compatibility"]["maximum_brent_difference"]
            and row["v2_residual"] < 1e-12)
        rows.append(row)
    elapsed = time.perf_counter() - start
    examples = [
        {"mean": mean, "result": v2.from_moments_v2(mean, 0.0, v2.DriverV2())}
        for mean in (1.5e308, -1.5e308, sys.float_info.max, -sys.float_info.max, 0.0)
    ]
    summary = {
        "schema": "hepta.moment-risk-v2.local-compatibility.v1",
        "all_passed": all(r["passed"] for r in rows),
        "cases": len(rows), "passed": sum(r["passed"] for r in rows),
        "failed_case_indices": [r["case"] for r in rows if not r["passed"]],
        "maxima": {k: max(r[k] for r in rows)
                   for k in ("legacy_difference", "brent_difference", "perturbed_difference",
                             "v2_residual")},
        "input_sequence_sha256": input_digest.hexdigest(),
        "compatibility_loop_seconds": elapsed, "boundary_examples": examples,
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "scipy": scipy.__version__, "mpmath": mpmath.__version__,
                        "platform": platform.platform(), "device": "local CPU",
                        "dtype": "float64 with exact rational intermediates"},
        "source_v2_sha256": hashlib.sha256(new_path.read_bytes()).hexdigest(),
        "reference_commit": COMMIT, "frozen_v1_artifacts_sha256": frozen,
        "frozen_audit_sha256": AUDIT_SHA, "training_steps": 0,
        "scope": "Regenerated V1 seed/distribution/draw schedule; not a replay claim for historical raw inputs. Scalar moment-value map only; V1 aggregation, gradient and gate APIs are not qualified as repaired.",
    }
    with (output / "CASES.jsonl").open("x") as stream:
        for row in rows:
            stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
    with (output / "SUMMARY.json").open("x") as stream:
        stream.write(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2, allow_nan=False))
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

