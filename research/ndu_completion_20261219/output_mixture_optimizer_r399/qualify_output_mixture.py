"""Independent sample-space checks and closed-form cases for output-mixture search."""
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from output_mixture_optimizer import maximize_output_mixture

checks, records = [], []


def check(label, condition):
    checks.append(dict(label=label, passed=bool(condition)))
    if not condition:
        raise AssertionError(label)


def encode(value):
    if type(value) is F:
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if type(value) is dict:
        return {key: encode(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [encode(item) for item in value]
    return value


def direct(old_outputs, new_outputs, targets, weight):
    quality = tuple(-F(1, 4) - ((1-weight)*a + weight*b - target)**2
                    for a, b, target in zip(old_outputs, new_outputs, targets))
    mean = sum(quality) / 128
    variance = sum((value-mean)**2 for value in quality) / 128
    return mean, variance


def upper_bounds_value(upper, mean, variance, beta):
    if beta == 0:
        return mean <= upper
    left = mean + beta - upper
    return left <= 0 or left**2 <= beta**2 * (1 + variance)


def lower_bounds_value(lower, mean, variance, beta):
    if beta == 0:
        return lower <= mean
    left = mean + beta - lower
    return left >= 0 and left**2 >= beta**2 * (1 + variance)


beta = F.from_float(0.1)
constant = lambda value: (F(value),) * 128
cases = [
    ("opposite_outputs", constant(-1), constant(1), constant(0), beta, F(1, 2), -F(1, 4)),
    ("right_endpoint", constant(1), constant(0), constant(0), beta, F(1), -F(1, 4)),
    ("left_endpoint", constant(0), constant(1), constant(0), beta, F(0), -F(1, 4)),
    ("nondyadic_optimizer", constant(-F(1, 2)), constant(1), constant(0), beta, F(1, 3), -F(1, 4)),
    ("paired_risk", (F(1), F(0))*64, (F(0), F(1))*64, constant(0), beta, F(1, 2), -F(1, 2)),
    ("identical", constant(F(1, 2)), constant(F(1, 2)), constant(0), beta, F(0), -F(1, 2)),
]
for variant, risk in enumerate((F(0), beta, F(1, 2))):
    x = tuple(F((i*5 + variant) % 17 - 8, 8) for i in range(128))
    z = tuple(F((i*7 + variant) % 19 - 9, 9) for i in range(128))
    target = tuple(F((i*3) % 11 - 5, 20) for i in range(128))
    cases.append(("patterned_%d" % variant, x, z, target, risk, None, None))

failure = None
try:
    for label, x, z, target, risk, true_weight, true_maximum in cases:
        old = tuple(-F(1, 4) - (a-t)**2 for a, t in zip(x, target))
        new = tuple(-F(1, 4) - (a-t)**2 for a, t in zip(z, target))
        amplitude = tuple((b-a)**2 for a, b in zip(x, z))
        journal = {}
        result = maximize_output_mixture(old, new, amplitude, risk, journal)
        check(label+".complete", journal["status"] == "COMPLETE" and journal["square_root_calls"] == 3)
        if true_weight is not None:
            check(label+".closed_form_optimizer", result["optimizer_interval"][0] <= true_weight <= result["optimizer_interval"][1])
            check(label+".closed_form_value", result["values"]["mixture"]["lower"] <= true_maximum <= result["objective_upper"])
        for name, row in result["values"].items():
            mean, var = direct(x, z, target, row["point"])
            check(label+"."+name+".sample_moments", row["mean"] == mean and row["variance"] == var)
            check(label+"."+name+".true_value_enclosure", lower_bounds_value(row["lower"], mean, var, risk) and upper_bounds_value(row["upper"], mean, var, risk))
            check(label+"."+name+".exact_root_squares", row["root_lower"]**2 <= 1+var <= row["root_upper"]**2)
        for index in range(33):
            mean, var = direct(x, z, target, F(index, 32))
            check(label+".independent_grid.%d" % index, upper_bounds_value(result["objective_upper"], mean, var, risk))
        records.append(dict(label=label, journal=journal, result=result))
    base = dict(old=constant(-1), new=constant(-1), diversity=constant(0), beta=beta)
    refusals = (
        ("atom_count", dict(old=(F(-1),)*127), ValueError, "three exact 128-tuples required"),
        ("float_beta", dict(beta=0.1), TypeError, "exact Fraction required"),
        ("monotonicity", dict(beta=F(3, 4)), ValueError, "beta times support diameter must not exceed one"),
        ("negative_diversity", dict(diversity=constant(-1)), ValueError, "endpoint support or nonnegative diversity"),
        ("endpoint_support", dict(old=constant(-3)), ValueError, "endpoint support or nonnegative diversity"),
        ("interior_support", dict(diversity=constant(4)), ValueError, "interior reconstruction support"),
        ("iteration_cap", dict(iterations=49), ValueError, "search iteration bound"),
        ("precision_cap", dict(precision=81), ValueError, "root precision bound"),
        ("bit_cap", dict(diversity=(F(1 << 8192),)+(F(0),)*127), ValueError, "fraction bit budget exceeded"),
    )
    for label, replacements, error_type, message in refusals:
        journal, error = {}, None
        try:
            maximize_output_mixture(**dict(base, **replacements), journal=journal)
        except BaseException as caught:
            error = caught
        check(label+".refusal", type(error) is error_type and str(error) == message and journal["status"] == "FAILED")
        records.append(dict(label=label, expected_refusal=True, journal=journal))
    late = dict(old=constant(-1), new=(F(-5, 4),)*64+(F(-3, 4),)*64,
                diversity=constant(0), beta=F(1, 1 << 8186), precision=8)
    spec = importlib.util.spec_from_file_location("original_optimizer", HERE/"history_v1/output_mixture_optimizer.py")
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    old_journal, old_error = {}, None
    try:
        original.maximize_output_mixture(**late, journal=old_journal)
    except BaseException as caught:
        old_error = caught
    check("original_late_refusal.actual", type(old_error) is ValueError and str(old_error) == "fraction bit budget exceeded")
    check("original_late_refusal.missing_prefix", old_journal["square_root_calls"] == 2 and "values" not in old_journal)
    records.append(dict(label="original_late_refusal", historical_original=True, journal=old_journal))
    journal, error = {}, None
    try:
        maximize_output_mixture(**late, journal=journal)
    except BaseException as caught:
        error = caught
    check("fixed_late_refusal.actual", type(error) is ValueError and str(error) == "fraction bit budget exceeded")
    check("fixed_late_refusal.old_return", set(journal["values"]) == {"old"} and journal["values"]["old"]["lower"] == journal["values"]["old"]["upper"] == -1)
    pending = journal["current_value"]
    check("fixed_late_refusal.new_lower", pending["name"] == "new" and pending["row"]["lower"] == -1-F(1,1 << 8191) and "upper" not in pending["row"])
    check("fixed_late_refusal.root_prefix", journal["square_root_calls"] == journal["square_root_returns"] == 2 and pending["row"]["root_witness"]["floor"] == 263)
    check("fixed_late_refusal.input_prefix", journal["input_accumulator"]["completed_atoms"] == 128 and journal["input_accumulator"]["mean_sums"] == [F(-128), F(0), F(0)])
    check("fixed_late_refusal.operation", journal["current_operation"]["kind"] == "*" and journal["current_operation"]["stage"] == "result_admission" and journal["maximum_bits"] == 8195)
    records.append(dict(label="fixed_late_refusal", expected_refusal=True, journal=journal))
    journal, error = {}, None
    try:
        maximize_output_mixture(**dict(late, beta=F(1, 1 << 8189)), journal=journal)
    except BaseException as caught:
        error = caught
    check("derivative_late_refusal.actual", type(error) is ValueError and str(error) == "fraction bit budget exceeded")
    derivatives = journal["derivatives"]
    check("derivative_late_refusal.completed_left", len(derivatives) == 2 and derivatives[0]["status"] == "COMPLETE" and derivatives[0]["direction"] == 0)
    check("derivative_late_refusal.right_prefix", derivatives[1]["point"] == 1 and derivatives[1]["mean_prime"] == 0 and derivatives[1]["variance_prime"] == F(1, 8) and "risk_term" not in derivatives[1])
    check("derivative_late_refusal.exact_stage", journal["square_root_calls"] == 0 and journal["current_operation"]["stage"] == "result_admission" and journal["maximum_bits"] == 8193)
    records.append(dict(label="derivative_late_refusal", expected_refusal=True, journal=journal))
    prior = json.loads((HERE/"history_v2/QUALIFICATION_V2.json").read_text())
    prior_cases = {row["label"]: row for row in prior["cases"]}
    for row in records:
        if "result" in row:
            check(row["label"]+".unchanged_v2_mathematics", encode(row["result"]) == prior_cases[row["label"]]["result"])
except BaseException as error:
    failure = dict(type=type(error).__name__, message=str(error))
report = dict(schema="hepta.output-mixture.independent-qualification.v1",
              status="PASS" if failure is None else "FAILED", first_error=failure,
              check_count=len(checks), checks=checks, cases=records,
              candidate_cases=len(cases), refusal_cases=11, historical_refusal_cases=1, model_calls=0,
              source_sha256=hashlib.sha256((HERE/"output_mixture_optimizer.py").read_bytes()).hexdigest(),
              qualification_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              scope="Synthetic exact sample-space checks; no actual model outputs or deployment admission.")
raw = (json.dumps(encode(report), sort_keys=True, separators=(",", ":"))+"\n").encode()
with (HERE/"QUALIFICATION_V3.json").open("xb") as stream:
    stream.write(raw)
if (HERE/"QUALIFICATION_V3.json").read_bytes() != raw:
    raise RuntimeError("qualification whole readback")
print(json.dumps(dict(status=report["status"], checks=len(checks), first_error=failure,
                     bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())))
raise SystemExit(0 if failure is None else 1)
