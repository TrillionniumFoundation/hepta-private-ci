"""Independent finite-distribution enumeration. Does not import the formula module."""
from fractions import Fraction
from itertools import product

def rational(value):
    if type(value) not in (int, str):
        raise ValueError("nonliteral rational")
    answer = Fraction(value)
    if max(abs(answer.numerator).bit_length(), answer.denominator.bit_length()) > 256:
        raise ValueError("capacity")
    return answer

def enumerate_fixture(item):
    population = [rational(x) for x in item["population_weights"]]
    target = [rational(x) for x in item["target"]]
    features = [[rational(x) for x in row] for row in item["features"]]
    outcomes = [[rational(x) for x in row] for row in item["outcomes"]]
    weights = [rational(x) for x in item["weights"]]
    steps = item["steps"]
    maps = item["observation_maps"]
    cells = len(features)
    if not (1 <= cells <= 3 and len(population) == len(target) == 4
            and 1 <= len(outcomes) <= 4 and 1 <= steps <= 12):
        raise ValueError("finite oracle domain")
    if len(outcomes) != len(weights) or sum(weights) != 1 or any(w <= 0 for w in weights):
        raise ValueError("draw distribution")
    if sum(population) != 1 or any(w <= 0 for w in population):
        raise ValueError("population")
    if len(maps) != cells or any(len(row) != 4 for row in features):
        raise ValueError("feature shape")
    if any(len(row) != cells for row in outcomes):
        raise ValueError("joint draw shape")
    if any(not row or any(type(k) is not int or not 0 <= k < steps for k in row) for row in maps):
        raise ValueError("observation map")

    gram = [[sum(population[x] * features[j][x] * features[k][x] for x in range(4))
             for k in range(cells)] for j in range(cells)]
    if gram != [[Fraction(j == k) for k in range(cells)] for j in range(cells)]:
        raise ValueError("literal population is not orthonormal")
    coefficients = [sum(population[x] * target[x] * features[j][x] for x in range(4))
                    for j in range(cells)]
    draw_means = [sum(weights[z] * outcomes[z][j] for z in range(len(outcomes)))
                  for j in range(cells)]
    draw_covariance = [[sum(weights[z] * (outcomes[z][j] - draw_means[j]) *
                            (outcomes[z][k] - draw_means[k]) for z in range(len(outcomes)))
                       for k in range(cells)] for j in range(cells)]
    residual = [target[x] - sum(coefficients[j] * features[j][x] for j in range(cells))
                for x in range(4)]
    tail = sum(population[x] * residual[x] * residual[x] for x in range(4))
    if draw_means != coefficients:
        raise ValueError("unbiased elementary marginal contract")
    total_mass = Fraction()
    risk = Fraction()
    estimator_means = [Fraction() for _ in range(cells)]
    estimator_second = [[Fraction() for _ in range(cells)] for _ in range(cells)]
    wrong_random_quota = Fraction()
    histories = []
    loss_evaluations = 0
    for choices in product(range(len(outcomes)), repeat=steps):
        mass = Fraction(1)
        for z in choices:
            mass *= weights[z]
        selected = maps
        if item.get("selection") == "first_one_stops":
            selected = [[0]] if outcomes[choices[0]][0] == 1 else [[0, 1]]
        elif "selection" in item:
            raise ValueError("unknown fixed stopping control")
        means = [sum((outcomes[choices[k]][j] for k in selected[j]), Fraction()) / len(selected[j])
                 for j in range(cells)]
        squared_errors = []
        for x in range(4):
            prediction = sum((means[j] * features[j][x] for j in range(cells)), Fraction())
            squared_errors.append((prediction - target[x]) ** 2)
            loss_evaluations += 1
        # The oracle's risk is computed only from pointwise prediction losses.
        integrated_loss = sum(population[x] * squared_errors[x] for x in range(4))
        total_mass += mass
        risk += mass * integrated_loss
        for j in range(cells):
            estimator_means[j] += mass * means[j]
            for k in range(cells):
                estimator_second[j][k] += mass * means[j] * means[k]
        wrong_random_quota += mass * sum(draw_covariance[j][j] / len(selected[j]) for j in range(cells))
        histories.append(["".join(str(x) for x in choices), mass, means,
                          squared_errors, integrated_loss, [len(row) for row in selected]])
    if total_mass != 1:
        raise AssertionError("complete finite probability mass")
    covariance = [[estimator_second[j][k] - estimator_means[j] * estimator_means[k]
                   for k in range(cells)] for j in range(cells)]
    return {"id": item["id"], "group": item["group"], "status": "enumerated",
            "risk": risk, "mass": total_mass, "coefficients": coefficients,
            "tail_from_population": tail, "gram": gram,
            "elementary_means": draw_means, "elementary_covariance": draw_covariance,
            "estimator_means": estimator_means, "estimator_covariance": covariance,
            "fixed_formula_substitution": wrong_random_quota,
            "history_columns": ["draw_indices", "probability", "estimated_coefficients",
                                "four_point_squared_errors", "population_loss", "effective_counts"],
            "histories": histories,
            "counts": {"training_histories": len(histories),
                       "population_loss_evaluations": loss_evaluations}}

def quota_grid(item):
    visited = 0
    feasible = 0
    minimum = None
    minimizers = []
    records = []
    for quotas in product(*(range(1, n + 1) for n in item["ranges"])):
        visited += 1
        cost = sum(n * c for n, c in zip(quotas, item["costs"]))
        if cost > item["budget"]:
            records.append([list(quotas), cost, False, None])
            continue
        feasible += 1
        objective = sum((Fraction(v, n) for v, n in zip(item["variances"], quotas)), Fraction())
        records.append([list(quotas), cost, True, objective])
        if minimum is None or objective < minimum:
            minimum = objective
            minimizers = [list(quotas)]
        elif objective == minimum:
            minimizers.append(list(quotas))
    return {"id": item["id"], "minimum": minimum, "minimizers": minimizers,
            "visited": visited, "feasible": feasible,
            "record_columns": ["quotas", "cost", "feasible", "variance_objective"],
            "records": records}

def run_reference(inputs, emit):
    summaries = []
    grids = []
    counts = {"reference_fixtures": 0, "reference_histories": 0,
              "population_loss_evaluations": 0, "quota_vectors_visited": 0,
              "quota_vectors_feasible": 0}
    for item in inputs["fixtures"]:
        try:
            result = enumerate_fixture(item)
            emit("reference/" + item["id"] + ".json", result)
            summary = {key: value for key, value in result.items() if key != "histories"}
            summaries.append(summary)
            counts["reference_fixtures"] += 1
            counts["reference_histories"] += result["counts"]["training_histories"]
            counts["population_loss_evaluations"] += result["counts"]["population_loss_evaluations"]
        except BaseException as exc:
            emit("reference/" + item["id"] + ".failure.json",
                 {"id": item["id"], "error_type": type(exc).__name__, "message": str(exc),
                  "completed": [r["id"] for r in summaries], "counts": counts})
            raise
    for item in inputs["quota_oracles"]:
        result = quota_grid(item)
        emit("reference/" + item["id"] + ".json", result)
        grids.append({key: value for key, value in result.items() if key != "records"})
        counts["quota_vectors_visited"] += result["visited"]
        counts["quota_vectors_feasible"] += result["feasible"]
    return {"summaries": summaries, "quota_grids": grids, "counts": counts,
            "independence_scope": "Separate enumeration code, same author; no primary import or formula-risk reuse. Quota oracle separately enumerates its stated variance objective."}
