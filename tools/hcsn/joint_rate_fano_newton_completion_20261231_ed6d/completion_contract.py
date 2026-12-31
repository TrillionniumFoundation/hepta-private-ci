"""Pinned inputs for one new two-point request; import performs no science."""
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import struct
import sys

REQUEST_ID = "hcsn-joint-rate-fano-newton-completion-20261231-ed6d-v1"
UPSTREAM_COMMIT = "e06730e5416b708598fc3e6968afcb005a75b6a5"
EDITOR_PATH = "tools/hcsn/joint_rate_fano_edit_20261231_r12/editor.py"
QUALIFY_PATH = "tools/hcsn/joint_rate_fano_edit_20261231_r12/qualify.py"
CORE_PATH = "tools/hcsn/rate_variability_20261231_r11/variance_core.py"
EDITOR_SHA = "3c6843f13427461d60816349a0734383d2e7925f82363f86b3f2cf6fa85627e7"
QUALIFY_SHA = "3d09e8549cda2be4b9854c49cc40222eda245e230fc1571ab42a6183f5c399f0"
CORE_SHA = "cdf685c52bfc02a44bb315f861692807b25ec1ac0d7eff9dfe1dedd6eeb49623"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
DOMAIN_SHA = "bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8"
NEWTON_SHA = "38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d"
NEWTON_SOURCE_SHA = "ef2ab72f001b95ffffcbd37ec6dba287fa7491de6c7c80532631a8188a330e9d"
ORIGINAL_SHA = "3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"
DOMAIN_SOURCE_SHA = "08a451b0e1b329a95a023937b89ecb281fbcfed63da9edebbd52d794469aaee7"
NEWTON_EXECUTION = "22e77dcb-6e29-4f6a-9bcf-7b34396f2222"
SCIENCE_SECONDS = 180
WORKER_BYTES = 768 * 1024**2
ENCODINGS = (("F64", "d", "bc9025459ba2dbbf"), ("F32", "f", "da14ddbe"))
COUNTS = dict(solves=2, steps=314, field_transform_terms=36267,
              coefficient_rounds=40192, recurrence_products=911856,
              residual_products=1554300, queries=2, observations=2,
              point_attempts=2, bisection_points=0, stored_format_points=2,
              parameter_write_attempts=4, parameter_write_completions=4,
              control_attempts=10)
CONTROL_NAMES = ("complex_rate", "nan_rate", "bool_rate", "sequence_normalized",
                 "rate_boundary", "normalized_boundary", "custom_real", "wrong_saved_domain",
                 "F32_leaves_narrow_domain", "wide_overlapping_interval")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, expected, size):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == size,
            "Missing, redirected or wrong-size fixed input")
    raw = path.read_bytes()
    require(len(raw) == size and sha(raw) == expected, "Fixed input identity mismatch")
    return raw


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def snapshot(root, manifest_path, manifest_sha):
    root = Path(root).resolve()
    raw = Path(manifest_path).read_bytes()
    require(sha(raw) == manifest_sha, "Frozen execution manifest changed")
    manifest = json.loads(raw)
    require(manifest["request_id"] == REQUEST_ID and manifest["upstream_commit"] == UPSTREAM_COMMIT,
            "New request or upstream identity differs")
    observed = {}
    for row in manifest["files"]:
        rel = Path(row["path"])
        require(not rel.is_absolute() and ".." not in rel.parts and row["path"] not in observed,
                "Unsafe or duplicate manifest path")
        path = root / rel
        require(path.resolve().is_relative_to(root), "Source escaped frozen root")
        observed[row["path"]] = sha(pinned(path, row["sha256"], row["bytes"]))
    for path, expected in ((EDITOR_PATH, EDITOR_SHA), (QUALIFY_PATH, QUALIFY_SHA), (CORE_PATH, CORE_SHA)):
        require(observed.get(path) == expected, "Required original source is not pinned")
    for name in ("completion_contract.py", "verify_completion.py", "qualify_newton.py"):
        path = Path(__file__).with_name(name).resolve()
        require(path.is_relative_to(root), "Driver must be inside frozen source root")
        require(observed.get(str(path.relative_to(root))) == sha(path.read_bytes()),
                "Driver source omitted from manifest")
    rel = Path(manifest["protocol_path"])
    require(not rel.is_absolute() and ".." not in rel.parts and str(rel) in observed,
            "Protocol omitted from frozen manifest")
    protocol = json.loads((root / rel).read_text())
    require(protocol["request_id"] == REQUEST_ID and protocol["scientific_seconds"] == SCIENCE_SECONDS
            and protocol["success_counts"] == COUNTS and protocol["runtime_adopted"] is False,
            "Frozen protocol differs from the two-point contract")
    return observed


