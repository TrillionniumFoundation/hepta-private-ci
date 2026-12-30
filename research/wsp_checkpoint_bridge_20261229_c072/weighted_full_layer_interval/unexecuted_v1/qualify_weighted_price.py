"""One bounded qualification of the original 31 real weighted PRICE inequalities.

No candidate, training, ML import, model forward, or full-base access.
The affine arithmetic and scalar GELU enclosures are explicitly counted.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import types


def frozen_sources(args):
    raw = args.protocol.read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != args.protocol_sha256:
        raise ValueError("PROTOCOL_SHA_OR_SIZE")
    protocol = json.loads(raw)
    root, sources = Path(__file__).resolve().parent, {}
    for name, digest in protocol["sources"].items():
        source = (root/name).read_bytes()
        if len(source) > 65536 or hashlib.sha256(source).hexdigest() != digest:
            raise ValueError("FROZEN_SOURCE_SHA_OR_SIZE")
        sources[name] = source
    design = (root/protocol["design_file"]).read_bytes()
    if len(design) > 131072 or hashlib.sha256(design).hexdigest() != protocol["design_sha256"]:
        raise ValueError("FROZEN_DESIGN_SHA_OR_SIZE")
    modules = {}
    for name in ("bounded_io", "interval_math", "interval_controls", "price_interval_inputs"):
        module = types.ModuleType(name)
        exec(compile(sources[name+".py"], str(root/(name+".py")), "exec"), module.__dict__)
        modules[name] = module
    return protocol, modules


def budgets(inputs, k):
    wp1, wp3 = inputs["weights"]["parent"]
    wc1, wc3 = inputs["weights"]["child"]
    act = inputs["act"]
    base = act["act_head.2.weight"]
    aa, bb = act["model.act_head.2.A"], act["model.act_head.2.B"]
    k.need(len(base) == 512 and len(aa) == 64 and len(bb) == 2, "FIXED_ACT_ARRAY_SHAPES")
    merged = list(base)
    for row in range(2):
        for col in range(64):
            product = k.round_f32(bb[row]*aa[col], 2*k.Q)
            merged[row*256+col] = k.round_f32(base[row*256+col]+product, k.Q)
    squares = {
        "parent_W1": sum(x*x for x in wp1), "parent_head": sum(x*x for x in wp3),
        "parent_ACT": sum(x*x for x in base),
        "child_W1_spend": sum((a-b)**2 for a, b in zip(wc1, wp1)),
        "child_head_spend": sum((a-b)**2 for a, b in zip(wc3, wp3)),
        "fixed_ACT_spend": sum((a-b)**2 for a, b in zip(merged, base)),
    }
    terms = {name: k.Fraction(value, 1 << (2*k.Q)) for name, value in squares.items()}
    layer2, global2 = inputs["layer"]**2, inputs["global"]**2
    denominator = terms["parent_W1"]+terms["parent_head"]+terms["parent_ACT"]
    global_limit = global2*denominator
    remaining = global_limit-terms["fixed_ACT_spend"]
    k.need(all(terms[name] > 0 for name in ("parent_W1", "parent_head", "parent_ACT")), "NONZERO_PARENT_NORMS")
    child_gates = {
        "W1": terms["child_W1_spend"] <= layer2*terms["parent_W1"],
        "head": terms["child_head_spend"] <= layer2*terms["parent_head"],
        "ACT": terms["fixed_ACT_spend"] <= layer2*terms["parent_ACT"],
        "global": terms["child_W1_spend"]+terms["child_head_spend"]+terms["fixed_ACT_spend"] <= global_limit,
    }
    k.need(all(child_gates.values()), "ORIGINAL_CHILD_REAL_BUDGET_MEMBERSHIP")
    r1_sq = min(layer2*terms["parent_W1"], remaining)
    r3_sq = min(layer2*terms["parent_head"], remaining)
    k.need(remaining > 0 and r1_sq > 0 and r3_sq > 0, "POSITIVE_EXACT_REMAINING_RADII")
    r1 = k.sqrt_rational(r1_sq.numerator, r1_sq.denominator)
    r3 = k.sqrt_rational(r3_sq.numerator, r3_sq.denominator)
    public = {name: k.fraction_record(value) for name, value in terms.items()}
    public.update(global_limit_squared=k.fraction_record(global_limit),
                  remaining_global_squared=k.fraction_record(remaining),
                  R1_squared=k.fraction_record(r1_sq), R3_squared=k.fraction_record(r3_sq),
                  R1=k.interval_record(r1), R3=k.interval_record(r3),
                  original_child_exact_budget_gates=child_gates,
                  fixed_ACT_RNE32_products=128, fixed_ACT_RNE32_additions=128)
    return r1, r3, public


def affine(x, matrix, bias, q):
    return [sum(a*b for a, b in zip(row, x))+(offset << q)
            for row, offset in zip(matrix, bias)]


def pair_bound(row, matrix, bias, w, r1, r3, wn, constants, k):
    xj, xy = row["xj"], row["xy"]
    aj, ay = affine(xj, matrix, bias, k.Q), affine(xy, matrix, bias, k.Q)
    nj, ny = k.norm(xj, k.Q), k.norm(xy, k.Q)
    dx = k.norm([a-b for a, b in zip(xj, xy)], k.Q)
    da_exact = [a-b for a, b in zip(aj, ay)]
    da = k.dyadic(max(abs(v) for v in da_exact), 2*k.Q)
    weighted_da = k.norm([head*v for head, v in zip(w, da_exact)], 3*k.Q)
    small_norm = k.minimum(nj, ny)
    triangle = k.scale(k.add(nj, ny), 113, 100)
    paired = k.add(k.scale(dx, 113, 100), k.scale(k.multiply(da, small_norm), 4, 5))
    cu = k.minimum(triangle, paired)
    cw = k.minimum(k.multiply(wn, triangle),
                   k.add(k.scale(k.multiply(wn, dx), 113, 100),
                         k.scale(k.multiply(weighted_da, small_norm), 4, 5)))
    hj = [k.gelu(a, 2*k.Q, constants["c"]) for a in aj]
    hy = [k.gelu(a, 2*k.Q, constants["c"]) for a in ay]
    hd = [k.subtract(a, b) for a, b in zip(hj, hy)]
    lo = sum(head*(value[0] if head >= 0 else value[1]) for head, value in zip(w, hd))
    hi = sum(head*(value[1] if head >= 0 else value[0]) for head, value in zip(w, hd))
    margin = lo // (1 << k.Q), k.ceiling(hi, 1 << k.Q)
    hdn = k.interval_norm(hd)
    w1_term, head_term = k.multiply(r1, cw), k.multiply(r3, hdn)
    cross_term = k.multiply(k.multiply(r1, r3), cu)
    total = k.add(k.add(w1_term, head_term), cross_term)
    remaining = k.subtract(margin, total)
    k.need(all(v[0] >= 0 and v[0] <= v[1] for v in (cu, cw, r1, r3, hdn, total)), "NONNEGATIVE_BOUND_FACTORS")
    exact_zero = sum(a == 0 for a in aj+ay)
    tail = sum(abs(a) >= 8 << (2*k.Q) for a in aj+ay)
    polynomial = 1536-exact_zero-tail
    public = {"row_index": row["index"], "fixed_wrong_class": row["j"], "true_class": row["y"],
              "reference_margin": k.interval_record(margin), "change_upper_enclosure": k.interval_record(total),
              "remaining_margin": k.interval_record(remaining),
              "strict_exclusion": remaining[0] > 0,
              "Cu": k.interval_record(cu), "Cw": k.interval_record(cw),
              "head_hidden_difference_norm": k.interval_record(hdn),
              "W1_term": k.interval_record(w1_term), "head_term": k.interval_record(head_term),
              "cross_term": k.interval_record(cross_term),
              "maximum_GELU_interval_width_numerator": str(max(v[1]-v[0] for v in hj+hy)),
              "GELU_counts": {"exact_zero": exact_zero, "tail": tail, "polynomial": polynomial},
              "exact_affine_dot_products": 1536, "terms_per_dot": 768}
    if total[1] > 0:
        public["margin_to_change_upper_ratio_lower"] = k.fraction_record(k.Fraction(margin[0], total[1]))
    return public


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--learning-root", type=Path, required=True)
    parser.add_argument("--act-packet", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol, modules = frozen_sources(args)
    c, k = modules["bounded_io"], modules["interval_math"]
    os.umask(0o077)
    args.output.mkdir(mode=0o700, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    result = {"schema": "hepta.weighted-price-real-interval.qualification.v1",
              "protocol_sha256": args.protocol_sha256, "sources": protocol["sources"],
              "model_forwards": 0, "encoder_forwards": 0, "ACT_forwards": 0, "GPU_calls": 0,
              "training_steps": 0, "candidate_count": 0, "base_model_reads_or_downloads": 0,
              "new_observations": 0, "production_writes": 0, "native_F32_universal_claim": False,
              "all_rows_historical_TRAIN_and_selection_exposed": True, "per_wrong_row": []}
    try:
        result["initial_cgroup"] = c.isolated_process()
        c.need(list(sys.version_info[:3]) == protocol["runtime"]["python_version"], "PYTHON_VERSION_PIN")
        c.need(k.P == protocol["fixed_precision_bits"] and k.TAYLOR_DEGREE == protocol["Taylor_degree"]
               and k.TAIL_CUTOFF == protocol["tail_cutoff"], "FROZEN_ARITHMETIC_PARAMETERS")
        constants = k.constants()
        result["constant_bounds"] = {"pi_lower": k.fraction_record(constants["pi"][0]),
                                     "pi_upper": k.fraction_record(constants["pi"][1]),
                                     "normal_density_coefficient": k.interval_record(constants["c"]),
                                     "global_gprime_upper": k.fraction_record(constants["gprime_upper"])}
        result["controls"] = modules["interval_controls"].run(k, constants)
        inputs = modules["price_interval_inputs"].load(args, protocol, c, k)
        result["input_sha256"] = inputs["hashes"]
        result["pair_identity_sha256"] = inputs["pair_identity_sha256"]
        r1, r3, result["exact_budget"] = budgets(inputs, k)
        wp1, wp3 = inputs["weights"]["parent"]
        matrix = [wp1[i*768:(i+1)*768] for i in range(768)]
        wn = k.norm(wp3, k.Q)
        with (args.output/"PROGRESS.public.ndjson").open("xb") as progress:
            for row in inputs["rows"]:
                record = pair_bound(row, matrix, inputs["bias"], wp3, r1, r3, wn, constants, k)
                result["per_wrong_row"].append(record)
                progress.write(c.canonical(record)+b"\n")
                progress.flush()
                os.fsync(progress.fileno())
        result["pinned_inputs_unchanged"] = modules["price_interval_inputs"].unchanged(inputs, c)
        rows = result["per_wrong_row"]
        c.need(len(rows) == 31, "COMPLETE_FIXED_31_PAIRS")
        excluded = sum(row["strict_exclusion"] for row in rows)
        minimum = min(int(row["remaining_margin"]["lower_numerator"]) for row in rows)
        gelu_counts = {key: sum(row["GELU_counts"][key] for row in rows)
                       for key in ("exact_zero", "tail", "polynomial")}
        result.update(status="PASS_STRICT_REAL_BOUND_EVALUATION", completed_pairs=31,
                      strictly_excluded_pairs=excluded, inconclusive_pairs=31-excluded,
                      all_original_31_wrong_pairs_excluded=excluded == 31,
                      historical_correct_count_upper_bound=1 if excluded == 31 else 32-excluded,
                      minimum_remaining_margin_lower=k.interval_record((minimum, minimum)),
                      GELU_counts=gelu_counts, scalar_GELU_enclosures=47616,
                      exact_affine_dot_products=47616, terms_per_dot=768,
                      exact_affine_multiplications=36569088,
                      polynomial_term_recurrences=129*gelu_counts["polynomial"])
        result["final_cgroup"] = c.resources()
    except Exception as exc:
        result.update(status="FAILED_QUALIFICATION_RETAINED", error_type=type(exc).__name__, error=str(exc))
    result.update(wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu_started,
                  python=sys.version, completed_records=len(result["per_wrong_row"]))
    c.write_json(args.output/"RESULT.public.json", result)
    print(json.dumps({key: result[key] for key in ("status", "completed_records", "protocol_sha256",
                                                  "wall_seconds", "cpu_seconds")}, sort_keys=True))
    return 0 if result["status"] == "PASS_STRICT_REAL_BOUND_EVALUATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
