"""Frozen inputs and identities for the nonnegative posterior residual unit."""
import hashlib
import io
import json
from fractions import Fraction
from pathlib import Path
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
TRAIN_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
FIT_SHA = "19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d"
TRAIN_MEMBER_SHA = "4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"
FIT_RESULT_SHA = "2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718"
FIT_CHECK_SHA = "3c9b7abab4f6043844356f2263cf7bc9c8fc54e111979e88498fecef6656b7b6"
Q_ARCHIVE_SHA = "de08b356a69275fcdfd826074d8443a94271e984e71dc70033dd1d88c8be945e"
FIELD_ARCHIVE_SHA = "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
REPRESENTATIONS = ("hcsn", "ewma")
BUDGET, BUFFER = 4., 1.1
SOLVER_OPTIONS = dict(presolve=True, maxiter=10000, time_limit=10.,
    primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9,
    simplex_dual_edge_weight_strategy="steepest-devex")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(raw, expected):
    if sha(raw) != expected:
        raise ValueError("Frozen artifact hash mismatch")
    return raw


def write_json(path, value):
    path = Path(path)
    pending = path.with_name(path.name+".pending")
    pending.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")
    pending.replace(path)


def fingerprint():
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    actual = {name:sha((HERE/name).read_bytes()) for name in manifest["own_sources"]}
    if actual != manifest["source_sha256"]:
        raise ValueError("Frozen source bytes changed")
    actual["SOURCE_MANIFEST.json"] = sha((HERE/"SOURCE_MANIFEST.json").read_bytes())
    return actual


def load_inputs(training_archive, fit_archive):
    import gzip

    train_raw = checked(Path(training_archive).read_bytes(), TRAIN_SHA)
    fit_raw = checked(Path(fit_archive).read_bytes(), FIT_SHA)
    with zipfile.ZipFile(io.BytesIO(train_raw)) as archive:
        raw_rows = checked(archive.read("results/TRAIN_EPISODES.jsonl.gz"), TRAIN_MEMBER_SHA)
        base_field_raw = archive.read("results/FIELDS.npz")
    rows = [json.loads(line) for line in gzip.decompress(raw_rows).splitlines()]
    if len(rows) != 384 or any(row["split"] != "train" for row in rows):
        raise ValueError("Exactly the saved 384 TRAIN rows are required")
    with zipfile.ZipFile(io.BytesIO(fit_raw)) as archive:
        old_raw = checked(archive.read("results/science/RESULTS.json"), FIT_RESULT_SHA)
        check_raw = checked(archive.read("results/INDEPENDENT_CHECK.json"), FIT_CHECK_SHA)
        q_raw = checked(archive.read("results/science/POSTERIOR.npz"), Q_ARCHIVE_SHA)
        field_raw = checked(archive.read("results/science/FIELDS.npz"), FIELD_ARCHIVE_SHA)
    old, reference = json.loads(old_raw), json.loads(check_raw)
    if (old["status"] != "completed" or reference["status"] != "completed"
            or not reference["all_applicable_checks_pass"]
            or reference["posterior_archive_sha256"] != Q_ARCHIVE_SHA):
        raise ValueError("The prior qualified reference is required")
    epsilon = Fraction(reference["exact_reference"]["maximum_q_error_exact"])
    if not 0 <= epsilon <= Fraction.from_float(1e-12):
        raise ValueError("The saved exact-q error bound is not admissible")
    with np.load(io.BytesIO(q_raw), allow_pickle=False) as arrays:
        joint = np.array(arrays["joint"], copy=True)
    if (joint.dtype != np.dtype("<f8") or joint.shape != (384, 24)
            or not np.isfinite(joint).all() or np.any(joint < 0) or np.any(joint > 1)):
        raise ValueError("The saved finite F64 joint posterior is required")
    inputs = {}
    with np.load(io.BytesIO(base_field_raw), allow_pickle=False) as base, np.load(io.BytesIO(field_raw), allow_pickle=False) as fit:
        for name in REPRESENTATIONS:
            h = np.asarray([row["features"][name] for row in rows], dtype="<f8")
            prior, base_prior = np.array(fit[name+"_prior"], copy=True), np.array(base[name+"_prior"], copy=True)
            plan = old["probes"][name]
            rms = np.asarray(plan["rms"], dtype="<f8")
            indices = np.asarray(plan["old_constraint_row_indices"], dtype=np.int64)
            signs = np.asarray(plan["constraint_signs"], dtype=np.int64)
            margins = np.asarray(plan["required_margins"], dtype="<f8")
            if (h.shape != (384, 24) or not np.isfinite(h).all()
                    or np.max(abs(h)) > 1+2e-12 or prior.dtype != np.dtype("<f4")
                    or prior.shape != (2, 48) or base_prior.shape != (2, 24)
                    or base_prior.dtype != np.dtype("<f4")
                    or prior[:, :24].tobytes() != base_prior.tobytes() or np.any(prior[:, 24:])
                    or not np.isfinite(prior).all() or not np.array_equal(prior[0], -prior[1])):
                raise ValueError("Original F32 parent rows must be preserved exactly")
            if (rms.shape != (48,) or not np.isfinite(rms).all() or np.any(rms <= 0)
                    or indices.shape != (354,) or len(set(indices.tolist())) != 354
                    or np.any(indices < 0) or np.any(indices >= 384)
                    or signs.shape != (354,) or not np.isin(signs, (-1, 1)).all()
                    or margins.shape != (354,) or not np.isfinite(margins).all() or np.any(margins <= 0)):
                raise ValueError("Frozen named scales and all 354 positive-margin rows are required")
            if [rows[i]["row_id"] for i in indices] != plan["old_constraint_row_ids"]:
                raise ValueError("Frozen constraint row identity mismatch")
            inputs[name] = dict(h=h, design=np.column_stack((h, joint)), prior=prior,
                rms=rms, indices=indices, signs=signs, margins=margins,
                roles=plan["constraint_roles"], target_indices=plan["selected_target_row_indices"])
    if inputs["hcsn"]["rms"][24:].tobytes() != inputs["ewma"]["rms"][24:].tobytes():
        raise ValueError("The same frozen posterior scales are required for both representations")
    return dict(rows=rows, joint=joint, epsilon=epsilon, representations=inputs,
        reference_identity=dict(execution_id=reference["execution_id"], source_commit=reference["source_commit"],
            check_sha256=FIT_CHECK_SHA, q_archive_sha256=Q_ARCHIVE_SHA,
            exact_error=str(epsilon), reference_recomputed=False),
        raw_inputs=dict(training=train_raw, fit=fit_raw))
