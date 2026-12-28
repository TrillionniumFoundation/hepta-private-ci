#!/usr/bin/env python3
"""Exact frozen-field bounds with runtime normalizer enclosure; no model calls."""
import argparse, ast, hashlib, json, math, struct, sys, time, zipfile
from fractions import Fraction as Q
from pathlib import Path

FIELD_SHA = "14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c"
HEAD_SHA = "9e5ec640c6ecf5c6f67d639b3661b25c2f93ed260a102315454875af49a7f9a4"
FIELD_SOURCE_SHA = "38b235a5dff9c8620a5af6628eefca4f4d75f0804d9739264a3be58a6c6efa91"
def digest(data): return hashlib.sha256(data).hexdigest()
def fraction_record(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator), "approximate_f64": float(x)}
def read_npy(z, name, shape, descr):
    data = z.read(name + ".npy")
    if data[:6] != b"\x93NUMPY" or data[6:8] not in (b"\x01\x00", b"\x02\x00"):
        raise ValueError("unsupported NPY")
    k = 2 if data[6:8] == b"\x01\x00" else 4
    size = int.from_bytes(data[8:8+k], "little")
    hdr = ast.literal_eval(data[8+k:8+k+size].decode("latin1"))
    if hdr != {"descr": descr, "fortran_order": False, "shape": shape}:
        raise ValueError("unexpected array header: " + name)
    fmt = {"<f4":"f", "<f8":"d", "<i8":"q"}[descr]
    payload = data[8+k+size:]
    if len(payload) != math.prod(shape) * struct.calcsize("<"+fmt):
        raise ValueError("unexpected payload size")
    values = [x[0] for x in struct.iter_unpack("<"+fmt, payload)]
    if any(not math.isfinite(x) for x in values):
        raise ValueError("non-finite array")
    return values
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    t0, c0 = time.perf_counter(), time.process_time()
    if args.output.exists():
        raise SystemExit("output already exists: never overwrite an earlier result")
    root = args.root
    sources = {
        "field": root/"cloud_fit_v1/run_v1/FIELD.npz",
        "head_bound": root/"theory/fitted_neighborhood_v1/HEAD_NORM_BOUNDS_V2.json",
        "field_source": root/"field.py",
        "checker": Path(__file__),
        "proof": Path(__file__).with_name("PROOF_ZH.md"),
        "protocol": Path(__file__).with_name("PROTOCOL.json"),
    }
    data = {k:p.read_bytes() for k,p in sources.items()}
    hashes = {k:digest(v) for k,v in data.items()}
    for k, expected in (("field",FIELD_SHA),("head_bound",HEAD_SHA),("field_source",FIELD_SOURCE_SHA)):
        if hashes[k] != expected: raise ValueError("frozen hash mismatch: " + k)
    head = json.loads(data["head_bound"])
    normr = head["maximum_row_norm_upper"]
    max_norm = Q(int(normr["numerator"]),int(normr["denominator"]))
    head_checks = {
        "bound_completed": head["completed"] is True,
        "head_shape": head["head_shape"] == [50304,128],
        "head_dtype": head["head_dtype"] == "float32",
        "parent_rows_match": head["parent_rows_match"] is True,
        "field_binding": head["input_source_sha256"]["field"] == FIELD_SHA,
        "all_head_rows_norm_below_two": 0 < max_norm < 2,
    }
    with zipfile.ZipFile(sources["field"]) as z:
        cf = read_npy(z,"centers",(33,128),"<f4")
        af = read_npy(z,"amplitudes",(33,),"<f8")
        rf = read_npy(z,"radii2",(33,),"<f8")
        qf = read_npy(z,"norms2",(33,),"<f8")
        labels = read_npy(z,"labels",(33,),"<i8")
    centers = [[Q(v) for v in cf[128*i:128*(i+1)]] for i in range(33)]
    rho = [sum((x*x for x in c),Q()) for c in centers]
    amplitudes, radii2, norms2 = [list(map(Q,v)) for v in (af,rf,qf)]
    u, u32, eta32 = Q(1,2**53), Q(1,2**24), Q(1,2**149)
    gd, gs = 130*u/(1-130*u), 128*u/(1-128*u)
    gh32 = 256*u32/(1-256*u32)
    expanded = [r/(1-gd) for r in radii2]
    head_logit_bound = 512*(1+gh32) + 512*eta32/(1-256*u32)
    arithmetic_checks = {
        "gamma_distance_below_one": 0 < gd < 1,
        "gamma_dot_below_one_third": 0 < gs < Q(1,3),
        "native_head_bound_below_513": head_logit_bound < 513,
        "unit_roundoff_below_one": 0 < u < 1,
    }
    rows = []
    bounds = []
    for i,(rr,qq,aa,r0,re) in enumerate(zip(rho,norms2,amplitudes,radii2,expanded)):
        real = aa*(rr+r0/4)/qq
        normalizer_lower = rr*(1-gs)
        normalizer_upper = rr*(1+gs)
        correction = (1+gs)*(1+u)**6*aa/normalizer_lower*(rr+re/4+3*u*(3*rr+re)/2)
        native = correction + 530*u + 531*u32 + eta32
        checks = {
            "positive_inputs": min(rr,qq,aa,r0) > 0,
            "runtime_normalizer_lower_positive": normalizer_lower > 0,
            "saved_qbar_within_conditional_runtime_interval": normalizer_lower <= qq <= normalizer_upper,
            "input_magnitudes_in_verified_range": all(Q(1,2**32) <= v <= 2**32 for v in (rr,qq,aa,r0)),
            "real_radius_inside_positive_dot_region": r0 < rr,
            "expanded_radius_less_than_half_center_norm": 4*re < rr,
            "expanded_hidden_norm_below_256": 2*(rr+re) < 256**2,
            "real_amplitude_upper_below_17": real < 17,
            "f64_correction_upper_below_17": correction < 17,
            "effective_f32_logit_increment_upper_below_17": native < 17,
            "valid_vocab_label": 0 <= labels[i] < 50304,
        }
        rows.append({"cell":i,"rho":float(rr),"saved_qbar":qf[i],"saved_radius2":rf[i],
                     "runtime_normalizer_lower":fraction_record(normalizer_lower),
                     "runtime_normalizer_upper":fraction_record(normalizer_upper),
                     "expanded_radius2_upper":float(re),"amplitude":af[i],
                     "real_increment_upper":float(real),"f64_correction_upper":float(correction),
                     "effective_f32_increment_upper":float(native),"checks":checks,
                     "passed":all(checks.values())})
        bounds.append((native,real,correction))
    pair_failures = []
    pairs = 0
    for i in range(33):
        for j in range(i+1,33):
            distance2 = sum(((x-y)**2 for x,y in zip(centers[i],centers[j])),Q())
            b,c = expanded[i],expanded[j]
            gap = distance2-b-c
            passed = gap > 0 and gap*gap > 4*b*c
            pairs += 1
            if not passed: pair_failures.append([i,j])
    n = 5092
    sample_checks = {
        "selected_sample_size_satisfies_exact_tail":20*pow(1699,n) <= pow(1700,n),
        "one_fewer_sample_does_not_satisfy_exact_tail":20*pow(1699,n-1) > pow(1700,n-1),
        "risk_budget_identity": Q(17)*Q(1,1700) == Q(1,100),
    }
    source_unchanged = all(digest(p.read_bytes())==hashes[k] for k,p in sources.items())
    maximum_index = max(range(33),key=lambda i:bounds[i][0])
    passed = (all(head_checks.values()) and all(arithmetic_checks.values()) and
              all(r["passed"] for r in rows) and not pair_failures and
              all(sample_checks.values()) and source_unchanged and pairs==528)
    out = {
        "schema":"pft.local-field.population-risk-bound.v2",
        "completed":True,"all_exact_checks_passed":passed,
        "field_and_source_hashes":hashes,"source_inputs_unchanged":source_unchanged,
        "head_checks":head_checks,"head_bound_read_is_not_a_new_model_scan":True,
        "arithmetic_checks":arithmetic_checks,
        "implementation_scope":"conditional standard F64 geometry/dot/normalizer and F32 bias-free head/output arithmetic as specified in PROOF_ZH.md",
        "runtime_normalizer_equals_saved_qbar_required":False,
        "runtime_normalizer_lower_formula":"rho*(1-gamma_128_f64)",
        "f32_center_squares_exact_in_f64":True,
        "conditional_positive_normalizer_additions_max":127,
        "prior_v1_result_sha256":"1fad03c711af10d6bee2dc0bbe0cd1242766c8fa830848c1e75dabe60ad662db",
        "native_head_logit_bound":fraction_record(head_logit_bound),
        "rows":rows,"expanded_ball_pairs_checked":pairs,"expanded_ball_pair_failures":pair_failures,
        "maximum_cell":maximum_index,
        "maximum_real_increment_upper":fraction_record(bounds[maximum_index][1]),
        "maximum_f64_correction_upper":fraction_record(bounds[maximum_index][2]),
        "maximum_effective_f32_increment_upper":fraction_record(bounds[maximum_index][0]),
        "global_increment_upper":17,
        "iid_zero_hit_design":{
            "epsilon":{"numerator":1,"denominator":100},
            "eta":{"numerator":1,"denominator":20},
            "support_probability_threshold":{"numerator":1,"denominator":1700},
            "minimum_n":n,"exact_integer_checks":sample_checks,
            "actual_new_population_samples_observed":0,
            "current_304_rows_establish_this_iid_claim":False,
            "required":"freeze model, field, arithmetic and target distribution before an independent sample; use all results with no replacements"
        },
        "model_forward_calls":0,"head_forward_calls":0,"candidate_fits":0,
        "third_panel_reads":0,"parameter_writes":0,
        "wall_seconds":time.perf_counter()-t0,"cpu_seconds":time.process_time()-c0,
    }
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x",encoding="utf8") as f: json.dump(out,f,ensure_ascii=False,indent=2); f.write("\n")
    print(json.dumps({"output":str(args.output),"sha256":digest(args.output.read_bytes()),
                      "all_exact_checks_passed":passed,"maximum_native_upper":float(bounds[maximum_index][0]),
                      "expanded_pairs":pairs,"model_forward_calls":0}))
    return 0 if passed else 1
if __name__=="__main__": sys.exit(main())
