"""Post-seal independent Decimal diagnostics; not an outward-rounding proof."""
from decimal import Decimal, FloatOperation, localcontext
from .q_contract import DECIMAL_TOLERANCE
from .q_points import require


def decimal_fraction(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def expected_work(problem):
    k = len(problem.model_ids)
    leaves = sum(hasattr(n, "scenario_id") for n in problem.nodes)
    internal = [n for n in problem.nodes if not hasattr(n, "scenario_id")]
    positive_terms = leaves * sum(eta > 0 for eta in problem.eta)
    pairs = sum(len(n.children) ** 2 for n in internal)
    means = sum(len(n.children) for n in internal)
    return dict(root_attempts=len(internal), roots=len(internal),
        h_evaluations=280 * len(internal), leaf_nodes=leaves,
        leaf_terms=leaves * len(problem.modalities),
        leaf_log_attempts=positive_terms, leaf_logs=positive_terms,
        mixture_products=k * positive_terms, mean_terms=means, variance_pairs=pairs,
        directional_mean_terms=k * means, directional_variance_pairs=k * pairs)


def decimal_text(text):
    require(type(text) is str and 0 < len(text) <= 256, "REFERENCE_DECIMAL_TEXT")
    value = Decimal(text)
    require(value.is_finite(), "REFERENCE_DECIMAL_FINITE")
    return value


def contains(bounds, value, checkpoint, label):
    checkpoint()
    lo, hi = bounds
    slack = Decimal(DECIMAL_TOLERANCE)
    require(value.is_finite() and decimal_fraction(lo) - slack <= value
        <= decimal_fraction(hi) + slack, "INDEPENDENT_ENCLOSURE_DIAGNOSTIC")
    return dict(label=label, reference=str(value), passed=True)


def compare_point(point, reference, problem, checkpoint):
    require(type(reference) is dict and set(reference) == {
        "value", "gradient", "node_values", "node_gradients", "leaf_mixtures", "work"},
        "REFERENCE_RETURN_SCHEMA")
    require(reference["work"] == expected_work(problem), "INDEPENDENT_REFERENCE_WORK")
    count, models = len(problem.nodes), len(problem.model_ids)
    require(len(reference["node_values"]) == count
        and len(reference["node_gradients"]) == count
        and len(reference["gradient"]) == models, "REFERENCE_AXES")
    require(reference["value"] == reference["node_values"][-1]
        and reference["gradient"] == reference["node_gradients"][-1], "REFERENCE_ROOT")
    checks = []
    with localcontext() as ctx:
        ctx.prec = 110
        ctx.traps[FloatOperation] = True
        for index, (bounds, text) in enumerate(zip(point["values"], reference["node_values"])):
            checks.append(contains(bounds, decimal_text(text), checkpoint,
                                   "node_value:%d" % index))
        for index, (bounds, row) in enumerate(zip(
                point["node_gradients"], reference["node_gradients"])):
            require(type(row) is list and len(row) == models, "REFERENCE_GRADIENT_AXIS")
            for model, (interval, text) in enumerate(zip(bounds, row)):
                checks.append(contains(interval, decimal_text(text), checkpoint,
                    "node_gradient:%d:%d" % (index, model)))
        leaves = [i for i, n in enumerate(problem.nodes) if hasattr(n, "scenario_id")]
        require([r["node"] for r in reference["leaf_mixtures"]] == leaves,
                "REFERENCE_COMPLETE_LEAF_TRACE")
        for row in reference["leaf_mixtures"]:
            require([t["modality"] for t in row["terms"]]
                == list(range(len(problem.modalities))), "REFERENCE_COMPLETE_MODALITY_TRACE")
            for eta, term in zip(problem.eta, row["terms"]):
                require(term["skipped_numeric"] is (eta == 0), "ZERO_ETA_SCOPE")
                if eta != 0:
                    require(decimal_text(term["eta"]) == decimal_fraction(eta)
                        and 0 < decimal_text(term["mixture"]) <= 1,
                        "REFERENCE_LEAF_TRACE_DOMAIN")
                    decimal_text(term["log_mixture"])
    return dict(passed=True, checks=checks, tolerance=DECIMAL_TOLERANCE,
                outward_roundoff_proof=False, finite_difference_calls=0)
