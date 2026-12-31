#!/usr/bin/env python3
"""Stored HX archive audit: bytes, structure and exact saved-evidence algebra only.

This module never imports the financial model, evaluates its field, generates
jets, runs qualify, launches a provider job, or establishes analytic enclosures.
"""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math
import sys
import zipfile

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
FIXED_REF = "22d8988d0e3186328a0d6f5919c100c4e7e69e35"
PREFIX = "tools/hcsn/financial_feedback_field_20261230_r4/run_v1/"
ARCHIVE_NAME = "IDEAL_HX_FIELD_R4_V1.zip"
ARCHIVE_SHA256 = "6885d5672f34f99cad0fa997674742313ffe9abb7bf6b59670fcd0c2ff556f42"
ARCHIVE_BLOB = "de49a0184ad0816c5268153d63c0be93e855be9e"
DEGREE = 20
TOLERANCE = Fraction(1, 10**12)
PATCH_TOLERANCE = Fraction(1, 10**13)
NODE_TOLERANCE = Fraction(1, 10**14)


def identity(raw):
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
    }


def rational_pair(values):
    assert len(values) == 2
    left, right = map(Fraction, values)
    assert left <= right
    return left, right


def saved_float(value):
    assert type(value) is float and math.isfinite(value)
    return Fraction.from_float(value)


def record_key(record):
    return Fraction(record["left"]), Fraction(record["right"]), record["depth"]


def saved_error_algebra(record):
    """Verify arithmetic conditional on the saved jet/derivative inclusions."""
    left, right, depth = record_key(record)
    width = right - left
    assert type(depth) is int and 0 <= depth <= 12
    assert width == Fraction(16, 2**depth)
    assert (left / width).denominator == 1
    assert 0 <= left < right <= 16
    assert Fraction.from_float(float(left)) == left
    assert Fraction.from_float(float(right)) == right
    p = [saved_float(x) for x in record["taylor_coefficients"]]
    q = [saved_float(x) for x in record["q_coefficients"]]
    assert len(p) == DEGREE + 1 and len(q) == DEGREE - 1
    assert len(record["left_jet"]) == DEGREE + 1

    coefficient_error = Fraction(0)
    width_power = Fraction(1)
    for coefficient, inclusion in zip(p, record["left_jet"]):
        low, high = rational_pair(inclusion)
        coefficient_error += max(abs(coefficient - width_power * low),
                                 abs(coefficient - width_power * high))
        width_power *= width
    low, high = rational_pair(record["next_derivative"])
    remainder = max(abs(low), abs(high)) * width_power

    node_values, node_errors = [], []
    for location, name in ((left, "left_node"), (right, "right_node")):
        node = record[name]
        assert Fraction(node["x"]) == location
        value = saved_float(node["value"])
        low, high = rational_pair(node["inclusion"])
        error = max(abs(value - low), abs(value - high))
        assert error == Fraction(node["error"]) and error <= NODE_TOLERANCE
        node_values.append(value)
        node_errors.append(error)

    # Reverse cumulative sums form the exact endpoint-correction coefficients.
    tail = Fraction(0)
    reversed_targets = []
    for coefficient in reversed(p[2:]):
        tail += coefficient
        reversed_targets.append(-tail)
    exact_q = list(reversed(reversed_targets))
    q_rounding = sum((abs(actual - exact) for actual, exact in zip(q, exact_q)), Fraction(0))
    norm = sum(map(abs, node_values), Fraction(0)) + sum(map(abs, q), Fraction(0))
    gamma64 = Fraction(64, 2**53 - 64)
    floating = gamma64 * (1 + norm) + Fraction(1, 2**900)
    beta = coefficient_error + remainder
    total = 2 * beta + max(node_errors) + q_rounding / 4 + floating
    computed = {
        "coefficient_error": coefficient_error,
        "taylor_remainder": remainder,
        "beta": beta,
        "node_error": max(node_errors),
        "q_rounding": q_rounding,
        "coefficient_norm": norm,
        "floating_error": floating,
        "total": total,
    }
    saved = {key: Fraction(value) for key, value in record["error_terms"].items()}
    assert computed == saved
    assert all(value >= 0 for value in computed.values())
    gates = {
        "beta": beta <= PATCH_TOLERANCE,
        "coefficient_norm": norm <= 2**32,
        "total": total <= TOLERANCE,
    }
    assert (record["status"] == "accepted") == all(gates.values())
    return computed, gates


