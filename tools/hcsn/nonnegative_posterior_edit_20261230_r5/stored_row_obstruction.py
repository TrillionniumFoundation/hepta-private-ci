"""Exact one-row Farkas scan on previously stored TRAIN rows; standard library only."""
import argparse
import ast
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import struct
import sys
import time
import uuid
import zipfile

TRAIN_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
FIT_SHA = "19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d"
TRAIN_MEMBER_SHA = "4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"
RESULT_SHA = "2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718"
Q_SHA = "de08b356a69275fcdfd826074d8443a94271e984e71dc70033dd1d88c8be945e"
FIELDS_SHA = "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
ORIGINAL_REQUEST = "hcsn-nonnegative-posterior-a0f26b0d-20261231-colab-v1"


def checked(raw, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Frozen byte identity mismatch")
    return raw


def npy(npz, name, descr, shape):
    with zipfile.ZipFile(io.BytesIO(npz)) as archive:
        raw = archive.read(name+".npy")
    if raw[:6] != b"\x93NUMPY":
        raise ValueError("NPY magic mismatch")
    version = tuple(raw[6:8])
    if version == (1, 0):
        length, start = struct.unpack("<H", raw[8:10])[0], 10
    elif version == (2, 0):
        length, start = struct.unpack("<I", raw[8:12])[0], 12
    else:
        raise ValueError("Only the recorded ordinary NPY versions are supported")
    header = ast.literal_eval(raw[start:start+length].decode("latin1"))
    if header != dict(descr=descr, fortran_order=False, shape=shape):
        raise ValueError("Frozen C-order floating array contract mismatch")
    body = raw[start+length:]
    fmt = "f" if descr == "<f4" else "d"
    if descr not in ("<f4", "<f8"):
        raise ValueError("Only finite binary32/binary64 arrays")
    values = struct.unpack("<"+str(math.prod(shape))+fmt, body)
    if not all(math.isfinite(v) for v in values):
        raise ValueError("Nonfinite saved values")
    return values, body


def witness_check(w):
    f = lambda value: Fraction.from_float(float.fromhex(value))
    a = [w["required_sign"]*(f(pair[0])-f(pair[1])) for pair in w["posterior_hex_pairs"]]
    p = sum((f(h)*(f(v)-f(u)) for h, u, v in zip(
        w["old_features_hex"], w["parent_output0_hex"], w["parent_output1_hex"])), Fraction(0))
    rhs = f(w["required_margin_hex"])-w["required_sign"]*p
    assert [str(v) for v in a] == w["projection_exact"]
    assert str(rhs) == w["positive_rhs_exact"] and str(p) == w["parent_score_exact"]
    assert rhs > 0 and all(v <= 0 for v in a)
    assert w["multiplier_exact"] == "1"
    return True


def analyze(training_archive, fit_archive, output_file, source_commit):
    if sys.flags.optimize or len(source_commit) != 40 or any(v not in "0123456789abcdef" for v in source_commit):
        raise ValueError("Assertions and full source commit are required")
    started = time.perf_counter()
    train_bytes = checked(Path(training_archive).read_bytes(), TRAIN_SHA)
    fit_bytes = checked(Path(fit_archive).read_bytes(), FIT_SHA)
    with zipfile.ZipFile(io.BytesIO(train_bytes)) as archive:
        train_raw = checked(archive.read("results/TRAIN_EPISODES.jsonl.gz"), TRAIN_MEMBER_SHA)
        base_fields = archive.read("results/FIELDS.npz")
    rows = [json.loads(line) for line in gzip.decompress(train_raw).splitlines()]
    assert len(rows) == 384 and all(row["split"] == "train" for row in rows)
    with zipfile.ZipFile(io.BytesIO(fit_bytes)) as archive:
        old = json.loads(checked(archive.read("results/science/RESULTS.json"), RESULT_SHA))
        q_raw = checked(archive.read("results/science/POSTERIOR.npz"), Q_SHA)
        fields = checked(archive.read("results/science/FIELDS.npz"), FIELDS_SHA)
    assert old["status"] == "completed"
    joint, _ = npy(q_raw, "joint", "<f8", (384, 24))
    assert all(0 <= v <= 1 for v in joint)
    f = Fraction.from_float
    report = dict(schema="hepta.hcsn.nonnegative-stored-row-obstruction.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        source_commit=source_commit, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(), original_unknown_request=ORIGINAL_REQUEST,
        original_request_lp_calls=None, independent_saved_record_analysis=True,
        input_archive_sha256=dict(training=TRAIN_SHA, fit=FIT_SHA),
        input_member_sha256=dict(train_rows=TRAIN_MEMBER_SHA, frozen_plan=RESULT_SHA, posterior=Q_SHA, fields=FIELDS_SHA),
        loaded_train_rows=384, lp_calls=0, optimizer_calls=0, core_forward_calls=0,
        filter_calls=0, new_seeds=0, decoded_validation=False, new_candidates=0,
        rms_recomputed=False, old_constraints_changed=False, constraint_rows_scanned=0,
        reports={}, scope="Exact stored TRAIN rows only; no claim about ideal q or unseen data.")
    shared_scales = None
    for name in ("hcsn", "ewma"):
        parent, parent_body = npy(fields, name+"_prior", "<f4", (2, 48))
        base, base_body = npy(base_fields, name+"_prior", "<f4", (2, 24))
        assert parent_body[:96]+parent_body[192:288] == base_body
        assert all(parent[48*k+j] == 0 for k in range(2) for j in range(24, 48))
        assert all(parent[j] == -parent[48+j] for j in range(48))
        plan = old["probes"][name]
        ids, signs, margins = plan["old_constraint_row_indices"], plan["constraint_signs"], plan["required_margins"]
        roles, scales = plan["constraint_roles"], plan["rms"]
        assert len(ids) == len(signs) == len(margins) == len(roles) == 354 and len(set(ids)) == 354
        assert all(type(i) is int and 0 <= i < 384 for i in ids)
        assert all(type(s) is int and s in (-1, 1) for s in signs)
        assert [rows[i]["row_id"] for i in ids] == plan["old_constraint_row_ids"]
        assert len(scales) == 48 and all(math.isfinite(v) and v > 0 for v in scales)
        qscale_bytes = struct.pack("<24d", *scales[24:])
        if shared_scales is None: shared_scales = qscale_bytes
        assert qscale_bytes == shared_scales
        weights = [f(parent[48+j])-f(parent[j]) for j in range(24)]
        found, positive_rhs, first = [], 0, None
        for k, (index, sign, mu, role) in enumerate(zip(ids, signs, margins, roles)):
            assert math.isfinite(mu) and mu > 0
            row = rows[index]
            h = [float(v) for v in row["features"][name]]
            assert len(h) == 24 and all(math.isfinite(v) and abs(v) <= 1+2e-12 for v in h)
            q = joint[index*24:(index+1)*24]
            a = [sign*(f(q[2*j])-f(q[2*j+1])) for j in range(12)]
            fixed = sum((f(v)*w for v, w in zip(h, weights)), Fraction(0))
            rhs = f(float(mu))-sign*fixed
            positive_rhs += rhs > 0
            report["constraint_rows_scanned"] += 1
            if rhs <= 0 or any(v > 0 for v in a):
                continue
            found.append(dict(constraint_index=k, training_row_index=index, row_id=row["row_id"],
                seed=row["seed"], mirror=row["mirror"], kind=row["kind"], constraint_role=role,
                required_sign=sign, true_label=row["label"], positive_rhs_exact=str(rhs),
                maximum_projection_exact=str(max(a))))
            if first is None:
                first = dict(found[-1], multiplier_exact="1", projection_exact=[str(v) for v in a],
                    parent_score_exact=str(fixed), required_margin_hex=float(mu).hex(),
                    posterior_hex_pairs=[[q[2*j].hex(), q[2*j+1].hex()] for j in range(12)],
                    old_features_hex=[v.hex() for v in h],
                    parent_output0_hex=[v.hex() for v in parent[:24]],
                    parent_output1_hex=[v.hex() for v in parent[48:72]],
                    weak_margin_stored_problem_infeasible=True)
                assert witness_check(first)
        report["reports"][name] = dict(constraints=354, positive_rhs_rows=positive_rhs,
            exact_single_row_witness_count=len(found), witness_records=found, first_witness=first,
            restricted_stored_problem_infeasible=first is not None,
            self_contained_witness_reconstruction_pass=bool(first),
            budget_four_infeasible=first is not None, infeasible_even_without_budget=first is not None,
            old24_parent_bytes_match_original=True, original_48_scales_unchanged=True,
            scale_bytes_sha256=hashlib.sha256(struct.pack("<48d", *scales)).hexdigest(),
            no_witness_does_not_prove_feasible=first is None)
    assert report["constraint_rows_scanned"] == 708
    report.update(status="completed", elapsed_seconds=time.perf_counter()-started)
    with Path(output_file).open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(dict(status=report["status"], execution_id=report["execution_id"],
        witnesses={name:p["exact_single_row_witness_count"] for name, p in report["reports"].items()},
        lp_calls=0, elapsed_seconds=report["elapsed_seconds"]), separators=(",", ":")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("training-archive", "fit-archive", "output-file", "source-commit"):
        parser.add_argument("--"+key, required=True)
    args = parser.parse_args()
    analyze(args.training_archive, args.fit_archive, args.output_file, args.source_commit)
