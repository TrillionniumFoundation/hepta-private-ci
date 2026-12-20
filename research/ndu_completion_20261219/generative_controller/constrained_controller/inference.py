"""Raw-only seven/ten-coordinate inference; independent of the old frozen API."""
import math

from .uncertainty_observation import initial_confidence_features, need

DIMENSIONS = {"raw7": 7, "uncertainty10": 10}
ARITHMETIC = "family-ordered binary64 products; math.fsum; frozen clips; strict comparison; no deadband"


def raw_features(damaged, initial, family):
    need(family in DIMENSIONS, "known raw feature family")
    need(initial["action"] == "initial", "initial-only feature interface")
    need("cleaned" not in initial and "known_projected" not in initial, "raw-only record required")
    need(type(damaged) is str and damaged.isascii() and 4 <= len(damaged) <= 63
         and all(32 <= ord(char) <= 126 for char in damaged), "raw mask domain")
    need(damaged[0] != " " and damaged[-1] != " " and all(char != "_" if i % 2 == 0 else char in ("_", " ")
         for i, char in enumerate(damaged)), "frozen alternating mask")
    raw = initial["raw_text"]
    need(type(raw) is str and raw.isascii() and len(raw) == len(damaged), "complete raw caption domain")
    known = [i for i, char in enumerate(damaged) if char != "_"]
    missing = [i for i, char in enumerate(damaged) if char == "_"]
    need(all(raw[i] == damaged[i] for i in known) and all(33 <= ord(raw[i]) <= 126 and raw[i] != "_" for i in missing), "raw mask conformance")
    tokens = initial["output_token_count"]
    need(type(tokens) is int and 2 <= tokens <= len(damaged) + 1 and len(initial["output_token_ids"]) == tokens, "raw initial token bound")
    values = [1.0, len(damaged) / 63, max(-63, min(63, len(raw) - len(damaged))) / 63,
              sum(raw[i] != damaged[i] for i in known) / len(known),
              sum(raw[i] == "_" for i in missing) / len(missing) if missing else 0.0,
              float(raw.isascii()), tokens / 64]
    if family == "uncertainty10":
        values += initial_confidence_features(initial["token_observations"], initial["output_token_ids"], (151643, 151645))
    return values


def decide(values, initial_tokens, heads, family, method, eta, budget=128):
    need(family in DIMENSIONS, "known raw feature family")
    x = [float(value) for value in values]
    need(len(x) == DIMENSIONS[family] and all(math.isfinite(value) for value in x), "finite typed feature vector")
    need(x[0] == x[5] == 1 and x[2] == x[3] == x[4] == 0 and all(0 <= value <= 1 for value in x), "completed raw feature ranges")
    need(type(initial_tokens) is int and 0 <= initial_tokens <= 64 and x[6] == initial_tokens / 64, "observed token feature binding")
    need(type(budget) is int and budget >= initial_tokens and math.isfinite(eta) and 0 <= eta <= 1/64, "budget and rate domain")
    estimates = []
    for action in ("stop", "refine"):
        weights = heads[action]["weights"]
        need(len(weights) == len(x), "head/feature dimension")
        products = [float(x[i]) * float(weights[i]) for i in range(len(x))]
        need(all(math.isfinite(value) for value in products), "finite typed dot products")
        value = math.fsum(products)
        need(math.isfinite(value), "finite typed dot sum")
        estimates.append(value)
    if method == "ndu":
        stop, refine = max(-1.0, min(0.0, estimates[0])), max(-1.0, min(64 * eta, estimates[1]))
        advantage = stop - refine
        quantity = "clipped log conditional exponential moment"
    elif method == "expected_value":
        stop, refine = max(0.0, min(1.0, estimates[0])), max(-64 * eta, min(1.0, estimates[1]))
        advantage = refine - stop
        quantity = "clipped expected continuation value"
    else:
        raise ValueError("unknown raw critic objective")
    admissible = initial_tokens + 64 <= budget
    action = "refine" if admissible and advantage > 0 else "initial"
    return {"feature_family": family, "action": action, "refinement_admissible": admissible,
            "reserved_output_tokens": 64 if action == "refine" else 0, "stop_value": stop, "refine_value": refine,
            "refine_advantage": advantage, "quantity": quantity, "tie_rule": "strict comparison; equality stops"}