def main():
    root = Path(sys.argv[1]).resolve()
    out = root / "research/cell_system_review_20261231"
    out.mkdir(parents=True, exist_ok=True)
    receipt = json.loads((root / "inputs/PUBLIC_RECEIPT.json").read_bytes())
    external_results = (root / "inputs/RESULTS.json").read_bytes()
    fixed_index = json.loads((root / "FIXED_GITHUB_FILE_INDEX.json").read_bytes())
    assert fixed_index["ref"] == FIXED_REF
    tracked = {row["path"]: row for row in fixed_index["files"] if row["type"] == "file"}
    raw_archive = (root / ARCHIVE_NAME).read_bytes()
    archive_identity = identity(raw_archive)
    assert archive_identity == {
        "bytes": 3400510, "sha256": ARCHIVE_SHA256, "git_blob": ARCHIVE_BLOB
    }
    assert archive_identity["sha256"] == receipt["artifacts"][ARCHIVE_NAME]["sha256"]
    assert archive_identity["bytes"] == receipt["artifacts"][ARCHIVE_NAME]["size"]
    assert tracked[PREFIX + ARCHIVE_NAME]["sha"] == ARCHIVE_BLOB

    with zipfile.ZipFile(root / ARCHIVE_NAME) as archive:
        info = archive.infolist()
        names = [entry.filename for entry in info]
        assert len(names) == len(set(names)) == 18
        assert all(not Path(name).is_absolute() and ".." not in Path(name).parts for name in names)
        assert all(not entry.flag_bits & 1 for entry in info)
        assert sum(entry.file_size for entry in info) < 25_000_000
        members = {name: archive.read(name) for name in names}  # zipfile also checks member CRC.
    manifest_raw = members["RAW_ARTIFACT_MANIFEST.json"]
    assert manifest_raw == (root / "RAW_ARTIFACT_MANIFEST.published.json").read_bytes()
    manifest = json.loads(manifest_raw)
    assert set(manifest) == set(members) - {"RAW_ARTIFACT_MANIFEST.json"}
    member_identities = []
    tracked_matches = 0
    for name, raw in members.items():
        measured = identity(raw)
        if name in manifest:
            assert {"bytes": measured["bytes"], "sha256": measured["sha256"]} == manifest[name]
        github = tracked.get(PREFIX + name)
        if github is not None:
            assert measured["bytes"] == github["size"] and measured["git_blob"] == github["sha"]
            tracked_matches += 1
        member_identities.append({
            "path": name, **measured,
            "matches_archive_manifest": name in manifest,
            "tracked_at_fixed_ref": github is not None,
            "matches_fixed_git_blob": True if github is not None else None,
        })

    field_raw = members["science/FIELD.json"]
    assert field_raw == members["science/BUILD.json"]
    field_identity = identity(field_raw)
    assert field_identity == receipt["field"]
    assert members["science/RESULTS.json"] == external_results
    results = json.loads(external_results)
    metadata = json.loads(members["science/RUN_METADATA.json"])
    assert metadata["source_commit"] == results["source_commit"] == receipt["science_commit"]
    assert metadata["execution_id"] == results["execution_id"] == receipt["request_id"]
    assert metadata["status"] == results["status"] == "accepted"
    assert metadata["scientific_elapsed_seconds"] == results["elapsed_seconds"]
    for name, expected in metadata["artifacts"].items():
        measured = identity(members["science/" + name])
        assert expected == {"bytes": measured["bytes"], "sha256": measured["sha256"]}

    field = json.loads(field_raw)
    assert field["schema"] == "hcsn.ideal_hx_uniform_field.v1"
    assert field["status"] == "accepted" and field["admission"]["accepted"] is True
    assert field["degree"] == DEGREE and Fraction(field["tolerance"]) == TOLERANCE
    assert Fraction(field["saturation_location"]) == 16
    admission = next(c["details"] for c in results["checks"]
                     if c["name"] == "exact_BASE_financial_admission")
    assert field["base_ratios"] == field["admission"]["base_ratios"] == admission["base_ratios"]

    attempts = field["attempts"]
    patches = field["patches"]
    rows = [json.loads(line) for line in members["science/ATTEMPTS.ndjson"].splitlines()]
    assert len(attempts) == 313 and len(patches) == 157 and len(rows) == 626
    assert len(set(map(record_key, attempts))) == 313
    assert Counter(row["status"] for row in attempts) == {"accepted": 157, "subdivide": 156}
    assert results["counts"]["cell_attempts"] == 313
    pending = [(Fraction(0), Fraction(16), 0)]
    accepted, leaf_rows = [], []
    previous_counts = {name: 0 for name in results["counts"]}
    previous_elapsed = 0
    shared_nodes = {}
    failed_gates = Counter()
    all_bounds = []
    for index, attempt in enumerate(attempts):
        key = record_key(attempt)
        assert pending.pop() == key, ("preorder split mismatch", index)
        start, complete = rows[2 * index:2 * index + 2]
        assert start["attempt"] == {
            "left": attempt["left"], "right": attempt["right"],
            "depth": attempt["depth"], "status": "started"
        }
        assert complete["attempt"] == attempt
        for entry in (start, complete):
            counts = entry["counts"]
            assert set(counts) == set(previous_counts) == set(results["limits"])
            assert counts["cell_attempts"] == index + 1
            assert all(type(counts[name]) is int
                       and previous_counts[name] <= counts[name] <= results["counts"][name]
                       <= results["limits"][name] for name in counts)
            assert previous_elapsed <= entry["elapsed_seconds"] <= results["elapsed_seconds"]
            previous_counts, previous_elapsed = counts, entry["elapsed_seconds"]
        error, gates = saved_error_algebra(attempt)
        all_bounds.append(error["total"])
        for side in ("left_node", "right_node"):
            node = attempt[side]
            location = Fraction(node["x"])
            if location in shared_nodes:
                assert shared_nodes[location] == node
            else:
                shared_nodes[location] = node
        left, right, depth = key
        if attempt["status"] == "subdivide":
            assert depth < 12
            middle = (left + right) / 2
            pending.extend(((middle, right, depth + 1), (left, middle, depth + 1)))
            failed_gates.update(name for name, passed in gates.items() if not passed)
        else:
            accepted.append(attempt)
            leaf_rows.append({
                "leaf_index": len(leaf_rows), "attempt_index": index,
                "left": str(left), "right": str(right), "depth": depth,
                "degree_cap": DEGREE, "p_coefficients": 21, "q_coefficients": 19,
                "saved_error_terms_match_exact_algebra": True,
                "node_identity_and_error_verified": True,
                "total_exact": str(error["total"]),
                "total_below_frozen_tolerance": error["total"] <= TOLERANCE,
            })
    assert not pending
    assert accepted == patches
    expected_left, previous_endpoint = Fraction(0), None
    for patch in patches:
        left, right, depth = record_key(patch)
        assert left == expected_left and left < right <= 16
        left_value = patch["left_node"]["value"].hex()
        right_value = patch["right_node"]["value"].hex()
        assert previous_endpoint is None or previous_endpoint == left_value
        expected_left, previous_endpoint = right, right_value
    assert expected_left == 16
    maximum = max(Fraction(row["total_exact"]) for row in leaf_rows)
    summary = next(c["details"] for c in results["checks"]
                   if c["name"] == "complete_continuous_cover_and_uniform_error")
    assert maximum == Fraction(field["maximum_error"]) == Fraction(summary["maximum_error"])
    assert maximum == Fraction(receipt["scientific_result"]["uniform_maximum_error_exact"])
    assert maximum < Fraction(1, 5_000_000_000_000)
    assert (summary["leaves"], summary["attempts"], summary["failed_coarser_attempts"]) == (157, 313, 156)

    leaf_path = out / "HX_RAW_LEAF_RECHECK.json"
    leaf_data = {
        "schema": "hepta.hx_saved_leaf_algebra_recheck.v1",
        "source_field_sha256": field_identity["sha256"],
        "scope": "exact arithmetic on saved coefficients and claimed interval endpoints",
        "analytic_interval_truth_independently_reproved": False,
        "leaves": leaf_rows,
    }
    leaf_raw = (json.dumps(leaf_data, indent=2) + "\n").encode()
    leaf_path.write_bytes(leaf_raw)
    report = {
        "schema": "hepta.hx_raw_artifact_recheck.v1",
        "status": "passed",
        "repository": REPOSITORY, "fixed_ref": FIXED_REF,
        "science_commit": results["source_commit"],
        "scientific_executions_by_this_review": 0,
        "archive": {"repository_path": PREFIX + ARCHIVE_NAME, **archive_identity},
        "archive_member_count": len(members),
        "manifest_declared_members_matched": len(manifest),
        "member_git_blobs_matched_to_fixed_tree": tracked_matches,
        "field_and_build_byte_identical": True,
        "field": {
            **field_identity,
            "standalone_tracked_file_at_fixed_ref": False,
            "binding": "bytes inside fixed Git-anchored ZIP; field SHA256 and Git blob also match PUBLIC_RECEIPT",
        },
        "members": member_identities,
        "structure": {
            "domain": ["0", "16"], "gap_free": True, "non_overlapping_interiors": True,
            "accepted_leaves": 157, "completed_attempts": 313, "failed_coarser_attempts": 156,
            "ndjson_rows": 626, "started_completed_pairs": 313,
            "all_completed_ndjson_records_equal_field_attempts": True,
            "full_binary_midpoint_tree_verified": True,
            "declared_left_first_preorder_verified": True,
            "all_accepted_attempts_equal_patches": True,
            "maximum_depth": max(row["depth"] for row in attempts),
            "depth_limit": 12, "degree_cap": 20,
            "coefficient_lengths": {"p": 21, "q": 19, "left_jet": 21},
            "shared_node_count": len(shared_nodes),
            "shared_endpoint_binary64_values_identical": True,
            "all_node_coordinates_and_saved_errors_checked": True,
        },
        "saved_evidence_algebra": {
            "attempts_rechecked": 313, "terms_per_attempt": 8, "exact_term_equalities": 2504,
            "accepted_leaf_gates_rechecked": 157, "failed_attempt_gates_rechecked": 156,
            "failed_gate_occurrences_nonexclusive": dict(failed_gates),
            "maximum_exact": str(maximum),
            "maximum_matches_field_results_and_receipt": True,
            "strictly_below_2e_minus_13": True,
            "maximum_leaf_indices": [row["leaf_index"] for row in leaf_rows
                                     if Fraction(row["total_exact"]) == maximum],
            "bound_claim": "conditional arithmetic consistency given recorded analytic interval enclosures",
        },
        "counts_and_time": {
            "all_attempt_counters_monotone_and_within_original_limits": True,
            "all_attempt_timestamps_monotone_and_within_science_time": True,
            "last_attempt_elapsed_seconds": previous_elapsed,
            "original_science_elapsed_seconds": results["elapsed_seconds"],
            "original_counter_semantics": results["operation_count_semantics"],
        },
        "leaf_audit_artifact": {"name": leaf_path.name, **identity(leaf_raw)},
        "prohibited_or_unperformed_work": {
            "financial_model_imports": 0, "field_or_jet_generation_calls": 0,
            "qualify_runs": 0, "new_provider_jobs": 0, "financial_point_evaluations": 0,
            "analytic_derivative_enclosures_reproved": False,
            "Taylor_remainder_lemma_reproved": False,
            "Horner_rounding_lemma_reproved": False,
            "independent_full_domain_proof": False,
        },
        "limitations": [
            "All 313 saved records were checked, including 156 failed coarse attempts; no attempt was dropped.",
            "Fraction confirms exact algebra of the stored evidence, not that analytic derivatives lie in recorded intervals.",
            "The gamma64 rounding allowance is recomputed from its declared formula; its analytic/runtime applicability is not independently reproved.",
            "Fixed BASE and fixed saturation only; no parameter-gradient, Green/Laplace, HIA, Agentd or training claim.",
            "The earlier summary-only review remains a historical stage; this separate report closes its raw-material access gap."
        ],
    }
    report_path = out / "HX_RAW_ARTIFACT_RECHECK.json"
    report_raw = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    report_path.write_bytes(report_raw)
    print(json.dumps({
        "status": "passed", "members": len(members), "manifest_matches": len(manifest),
        "tracked_git_blob_matches": tracked_matches, "leaves": len(patches),
        "attempts": len(attempts), "rows": len(rows),
        "exact_term_equalities": 2504, "max_depth": report["structure"]["maximum_depth"],
        "argmax_leaves": report["saved_evidence_algebra"]["maximum_leaf_indices"],
        "failed_gate_occurrences": dict(failed_gates),
        "report": identity(report_raw), "leaf_report": identity(leaf_raw),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
