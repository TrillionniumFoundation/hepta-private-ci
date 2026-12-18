"""Export a pinned Dec12 HX dual-contact fixture; this does not execute CUDA.

Example:
  python -B make_cloud_reference.py --source-root /path/to/latest-source \
    --output /path/to/cloud_contact_reference.npz

The reference is the repository's analytic SciPy float64 implementation,
including its documented near-boundary expansion, not an arbitrary-precision oracle.
"""
import argparse
import dataclasses
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import scipy

SOURCE_COMMIT = "1936e7e39c4f7ad82e2cb064086b5a04b290747d"
PREFIX = "experiments/hcsn_rollover_flow"
SEED = 2026121317
LIMITS = {
    "float32": {"forward_abs": 1e-5, "derivative_abs": 2e-4},
    "float64": {"forward_abs": 2e-8, "derivative_abs": 2e-6},
}
GROUPS = ["random", "free_boundary", "flow_state_zero", "grid_knots_and_sides"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.source_root.resolve()
    git = lambda *a: subprocess.check_output(["git", *a], cwd=root, text=True).strip()
    if git("rev-parse", "HEAD") != SOURCE_COMMIT:
        raise RuntimeError("Source HEAD is not the pinned Dec12 commit")
    if git("status", "--porcelain", "--untracked-files=all", "--",
           PREFIX + "/flow", PREFIX + "/theory"):
        raise RuntimeError("The imported source directories have local changes")
    manifest = {}
    for name in ("flow/kernel.py", "theory/contact.py", "theory/hx.py"):
        path = PREFIX + "/" + name
        raw = (root / path).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != git("rev-parse", SOURCE_COMMIT + ":" + path):
            raise RuntimeError("Source blob mismatch: " + path)
        manifest[name] = {"git_blob_sha": blob, "sha256": hashlib.sha256(raw).hexdigest()}
    sys.path.insert(0, str(root / PREFIX))
    kernel = importlib.import_module("flow.kernel")
    contact = importlib.import_module("theory.contact")
    if Path(kernel.__file__).resolve() != root / PREFIX / "flow/kernel.py":
        raise RuntimeError("Imported the wrong flow module")
    rng = np.random.default_rng(SEED)
    random = rng.uniform(-2.0, 2.0, 3072)
    offsets = np.array([-1e-8, 0.0, 1e-8])
    knots = (np.arange(-512, 513, 8)[:, None] / kernel.SCALE + offsets).ravel()
    pieces = [random, offsets, kernel.CENTER + offsets, knots]
    x = np.concatenate(pieces)
    group = np.concatenate([np.full(len(p), i, dtype=np.int16) for i, p in enumerate(pieces)])
    table = np.asarray(kernel.LOOK, dtype="<f8")
    if table.shape != (4096, 8) or not np.isfinite(table).all():
        raise RuntimeError("Unexpected table")

    def reference(points):
        a, r, ax, rx = contact.contact_channels(kernel.BASE, points)
        return np.column_stack((1 + 0.7*a/(1+a), r, 0.7*ax/(1+a)**2, rx))

    exact64 = reference(x)
    exact32 = reference(x.astype(np.float32).astype(np.float64))
    z = (x + 8.0) * kernel.SCALE
    index = np.floor(z).astype(int)
    d = z - index
    a, b, c, e, f, g, h, j = table[index].T
    cpu = np.column_stack((a+d*(b+d*(c+d*e)), f+d*(g+d*(h+d*j)),
                           kernel.SCALE*(b+d*(2*c+3*d*e)),
                           kernel.SCALE*(g+d*(2*h+3*d*j))))
    delta = np.max(np.abs(cpu-exact64), axis=0)
    left, right = table[:-1].reshape(-1, 2, 4), table[1:].reshape(-1, 2, 4)
    c0 = float(np.max(np.abs(left.sum(2)-right[:, :, 0])))
    c1 = float(kernel.SCALE*np.max(np.abs(left[:, :, 1]+2*left[:, :, 2]+3*left[:, :, 3]-right[:, :, 1])))
    if not np.isfinite(exact64).all() or not np.isfinite(exact32).all():
        raise RuntimeError("Nonfinite analytic fixture")
    if max(delta[:2]) > LIMITS["float64"]["forward_abs"] or max(delta[2:]) > LIMITS["float64"]["derivative_abs"]:
        raise RuntimeError("CPU interpolation preflight failed: " + repr(delta))
    if c0 > 1e-12 or c1 > 3e-11:
        raise RuntimeError("Hermite C1 preflight failed")

    teacher_rng = np.random.default_rng(SEED + 1)
    features = np.column_stack((teacher_rng.normal(0, 0.75, (64, 3)), np.ones(64)))
    theta = np.array([0.35, -0.25, 0.20, 0.10])
    teacher_x = 0.6*np.tanh(features @ theta)
    teacher_values = reference(teacher_x)[:, :2]
    metadata = {
        "schema": "hepta.cloud_contact_reference.v1", "source_commit": SOURCE_COMMIT,
        "source_subtree": git("rev-parse", SOURCE_COMMIT + ":" + PREFIX),
        "source_files": manifest, "table_sha256": hashlib.sha256(table.tobytes()).hexdigest(),
        "table_shape": list(table.shape), "seed": SEED, "random_points": 3072,
        "coordinate": "x=log(V/B); flow state s=x-CENTER; derivatives are with respect to x",
        "flow_center": kernel.CENTER, "scale": kernel.SCALE, "table_domain": [-8.0, 8.0],
        "test_domain": [-2.0, 2.0], "channel_names": ["K=1+0.7*(E/B)/(1+E/B)", "R=1-M/M_infinity"],
        "risk_gain": 1.0, "group_names": GROUPS, "group_counts": [len(p) for p in pieces],
        "reference_columns": ["K", "R", "dK_dx", "dR_dx"],
        "reference_precision": "analytic repository SciPy float64, not arbitrary precision",
        "float32_reference_inputs": "x rounded to float32, then evaluated by the float64 reference",
        "physical_parameters": dataclasses.asdict(kernel.BASE), "boundary_B": kernel.BASE.B,
        "limits_fixed_before_gpu_execution": LIMITS,
        "limit_basis": "Engineering diagnostic gates, not uniform error bounds; no runtime overrides.",
        "cpu_preflight": {"only_cpu": True, "max_abs_errors": delta.tolist(),
                          "max_knot_value_gap": c0, "max_knot_derivative_gap": c1},
        "teacher_fixture": {"purpose": "64 synthetic analytic teacher examples; GPU chain only",
                            "input_rule": "x=0.6*tanh(features@theta)", "seed": SEED+1,
                            "no_real_task_or_generalization_claim": True},
        "environment": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as stream:
        np.savez_compressed(stream, metadata=np.array(json.dumps(metadata, sort_keys=True)),
                            table=table, x=x, group=group, exact64=exact64, exact32=exact32,
                            teacher_features=features, teacher_theta=theta, teacher_values=teacher_values)
    receipt = {"reference": str(args.output.resolve()), "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
               "bytes": args.output.stat().st_size, "metadata": metadata, "cuda_executed": False}
    args.output.with_suffix(".json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"reference": receipt["reference"], "sha256": receipt["sha256"],
                      "bytes": receipt["bytes"], "points": len(x), "cpu_preflight": metadata["cpu_preflight"],
                      "cuda_executed": False}, indent=2))


if __name__ == "__main__":
    main()
