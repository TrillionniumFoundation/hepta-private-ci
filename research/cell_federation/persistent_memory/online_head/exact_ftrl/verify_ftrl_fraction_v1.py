#!/usr/bin/env python3
"""Eight prospective exact-Fraction controls. No model, provider or repository imports."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import time
import traceback

F = Fraction
COUNTS = {"oracle_entered": 0, "oracle_completed": 0, "objective_evaluations": 0}
JOURNAL = None
LIMITS = None

def need(value, message):
    if not value:
        raise ValueError(message)

def serial(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value

def encoded(value):
    return (json.dumps(serial(value), sort_keys=True, allow_nan=False) + chr(10)).encode()

def journal(value):
    need(JOURNAL is not None, "case journal is not open")
    JOURNAL.write(encoded(value))
    JOURNAL.flush()

def vector(value):
    need(type(value) is list and value and all(type(x) is str for x in value), "literal rational vector required")
    return [F(x) for x in value]

def matrix(value):
    need(type(value) is list and value, "literal matrix required")
    result = [vector(row) for row in value]
    need(len({len(row) for row in result}) == 1, "ragged matrix")
    return result

def config(value):
    anchor = matrix(value["anchor"])
    p, k = len(anchor), len(anchor[0])
    lam = F(value["lambda"])
    need(1 <= p <= 2 and 1 <= k <= 2 and lam > 0, "fixed positive small cohort required")
    return {"anchor": anchor, "lambda": lam, "p": p, "k": k}

def rows(value, cfg):
    need(type(value) is list and len(value) <= 8, "finite prefix required")
    answer = []
    for item in value:
        a, y, w = vector(item["a"]), vector(item["y"]), F(item["w"])
        need(len(a) == cfg["p"] and len(y) == cfg["k"] and w >= 0, "row dimensions/weight differ")
        answer.append({"a": a, "y": y, "w": w})
    return answer

def zero(n, m):
    return [[F(0) for _ in range(m)] for _ in range(n)]

def norm2(value):
    return sum((x*x for x in value), F(0))

def dot(a, b):
    need(len(a) == len(b), "dot dimensions")
    return sum((x*y for x, y in zip(a, b)), F(0))

def predict(w, a):
    return [sum((a[i]*w[i][j] for i in range(len(a))), F(0)) for j in range(len(w[0]))]

def difference(a, b):
    need(len(a) == len(b) and all(len(ar) == len(br) for ar, br in zip(a, b)), "matrix difference shape")
    return [[x-y for x, y in zip(ar, br)] for ar, br in zip(a, b)]

def frobenius2(a):
    return sum((norm2(row) for row in a), F(0))

def quadratic(v, s):
    return sum((v[i][j]*s[i][n]*v[n][j] for j in range(len(v[0]))
                for i in range(len(v)) for n in range(len(v))), F(0))

def stats(cfg, data):
    p, k, lam = cfg["p"], cfg["k"], cfg["lambda"]
    s, b = zero(p, p), zero(p, k)
    for i in range(p):
        s[i][i] = lam
        for j in range(k):
            b[i][j] = lam*cfg["anchor"][i][j]
    for row in data:
        a, y, weight = row["a"], row["y"], row["w"]
        for i in range(p):
            for n in range(p):
                s[i][n] += weight*a[i]*a[n]
            for j in range(k):
                b[i][j] += weight*a[i]*y[j]
    return s, b

def objective(cfg, data, w):
    COUNTS["objective_evaluations"] += 1
    need(COUNTS["objective_evaluations"] <= LIMITS["maximum_objective_evaluations"], "objective budget exceeded")
    total = cfg["lambda"]*frobenius2(difference(w, cfg["anchor"]))
    for row in data:
        pred = predict(w, row["a"])
        total += row["w"]*norm2([y-p for y, p in zip(row["y"], pred)])
    return total

def oracle(s, b):
    COUNTS["oracle_entered"] += 1
    call = COUNTS["oracle_entered"]
    need(call <= LIMITS["maximum_oracle_solves"], "oracle budget exceeded")
    journal({"kind": "oracle_entered", "call": call, "S": s, "B": b})
    n, k = len(s), len(b[0])
    augmented = [list(s[i])+list(b[i]) for i in range(n)]
    for column in range(n):
        pivot = next((i for i in range(column, n) if augmented[i][column] != 0), None)
        need(pivot is not None, "singular exact oracle matrix")
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [x/divisor for x in augmented[column]]
        for i in range(n):
            if i != column:
                multiplier = augmented[i][column]
                augmented[i] = [x-multiplier*y for x, y in zip(augmented[i], augmented[column])]
    answer = [row[n:n+k] for row in augmented]
    need(all(sum((s[i][n]*answer[n][j] for n in range(len(s))), F(0)) == b[i][j]
             for i in range(len(s)) for j in range(k)), "oracle exact normal equation differs")
    COUNTS["oracle_completed"] += 1
    journal({"kind": "oracle_completed", "call": call, "W": answer})
    return answer

def determinant(s):
    need(len(s) in (1, 2), "registered determinant dimension")
    return s[0][0] if len(s) == 1 else s[0][0]*s[1][1]-s[0][1]*s[1][0]

def sequence(cfg, data, tag):
    s, b = stats(cfg, [])
    w = oracle(s, b)
    minimum = objective(cfg, [], w)
    need(w == cfg["anchor"] and minimum == 0, "initial optimum differs")
    output = {"initial_S": s, "initial_B": b, "initial_W": w, "steps": []}
    for i, row in enumerate(data, 1):
        a, y, weight = row["a"], row["y"], row["w"]
        v_matrix = oracle(s, [[entry] for entry in a])
        v = [entry[0] for entry in v_matrix]
        h = dot(a, v)
        x = weight*h
        residual = [target-pred for target, pred in zip(y, predict(w, a))]
        pre_loss = weight*norm2(residual)
        next_s, next_b = stats(cfg, data[:i])
        next_w = oracle(next_s, next_b)
        next_minimum = objective(cfg, data[:i], next_w)
        update = [[w[n][j]+weight*v[n]*residual[j]/(1+x)
                   for j in range(cfg["k"])] for n in range(cfg["p"])]
        increment = pre_loss/(1+x)
        step = {"tag": tag, "prefix": i, "row": row, "S_before": s, "B_before": b,
                "W_before": w, "h_previous": h, "x": x, "q": x/(1+x),
                "pre_residual": residual, "pre_loss": pre_loss, "S": next_s, "B": next_b,
                "W": next_w, "rank_one_expression": update, "minimum_before": minimum,
                "minimum": next_minimum, "formula_increment": increment}
        journal({"kind": "prefix_actual", **step})
        need(h >= 0 and x >= 0, "leverage/weight sign differs")
        need(next_w == update, "independent exact solve and rank-one expression differ")
        need(next_minimum-minimum == increment, "direct objective increment differs")
        need(determinant(next_s) == determinant(s)*(1+x), "determinant lemma differs")
        output["steps"].append(step)
        s, b, w, minimum = next_s, next_b, next_w, next_minimum
    output.update({"S": s, "B": b, "W": w, "minimum": minimum,
                   "prequential_loss": sum((step["pre_loss"] for step in output["steps"]), F(0))})
    return output

def base(case):
    cfg = config(case["config"])
    return cfg, rows(case.get("rows", []), cfg)

def regret_identity(cfg, data, seq, comparator, g_squared):
    need(len(comparator) == cfg["p"] and all(len(row) == cfg["k"] for row in comparator),
         "comparator shape differs")
    regularizer = cfg["lambda"]*frobenius2(difference(comparator, cfg["anchor"]))
    comparator_loss = objective(cfg, data, comparator)-regularizer
    regret = seq["prequential_loss"]-comparator_loss
    distance = quadratic(difference(comparator, seq["W"]), seq["S"])
    correction = sum((step["pre_loss"]*step["q"] for step in seq["steps"]), F(0))
    q_sum = sum((step["q"] for step in seq["steps"]), F(0))
    journal({"kind": "regret_identity_actual", "comparator": comparator, "regret": regret,
             "regularizer": regularizer, "S_distance": distance, "correction": correction, "q_sum": q_sum})
    need(all(step["pre_loss"] <= g_squared for step in seq["steps"]), "registered G bound fails")
    need(regret == regularizer-distance+correction, "exact regret identity differs")
    need(regret <= regularizer+g_squared*q_sum, "rational regret upper bound fails")
    return {"comparator": comparator, "regret": regret, "regularizer": regularizer,
            "S_distance": distance, "loss_leverage_correction": correction,
            "q_sum": q_sum, "rational_bound": regularizer+g_squared*q_sum}

def deployment_algebra(cfg, data, seq, deployed, comparator):
    need(len(deployed) == len(data), "one hypothetical pre-label head required per task")
    need(len(comparator) == cfg["p"] and all(len(row) == cfg["k"] for row in comparator), "comparator shape")
    need(all(len(head) == cfg["p"] and all(len(row) == cfg["k"] for row in head) for head in deployed),
         "hypothetical head shape")
    actual_loss, comparator_loss, signed_gap = F(0), F(0), F(0)
    events = []
    for row, step, head in zip(data, seq["steps"], deployed):
        pred = predict(head, row["a"])
        ref = predict(step["W_before"], row["a"])
        delta = [a-b for a, b in zip(pred, ref)]
        actual = row["w"]*norm2([y-p for y, p in zip(row["y"], pred)])
        gap = row["w"]*(norm2(delta)-2*dot(step["pre_residual"], delta))
        comp = row["w"]*norm2([y-p for y, p in zip(row["y"], predict(comparator, row["a"]))])
        event = {"prefix": step["prefix"], "pre_label_head": head, "actual_prediction": pred,
                 "reference_prediction": ref, "prediction_delta": delta,
                 "actual_loss": actual, "signed_deviation": gap, "comparator_loss": comp,
                 "ordering_scope": "hypothetical mathematical policy; no task clock"}
        journal({"kind": "deployment_algebra_actual", **event})
        need(actual-step["pre_loss"] == gap, "per-task signed deviation differs")
        actual_loss += actual
        comparator_loss += comp
        signed_gap += gap
        events.append(event)
    actual_regret = actual_loss-comparator_loss
    exact_regret = seq["prequential_loss"]-comparator_loss
    need(actual_regret == exact_regret+signed_gap, "deployed regret equality differs")
    return {"scope": "hypothetical arithmetic policy, no actual serving",
            "actual_loss": actual_loss, "comparator_loss": comparator_loss,
            "deployed_regret": actual_regret, "exact_reference_regret": exact_regret,
            "signed_D": signed_gap, "events": events}

def f01(case, cases):
    cfg, data = base(case)
    seq = sequence(cfg, data, "F01")
    step = seq["steps"][0]
    current_v = oracle(step["S"], [[a] for a in data[0]["a"]])
    current_h = dot(data[0]["a"], [x[0] for x in current_v])
    wrong = step["pre_loss"]/(1+data[0]["w"]*current_h)
    need(step["minimum"] == F(case["expected"]["minimum_increment"]), "F01 minimum differs")
    need(wrong == F(case["expected"]["wrong_current_inverse_increment"]) and wrong != step["minimum"],
         "F01 wrong-inverse counterexample differs")
    return {"minimum_increment": step["minimum"], "wrong_current_inverse_increment": wrong}

def f02(case, cases):
    cfg, data = base(case)
    seq = sequence(cfg, data, "F02")
    zero_step = seq["steps"][2]
    need(zero_step["row"]["w"] == 0 and zero_step["W"] == zero_step["W_before"]
         and zero_step["minimum"] == zero_step["minimum_before"], "zero-weight prefix changed")
    return seq

def f03(case, cases):
    cfg, data = base(cases[case["sequence_ref"]])
    seq = sequence(cfg, data, "F03")
    result = [regret_identity(cfg, data, seq, matrix(value), F(case["G_squared"]))
              for value in case["comparators"]]
    product = F(1)
    for step in seq["steps"]:
        product *= 1+step["x"]
    ratio = determinant(seq["S"])/determinant(seq["initial_S"])
    need(product == ratio, "F03 determinant product differs")
    return {"comparators": result, "determinant_ratio": ratio, "prefix_product": product,
            "logarithm_numerically_evaluated": False}

def f04(case, cases):
    cfg, data = base(case)
    q = F(case["q"])
    need(q == 4096, "registered Q differs")
    normalized_cfg = {"p": cfg["p"], "k": cfg["k"], "lambda": cfg["lambda"]/q**2,
                      "anchor": [[x/q for x in row] for row in cfg["anchor"]]}
    normalized_data = [{"a": [a/q for a in row["a"]],
                        "y": [y/q**2 for y in row["y"]], "w": row["w"]} for row in data]
    raw = sequence(cfg, data, "F04-raw")
    normalized = sequence(normalized_cfg, normalized_data, "F04-normalized")
    pairs = []
    for a, b in zip(raw["steps"], normalized["steps"]):
        need(a["W"] == [[q*x for x in row] for row in b["W"]], "word/normalized head differs")
        need(a["S"] == [[q**2*x for x in row] for row in b["S"]], "S scale differs")
        need(a["B"] == [[q**3*x for x in row] for row in b["B"]], "B scale differs")
        need(a["minimum"] == q**4*b["minimum"] and a["pre_loss"] == q**4*b["pre_loss"],
             "objective/loss Q24 scale differs")
        need(a["h_previous"] == b["h_previous"], "leverage is not invariant")
        pairs.append({"prefix": a["prefix"], "raw_minimum": a["minimum"],
                      "normalized_minimum": b["minimum"], "common_leverage": a["h_previous"]})
    raw_ratio = determinant(raw["S"])/determinant(raw["initial_S"])
    norm_ratio = determinant(normalized["S"])/determinant(normalized["initial_S"])
    need(raw_ratio == norm_ratio, "determinant ratio unit conversion differs")
    return {"prefix_pairs": pairs, "common_determinant_ratio": raw_ratio}

def f05(case, cases):
    cfg = config(case["config"])
    data = rows([case["row"] for _ in range(case["repeat"])], cfg)
    seq = sequence(cfg, data, "F05")
    deployed = [matrix(case["deployed"]) for _ in data]
    comparator = matrix(case["comparator"])
    result = deployment_algebra(cfg, data, seq, deployed, comparator)
    g_squared = F(case["G_squared"])
    need(all(step["pre_loss"] <= g_squared for step in seq["steps"]), "F05 G premise fails")
    ratio = determinant(seq["S"])/determinant(seq["initial_S"])
    regularizer = cfg["lambda"]*frobenius2(difference(comparator, cfg["anchor"]))
    need(result["deployed_regret"] == F(case["expected"]["deployed_regret"]), "F05 actual regret differs")
    need(ratio == F(case["expected"]["determinant_ratio"]), "F05 determinant ratio differs")
    need(result["deployed_regret"] > regularizer+3*g_squared,
         "F05 rational certificate against naive transfer differs")
    return {**result, "determinant_ratio": ratio, "regularizer": regularizer,
            "naive_bound_strictly_below": regularizer+3*g_squared,
            "production_adoption_executed": False}

def half_up_word(value):
    need(F(-65537, 2) <= value < F(65535, 2), "out-of-range word cannot be quantized")
    low = value.numerator//value.denominator
    result = low if value < F(low)+F(1, 2) else low+1
    need(-32768 <= result <= 32767 and abs(value-result) <= F(1, 2), "half-word guarantee differs")
    return F(result)

def f06(case, cases):
    cfg = config(case["config"])
    need(len(case["weights"]) == len(case["targets"]) == 8, "fixed alternating stream differs")
    data = rows([{"a": case["feature"], "y": y, "w": w}
                 for y, w in zip(case["targets"], case["weights"])], cfg)
    seq = sequence(cfg, data, "F06")
    head = [list(row) for row in cfg["anchor"]]
    deployed, edited = [], []
    for step in seq["steps"]:
        deployed.append(head)
        candidate = [[half_up_word(word) for word in row] for row in step["W"]]
        before = objective(cfg, data[:step["prefix"]], head)
        after = objective(cfg, data[:step["prefix"]], candidate)
        improvement = before-after
        expected_improvement = F(case["expected"]["odd_integer_objective_improvement"]
            if step["prefix"] % 2 else case["expected"]["even_integer_objective_improvement"])
        event = {"prefix": step["prefix"], "old_head": head, "exact_prefix_head": step["W"],
                 "quantized_candidate": candidate, "integer_objective_before": before,
                 "integer_objective_after": after, "improvement": improvement,
                 "hypothetical_adoption": True, "production_adoption_executed": False}
        journal({"kind": "quantized_integer_objective", **event})
        need(improvement == expected_improvement and improvement > 0, "strict integer improvement differs")
        need(candidate[0][0] == 0 and candidate[1][0] ==
             F(case["expected"]["post_label_bias_words"][step["prefix"]-1]), "alternating head differs")
        edited.append(event)
        head = candidate
    comparator = matrix(case["comparator"])
    result = deployment_algebra(cfg, data, seq, deployed, comparator)
    for key in ("actual_loss", "comparator_loss", "deployed_regret"):
        expected_key = "deployed_loss" if key == "actual_loss" else key
        need(result[key] == F(case["expected"][expected_key]), "F06 arithmetic total differs: "+key)
    g_squared = F(case["G_squared"])
    need(all(step["pre_loss"] <= g_squared for step in seq["steps"]), "F06 G premise fails")
    ratio = determinant(seq["S"])/determinant(seq["initial_S"])
    need(ratio == F(case["expected"]["determinant_ratio"]), "F06 determinant ratio differs")
    need(result["deployed_regret"] > 3*g_squared, "F06 rational no-transfer certificate differs")
    return {**result, "integer_edits": edited, "determinant_ratio": ratio,
            "naive_bound_strictly_below": 3*g_squared, "production_adoption_executed": False}

def f07(case, cases):
    cfg = config(case["config"])
    sequences = []
    constants = []
    for i, targets in enumerate(case["target_orders"]):
        data = rows([{"a": case["feature"], "y": [y], "w": case["weight"]} for y in targets], cfg)
        sequences.append(sequence(cfg, data, "F07-order-"+str(i+1)))
        constants.append(sum((row["w"]*norm2(row["y"]) for row in data), F(0)))
    a, b = sequences
    expected = case["expected"]
    need(a["S"] == b["S"] == matrix(expected["S"]), "F07 final S differs")
    need(a["B"] == b["B"] == matrix(expected["B"]), "F07 final B differs")
    need(constants[0] == constants[1] == F(expected["target_constant"]), "F07 objective constant differs")
    need(a["minimum"] == b["minimum"] == F(expected["minimum"]), "F07 final minima differ")
    losses = [a["prequential_loss"], b["prequential_loss"]]
    need(losses == vector(expected["prequential_losses"]) and losses[0] != losses[1],
         "F07 different ordered prequential losses missing")
    return {"same_S": a["S"], "same_B": a["B"], "same_target_constant": constants[0],
            "same_minimum": a["minimum"], "different_prequential_losses": losses}

def f08(case, cases):
    cfg, data = base(case)
    before = sequence(cfg, data, "F08-before-removal")
    after = sequence(cfg, [], "F08-after-removal")
    delta = after["minimum"]-before["minimum"]
    expected = case["expected"]
    need(before["minimum"] == F(expected["before_minimum"]) and after["minimum"] ==
         F(expected["after_minimum"]) and delta == F(expected["minimum_change"]) and delta < 0,
         "F08 deletion boundary differs")
    return {"before_minimum": before["minimum"], "after_minimum": after["minimum"],
            "negative_minimum_change": delta, "append_only_premise_holds": False}

CONTROLS = {"F01": f01, "F02": f02, "F03": f03, "F04": f04,
            "F05": f05, "F06": f06, "F07": f07, "F08": f08}

def unique_pairs(items):
    value = {}
    for key, item in items:
        need(key not in value, "duplicate protocol key")
        value[key] = item
    return value

def refuse_float(value):
    raise ValueError("floating protocol number is not permitted: "+value)

def write_new(path, raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    global JOURNAL, LIMITS
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, tick = time.time_ns(), time.monotonic_ns()
    initial_usage = resource.getrusage(resource.RUSAGE_SELF)
    args.output.mkdir(parents=True, exist_ok=False)
    results, error, accepted = [], None, False
    try:
        source = Path(__file__).read_bytes()
        protocol_raw = args.protocol.read_bytes()
        need(len(source) <= 100000 and len(protocol_raw) <= 100000, "frozen input byte bound")
        need(hashlib.sha256(source).hexdigest() == args.source_sha256, "runner source differs")
        need(hashlib.sha256(protocol_raw).hexdigest() == args.protocol_sha256, "protocol differs")
        protocol = json.loads(protocol_raw, object_pairs_hook=unique_pairs,
                              parse_float=refuse_float, parse_constant=refuse_float)
        LIMITS = protocol
        need(protocol["schema"] == "hepta.memory-ridge.exact-ftrl.fraction-protocol.v1",
             "registered protocol schema differs")
        need(protocol["fixed_order"] == list(CONTROLS) and protocol["controls"] == 8,
             "registered eight controls differ")
        need(protocol["maximum_oracle_solves"] == protocol["expected_completed_oracle_solves"] == 84
             and protocol["maximum_objective_evaluations"] == 128, "registered finite budgets differ")
        cases = {case["id"]: case for case in protocol["cases"]}
        need(len(cases) == len(protocol["cases"]) == 8 and list(cases) == list(CONTROLS),
             "duplicate/reordered cases")
        source_copy = write_new(args.output/"RUNNER_ORIGINAL.py", source)
        protocol_copy = write_new(args.output/"PROTOCOL_ORIGINAL.json", protocol_raw)
        write_new(args.output/"START.json", encoded({
            "schema": "hepta.ftrl-fraction.start.v1", "pid": os.getpid(),
            "started_unix_ns": started, "source": source_copy, "protocol": protocol_copy,
            "model_calls": 0, "provider_calls": 0, "rust_builds": 0,
            "scope": "finite exact arithmetic; no actual task arrival or serving observation"}))
        for case_id in protocol["fixed_order"]:
            before = dict(COUNTS)
            actual, failure = None, None
            with (args.output/(case_id+".prefix.jsonl")).open("xb") as stream:
                JOURNAL = stream
                journal({"kind": "case_entered", "control": case_id, "input": cases[case_id]})
                try:
                    actual = CONTROLS[case_id](cases[case_id], cases)
                except BaseException as case_error:
                    failure = {"type": type(case_error).__name__, "message": str(case_error),
                               "traceback": "".join(traceback.format_exception(case_error))}
                    journal({"kind": "case_failed", "failure": failure})
                finally:
                    stream.flush()
                    os.fsync(stream.fileno())
                    JOURNAL = None
            counts = {key: COUNTS[key]-before[key] for key in COUNTS}
            result = {"control": case_id, "accepted": failure is None, "actual": actual,
                      "failure": failure, "counts": counts, "model_calls": 0,
                      "provider_calls": 0, "production_adoption_executed": False}
            record = write_new(args.output/(case_id+".json"), encoded(result))
            results.append({"control": case_id, "accepted": failure is None, "result": record, "counts": counts})
            print("HEPTA_FTRL_FRACTION_V1 "+json.dumps(serial(results[-1]), sort_keys=True), flush=True)
        accepted = all(item["accepted"] for item in results)
        need(not accepted or COUNTS["oracle_entered"] == COUNTS["oracle_completed"] == 84,
             "completed arithmetic call count differs")
    except BaseException as outer_error:
        accepted = False
        error = {"type": type(outer_error).__name__, "message": str(outer_error),
                 "traceback": "".join(traceback.format_exception(outer_error))}
        write_new(args.output/"EXCEPTION.txt", error["traceback"].encode())
        print(error["traceback"], flush=True)
    finally:
        end_usage = resource.getrusage(resource.RUSAGE_SELF)
        receipt = {"schema": "hepta.ftrl-fraction.finish.v1", "accepted": accepted,
            "controls": results, "outer_failure": error, "counts": COUNTS,
            "finished_unix_ns": time.time_ns(), "operation_wall_ns": time.monotonic_ns()-tick,
            "operation_user_cpu_seconds": end_usage.ru_utime-initial_usage.ru_utime,
            "operation_system_cpu_seconds": end_usage.ru_stime-initial_usage.ru_stime,
            "cost_scope": "this main arithmetic operation; excludes interpreter startup and exit; no speed claim",
            "automatic_retry": False, "model_calls": 0, "provider_calls": 0,
            "rust_builds": 0, "actual_user_tasks": 0, "production_adoption_executed": False}
        write_new(args.output/"FINISH.json", encoded(receipt))
    return 0 if accepted else 1

if __name__ == "__main__":
    raise SystemExit(main())
