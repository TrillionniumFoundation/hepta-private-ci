"""SOURCE_ONLY finite qualification menu for the observed-terminal gate.
An external owner must retain this journal on success or failure. No model import.
"""
from dataclasses import asdict
from fractions import Fraction as F
from math import nextafter
from unittest.mock import patch

import training_dyadic_gate as gate
from global_ndu_embedding import EmbeddedValue


def require(condition, message):
    if not condition:
        raise ArithmeticError(message)


def reference(row, old, candidate, beta, expected_accept):
    result, journal = row["_returned_object"], row["journal"]
    record = row["reference"] = {}
    exact = [tuple(F.from_float(value) for value in values) for values in (old, candidate)]
    means = [sum(values, F(0)) / 128 for values in exact]
    seconds = [sum((value * value for value in values), F(0)) / 128 for values in exact]
    variances = [second - mean * mean for mean, second in zip(means, seconds)]
    record.update(means=means, seconds=seconds, variances=variances)
    b = F.from_float(beta)
    require(result.beta == b and result.delta == 1, "original binary64 objective")
    if beta == 0.1:
        require(result.beta == F(3602879701896397, 2**55)
                and result.beta != F(1, 10), "binary64 beta must not become decimal 1/10")
    stages = journal["old_root"]["completed_fraction_stages"]
    lower, upper = F(stages["sqrt_lower"]), F(stages["sqrt_upper"])
    record.update(root_lower=lower, root_upper=upper)
    require(lower * lower <= 1 + variances[0] <= upper * upper
            and 0 <= upper - lower <= F(1, 2**64), "independent exact root enclosure")
    eta, scale = means[0], (lower + upper) / 2
    require(result.aux_eta == eta and result.aux_lambda == scale, "one old auxiliary pair")
    direct = []
    for values in exact:
        atoms = tuple(value - b * (value - eta)**2 / (2 * scale) for value in values)
        direct.append(sum(atoms, F(0)) / 128 + b - b * (scale + 1 / scale) / 2)
    gap = b * ((upper - lower) / 2)**2 / (2 * scale)
    expected_lower = direct[1] - direct[0] - gap
    record.update(atomwise_G=direct, old_gap_upper=gap, improvement_lower=expected_lower)
    require((result.old_embedded_value, result.candidate_embedded_value) == tuple(direct)
            and result.embedded_gain == direct[1] - direct[0]
            and result.old_gap_upper == gap and result.improvement_lower == expected_lower,
            "atomwise reference differs from moment implementation")
    require(result.accepted is expected_accept and result.accepted == (expected_lower > 0),
            "strict acceptance result")
    require(journal["old_moments"]["binary64_hex_prefix"] == [x.hex() for x in old]
            and journal["candidate_moments"]["binary64_hex_prefix"] == [x.hex() for x in candidate],
            "complete ordered binary64 witnesses")
    old_prepared = journal["old_embedding"]["prepared_result"]
    candidate_prepared = journal["candidate_embedding"]["prepared_result"]
    require(type(old_prepared) is EmbeddedValue and type(candidate_prepared) is EmbeddedValue
            and old_prepared.eta == eta and candidate_prepared.eta == eta
            and old_prepared.scale == scale and candidate_prepared.scale == scale,
            "both actual embedding calls use the old auxiliary pair")
    rows = (journal, journal["old_moments"], journal["candidate_moments"],
            journal["old_root"], journal["old_embedding"], journal["candidate_embedding"])
    require([item["checked_operations"] for item in rows] == [10, 388, 388, 13, 19, 19],
            "exact successful checked-operation counts")
    require(journal["total_checked_operations"] == 837
            and journal["maximum_all_fraction_bits"] <= 256
            and journal["old_root"]["maximum_root_integer_bits"] <= 253,
            "original bounded arithmetic contracts")
    if old == candidate:
        require(not result.accepted and result.embedded_gain == 0
                and result.improvement_lower <= 0, "identical law cannot pass")
    row["reference"] = gate.json_evidence(record)


