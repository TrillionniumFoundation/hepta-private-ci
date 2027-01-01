"""SOURCE_ONLY recentering of one saved successful training gate witness.
No filesystem, model, provider, square-root or old-candidate calls.
The caller separately retains the raw input and binds the original training run.
"""
from fractions import Fraction as F
import hashlib
import json
import re

GATE_SHA256 = "c741e95db1edd93f2ffc2e9595ef83286d5a3b176d0f58eec8eca7085c416c6a"
MAX_RAW = 262144
MAX_BITS = 1024
MAX_OPERATIONS = 4096
BETA = F(3602879701896397, 1 << 55)
LO, HI = F(-9, 4), F(-1, 4)
HEX_TERMINAL = re.compile(r"-0x1\.([0-9a-f]{13})p(-2|-1|\+0|\+1)\Z")
PIN = re.compile(r"[0-9a-f]{64}\Z")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _same(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return left.keys() == right.keys() and all(_same(left[k], right[k]) for k in left)
    if type(left) is list:
        return len(left) == len(right) and all(_same(a, b) for a, b in zip(left, right))
    return left == right


def _eq(journal, label, actual, expected):
    row = dict(label=label, actual=actual, expected=expected, passed=None)
    journal["checks"].append(row)
    row["passed"] = _same(actual, expected)
    _require(row["passed"], "saved witness mismatch: " + label)


def _decimal(text, positive=False):
    _require(type(text) is str and 1 <= len(text) <= 160, "bounded decimal integer")
    _require(re.fullmatch(r"-?(0|[1-9][0-9]*)", text) is not None, "canonical decimal integer")
    value = int(text)
    _require(str(value) == text and abs(value).bit_length() <= 512, "decimal integer bit bound")
    _require(not positive or value > 0, "positive denominator")
    return value


def _fraction(value):
    _require(type(value) is dict and set(value) == {"numerator", "denominator"},
             "exact decimal Fraction wire required")
    n, d = _decimal(value["numerator"]), _decimal(value["denominator"], True)
    result = F(n, d)
    _require((result.numerator, result.denominator) == (n, d), "reduced Fraction wire")
    return result


def _no_float(text):
    raise ValueError("JSON floating or nonfinite scalar forbidden")


def _pairs(items):
    result = {}
    _require(len(items) <= 128, "JSON object member bound")
    for key, value in items:
        _require(type(key) is str and len(key) <= 256 and key not in result,
                 "unique bounded JSON key")
        result[key] = value
    return result


def _shape(value):
    stack, count = [(value, 0)], 0
    while stack:
        item, depth = stack.pop()
        count += 1
        _require(depth <= 24 and count <= 20000, "JSON structure bound")
        if type(item) is dict:
            stack.extend((v, depth + 1) for v in item.values())
        elif type(item) is list:
            _require(len(item) <= 1024, "JSON list bound")
            stack.extend((v, depth + 1) for v in item)
        elif type(item) is str:
            _require(len(item) <= 1024, "JSON text bound")
        else:
            _require(item is None or type(item) in (bool, int), "JSON scalar type")
    return count

class Arithmetic:
    def __init__(self, journal):
        self.journal = journal

    def number(self, value):
        _require(type(value) is F, "internal exact Fraction")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.journal["maximum_fraction_bits"] = max(self.journal["maximum_fraction_bits"], bits)
        _require(bits <= MAX_BITS, "postprocessor fraction bit bound")
        return value

    def op(self, mode, left, right):
        self.number(left)
        self.number(right)
        self.journal["current_operation"] = dict(mode=mode, left=left, right=right)
        _require(self.journal["operations"] < MAX_OPERATIONS, "postprocessor operation bound")
        self.journal["operations"] += 1
        if mode == "add":
            value = left + right
        elif mode == "sub":
            value = left - right
        elif mode == "mul":
            value = left * right
        elif mode == "div":
            _require(right != 0, "postprocessor zero divisor")
            value = left / right
        else:
            raise ValueError("unknown arithmetic mode")
        self.number(value)
        self.journal["current_operation"] = None
        return value


def _terminal(text):
    _require(type(text) is str, "binary64 hex string")
    match = HEX_TERMINAL.fullmatch(text)
    _require(match is not None, "canonical normal negative binary64 terminal")
    mantissa = (1 << 52) + int(match.group(1), 16)
    exponent = int(match.group(2))
    value = F(-mantissa, 1 << (52 - exponent))
    _require(LO <= value <= HI, "terminal outside original payoff box")
    _require((1 << 54) % value.denominator == 0, "terminal lattice")
    return value


def _moments(saved, label, journal, calc):
    row = dict(current_index=None, atoms=[], mean=None, second=None, variance=None)
    journal["moments"][label] = row
    _require(type(saved) is dict and saved.get("status") == "COMPLETE",
             "complete saved moments required")
    _require({"first_error", "current_index", "prepared_result"} <= set(saved),
             "saved moment completion fields")
    _eq(journal, label + ".first_error", saved.get("first_error"), None)
    _eq(journal, label + ".expected_atoms", saved.get("expected_atoms"), 128)
    _eq(journal, label + ".probability", saved.get("equal_atom_probability"), "1/128")
    _eq(journal, label + ".current_index", saved.get("current_index"), None)
    values = saved.get("binary64_hex_prefix")
    _require(type(values) is list and len(values) == 128, "complete terminal hex prefix")
    total, second_total = F(0), F(0)
    for index, text in enumerate(values):
        row["current_index"] = index
        atom = dict(index=index, hex=text, exact=None, sum_before=total,
                    second_before=second_total, sum_after=None, second_after=None)
        row["atoms"].append(atom)
        atom["exact"] = value = calc.number(_terminal(text))
        total = calc.op("add", total, value)
        atom["sum_after"] = total
        square = calc.op("mul", value, value)
        second_total = calc.op("add", second_total, square)
        atom["second_after"] = second_total
    row["mean"] = mean = calc.op("div", total, F(128))
    row["second"] = second = calc.op("div", second_total, F(128))
    row["variance"] = variance = calc.op("sub", second, calc.op("mul", mean, mean))
    _require(variance >= 0, "negative recomputed variance")
    prepared = saved.get("prepared_result")
    _require(type(prepared) is dict and set(prepared) == {"mean", "second", "variance"},
             "complete prepared moments")
    for name, actual in (("mean", mean), ("second", second), ("variance", variance)):
        _eq(journal, label + "." + name, _fraction(prepared[name]), actual)
    _require((1 << 61) % mean.denominator == 0, "mean lattice")
    row["current_index"] = None
    return mean, second, variance


def _embedded(mean, variance, beta, eta, scale, calc, label):
    row = dict(mean=mean, variance=variance, beta=beta, eta=eta, scale=scale,
               stages={}, result=None)
    calc.journal["embeddings"][label] = row
    stages = row["stages"]
    stages["offset"] = offset = calc.op("sub", mean, eta)
    stages["offset_square"] = square = calc.op("mul", offset, offset)
    stages["centered"] = centered = calc.op("add", variance, square)
    stages["twice_scale"] = twice = calc.op("mul", F(2), scale)
    stages["coefficient"] = coefficient = calc.op("div", beta, twice)
    stages["penalty"] = penalty = calc.op("mul", coefficient, centered)
    stages["terminal"] = terminal = calc.op("sub", mean, penalty)
    stages["half_beta"] = half = calc.op("div", beta, F(2))
    stages["reciprocal"] = reciprocal = calc.op("div", F(1), scale)
    stages["scale_sum"] = scale_sum = calc.op("add", scale, reciprocal)
    stages["constant_penalty"] = cp = calc.op("mul", half, scale_sum)
    stages["constant"] = constant = calc.op("sub", beta, cp)
    stages["value"] = value = calc.op("add", terminal, constant)
    row["result"] = dict(mean=mean, variance=variance, eta=eta, scale=scale,
        terminal_expectation=terminal, outer_constant=constant, value=value)
    return row["result"]


def _saved_embedded(saved, expected, label, journal):
    _require(type(saved) is dict and set(saved) == set(expected), "complete embedded return")
    actual = journal["saved_fields"][label] = {}
    for name in expected:
        journal["current_saved_field"] = label + "." + name
        actual[name] = _fraction(saved[name])
    _eq(journal, label, actual, expected)
    journal["current_saved_field"] = None

def _root(gate, old, beta, journal, calc):
    row = journal["root"]
    saved = gate["returned_values"]["old_root"]
    prefix = row["saved_fields"] = {}
    _require(type(saved) is dict, "saved root return")
    _eq(journal, "root.precision_bits", saved.get("precision_bits"), 64)
    names = ("mean", "variance", "beta", "delta", "sqrt_lower", "sqrt_upper",
             "value_lower", "value_upper", "width_upper_bound")
    _require(set(saved) == set(names) | {"precision_bits"}, "complete root return")
    for name in names:
        row["current_field"] = name
        prefix[name] = _fraction(saved[name])
    row["current_field"] = None
    lower, upper = prefix["sqrt_lower"], prefix["sqrt_upper"]
    scale = 1 << 64
    row["scaled_lower"] = scaled_lower = calc.op("mul", lower, F(scale))
    row["scaled_upper"] = scaled_upper = calc.op("mul", upper, F(scale))
    _require(scaled_lower.denominator == scaled_upper.denominator == 1,
             "root endpoints must use the saved dyadic grid")
    floor, ceiling = scaled_lower.numerator, scaled_upper.numerator
    _require(0 < floor <= ceiling <= floor + 1, "root dyadic neighbor order")
    row["radicand"] = radicand = calc.op("add", F(1), old[2])
    numerator, denominator = radicand.numerator, radicand.denominator
    scaled_numerator = numerator << 128
    lower_square = floor * floor * denominator
    upper_square = ceiling * ceiling * denominator
    row["integer_products"] = dict(scaled_numerator=scaled_numerator,
                                  lower_square=lower_square, upper_square=upper_square)
    _require(max(scaled_numerator.bit_length(), lower_square.bit_length(),
                 upper_square.bit_length()) <= 512, "saved root integer bound")
    exact = lower_square == scaled_numerator
    _require(lower_square <= scaled_numerator <= upper_square,
             "saved root square enclosure")
    _require((exact and ceiling == floor) or
             (not exact and ceiling == floor + 1 and scaled_numerator < upper_square),
             "saved root exact or strict neighbor enclosure")
    expected_witness = dict(precision_bits=64, scale=scale, numerator=str(numerator),
        denominator=str(denominator), scaled_numerator=str(scaled_numerator),
        isqrt_operand=str(scaled_numerator // denominator), floor=str(floor),
        lower_square_product=str(lower_square), upper_numerator=str(ceiling),
        upper_square_product=str(upper_square), exact_square=exact)
    _eq(journal, "root.integer_witness", gate["old_root"].get("root_witness"), expected_witness)
    expected = dict(mean=old[0], variance=old[2], beta=beta, delta=F(1),
        sqrt_lower=lower, sqrt_upper=upper,
        value_lower=calc.op("sub", old[0], calc.op("mul", beta, calc.op("sub", upper, F(1)))),
        value_upper=calc.op("sub", old[0], calc.op("mul", beta, calc.op("sub", lower, F(1)))),
        width_upper_bound=calc.op("div", beta, F(scale)))
    _eq(journal, "root.return_fields", prefix, expected)
    row["midpoint"] = midpoint = calc.op("div", calc.op("add", lower, upper), F(2))
    row["radius"] = radius = calc.op("div", calc.op("sub", upper, lower), F(2))
    _require(1 <= midpoint <= 2 and radius in (F(0), F(1, 1 << 65)),
             "original mean/variance root domain")
    coefficient = calc.op("div", beta, calc.op("mul", F(2), midpoint))
    row["gap_upper"] = gap = calc.op("mul", coefficient, calc.op("mul", radius, radius))
    pair = gate.get("auxiliary_pair")
    _require(type(pair) is dict and set(pair) == {"eta", "scale", "root_radius", "old_gap_upper"},
             "saved auxiliary pair")
    actual_pair = row["saved_pair"] = {}
    for name in ("eta", "scale", "root_radius", "old_gap_upper"):
        row["current_field"] = name
        actual_pair[name] = _fraction(pair[name])
    _eq(journal, "root.auxiliary_pair", actual_pair,
        dict(eta=old[0], scale=midpoint, root_radius=radius, old_gap_upper=gap))
    row["current_field"] = None
    return midpoint, radius, coefficient, gap


def _binding(binding):
    keys = {"witness_sha256", "gate_source_sha256", "trial_label",
            "old_generation", "candidate_generation"}
    _require(type(binding) is dict and set(binding) == keys, "exact binding fields")
    for key in ("witness_sha256", "gate_source_sha256", "old_generation", "candidate_generation"):
        _require(type(binding[key]) is str and PIN.fullmatch(binding[key]) is not None,
                 "binding digest format")
    _require(binding["gate_source_sha256"] == GATE_SHA256, "original gate source declaration")
    _require(type(binding["trial_label"]) is str and 1 <= len(binding["trial_label"]) <= 256,
             "bounded trial label")

def recenter_saved_trial(raw, binding, journal):
    """Validate and extend one complete saved witness; return exact rational data.
    A false original acceptance is retained. This function never activates a policy.
    """
    _require(type(journal) is dict and not journal, "fresh caller-owned journal required")
    journal.update(schema="hepta.training-recenter.saved-witness.v1", status="STARTED",
        stage="BINDING", binding=None, input_bytes=None, input_sha256=None,
        checks=[], moments={}, root={}, embeddings={}, saved_fields={}, recenter={},
        current_saved_field=None, current_operation=None, operations=0,
        maximum_fraction_bits=0, result=None, first_error=None,
        model_calls=0, provider_calls=0, H_calls=0, sqrt_calls=0,
        old_candidate_calls=0, training_decisions_changed=0,
        physical_law_admitted=False, fees_included=False,
        ideal_real_model_error_certified=False, deployment_law_certified=False,
        source_bytes_independently_loaded=False, production_activation=False)
    calc = Arithmetic(journal)
    try:
        _binding(binding)
        journal["binding"] = dict(binding)
        journal["stage"] = "RAW_IDENTITY"
        _require(type(raw) is bytes, "exact raw bytes required")
        journal["input_bytes"] = len(raw)
        _require(0 < len(raw) <= MAX_RAW, "saved witness byte bound")
        journal["input_sha256"] = hashlib.sha256(raw).hexdigest()
        _eq(journal, "input.sha256", journal["input_sha256"], binding["witness_sha256"])
        journal["stage"] = "JSON_PARSE"
        witness = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                             parse_int=_decimal, parse_float=_no_float, parse_constant=_no_float)
        journal["json_nodes"] = _shape(witness)
        _require(type(witness) is dict, "witness object")
        expected_keys = {"schema", "old_generation", "candidate_generation", "trial_label",
                         "gate", "physical_law_admission", "fees_included", "production_activation"}
        _require(set(witness) == expected_keys, "complete original witness fields")
        _eq(journal, "witness.schema", witness["schema"], "hepta.training-dyadic-trial.v1")
        for name in ("old_generation", "candidate_generation", "trial_label"):
            _eq(journal, "witness." + name, witness[name], binding[name])
        for name in ("physical_law_admission", "fees_included", "production_activation"):
            _eq(journal, "witness." + name, witness[name], False)
        gate = witness["gate"]
        _require(type(gate) is dict, "saved gate journal")
        _require(type(gate.get("returned_values")) is dict and
                 set(gate["returned_values"]) == {"old_root", "old_embedding", "candidate_embedding"},
                 "complete saved returned values")
        _eq(journal, "gate.schema", gate.get("schema"), "hepta.observed-binary64-acceptance.v1")
        _eq(journal, "gate.format", gate.get("python_float_format"), [2, 53, -1021, 1024])
        _eq(journal, "gate.target", gate.get("target"), "128_equal_weight_observed_reconstruction_terminals")
        for name in ("fees_included", "ideal_real_model_error_certified", "deployment_law_certified"):
            _eq(journal, "gate." + name, gate.get(name), False)
        for name in (None, "old_moments", "candidate_moments", "old_root", "old_embedding", "candidate_embedding"):
            saved = gate if name is None else gate.get(name)
            _require(type(saved) is dict and
                     {"status", "first_error", "current_operation"} <= set(saved),
                     "complete gate child journal")
            prefix = "gate" if name is None else name
            _eq(journal, prefix + ".status", saved.get("status"), "COMPLETE")
            _eq(journal, prefix + ".first_error", saved.get("first_error"), None)
            _eq(journal, prefix + ".current_operation", saved.get("current_operation"), None)
        beta_hex = gate.get("beta_binary64_hex")
        _require(type(beta_hex) is str and beta_hex in ("0x0.0p+0", "-0x0.0p+0", "0x1.999999999999ap-4"),
                 "original beta binary64 hex")
        beta = BETA if beta_hex == "0x1.999999999999ap-4" else F(0)
        journal["stage"] = "OLD_MOMENTS"
        old = _moments(gate["old_moments"], "old", journal, calc)
        journal["stage"] = "CANDIDATE_MOMENTS"
        new = _moments(gate["candidate_moments"], "candidate", journal, calc)
        journal["stage"] = "SAVED_ROOT"
        scale, radius, coefficient, gap = _root(gate, old, beta, journal, calc)
        journal["stage"] = "OLD_PAIR"
        old_g = _embedded(old[0], old[2], beta, old[0], scale, calc, "old")
        new_g = _embedded(new[0], new[2], beta, old[0], scale, calc, "candidate_old_pair")
        for label, expected in (("old_embedding", old_g), ("candidate_embedding", new_g)):
            _saved_embedded(gate["returned_values"][label], expected, label + ".return", journal)
            _saved_embedded(gate[label].get("prepared_result"), expected, label + ".prepared", journal)
        gain = calc.op("sub", new_g["value"], old_g["value"])
        lower = calc.op("sub", gain, gap)
        saved_result = gate.get("prepared_result")
        expected_result = dict(accepted=lower > 0, beta=beta, delta=F(1), aux_eta=old[0],
            aux_lambda=scale, old_gap_upper=gap, old_embedded_value=old_g["value"],
            candidate_embedded_value=new_g["value"], embedded_gain=gain, improvement_lower=lower)
        _require(type(saved_result) is dict and set(saved_result) == set(expected_result),
                 "complete saved GateResult")
        _require(type(saved_result["accepted"]) is bool, "saved acceptance Boolean")
        actual = journal["saved_fields"]["gate_result"] = {}
        for name in expected_result:
            journal["current_saved_field"] = "gate_result." + name
            actual[name] = saved_result[name] if name == "accepted" else _fraction(saved_result[name])
        _eq(journal, "gate.prepared_result", actual, expected_result)
        _eq(journal, "gate.checked_operation_total", gate.get("total_checked_operations"), 837)
        journal["current_saved_field"] = None
        journal["stage"] = "RECENTER"
        row = journal["recenter"]
        row["mean_shift"] = mean_shift = calc.op("sub", new[0], old[0])
        _require((1 << 61) % mean_shift.denominator == 0, "mean-shift lattice")
        row["shift_square"] = shift_square = calc.op("mul", mean_shift, mean_shift)
        row["bonus"] = bonus = calc.op("mul", coefficient, shift_square)
        row["improved"] = improved = calc.op("add", lower, bonus)
        centered = _embedded(new[0], new[2], beta, new[0], scale, calc, "candidate_recentered")
        _eq(journal, "recenter.direct_identity", improved,
            calc.op("sub", calc.op("sub", centered["value"], old_g["value"]), gap))
        ratio = None
        if beta == 0:
            branch = "ZERO_BETA"
        elif mean_shift == 0:
            branch = "ZERO_MEAN_SHIFT"
        elif gap == 0:
            branch = "EXACT_OLD_ROOT"
        else:
            branch = "NONZERO_MEAN_SHIFT_AND_ROOT_RADIUS"
            row["ratio"] = ratio = calc.op("div", bonus, gap)
            _require(ratio >= 256, "source lattice ratio lower bound")
        row["branch"] = branch
        result = dict(beta=beta, delta=F(1), mean_shift=mean_shift,
            old_aux_eta=old[0], old_aux_lambda=scale, old_root_radius=radius,
            old_gap_upper=gap, original_gate_accepted=expected_result["accepted"],
            same_pair_improvement_lower=lower, centering_bonus=bonus,
            recentered_improvement_lower=improved, bonus_over_old_gap=ratio,
            lattice_branch=branch, recentered_bound_positive=improved > 0,
            actual_training_action_authorized=False)
        journal.update(result=result, status="COMPLETE", stage="COMPLETE")
        return result
    except BaseException as error:
        journal["status"] = "REFUSED" if isinstance(error, ValueError) else "FAILED"
        journal["first_error"] = dict(type=type(error).__name__, message=str(error)[:512])
        raise


def exact_json(value):
    """Data-only conversion for a future bounded owner; never rounds a Fraction."""
    if type(value) is F:
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if type(value) is dict:
        return {key: exact_json(item) for key, item in value.items()}
    if type(value) is list:
        return [exact_json(item) for item in value]
    if value is None or type(value) in (str, bool, int):
        return value
    raise TypeError("unexpected saved-result value")
