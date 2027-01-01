"""Closed-form side of nine frozen finite controls; no model or runtime owner."""
from fractions import Fraction
from math import isqrt

def fraction(value):
    if type(value) not in (str, int):
        raise ValueError("only literal rational strings/integers")
    result = Fraction(value)
    if max(abs(result.numerator).bit_length(), result.denominator.bit_length()) > 256:
        raise ValueError("rational capacity")
    return result

def sqrt_exact(value):
    value = fraction(value) if not isinstance(value, Fraction) else value
    if value < 0:
        raise ValueError("negative square")
    a, b = isqrt(value.numerator), isqrt(value.denominator)
    if a * a != value.numerator or b * b != value.denominator:
        raise ValueError("this finite control requires an exact rational square root")
    return Fraction(a, b)

def risk_sum(variances, quotas):
    if len(variances) != len(quotas) or not quotas:
        raise ValueError("shape")
    if any(n <= 0 for n in quotas):
        raise ValueError("nonpositive quota")
    return sum((v / n for v, n in zip(variances, quotas)), Fraction())

def continuous(variances, costs, budget):
    if budget <= 0 or any(x <= 0 for x in variances + costs):
        raise ValueError("positive-domain requirement")
    length = sum((sqrt_exact(v * c) for v, c in zip(variances, costs)), Fraction())
    quotas = [budget * sqrt_exact(v / c) / length for v, c in zip(variances, costs)]
    return quotas, length * length / budget

def balanced(budget, cells):
    if type(budget) is not int or type(cells) is not int or not 1 <= cells <= budget:
        raise ValueError("integer budget domain")
    k, r = divmod(budget, cells)
    return [k + 1] * r + [k] * (cells - r)

def run_primary(inputs, emit):
    stats = {"groups_completed": 0, "assertions": 0,
             "closed_form_case_evaluations": 0,
             "continuous_allocation_calls": 0, "balanced_allocation_calls": 0}
    records = []

    def check(condition, label):
        stats["assertions"] += 1
        if not condition:
            raise AssertionError(label)

    for item in inputs["cases"]:
        try:
            stats["closed_form_case_evaluations"] += 1
            kind = item["kind"]
            values = {}
            if kind in ("continuous", "floor", "balanced"):
                v = [fraction(x) for x in item["v"]]
                c = [fraction(x) for x in item["c"]]
                budget = fraction(item["budget"])
                n = [fraction(x) for x in item["quota"]]
                exact_n, continuous_risk = continuous(v, c, budget)
                stats["continuous_allocation_calls"] += 1
                cost = sum((a * b for a, b in zip(c, n)), Fraction())
                values = {"risk": fraction(item["tail"]) + risk_sum(v, n),
                          "cost": cost, "continuous": continuous_risk,
                          "leftover": budget - cost, "continuous_quotas": exact_n}
                check(cost <= budget, item["id"] + ": budget")
                check(all(x.denominator == 1 and x >= 1 for x in n), "integer quota")
                if kind == "continuous":
                    check(n == exact_n, "attained continuous minimizer")
                elif kind == "floor":
                    check(all(x >= 2 for x in exact_n), "floor premise")
                    check(n == [x.numerator // x.denominator for x in exact_n], "floor quota")
                    values["twice_bound"] = 2 * continuous_risk
                    check(values["risk"] <= values["twice_bound"], "floor bound")
                else:
                    chosen = balanced(int(budget), len(n))
                    stats["balanced_allocation_calls"] += 1
                    check(n == chosen, "balanced integer quota")
                    values["gap"] = values["risk"] - continuous_risk
                    check(values["gap"] > 0, "nondivisible strict gap")
            elif kind == "expansion":
                budget = int(fraction(item["budget"]))
                old_n, new_n = balanced(budget, 1), balanced(budget, 2)
                stats["balanced_allocation_calls"] += 2
                tail = fraction(item["theta_new"]) ** 2
                old = tail + risk_sum([Fraction(1)], old_n)
                new = risk_sum([Fraction(1), Fraction(1)], new_n)
                values = {"old": old, "new": new, "gain": old - new,
                          "old_quotas": old_n, "new_quotas": new_n}
                check(values["gain"] == tail - (new - Fraction(1, budget)), "expansion identity")
            elif kind == "adaptive":
                p = fraction(item["p"])
                mean = p + (1 - p) * p / 2
                second = p + (1 - p) * p / 4
                mse = second - 2 * p * mean + p * p
                wrong = p * (1 - p) * (p + (1 - p) / 2)
                values = {"mean": mean, "mse": mse, "fixed_formula_misuse": wrong,
                          "bias": mean - p, "variance": second - mean * mean,
                          "risk_gap": mse - wrong}
                check(mean != p and mse != wrong, "adaptive counterexample")
            elif kind == "copy":
                values = {"copied": Fraction(1), "independent": Fraction(1, 2)}
                check(values["copied"] > values["independent"], "copies are not iid")
            elif kind == "proxy":
                n = item["n"]
                values = {"risk": Fraction(0), "proxy_lower": fraction(item["proxy_variance"]) / n}
                check(values["proxy_lower"] > values["risk"], "upper variance is not risk lower bound")
            elif kind == "envelope":
                check(item["s"] == 1, "fixed exact envelope instance")
                B, V, C = (fraction(item[k]) for k in ("B", "V", "budget"))
                m_star = sqrt_exact(sqrt_exact(B * C / V))
                m = fraction(item["m"])
                n = item["quota"]
                stats["balanced_allocation_calls"] += 1
                check(n == balanced(int(C), int(m)), "envelope quota")
                check(Fraction(2) <= m_star <= C / 2, "integer bound premise")
                variance = risk_sum([V] * int(m), n)
                values = {"m_star": m_star, "envelope": B / (m * m) + V * m * m / C,
                          "variance": variance, "risk": fraction(item["tail"]) + variance,
                          "generic_bound": 6 * B / sqrt_exact(B * C / V)}
                check(-2 * B / (m ** 3) + 2 * V * m / C == 0, "stationary point")
                check(values["risk"] <= values["generic_bound"], "conservative integer bound")
            else:
                raise ValueError("unknown fixed case")
            for key, expected in item["expected"].items():
                check(values[key] == fraction(expected), item["id"] + ": " + key)
            record = {"id": item["id"], "status": "passed", "values": values}
            emit("primary/" + item["id"] + ".json", record)
            records.append(record)
            stats["groups_completed"] += 1
        except BaseException as exc:
            emit("primary/" + item["id"] + ".failure.json",
                 {"id": item["id"], "status": "failed", "error_type": type(exc).__name__,
                  "message": str(exc), "completed": [r["id"] for r in records], "stats": stats})
            raise
    check(stats["groups_completed"] == 9, "exact nine groups")
    return {"records": records, "stats": stats,
            "scope": "Finite symbolic formula controls, not general theorem proof or observed model gains."}
