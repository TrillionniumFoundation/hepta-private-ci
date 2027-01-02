"""Conditional D5/Q16 full-cost reference; it never authorizes deployment."""
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PINS = {
    "reference_q16_action.py": "06c78f238be4d46a31612c9908a00b3c1c12d03912b92d88d97bdcad180d610d",
    "rational_log_interval.py": "cdd0b93eb5d0cc1bd161433d7118321284650897f0800aa1f3eff69f1937b9d4",
}
CATEGORIES = ("candidate_discovery", "failed_search", "evaluation", "deployment",
              "migration", "recovery", "storage", "maintenance", "additional_inference")
UNIT = "additive_natural_log_wealth_utility"
SCOPE = "conditional_synthetic_D5_assumptions_only"
COMPARISON_SCALE = 1 << 64
MAX_U128 = (1 << 128) - 1


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def load_reference(name):
    path = ROOT / "q16_action_r2" / "value_bridge" / name
    need(hashlib.sha256(path.read_bytes()).hexdigest() == PINS[name], "reference source changed")
    spec = importlib.util.spec_from_file_location("full_cost_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = load_reference("reference_q16_action.py")
L = load_reference("rational_log_interval.py")


def rational(value):
    need(type(value) is list and len(value) == 2
         and all(type(x) is int and x.bit_length() <= 256 for x in value)
         and value[0] >= 0 and value[1] > 0, "nonnegative exact rational required")
    return F(*value)


def encoded(value):
    return [str(value.numerator), str(value.denominator)]


def validate_plan(plan):
    need(type(plan) is dict and set(plan) == {
        "catalog", "candidate_word", "baseline_word", "risk_domain_words", "fee",
        "future_uses", "unit", "costs", "source_record_sha256"}, "complete plan fields required")
    A.validate(plan["catalog"], plan["candidate_word"], 0, 0)
    A.validate(plan["catalog"], plan["baseline_word"], 0, 0)
    domain = plan["risk_domain_words"]
    need(type(domain) is list and len(domain) == 2 and all(type(x) is int for x in domain)
         and A.Q // 4 <= domain[0] <= domain[1] <= 3 * A.Q // 4, "closed D5 risk domain required")
    need(rational(plan["fee"]) <= 1, "fee outside declared domain")
    need(type(plan["future_uses"]) is int and 1 <= plan["future_uses"] <= 1_000_000,
         "explicit bounded future use count required")
    need(plan["unit"] == UNIT, "cost utility unit mismatch")
    costs = plan["costs"]
    need(type(costs) is dict and set(costs) == set(CATEGORIES), "all cost categories required")
    for entry in costs.values():
        need(type(entry) is dict and set(entry) == {"one_time", "per_use_upper"}, "cost fields required")
        rational(entry["one_time"])
        rational(entry["per_use_upper"])
    source = plan["source_record_sha256"]
    need(type(source) is str and len(source) == 64
         and all(c in "0123456789abcdef" for c in source), "source record binding required")


def bind_assumptions(plan, statement):
    """Check content binding only. The explicit synthetic scope is never evidence of deployment."""
    need(type(statement) is dict and set(statement) == {
        "scope", "plan_sha256", "risk_claim", "cost_claim", "source_pins"}, "bound statement required")
    need(statement["scope"] == SCOPE and statement["plan_sha256"] == digest(plan)
         and statement["source_pins"] == PINS, "statement source or subject mismatch")
    need(statement["risk_claim"] == "each_future_conditional_law_in_declared_closed_D5_interval"
         and statement["cost_claim"] == "all_categories_are_explicit_utility_upper_bounds",
         "risk and complete cost assumptions required")


@lru_cache(maxsize=512)
def wealth(catalog, word, fee):
    actions = {}
    for depth in range(5):
        for prefix in range(1 << depth):
            result = A.evaluate(catalog, word, depth, prefix)
            need(result["status"] == A.OUTPUT_BYTES, "Q16 action refused")
            actions[depth, prefix] = result["quantized_action"]
    paths, minimum = [], F(1)
    for history in range(32):
        value = F(1)
        for depth in range(5):
            action = actions[depth, history >> (5 - depth)]
            sign = 1 if (history >> (4 - depth)) & 1 else -1
            multiplier = 1 + sign * action - fee * abs(action)
            need(multiplier > 0, "nonpositive wealth multiplier on supported path")
            minimum = min(minimum, multiplier)
            value *= multiplier
        paths.append(value)
    return tuple(paths), minimum


def bound_domain(catalog, candidate, baseline, domain, fee):
    """Enclose the minimum expected actual Q16 log-ratio over the entire continuous interval."""
    catalog = tuple(tuple(row) for row in catalog)
    A.validate(catalog, candidate, 0, 0)
    A.validate(catalog, baseline, 0, 0)
    need(len(domain) == 2 and all(type(x) is int for x in domain)
         and A.Q // 4 <= domain[0] <= domain[1] <= 3 * A.Q // 4, "invalid risk domain")
    need(type(fee) is F and 0 <= fee <= 1, "exact nonnegative fee required")
    cw, cm = wealth(catalog, candidate, fee)
    bw, bm = wealth(catalog, baseline, fee)
    intervals = []
    for c, b in zip(cw, bw):
        ratio = c / b
        intervals.append(L.log_ratio(ratio.numerator, ratio.denominator))
    endpoints = []
    for theta in domain:
        weights = [((A.Q - theta) * u + theta * v, A.Q * A.D5) for u, v in catalog]
        lo, hi = L.weighted_sum(intervals, weights)
        endpoints.append({"theta_word": theta, "lower_q128": str(lo), "upper_q128": str(hi)})
    return {"lower_q128": str(min(int(e["lower_q128"]) for e in endpoints)),
            "upper_q128": str(min(int(e["upper_q128"]) for e in endpoints)),
            "endpoints": endpoints, "path_log_intervals_q128": [[str(a), str(b)] for a, b in intervals],
            "minimum_supported_multiplier": encoded(min(cm, bm))}


def comparison_projection(gross_lower, cost_upper):
    """Q64: round gain down and cost up; six u64 inputs for the HIA comparator."""
    need(type(gross_lower) is F and type(cost_upper) is F and cost_upper >= 0,
         "exact signed gain and nonnegative cost required")
    gain = max(0, gross_lower * COMPARISON_SCALE // 1)
    cost = -((-cost_upper * COMPARISON_SCALE) // 1)
    need(gain <= MAX_U128 and cost <= MAX_U128, "u128 comparison magnitude exceeded")
    return [int(gross_lower >= 0), gain >> 64, gain & ((1 << 64) - 1),
            cost >> 64, cost & ((1 << 64) - 1), 1]


def comparison_reference(words):
    need(type(words) is list and len(words) == 6
         and all(type(x) is int and 0 <= x < (1 << 64) for x in words), "six u64 words required")
    nonnegative, gh, gl, ch, cl, complete = words
    return int(nonnegative == complete == 1 and (gh, gl) > (ch, cl))


def qualify(plan, statement, source_record_bytes):
    validate_plan(plan)
    need(type(source_record_bytes) is bytes, "complete source bytes required")
    need(hashlib.sha256(source_record_bytes).hexdigest() == plan["source_record_sha256"],
         "source bytes do not match plan")
    source = json.loads(source_record_bytes)
    need(canonical(source) == source_record_bytes and type(source) is dict
         and all(source.get(key) == plan[key] for key in ("catalog", "candidate_word", "baseline_word")),
         "source policy identity mismatch")
    bind_assumptions(plan, statement)
    result = bound_domain(plan["catalog"], plan["candidate_word"], plan["baseline_word"],
                          plan["risk_domain_words"], rational(plan["fee"]))
    low, high = F(int(result["lower_q128"]), L.SCALE), F(int(result["upper_q128"]), L.SCALE)
    fixed = sum((rational(x["one_time"]) for x in plan["costs"].values()), F(0))
    recurring = sum((rational(x["per_use_upper"]) for x in plan["costs"].values()), F(0))
    count = plan["future_uses"]
    total = fixed + count * recurring
    net_low, net_high = count * low - total, count * high - total
    per_use = low - recurring
    minimum_uses = (fixed // per_use + 1) if per_use > 0 else None
    words = comparison_projection(count * low, total)
    return {**result, "plan_sha256": digest(plan), "statement_sha256": digest(statement),
            "total_cost_upper": encoded(total), "net_lower": encoded(net_low),
            "net_upper_at_charged_budget": encoded(net_high), "minimum_sufficient_uses": minimum_uses,
            "exact_bound_positive": net_low > 0, "comparison_q_fraction_bits": 64,
            "comparison_words": words, "conditional_numerical_pass": bool(comparison_reference(words)),
            "deployment_authorized": False,
            "scope": SCOPE}
