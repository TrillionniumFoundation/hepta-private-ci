"""Exact finite feature span: Gaussian elimination plus original-row verification.
No model, training, exp/log, LP, network, subprocess or change to any old result.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time

START = time.monotonic()
OPS = 0


def check(value, label):
    if not value:
        raise ValueError(label)


def bound(value):
    check(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 4096,
          "fraction_bit_budget")
    return value


def op(a, b, kind):
    global OPS
    OPS += 1
    check(OPS <= 100000, "operation_budget")
    if OPS % 64 == 0:
        check(time.process_time() < 10 and time.monotonic() - START < 15, "time_budget")
    if kind == "mul":
        value = a * b
    elif kind == "sub":
        value = a - b
    elif kind == "add":
        value = a + b
    else:
        check(b != 0, "zero_divisor")
        value = a / b
    return bound(value)


def rat(value):
    check(type(value) is list and len(value) == 2 and all(type(x) is str and len(x) <= 155 for x in value), "pair_shape")
    a, b = map(int, value)
    check(b > 0 and str(a) == value[0] and str(b) == value[1], "integer_words")
    check(max(abs(a).bit_length(), b.bit_length()) <= 512, "input_fraction_bits")
    v = F(a, b)
    check(v.numerator == a and v.denominator == b, "reduced_fraction")
    return v


def pair(v):
    return [str(v.numerator), str(v.denominator)]


def read(pin, limit):
    p = Path(pin["path"])
    check(p.is_absolute() and p.resolve() == p and p.is_file(), "physical_input")
    b = p.read_bytes()
    check(len(b) == pin["bytes"] <= limit and hashlib.sha256(b).hexdigest() == pin["sha256"], "input_pin")
    return b


def main():
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("alarm18")))
    signal.alarm(18)
    for key, value in [(resource.RLIMIT_CPU, (12, 13)), (resource.RLIMIT_AS, (256 << 20, 256 << 20)),
                       (resource.RLIMIT_FSIZE, (1 << 20, 1 << 20)), (resource.RLIMIT_NOFILE, (32, 32)),
                       (resource.RLIMIT_CORE, (0, 0))]:
        resource.setrlimit(key, value)
    check(len(sys.argv) == 3, "input_path_and_sha")
    cfg_raw = Path(sys.argv[1]).read_bytes()
    check(len(cfg_raw) <= 16384 and hashlib.sha256(cfg_raw).hexdigest() == sys.argv[2], "config_pin")
    cfg = json.loads(cfg_raw)
    check(cfg["schema"] == "hepta.fixed-feature.exact-span-input.v1", "schema")
    own = read(cfg["source"], 32768)
    check(Path(cfg["source"]["path"]) == Path(__file__).resolve(), "source_path")
    raw = read(cfg["features"], 1 << 20)
    matrix_raw = read(cfg["matrices"], 2 << 20)
    features, matrix = json.loads(raw), json.loads(matrix_raw)
    check(matrix["input_zip_sha256"] == "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d", "same_fixed_problem")
    groups = features["groups"]
    ids, special_id = features["equal_target_groups"], features["different_target_group"]
    check(len(groups) == 40 and len(ids) == len(set(ids)) == 39 and set(ids) | {special_id} == set(range(40))
          and special_id not in ids, "group_partition")
    check(all(groups[i]["group"] == i for i in range(40)), "group_order")
    vectors = [[rat(v) for v in group["reduced_feature18"]] for group in groups]
    check(all(len(v) == 18 for v in vectors), "feature_dimensions")
    check(all(rat(groups[i]["p_table"][1]) == rat(groups[i]["p_table"][2]) for i in ids), "39_equal_targets")
    check(rat(groups[special_id]["p_table"][1]) != rat(groups[special_id]["p_table"][2]), "one_unequal_target")
    original = [[vectors[i][coordinate] for i in ids] + [vectors[special_id][coordinate]]
                for coordinate in range(18)]
    work = [row[:] for row in original]
    pivots = []
    for column in range(39):
        pivot_row = next((r for r in range(len(pivots), 18) if work[r][column]), None)
        if pivot_row is None:
            continue
        rank = len(pivots)
        work[rank], work[pivot_row] = work[pivot_row], work[rank]
        pivot = work[rank][column]
        work[rank] = [op(v, pivot, "div") for v in work[rank]]
        for r in range(18):
            if r == rank or work[r][column] == 0:
                continue
            factor = work[r][column]
            work[r] = [op(v, op(factor, w, "mul"), "sub") for v, w in zip(work[r], work[rank])]
        pivots.append(column)
        if len(pivots) == 18:
            break
    inconsistent = [r for r in range(18) if not any(work[r][:-1]) and work[r][-1] != 0]
    coeff = [F(0)] * 39
    residuals = None
    if not inconsistent:
        for r, column in enumerate(pivots):
            coeff[column] = work[r][-1]
        residuals = []
        for coordinate in range(18):
            value = F(0)
            for a, i in zip(coeff, ids):
                value = op(value, op(a, vectors[i][coordinate], "mul"), "add")
            residuals.append(op(value, vectors[special_id][coordinate], "sub"))
        check(all(v == 0 for v in residuals), "independent_original_vector_identity")
    check(read(cfg["features"], 1 << 20) == raw and read(cfg["matrices"], 2 << 20) == matrix_raw
          and read(cfg["source"], 32768) == own and Path(sys.argv[1]).read_bytes() == cfg_raw, "all_inputs_unchanged")
    span = None if inconsistent else {"coefficients": [pair(v) for v in coeff], "equal_groups": ids, "different_group": special_id}
    result = {"schema": "hepta.fixed-feature.exact-span-result.v1", "complete": True,
              "matrix_sha256": hashlib.sha256(matrix_raw).hexdigest(), "feature_sha256": hashlib.sha256(raw).hexdigest(),
              "rank_39_rows": len(pivots), "augmented_rank": len(pivots) + bool(inconsistent), "pivot_equal_group_ids": [ids[i] for i in pivots],
              "special_group": special_id, "span_proved": not inconsistent, "span": span,
              "original_coordinate_residuals": None if residuals is None else [pair(v) for v in residuals],
              "max_coefficient_bits": max(max(abs(v.numerator).bit_length(), v.denominator.bit_length()) for v in coeff),
              "baseline_exact_continuous_table_shared_affine_tanh_obstruction": not inconsistent,
              "other_quality_feasible_shared_table_excluded": False,
              "rank_not_a_model_training_or_generalization_claim": True,
              "model_or_LP_or_exp_log_or_network_calls": 0, "operations": OPS,
              "cpu_seconds": time.process_time(), "wall_seconds": time.monotonic() - START,
              "input": cfg, "runtime": sys.version}
    target = Path(cfg["output"])
    check(target.is_absolute() and target.parent.resolve() == target.parent and not target.exists(), "fresh_output")
    body = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    check(len(body) <= 1 << 20, "output_limit")
    with target.open("xb") as f:
        check(f.write(body) == len(body), "full_write")
        f.flush(); os.fsync(f.fileno())
    check(target.read_bytes() == body, "output_readback")
    signal.alarm(0)
    print(json.dumps({"complete": True, "rank": len(pivots), "span_proved": not inconsistent,
                      "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), "operations": OPS}))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        signal.alarm(0)
        print(json.dumps({"complete": False, "error_type": type(exc).__name__, "error": str(exc), "operations": OPS}))
        raise SystemExit(1)
