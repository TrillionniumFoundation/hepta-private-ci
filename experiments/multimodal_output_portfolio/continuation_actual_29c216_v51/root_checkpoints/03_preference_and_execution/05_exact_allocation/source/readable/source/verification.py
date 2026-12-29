"""Independent KKT/objective checks. Does not import the solver or baselines."""
from fractions import Fraction as F
from rational import fraction, vector, require, INTERMEDIATE_BITS


def data(problem, ops):
    require(type(problem) is dict and set(problem) == {"g", "gram", "diagonal", "lower", "upper", "cost", "budget"},
            "Verifier exact complete problem")
    g = vector(problem["g"]); lower = vector(problem["lower"]); upper = vector(problem["upper"])
    c = vector(problem["cost"]); d = vector(problem["diagonal"]); b = fraction(problem["budget"])
    require(type(problem["gram"]) is list and len(problem["gram"]) <= 8,
            "Verifier finite Gram factor")
    rows = tuple(vector(x) for x in problem["gram"])
    require(all(x >= 0 for x in d) and all(x > 0 for x in c) and b >= 0
            and all(0 <= l <= u for l, u in zip(lower, upper)), "Verifier PSD and finite box")
    matrix = [[d[i] if i == j else F() for j in range(4)] for i in range(4)]
    # Independently assemble each outer product, not the solver's pairwise dot helper.
    for row in rows:
        for i in range(4):
            for j in range(4):
                matrix[i][j] = ops.add(matrix[i][j], ops.mul(row[i], row[j]))
    return g, tuple(tuple(x) for x in matrix), lower, upper, c, b


def exact_vector(value):
    require(type(value) is tuple and len(value) == 4 and all(type(x) is F
            and x.numerator.bit_length() <= INTERMEDIATE_BITS
            and x.denominator.bit_length() <= INTERMEDIATE_BITS for x in value),
            "Returned four exact rational values")
    return value


def value(g, matrix, r, ops):
    linear = F(); quadratic = F()
    for i in range(4):
        linear = ops.add(linear, ops.mul(g[i], r[i]))
        for j in range(4):
            quadratic = ops.add(quadratic, ops.mul(ops.mul(r[i], matrix[i][j]), r[j]))
    return ops.sub(linear, ops.div(quadratic, F(2)))


def feasible(r, lower, upper, c, b, ops):
    return all(l <= x <= u for x, l, u in zip(r, lower, upper)) and ops.dot(c, r) <= b


def solution(problem, witness, ops):
    require(type(witness) is dict and set(witness)=={'allocation','lambda','mu','nu','value'},
            "Complete exact KKT witness, no unknown fields")
    g, matrix, lower, upper, c, b = data(problem, ops)
    r = exact_vector(witness["allocation"]); mu = exact_vector(witness["mu"]); nu = exact_vector(witness["nu"])
    lam, claimed = witness["lambda"], witness["value"]
    require(all(type(x) is F and x.numerator.bit_length() <= INTERMEDIATE_BITS
            and x.denominator.bit_length() <= INTERMEDIATE_BITS for x in (lam, claimed)),
            "Bounded exact returned budget multiplier and objective")
    gradient = tuple(ops.sub(g[i], ops.dot(matrix[i], r)) for i in range(4))
    stationarity = tuple(ops.sub(ops.add(ops.sub(gradient[i], ops.mul(lam, c[i])), mu[i]), nu[i]) for i in range(4))
    spent = ops.dot(c, r)
    lower_products = tuple(ops.mul(mu[i], ops.sub(r[i], lower[i])) for i in range(4))
    upper_products = tuple(ops.mul(nu[i], ops.sub(upper[i], r[i])) for i in range(4))
    budget_product = ops.mul(lam, ops.sub(b, spent))
    computed = value(g, matrix, r, ops)
    checks = {"box_feasible": all(l <= x <= u for x, l, u in zip(r, lower, upper)),
              "budget_feasible": spent <= b,
              "nonnegative_duals": lam >= 0 and all(x >= 0 for x in mu + nu),
              "stationarity": all(x == 0 for x in stationarity),
              "lower_complementarity": all(x == 0 for x in lower_products),
              "upper_complementarity": all(x == 0 for x in upper_products),
              "budget_complementarity": budget_product == 0,
              "objective_recomputed_independently": computed == claimed}
    return {"passed": all(checks.values()), "checks": checks, "matrix": matrix,
            "objective": computed, "spent": spent, "budget_slack": ops.sub(b, spent),
            "stationarity": stationarity, "lower_products": lower_products,
            "upper_products": upper_products, "budget_product": budget_product,
            "meaning": "global maximum of this exact concave quadratic when all checks pass",
            "model_or_dynamic_NDU_optimality_claimed": False, "arithmetic_operations": ops.count}