def resource_admission(path, manifest_sha):
    """Observe the owning Linux wrapper's limits; never set or relax them here."""
    import ctypes

    require(sys.platform == "linux" and sys.implementation.name == "cpython"
            and sys.version_info[:2] in ((3, 12), (3, 13), (3, 14))
            and not sys.flags.optimize, "Frozen CPython runtime contract")
    require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and sys.float_info.max_exp == 1024, "Binary64 runtime required")
    raw = Path(path).read_bytes()
    handshake = json.loads(raw)
    worker = handshake["worker"]
    require(handshake["request_id"] == REQUEST_ID
            and handshake["manifest_sha256"] == manifest_sha
            and worker["identity"]["pid"] == os.getpid()
            and worker["identity"]["pgid"] == os.getpgrp()
            and worker["parent_pid"] == os.getppid()
            and list(resource.getrlimit(resource.RLIMIT_AS)) == [WORKER_BYTES] * 2
            and list(resource.getrlimit(resource.RLIMIT_CPU)) == [200, 210]
            and sorted(os.sched_getaffinity(0)) == [handshake["logical_cpu"]]
            and worker["rounding_mode"] == 0
            and worker["parent_death_signal_number"] == 15,
            "Owned resource handshake absent or different")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fegetround.restype = ctypes.c_int
    death_signal = ctypes.c_int(-1)
    require(libc.fegetround() == 0
            and libc.prctl(2, ctypes.byref(death_signal), 0, 0, 0) == 0
            and death_signal.value == 15, "Actual rounding or parent-death contract differs")
    return dict(sha256=sha(raw), observed=handshake,
                actual_rounding_mode=0, actual_parent_death_signal=death_signal.value,
                actual_address_limits=list(resource.getrlimit(resource.RLIMIT_AS)),
                actual_cpu_limits=list(resource.getrlimit(resource.RLIMIT_CPU)),
                actual_affinity=sorted(os.sched_getaffinity(0)))


def bind_saved_newton(raw, domain, targets):
    """Admit saved arithmetic only. No saved bound substitutes for a point solve."""
    require(len(raw) == 597456 and sha(raw) == NEWTON_SHA,
            "Saved Newton result identity differs")
    data = json.loads(raw)
    require(data["schema"] == "hepta.hcsn.monotone-fixed-domain-and-newton-bound.v1"
            and data["execution_id"] == NEWTON_EXECUTION
            and data["accepted"] is True and data["status"] == "completed"
            and data["source_sha256"] == NEWTON_SOURCE_SHA
            and data["input_sha256"] == ORIGINAL_SHA
            and data["baseline_sha256"] == DOMAIN_SHA
            and data["baseline_source_sha256"] == DOMAIN_SOURCE_SHA,
            "Saved Newton provenance differs")
    require(all(data[key] == 0 for key in (
        "new_ODE_solves", "new_financial_calls", "new_forward_calls",
        "optimization_calls", "new_root_calls", "parameter_fields_written"))
        and data["analytic_root_proposals"] == 1
        and data["encoded_candidates_bounded"] == 2
        and data["adopted_by_runtime"] is False,
        "Saved proposal must remain arithmetic-only and unadopted")
    saved = data["saved_newton"]
    gates = ("same_R12_target", "positive_point_derivative", "positive_whole_old_domain_J",
             "actual_encoded_segments_inside_old_domain",
             "F64_normalized_residual_at_most_1e_minus_10",
             "one_analytic_proposal_two_actual_encodings")
    require(saved["status"] == "completed" and saved["accepted"] is True
            and all(saved["gates"].get(key) is True for key in gates)
            and tuple(F(saved[key]) for key in
                      ("rate_target", "normalized_target", "fano_target")) == targets,
            "Saved proposal target or arithmetic gate differs")
    rows = saved["encoded_candidates"]
    require(len(rows) == 2, "Exactly the two saved encodings are required")
    candidates, provenance = {}, []
    for row, (name, code, hexadecimal) in zip(rows, ENCODINGS):
        actual = F(struct.unpack("<" + code, bytes.fromhex(hexadecimal))[0])
        require(row["format"] == name and row["status"] == "completed"
                and row["bytes_hex"] == hexadecimal and F(row["actual_c"]) == actual
                and row["actual_moments_queried"] is False
                and row["clock_written"] is False and row["adopted"] is False
                and row["segment_inside_old_domain"] is True
                and domain.drift[0] < actual < domain.drift[1],
                "Saved encoding must lie inside the original small domain")
        if name == "F64":
            require(F(row["normalized_residual_upper"]) <= F(1, 10**10),
                    "Saved F64 arithmetic residual gate differs")
        candidates[name] = actual
        provenance.append(dict(format=name, bytes_hex=hexadecimal, actual_c=actual,
            actual_moments_queried_before_this_request=False,
            saved_residual_bound=row["normalized_residual_upper"]))
    return candidates, dict(source_execution=NEWTON_EXECUTION,
        source_sha256=NEWTON_SOURCE_SHA, result_sha256=NEWTON_SHA,
        expanded_domain_used=False, rows=provenance,
        new_analytic_proposals_in_this_request=0, new_root_search_calls=0)
