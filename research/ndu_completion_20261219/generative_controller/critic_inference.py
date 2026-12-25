"""Portable inference only: Python binary64 products, math.fsum, clip, compare."""
import math

FEATURES = ("intercept", "input_length/63", "clip(initial_length_minus_input_length,-63,63)/63",
            "initial_known_violation_fraction", "initial_missing_unresolved_fraction",
            "initial_ascii_valid", "initial_output_tokens/64")
ARITHMETIC = "binary64 products in feature order 0..6; math.fsum reduction; clip; strict compare; no deadband"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def features(damaged, initial):
    """Seven initial-only floats; the API has no target or refinement parameter."""
    need(isinstance(damaged, str) and damaged.isascii() and 0 < len(damaged) <= 63, "critic input domain")
    raw = initial["raw_text"]
    need(isinstance(raw, str), "raw initial text")
    cleaned = raw.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        cleaned = cleaned[1:-1]
    fitted = (cleaned+"_"*len(damaged))[:len(damaged)]
    known = [i for i, char in enumerate(damaged) if i % 2 == 0 or char.isspace()]
    missing = [i for i, char in enumerate(damaged) if i % 2 and not char.isspace()]
    tokens = initial["output_token_count"]
    need(type(tokens) is int and 0 <= tokens <= 64, "initial token bound")
    return [1.0, len(damaged)/63, max(-63, min(63, len(cleaned)-len(damaged)))/63,
            sum(fitted[i] != damaged[i] for i in known)/len(known),
            sum(fitted[i] == "_" for i in missing)/len(missing) if missing else 0.0,
            float(cleaned.isascii()), tokens/64]


def dot(feature, weight):
    """Multiply separately in index order; do not delegate seven-term sums to BLAS."""
    need(len(feature) == len(weight) == 7, "seven dot-product coordinates")
    products = [float(feature[i])*float(weight[i]) for i in range(7)]
    need(all(math.isfinite(value) for value in products), "finite dot-product terms")
    value = math.fsum(products)
    need(math.isfinite(value), "finite dot-product result")
    return value


def decide(feature, initial_tokens, heads, method, eta, budget=128):
    values = [float(value) for value in feature]
    need(len(values) == 7 and all(math.isfinite(value) for value in values), "seven finite features")
    need(values[0] == 1 and -1 <= values[2] <= 1 and all(0 <= values[i] <= 1 for i in (1, 3, 4, 5, 6)), "bounded feature contract")
    need(type(initial_tokens) is int and 0 <= initial_tokens <= 64, "observed initial token count")
    need(abs(values[6]-initial_tokens/64) <= 1e-15, "token feature binding")
    need(math.isfinite(eta) and 0 <= eta <= 1/64 and type(budget) is int and budget >= initial_tokens, "budget/rate domain")
    stop_raw, refine_raw = (dot(values, heads[action]["weights"]) for action in ("stop", "refine"))
    if method == "ndu":
        stop, refine = max(-1.0, min(0.0, stop_raw)), max(-1.0, min(64*eta, refine_raw))
        advantage = stop-refine
        quantity = "clipped log conditional exponential moment"
    elif method == "expected_value":
        stop, refine = max(0.0, min(1.0, stop_raw)), max(-64*eta, min(1.0, refine_raw))
        advantage = refine-stop
        quantity = "clipped expected continuation value"
    else:
        raise ValueError("unknown critic method")
    admissible = initial_tokens+64 <= budget
    action = "refine" if admissible and advantage > 0 else "initial"
    return {"action": action, "refinement_admissible": admissible,
            "reserved_output_tokens": 64 if action == "refine" else 0,
            "stop_value": stop, "refine_value": refine, "refine_advantage": advantage,
            "quantity": quantity, "tie_rule": "strict comparison; equality stops"}
