"""Shared numerical profiles and source-pinned protocol for fresh experiments."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evaluate_raw_norm import ARMS, DT, KEYS, PRIOR, ROOT, SEEDS, model_for
from midpoint import forward as midpoint_forward
from probe_mesh import promoted_model

PROFILES = ("legacy32", "legacy64", "legacy64_x2", "midpoint64")
TRAIN_POP, VALIDATION_POP = 880001, 880003
CONFIRMATION_POPS = (880701, 880703)
RIDGES = (0., 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.)
DIRECTIONAL = (0., .1, 1., 10.)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def one_thread():
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        if os.environ.get(name) != "1":
            raise RuntimeError("launch with one numerical thread")


def extended_model(arm, dt, tables, manifest):
    if dt in DT:
        return promoted_model(arm, dt, tables, manifest)
    if dt != DT[-1] / 2:
        raise ValueError("only the predeclared double-work fine mesh is supported")
    model = promoted_model(arm, DT[-1], tables, manifest)
    model.dt, model.delay = dt, round(.05 / dt)
    if arm == "tanh":
        # Match the original coefficient-generation profile at the added mesh.
        model.alpha = (1-np.exp(-dt/np.geomspace(.05, 2, 28))).astype(np.float32).astype(np.float64)
    else:
        model.state_size = 26 + model.delay
        model.features = np.concatenate((model.features[:26],
                                         np.repeat(model.features[26:27], model.delay, axis=0)))
    return model


def encode(profile, arm, dt, params, x, tables, manifest):
    began = time.perf_counter()
    if profile == "legacy32":
        model = model_for(arm, dt, tables, manifest)
        typed = {k: v.astype(np.float32) for k, v in params.items()}
        signal = x.astype(np.float32)
    else:
        factor = 2 if profile == "legacy64_x2" else 1
        model = extended_model(arm, dt / factor, tables, manifest)
        typed = {k: v.astype(np.float64) for k, v in params.items()}
        signal = np.repeat(x.astype(np.float64), factor, axis=1)
    setup = time.perf_counter() - began
    began = time.perf_counter()
    run = midpoint_forward(model, typed, signal) if profile == "midpoint64" else model.forward(typed, signal)
    seconds = time.perf_counter() - began
    return run["features"].astype(np.float64), {
        "profile": profile, "arm": arm, "nominal_dt": dt, "actual_dt": model.dt,
        "internal_steps": signal.shape[1], "state_scalars": model.state_size * 8,
        "state_bytes_per_example": model.state_size * 8 * model.dtype.itemsize,
        "feature_origin_dtype": str(run["features"].dtype), "encoder_seconds": seconds,
        "setup_seconds": setup, "mass_error": run["mass_error"], "minimum_state": run["minimum_state"],
        "stencil_terms": run.get("stencil_terms"),
        "max_single_semigroup_tail_bound": run.get("max_single_semigroup_tail_bound"),
    }


def protocol_value():
    # Include the complete imported source closure, not just the new entrypoint.
    relatives = [
        "hcsn_continuation_20261207/evaluate_raw_norm.py",
        "hcsn_rollover_audit_20261206/operators.py", "hcsn_rollover_audit_20261206/robust_head.py",
        "hcsn_rollover_audit_20261206/run_attribution.py",
        "hcsn_continuation_20261205/dynamic_network/model.py",
        "hcsn_continuation_20261205/dynamic_network/experiment.py",
        "hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py",
        "hcsn_continuation_20261205/dynamic_network/standardized_fp32_readout/run.py",
        "hcsn_continuation_20261205/dynamic_network/generic_readout_controls/run.py",
        "hcsn_reset_identification_20261204/dynamic_flux_qualification/study.py",
        "hcsn_reset_identification_20261204/hx_reset_bridge/study.py",
        "hcsn_reset_identification_20261204/hx_reset_bridge/native_source/theory/he_xiong_reference.py",
        "hcsn_reset_identification_20261204/hx_reset_bridge/native_source/contract-edit/contract_edit.py",
    ]
    paths = [ROOT / "qualification" / p for p in relatives]
    paths += [HERE / p for p in ("study_profiles.py", "directional_head.py", "train_profiles.py",
                                "evaluate_profiles.py", "midpoint.py", "probe_mesh.py", "bounds.py",
                                "FRESH_PROTOCOL.md")]
    paths += [HERE.parent / "TABLES.json", HERE.parent / "frozen_tables.npz",
              HERE.parent / "raw_norm_repair/artifacts/candidates_cap_1000.npz",
              PRIOR / "robustness_results/candidates.npz"]
    return {"version": 1, "profiles": PROFILES, "arms": ARMS, "model_seeds": SEEDS,
            "train_population": TRAIN_POP, "train_latent_count": 256,
            "validation_population": VALIDATION_POP, "validation_latent_count": 128,
            "confirmation_populations": CONFIRMATION_POPS, "confirmation_latent_count": 512,
            "ridge_grid": RIDGES, "directional_grid": DIRECTIONAL,
            "head_precision": "FP64 constants and accumulation for all refitted profiles",
            "head_candidates_per_profile_arm_seed": 32,
            "source_sha256": {str(p.relative_to(ROOT)): sha(p) for p in paths},
            "hidden_optimizer_steps": 0, "confirmation_used_for_selection": False}


def check_protocol(path):
    expected = json.loads(path.read_text())
    current = json.loads(json.dumps(protocol_value()))
    if expected != current:
        raise ValueError("protocol, source or frozen input changed")
    return expected
