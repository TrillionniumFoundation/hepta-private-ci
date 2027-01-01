"""Conditional finite-law improvement gate for 128 observed binary64 terminals.
The target is reconstruction reward; physical laws, fees and activation are separate.
"""
from dataclasses import asdict, dataclass, is_dataclass
from fractions import Fraction as F
from math import isfinite
import sys

from global_ndu_embedding import embedding_value
from joint_moment_state import Evaluation, Work
from risk_interval import risk_interval

ATOM_COUNT = 128
PAYOFF_BOX = (F(-9, 4), F(-1, 4))


@dataclass(frozen=True)
class GateResult:
    accepted: bool
    beta: F
    delta: F
    aux_eta: F
    aux_lambda: F
    old_gap_upper: F
    old_embedded_value: F
    candidate_embedded_value: F
    embedded_gain: F
    improvement_lower: F


def _observed_moments(values, journal):
    with Work(journal, "observed_binary64_moments") as work:
        journal.update(schema="hepta.observed-binary64-moments.v1",
                       expected_atoms=ATOM_COUNT, equal_atom_probability="1/128",
                       current_index=None, binary64_hex_prefix=[], prepared_result=None)
        if type(values) is not tuple or len(values) != ATOM_COUNT:
            raise ValueError("exact tuple of 128 observed binary64 terminals required")
        total, total_square = F(0), F(0)
        for index, value in enumerate(values):
            journal["current_index"] = index
            if type(value) is not float:
                raise ValueError("Python binary64 float required")
            journal["binary64_hex_prefix"].append(value.hex())
            if not isfinite(value):
                raise ValueError("finite observed terminal required")
            exact = work.number(F.from_float(value))
            if not PAYOFF_BOX[0] <= exact <= PAYOFF_BOX[1]:
                raise ValueError("observed terminal outside [-9/4,-1/4]")
            total = work.op("add", total, exact)
            square = work.op("mul", exact, exact)
            total_square = work.op("add", total_square, square)
        mean = work.op("div", total, F(ATOM_COUNT))
        second = work.op("div", total_square, F(ATOM_COUNT))
        variance = work.op("sub", second, work.op("mul", mean, mean))
        if variance < 0:
            raise ArithmeticError("exact observed variance is negative")
        result = Evaluation(mean, second, variance)
        journal["current_index"] = None
        journal["prepared_result"] = asdict(result)
        return work.finish(result)


def compare_observed_terminals(old_values, candidate_values, beta, journal):
    """Use one old-law auxiliary pair for both G values and subtract the old gap."""
    with Work(journal, "observed_binary64_acceptance") as work:
        journal.update(schema="hepta.observed-binary64-acceptance.v1",
                       target="128_equal_weight_observed_reconstruction_terminals",
                       fees_included=False, ideal_real_model_error_certified=False,
                       deployment_law_certified=False, old_moments={}, candidate_moments={},
                       old_root={}, old_embedding={}, candidate_embedding={},
                       returned_values={}, prepared_result=None)
        binary_format = (sys.float_info.radix, sys.float_info.mant_dig,
                         sys.float_info.min_exp, sys.float_info.max_exp)
        journal["python_float_format"] = binary_format
        if binary_format != (2, 53, -1021, 1024):
            raise ValueError("binary64 Python float format required")
        if type(beta) is not float or beta not in (0.0, 0.1):
            raise ValueError("original binary64 beta 0.0 or 0.1 required")
        journal["beta_binary64_hex"] = beta.hex()
        exact_beta, delta = work.number(F.from_float(beta)), F(1)
        old = _observed_moments(old_values, journal["old_moments"])
        candidate = _observed_moments(candidate_values, journal["candidate_moments"])
        root = risk_interval(old, exact_beta, delta, 64, journal["old_root"])
        journal["returned_values"]["old_root"] = asdict(root)
        aux_eta = old.mean
        aux_lambda = work.op("div", work.op("add", root.sqrt_lower, root.sqrt_upper), F(2))
        radius = work.op("div", work.op("sub", root.sqrt_upper, root.sqrt_lower), F(2))
        coefficient = work.op("div", exact_beta, work.op("mul", F(2), aux_lambda))
        old_gap = work.op("mul", coefficient, work.op("mul", radius, radius))
        journal["auxiliary_pair"] = dict(eta=aux_eta, scale=aux_lambda,
                                         root_radius=radius, old_gap_upper=old_gap)
        old_g = embedding_value(old, exact_beta, delta, aux_eta, aux_lambda,
                                PAYOFF_BOX, journal["old_embedding"])
        journal["returned_values"]["old_embedding"] = asdict(old_g)
        candidate_g = embedding_value(candidate, exact_beta, delta, aux_eta, aux_lambda,
                                      PAYOFF_BOX, journal["candidate_embedding"])
        journal["returned_values"]["candidate_embedding"] = asdict(candidate_g)
        gain = work.op("sub", candidate_g.value, old_g.value)
        lower = work.op("sub", gain, old_gap)
        result = GateResult(lower > 0, exact_beta, delta, aux_eta, aux_lambda, old_gap,
                            old_g.value, candidate_g.value, gain, lower)
        journal["prepared_result"] = asdict(result)
        journals = (journal, journal["old_moments"], journal["candidate_moments"],
                    journal["old_root"], journal["old_embedding"], journal["candidate_embedding"])
        journal["total_checked_operations"] = sum(row["checked_operations"] for row in journals)
        journal["maximum_all_fraction_bits"] = max(row["maximum_fraction_bits"] for row in journals)
        return work.finish(result)


def json_evidence(value):
    """Encode exact rationals without decimal rounding; inputs are bounded journals."""
    if type(value) is F:
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if is_dataclass(value):
        return json_evidence(asdict(value))
    if type(value) is dict:
        return {key: json_evidence(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [json_evidence(item) for item in value]
    if value is None or type(value) in (str, bool, int):
        return value
    raise TypeError("unexpected dyadic evidence value")


def compare_and_retain(old_values, candidate_values, beta, evidence, trial_label,
                       old_generation, candidate_generation):
    """Save the full witness through Evidence.document before accepting a trial.
    That interface fsyncs the file, without a parent-directory durability barrier.
    """
    journal = {}
    witness = dict(schema="hepta.training-dyadic-trial.v1",
                       old_generation=old_generation, candidate_generation=candidate_generation,
                       trial_label=trial_label, gate=journal,
                       physical_law_admission=False, fees_included=False,
                       production_activation=False)
    name = "DYADIC." + trial_label + ".json"
    try:
        result = compare_observed_terminals(old_values, candidate_values, beta, journal)
    except BaseException:
        try:
            evidence.document(name, json_evidence(witness))
        except BaseException as retention_error:
            try:
                evidence.record_retention_failure("dyadic_trial_witness", retention_error)
            except BaseException:
                pass
        raise
    artifact = evidence.document(name, json_evidence(witness))
    return result, artifact
