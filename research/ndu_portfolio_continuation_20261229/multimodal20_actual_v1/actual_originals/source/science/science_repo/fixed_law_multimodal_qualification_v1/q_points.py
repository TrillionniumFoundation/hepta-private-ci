"""Independent exact relations on saved intervals and signed supporting planes."""
from fractions import Fraction as F

SCALE = 1 << 256


def require(ok, code):
    if not ok:
        raise AssertionError(code)


def integer(text):
    require(type(text) is str and 0 < len(text) <= 1235, "INTEGER_TEXT")
    value = int(text)
    require(str(value) == text and value.bit_length() <= 4096, "INTEGER_CANONICAL")
    return value


def ratio(row):
    require(type(row) is list and len(row) == 2, "RATIO_SCHEMA")
    n, d = (integer(x) for x in row)
    require(d > 0, "RATIO_DENOMINATOR")
    value = F(n, d)
    require((value.numerator, value.denominator) == (n, d), "RATIO_CANONICAL")
    return value


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def interval(row, lower=-9 * SCALE, upper=0):
    require(type(row) is dict and set(row) == {
        "lo_units", "hi_units", "denominator_bits", "width_units"}, "INTERVAL_SCHEMA")
    lo, hi = integer(row["lo_units"]), integer(row["hi_units"])
    require(type(row["denominator_bits"]) is int and row["denominator_bits"] == 256,
            "INTERVAL_SCALE")
    require(lower <= lo <= hi <= upper and integer(row["width_units"]) == hi - lo,
            "INTERVAL_DOMAIN_OR_WIDTH")
    return F(lo, SCALE), F(hi, SCALE)


def declared(problem):
    nodes = []
    for node in problem.nodes:
        if hasattr(node, "scenario_id"):
            nodes.append(dict(kind="joint_log_leaf", scenario_id=node.scenario_id,
                contexts=list(node.contexts), outcomes=list(node.outcomes)))
        else:
            nodes.append(dict(kind="chance", children=list(node.children),
                              probabilities=[pair(p) for p in node.probabilities]))
    return dict(task_id=problem.task_id, law_id=problem.law_id,
        fee_catalog_id=problem.fee_catalog_id, utility_id=problem.utility_id,
        model_ids=list(problem.model_ids), eta=[pair(x) for x in problem.eta],
        information_scope=problem.information_scope,
        law_semantics="FIXED_PAIRED_SCENARIOS_NOT_A_PRODUCT_OF_MARGINALS",
        modalities=[dict(modality_id=m.modality_id, label_ids=list(m.label_ids),
            context_ids=list(m.context_ids),
            predictions=[[[pair(p) for p in row] for row in table]
                         for table in m.predictions]) for m in problem.modalities],
        nodes=nodes, supports=[dict(mask=s.mask, fees=[pair(x) for x in s.fees])
                              for s in problem.supports])


def check_point(point, problem):
    require(type(point) is dict and set(point) == {
        "evaluation", "lower", "tangent_upper", "upper", "gradient_center",
        "gradient_error_inf", "fw_linear_upper"}, "POINT_SCHEMA")
    e = point["evaluation"]
    require(type(e) is dict and set(e) == {
        "task_id", "law_id", "fee_catalog_id", "utility_id", "model_ids",
        "modality_ids", "eta", "mask", "weights", "value", "gradient",
        "node_values", "node_gradients"}, "EVALUATION_SCHEMA")
    for key in ("task_id", "law_id", "fee_catalog_id", "utility_id"):
        require(e[key] == getattr(problem, key), "POINT_INPUT_IDENTITY")
    require(e["model_ids"] == list(problem.model_ids)
        and e["modality_ids"] == [m.modality_id for m in problem.modalities]
        and e["eta"] == [pair(x) for x in problem.eta], "MODEL_MODALITY_UTILITY_AXES")
    require(type(e["mask"]) is int and e["mask"] in [s.mask for s in problem.supports],
            "POINT_PAID_FACE")
    k, count = len(problem.model_ids), len(problem.nodes)
    require(type(e["weights"]) is list and len(e["weights"]) == k, "POINT_WEIGHT_AXIS")
    weights = tuple(ratio(x) for x in e["weights"])
    require(sum(weights, F(0)) == 1 and all(w >= 0 for w in weights)
        and all(w == 0 for j, w in enumerate(weights) if not e["mask"] & (1 << j)),
        "POINT_WEIGHT_SIMPLEX")
    require(len(e["node_values"]) == count and len(e["node_gradients"]) == count,
            "COMPLETE_NODE_AXIS")
    values = [interval(row) for row in e["node_values"]]
    gradients = []
    for row in e["node_gradients"]:
        require(type(row) is list and len(row) == k, "COMPLETE_GRADIENT_AXIS")
        gradients.append(tuple(interval(z, 0, 4096 * SCALE) for z in row))
    require(e["value"] == e["node_values"][-1]
        and e["gradient"] == e["node_gradients"][-1], "ROOT_NODE_SAME_POINT")
    grad = gradients[-1]
    linear = []
    for i in range(k):
        if e["mask"] & (1 << i):
            direction = tuple(F(int(i == j)) - weights[j] for j in range(k))
            linear.append(sum((max(d * lo, d * hi)
                for d, (lo, hi) in zip(direction, grad)), F(0)))
    cut_gap = max(linear)
    lower, value_upper = values[-1]
    tangent, upper = value_upper + cut_gap, min(F(0), value_upper + cut_gap)
    centers = [(lo + hi) / 2 for lo, hi in grad]
    error = max((hi - lo) / 2 for lo, hi in grad)
    require(cut_gap >= 0 and lower <= upper, "SIGNED_CUT_ORDER")
    require(ratio(point["lower"]) == lower and ratio(point["tangent_upper"]) == tangent
        and ratio(point["upper"]) == upper and ratio(point["fw_linear_upper"]) == cut_gap,
        "SIGNED_CUT_RECOMPUTATION")
    require([ratio(v) for v in point["gradient_center"]] == centers
        and ratio(point["gradient_error_inf"]) == error, "GRADIENT_SUMMARY")
    return dict(mask=e["mask"], weights=weights, lower=lower, upper=upper,
        values=values, gradient=grad, node_gradients=gradients, record=point)