def comparisons(problem, returned, optimum, expected, ops):
    g, matrix, lower, upper, c, b = data(problem, ops)
    require(all(x == 0 for x in lower), "Preregistered pure single-mode baseline")
    require(type(returned["single_lines"]) is tuple and len(returned["single_lines"]) == 4,
            "Complete four line returns")
    lines_ok = []
    line_values = []
    for i, line in enumerate(returned["single_lines"]):
        r = exact_vector(line["allocation"]); top = min(upper[i], ops.div(b, c[i]))
        x = r[i]; derivative = ops.sub(g[i], ops.mul(matrix[i][i], x))
        scalar_optimal = (top == 0 or (x == 0 and derivative <= 0)
            or (x == top and derivative >= 0) or (0 < x < top and derivative == 0))
        q = value(g, matrix, r, ops); line_values.append(q)
        lines_ok.append(line["mode"] == i and line["amplitude"] == x and line["upper_amplitude"] == top
            and all(r[j] == 0 for j in range(4) if j != i)
            and feasible(r, lower, upper, c, b, ops) and scalar_optimal and q == line["value"])
    chosen = max(range(4), key=lambda i: (line_values[i], -i))
    greedy = returned["single"]
    uniform = returned["uniform"]; ur = exact_vector(uniform["allocation"])
    level = uniform["level"]; require(type(level) is F and level >= 0, "Exact nonnegative common level")
    uniform_value = value(g, matrix, ur, ops)
    capacity = ops.dot(c, upper); uniform_spent = ops.dot(c, ur)
    gaps = {"joint_minus_greedy": ops.sub(optimum, greedy["value"]),
            "joint_minus_uniform": ops.sub(optimum, uniform_value)}
    gold = {k: fraction(expected[k]) for k in ("optimum", "greedy", "uniform", "greedy_gap", "uniform_gap")}
    checks = {"all_four_single_lines": all(lines_ok),
              "single_selected_by_full_line_values": greedy == returned["single_lines"][chosen],
              "uniform_feasible": feasible(ur, lower, upper, c, b, ops),
              "uniform_capped_equal_amplitude": ur == tuple(min(u, level) for u in upper),
              "uniform_fills_budget_or_capacity": uniform_spent == min(b, capacity),
              "uniform_value_recomputed": uniform["value"] == uniform_value,
              "manual_optimum_value": optimum == gold["optimum"],
              "manual_greedy_value": greedy["value"] == gold["greedy"],
              "manual_uniform_value": uniform_value == gold["uniform"],
              "manual_greedy_gap": gaps["joint_minus_greedy"] == gold["greedy_gap"],
              "manual_uniform_gap": gaps["joint_minus_uniform"] == gold["uniform_gap"],
              "global_optimum_not_below_comparators": all(x >= 0 for x in gaps.values())}
    return {"passed": all(checks.values()), "checks": checks, "gaps": gaps,
            "joint_value": optimum, "greedy_value": greedy["value"], "uniform_value": uniform_value,
            "single_line_values": tuple(line_values), "uniform_spent": uniform_spent,
            "manual_values_are_equation_claims_not_model_quality": True,
            "arithmetic_operations": ops.count}