def comparison(report, label, old, candidate, beta, expected_accept=None, refusal_spec=None):
    row = dict(label=label, status="ENTERED", journal={}, result=None)
    if refusal_spec is not None:
        stage, message, index, prefix = refusal_spec
        row["expected_refusal"] = dict(stage=stage, error_type="ValueError",
            message=message, current_index=index, binary64_hex_prefix=list(prefix))
    report["rows"].append(row)
    report["real_comparison_entries"] += 1
    try:
        result = gate.compare_observed_terminals(old, candidate, beta, row["journal"])
    except BaseException as error:
        row.update(status="RAISED", error_type=type(error).__name__, error=str(error)[:512])
        if refusal_spec is None:
            raise
        journal = row["journal"]
        first = dict(type="ValueError", message=message)
        require(type(error) is ValueError and str(error) == message
                and journal["status"] == "REFUSED" and journal["first_error"] == first,
                "exact input refusal and outer first_error")
        require(journal["mode"] == "observed_binary64_acceptance"
                and journal["checked_operations"] == 0 and journal["current_operation"] is None
                and journal["prepared_result"] is None and journal["returned_values"] == {}
                and all(journal[key] == {} for key in
                        ("old_root", "old_embedding", "candidate_embedding"))
                and "auxiliary_pair" not in journal and row["result"] is None,
                "refusal must precede root, embedding and returned result")
        if stage == "beta":
            require(journal["old_moments"] == {} and journal["candidate_moments"] == {}
                    and "beta_binary64_hex" not in journal and index is None and prefix == (),
                    "beta refusal must precede both observed reducers")
        else:
            require(stage in ("old_moments", "candidate_moments")
                    and journal["beta_binary64_hex"] == beta.hex(), "declared reducer stage")
            failed = journal[stage]
            require(failed["status"] == "REFUSED" and failed["first_error"] == first
                    and failed["mode"] == "observed_binary64_moments"
                    and failed["current_index"] == index
                    and failed["binary64_hex_prefix"] == list(prefix)
                    and failed["checked_operations"] == 0 and failed["current_operation"] is None
                    and failed["prepared_result"] is None,
                    "exact reducer refusal, index and observed hex prefix")
            if stage == "old_moments":
                require(journal["candidate_moments"] == {}, "candidate must not enter after old refusal")
            else:
                previous = journal["old_moments"]
                require(previous["status"] == "COMPLETE" and previous["first_error"] is None
                        and previous["checked_operations"] == 388
                        and previous["current_index"] is None
                        and previous["binary64_hex_prefix"] == [value.hex() for value in old]
                        and previous["prepared_result"] ==
                            dict(mean=F(-1), second=F(1), variance=F(0)),
                        "candidate refusal follows the fixed complete old law")
        row["status"] = "EXPECTED_REFUSAL"
        report["expected_refusals"] += 1
    else:
        row.update(status="RETURNED", result=gate.json_evidence(asdict(result)))
        report["direct_returns"] += 1
        require(refusal_spec is None, "invalid input unexpectedly returned")
        row["_returned_object"] = result
        try:
            reference(row, old, candidate, beta, expected_accept)
        finally:
            del row["_returned_object"]
        row["status"] = "PASS"


class RecordingEvidence:
    """Only a document-interface fixture; it does not claim disk durability."""
    def __init__(self, document_error=None, reporting_error=None):
        self.documents, self.secondary_errors = [], []
        self.document_error, self.reporting_error = document_error, reporting_error

    def document(self, name, value):
        self.documents.append((name, value))
        if self.document_error is not None:
            raise self.document_error
        return dict(file=name, fixture_only=True)

    def record_retention_failure(self, scope, error):
        self.secondary_errors.append((scope, error))
        if self.reporting_error is not None:
            raise self.reporting_error


def retention_cases(report, values, improved):
    for mode in ("saved_before_return", "successful_gate_document_failure",
                 "primary_and_retention_failure", "primary_and_retention_and_reporting_failure"):
        row = dict(label=mode, status="ENTERED", fixture_only=True, documents=[])
        report["rows"].append(row)
        primary = ValueError("fixed first gate failure")
        secondary = OSError("fixed witness write failure")
        tertiary = RuntimeError("fixed failure reporting failure")
        evidence = RecordingEvidence(
            None if mode == "saved_before_return" else secondary,
            tertiary if mode.endswith("and_reporting_failure") else None)
        primary_mode = mode.startswith("primary_and")
        caught, returned = None, None
        try:
            if primary_mode:
                report["injected_comparison_entries"] += 1
                with patch.object(gate, "compare_observed_terminals", side_effect=primary):
                    returned = gate.compare_and_retain(
                        values, improved, 0.1, evidence, "fixture.trial.0",
                        "old-generation", "new-generation")
            else:
                report["real_comparison_entries"] += 1
                returned = gate.compare_and_retain(
                    values, improved, 0.1, evidence, "fixture.trial.0",
                    "old-generation", "new-generation")
        except BaseException as error:
            caught = error
            row.update(error_type=type(error).__name__, error=str(error)[:512])
        else:
            result, artifact = returned
            row["returned"] = dict(result=gate.json_evidence(asdict(result)), artifact=artifact)
        finally:
            row["documents"] = evidence.documents
            row["secondary_errors"] = [
                dict(scope=scope, error_type=type(error).__name__, error=str(error)[:512])
                for scope, error in evidence.secondary_errors]
        if mode == "saved_before_return":
            require(caught is None and returned is not None and returned[0].accepted,
                    "witness must precede successful return")
        else:
            expected = primary if primary_mode else secondary
            require(caught is expected, "original error object must remain primary")
            if primary_mode:
                require(evidence.secondary_errors == [("dyadic_trial_witness", secondary)],
                        "actual secondary object reached the approved error-recording interface")
        require(len(evidence.documents) == 1, "no repeated witness write")
        if not primary_mode:
            require(evidence.documents[0][1]["gate"]["status"] == "COMPLETE",
                    "completed gate journal retained before document outcome")
            report["wrapper_arithmetic_returns"] += 1
        row["status"] = "PASS"


