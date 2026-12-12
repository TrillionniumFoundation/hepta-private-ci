"""Read-only independent audit of saved HX local-cost qualification evidence.

Only stdlib file parsing, hashing and Decimal arithmetic are used. Neither the
candidate nor its numerical oracle is imported or executed.
"""
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
HERE = ROOT / "hx_cost_boundary"
EXPECTED_RESULT = "ee3941b526c89c2edfb78e9812765c726af1474dc9c28b8f1a11d173c131a703"
EXPECTED_MANIFEST = "efef73c9c31ac5a9d6ead1969bfffe7dbb76a02ef5add9b77c32b1acfd543cd2"
REVIEWED = {
    "hx_cost_boundary/PROTOCOL.md": "29aca629828a1f801ccb719ae6fabaa3e2ac1558309de92f8e72ebfe2d2ac156",
    "hx_cost_boundary/cases.json": "be16bf9bf4090bd55baf284722161382afbef9e65fafacf195d2459355d002a6",
    "hx_cost_boundary/cost_boundary.py": "3a0325100db9bca969b7976ebfc3c019fe4dbd0c6f1d4b11a82960854cb2d382",
    "hx_cost_boundary/oracle.py": "db184aabb602c6776e4c76ea94c281d14711fc50e237bb2186ca0334ececcc52",
    "hx_cost_boundary/qualify.py": "54f4796512280f578817d1fd98431588596852ab1818a3d2181826f9b4bb8f49",
}
# Independently transcribed from the preregistered protocol, not source imports.
GATES = {
    "b0": ("2e-12", "2e-12", "1e-12", False),
    "threshold": ("3e-11", None, None, True),
    "boundary": ("2e-9", "2e-8", "1e-12", False),
    "residual": ("2e-11", None, None, False),
    "value": ("2e-9", "2e-7", "1e-7", False),
    "matching": ("2e-9", None, None, False),
    "gradient": ("2e-9", "2e-8", "1e-12", False),
    "risk": ("2e-10", "2e-9", "1e-12", False),
    "flow": ("3e-9", "3e-7", "1e-9", False),
    "flow_gradient": ("3e-8", "3e-6", "1e-9", False),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dec(value):
    return Decimal.from_float(value) if isinstance(value, float) else Decimal(value)


def close_saved(saved, actual):
    # Saved error fields were rounded once, and a few actual residuals were
    # independently rounded from mp numbers. Recomputed gates do not use them.
    return abs(dec(saved) - actual) <= Decimal("2e-13") * abs(actual) + Decimal("2e-25")


def identity(row):
    return row["configuration"], row["threshold_fraction"], row["semantic"]


def audit():
    began = time.monotonic()
    assert digest(HERE / "result_v1.json") == EXPECTED_RESULT
    assert digest(HERE / "SOURCE_MANIFEST.json") == EXPECTED_MANIFEST
    result = json.loads((HERE / "result_v1.json").read_text())
    summary = json.loads((HERE / "result_v1_summary.json").read_text())
    manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())
    roster = json.loads((HERE / "cases.json").read_text())
    assert result["expected_manifest_sha256"] == summary["manifest_sha256"] == EXPECTED_MANIFEST
    assert summary["result_sha256"] == EXPECTED_RESULT
    assert result["source_sha256"] == manifest["source_sha256"]
    assert len(manifest["source_sha256"]) == 15
    for name, value in manifest["source_sha256"].items():
        assert digest(ROOT / name) == value, name
    for name, value in REVIEWED.items():
        assert manifest["source_sha256"][name] == value, name

    configurations = roster["configurations"]
    fractions = [-.8, -.2, -1e-5, 0, 1e-5, .2, .8]
    semantics = ("stationary", "current_episode_only")
    assert roster["threshold_fractions"] == fractions
    assert roster["state_inputs"] == [-.05, 0, .05, .25, .8]
    assert roster["activity_inputs"] == [.08, .3]
    assert [c["name"] for c in configurations] == ["short", "baseline", "long"]
    inverse_expected = Counter((c["name"], f, s) for c in configurations for f in fractions for s in semantics)
    state_expected = Counter((*key, x) for key in inverse_expected for x in roster["state_inputs"])
    activity_expected = Counter(
        (c["name"], f, "stationary", x, t)
        for c in configurations for f in fractions for x in roster["activity_inputs"]
        for t in [0., c["delay"] / 2, c["delay"], 1.5 * c["delay"], .75, 2., 5., 8.]
    )
    assert Counter(identity(row) for row in result["inverse_rows"]) == inverse_expected
    assert Counter((*identity(row), row["x"]) for row in result["state_rows"]) == state_expected
    assert Counter((*identity(row), row["x"], row["time"]) for row in result["activity_rows"]) == activity_expected
    counts = {"inverse": 42, "states": 210, "activity": 336}
    assert result["expected_rows"] == result["actual_rows"] == manifest["expected_rows"] == counts
    assert len(result["checks"]) == 2934
    assert result["exceptions"] == result["failed_check_indices"] == []

    coverage = []
    def check_indices(indices, parent, fields):
        for index in indices:
            row = result["checks"][index]
            assert row["identity"] == {field: parent[field] for field in fields}
            coverage.append(index)

    for row in result["configuration_rows"]:
        check_indices([row["boundary_check"]], {"configuration": row["configuration"]["name"]}, ["configuration"])
    for row in result["inverse_rows"]:
        check_indices(row["checks"], row, ["configuration", "threshold_fraction", "semantic"])
        assert len(row["checks"]) == (9 if row["semantic"] == "stationary" else 11)
        solution = row["solution"]
        assert solution["cost"] == row["cost_input"] > 0
        assert dec(row["cost_input"]) == dec(row["cost_exact_binary_80digit"])
        assert solution["semantic"] == row["semantic"]
        assert solution["cost_interval"][0] < solution["cost"] < solution["cost_interval"][1]
        assert solution["q_derivative"] > 0 and 0 < solution["rho"] < 1
        assert solution["dc_dcost"] < 0 and solution["db_dcost"] < 0
        if row["semantic"] == "stationary":
            assert row["next_continuation_input"] is solution["next_continuation"] is None
            assert solution["dc_dnext"] is solution["db_dnext"] is None
        else:
            assert solution["next_continuation"] == row["next_continuation_input"]
            assert solution["dc_dnext"] > 0 and solution["db_dnext"] > 0

    inverse_lookup = {identity(row): row["solution"] for row in result["inverse_rows"]}
    traces = []
    for row in result["state_rows"]:
        check_indices(row["checks"] + row["risk_trace_one_sided_checks"], row,
                      ["configuration", "threshold_fraction", "semantic", "x"])
        actual = row["actual"]
        assert actual["solution"] == inverse_lookup[identity(row)]
        c = actual["solution"]["threshold"]
        expected_trace = abs(row["x"] - c) <= roster["risk_trace_collar"]
        expected_status = ("boundary_trace_refusal" if expected_trace else
                           ("continuation" if row["x"] > c else "immediate_intervention"))
        assert actual["risk_derivative_status"] == expected_status
        assert row["two_sided_risk_derivative_claimed"] == (not expected_trace)
        assert len(row["risk_trace_one_sided_checks"]) == (2 if expected_trace else 0)
        if expected_trace:
            assert actual["risk_cost_derivative"] is None
            traces.append({"case": identity(row), "x": row["x"], "threshold": c})
        else:
            assert actual["risk_cost_derivative"] is not None
        assert actual["value_cost_derivative"] == -actual["risk"]
        assert actual["financial_parameters_frozen"] is True
        assert actual["financial_parameter_gradients_implemented"] is False
        if row["x"] <= c:
            assert actual["value"] == actual["solution"]["boundary_value"]
            assert actual["value_x"] == 0
    assert len(traces) == result["risk_trace_rows"] == 6
    for row in result["activity_rows"]:
        check_indices(row["checks"], row, ["configuration", "threshold_fraction", "semantic", "x", "time"])
        assert len(row["checks"]) == 4
        assert row["semantic"] == "stationary"
        assert 1 <= row["generations_evaluated"] <= 256
    assert Counter(coverage) == Counter(range(2934))

    recalculated = []
    for index, row in enumerate(result["checks"]):
        primary_limit, relative_limit, floor, absolute_gate = GATES[row["gate"]]
        actual, reference = dec(row["actual"]), dec(row["reference_80digit"])
        assert actual.is_finite() and reference.is_finite()
        absolute = abs(actual - reference)
        normalized = absolute / (1 + abs(reference))
        relative = None if reference == 0 else absolute / abs(reference)
        use_relative = relative_limit is not None and abs(reference) >= Decimal(floor)
        passed = ((absolute if absolute_gate else normalized) <= Decimal(primary_limit)
                  and (not use_relative or relative <= Decimal(relative_limit)))
        assert row["primary_uses_absolute_error"] == absolute_gate
        assert row["primary_limit"] == float(primary_limit)
        assert row["relative_limit"] == (None if relative_limit is None else float(relative_limit))
        assert row["relative_gate_applied"] == use_relative
        assert row["passed"] == passed is True, (index, row["label"])
        assert close_saved(row["absolute_error"], absolute)
        assert close_saved(row["normalized_error"], normalized)
        if relative is None:
            assert row["relative_error"] is None
        else:
            assert close_saved(row["relative_error"], relative)
        recalculated.append({
            "index": index, "gate": row["gate"], "label": row["label"],
            "identity": row["identity"], "actual": row["actual"],
            "reference_80digit": row["reference_80digit"],
            "absolute_error": float(absolute), "normalized_error": float(normalized),
            "relative_error": None if relative is None else float(relative),
            "relative_gate_applied": use_relative,
        })

    assert len(result["negative_controls"]) == 105
    negative = []
    for row in result["negative_controls"]:
        reference = dec(row["reference"])
        separation = abs(dec(row["wrong_derivative"]) - reference) / (1 + abs(reference))
        assert close_saved(row["normalized_separation"], separation)
        negative.append({**row, "recomputed_separation": float(separation)})
    for group in result["negative_control_summary"]:
        kind = group["type"]
        threshold = .001 if kind == "wrong_stationary_rho_for_current_only" else .0001
        rows = [row for row in negative if row["configuration"] == group["configuration"] and row["type"] == kind]
        assert len(rows) == (7 if kind == "wrong_stationary_rho_for_current_only" else 28)
        maximum = max(row["recomputed_separation"] for row in rows)
        assert group["required_above"] == threshold
        assert maximum > threshold and group["passed"] is True
        assert math.isclose(group["maximum_normalized_separation"], maximum, rel_tol=2e-13)
    assert len(result["negative_control_summary"]) == 6
    assert len(result["rejection_checks"]) == 20
    assert len({row["label"] for row in result["rejection_checks"]}) == 20
    assert all(row["passed"] and row["reason"] for row in result["rejection_checks"])

    for key, value in result["summary"].items():
        assert summary[key] == value, key
    assert result["passed"] is result["summary"]["passed"] is True
    assert result["financial_parameter_gradients"] is False
    assert result["current_only_future_activity_defined"] is False
    assert result["global_external_cost_phase_numerically_qualified"] is False
    maxima = {}
    for gate in GATES:
        rows = [row for row in recalculated if row["gate"] == gate]
        maxima[gate] = {
            "checks": len(rows),
            "maximum_normalized": max(rows, key=lambda r: r["normalized_error"]),
            "maximum_relative_any_nonzero": max((r for r in rows if r["relative_error"] is not None),
                                                key=lambda r: r["relative_error"], default=None),
            "maximum_gated_relative": max((r for r in rows if r["relative_gate_applied"]),
                                           key=lambda r: r["relative_error"], default=None),
        }
        observed = maxima[gate]["maximum_normalized"]["normalized_error"]
        assert math.isclose(observed, summary["max_normalized_error_by_gate"][gate], rel_tol=2e-13, abs_tol=2e-25)

    return {
        "schema": "hepta.hcsn.independent-local-cost-evidence-audit.v1",
        "result_sha256": EXPECTED_RESULT, "manifest_sha256": EXPECTED_MANIFEST,
        "all_15_source_hashes_and_5_reviewed_source_identities_match": True,
        "all_roster_keys_and_check_references_verified": True,
        "all_2934_saved_checks_independently_recomputed_and_pass": True,
        "inverse_rows": 42, "state_rows": 210, "activity_rows": 336,
        "risk_trace_rows": traces, "negative_control_rows": 105,
        "negative_control_groups": result["negative_control_summary"],
        "rejection_checks_verified": 20, "exceptions": 0, "failed_checks": 0,
        "maxima_by_gate": maxima,
        "original_qualification_wall_seconds": result["wall_seconds"],
        "audit_wall_seconds": time.monotonic() - began,
        "candidate_imports": 0, "oracle_imports": 0,
        "new_fits": 0, "new_model_forwards": 0, "new_numerical_qualifications": 0,
        "scope": "Saved-evidence arithmetic and source audit only; local frozen-financial-parameter operator, not global phase or task training",
    }


if __name__ == "__main__":
    with localcontext() as ctx:
        ctx.prec = 100
        audited = audit()
    output = ROOT / "hx_cost_boundary_independent_audit.json"
    with output.open("x") as handle:
        json.dump(audited, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({key: value for key, value in audited.items() if key != "maxima_by_gate"}, indent=2))