def qualify(report):
    if type(report) is not dict or report:
        raise ValueError("fresh qualification report required")
    report.update(schema="hepta.training-dyadic-qualification.v2", status="STARTED",
                  rows=[], real_comparison_entries=0, direct_returns=0, wrapper_arithmetic_returns=0,
                  expected_refusals=0, injected_comparison_entries=0,
                  model_calls=0, provider_calls=0, H_calls=0,
                  real_training_executed=False, durability_executed=False, first_error=None)
    same = (-1.0,) * 128
    up = (-0.5,) * 128
    endpoints = (-2.25,) * 64 + (-0.25,) * 64
    varied = tuple(-0.25 - index / 64 for index in range(128))
    changed = tuple(value if index == 0 else value + 1 / 128
                    for index, value in enumerate(varied))
    try:
        valid = [
            ("identical_constant", same, same, 0.1, False),
            ("constant_improvement", same, up, 0.1, True),
            ("constant_regression", same, (-1.5,) * 128, 0.1, False),
            ("mean_arm_variance_does_not_penalize", endpoints, same, 0.0, True),
            ("same_mean_variance_improvement", endpoints, (-1.25,) * 128, 0.1, True),
            ("identical_maximum_variance", endpoints, endpoints, 0.1, False),
            ("single_ulp_improvement", same, (nextafter(-1.0, 0.0),) * 128, 0.1, True),
            ("lower_support_endpoint", (-2.25,) * 128, (-2.25,) * 128, 0.1, False),
            ("upper_support_endpoint", (-0.25,) * 128, (-0.25,) * 128, 0.1, False),
            ("nonconstant_pointwise_improvement", varied, changed, 0.1, True),
        ]
        for label, old, candidate, beta, accepted in valid:
            comparison(report, label, old, candidate, beta, accepted)
        shape_error = "exact tuple of 128 observed binary64 terminals required"
        type_error = "Python binary64 float required"
        finite_error = "finite observed terminal required"
        support_error = "observed terminal outside [-9/4,-1/4]"
        beta_error = "original binary64 beta 0.0 or 0.1 required"
        below, above = nextafter(-2.25, float("-inf")), nextafter(-0.25, 0.0)
        invalid = [
            ("old_count_127", same[:-1], up, 0.1,
             ("old_moments", shape_error, None, ())),
            ("candidate_count_129", same, up + up[:1], 0.1,
             ("candidate_moments", shape_error, None, ())),
            ("list_is_not_exact_tuple", list(same), up, 0.1,
             ("old_moments", shape_error, None, ())),
            ("integer_is_not_binary64", (-1,) + same[1:], up, 0.1,
             ("old_moments", type_error, 0, ())),
            ("old_nan", (float("nan"),) + same[1:], up, 0.1,
             ("old_moments", finite_error, 0, ("nan",))),
            ("old_infinity", (float("-inf"),) + same[1:], up, 0.1,
             ("old_moments", finite_error, 0, ("-inf",))),
            ("below_support", (below,) + same[1:], up, 0.1,
             ("old_moments", support_error, 0, (below.hex(),))),
            ("above_support", (above,) + same[1:], up, 0.1,
             ("old_moments", support_error, 0, (above.hex(),))),
            ("decimal_fraction_beta", same, up, F(1, 10),
             ("beta", beta_error, None, ())),
            ("boolean_beta", same, up, False,
             ("beta", beta_error, None, ())),
            ("other_binary64_beta", same, up, nextafter(0.1, 1.0),
             ("beta", beta_error, None, ())),
            ("candidate_boolean", same, (True,) + up[1:], 0.1,
             ("candidate_moments", type_error, 0, ())),
            ("candidate_nan", same, (float("nan"),) + up[1:], 0.1,
             ("candidate_moments", finite_error, 0, ("nan",))),
        ]
        for label, old, candidate, beta, refusal_spec in invalid:
            comparison(report, label, old, candidate, beta, refusal_spec=refusal_spec)
        retention_cases(report, same, up)
        require(len(report["rows"]) == 27 and report["real_comparison_entries"] == 25
                and report["direct_returns"] == 10 and report["expected_refusals"] == 13
                and report["wrapper_arithmetic_returns"] == 2
                and report["injected_comparison_entries"] == 2, "fixed finite menu counts")
        report["status"] = "COMPLETE"
    except BaseException as error:
        report["status"] = "FAILED"
        report["first_error"] = dict(type=type(error).__name__, message=str(error)[:512])
        raise
    return gate.json_evidence(report)


if __name__ == "__main__":
    raise SystemExit("No standalone PASS entry: invoke qualify(report) through a reviewed evidence owner.")
