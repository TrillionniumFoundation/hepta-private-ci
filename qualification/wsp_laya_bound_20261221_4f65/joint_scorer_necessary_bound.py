"""Exact stored-vector diagnostics, no model forward, training or candidates.

Computes the method in JOINT_SCORER_BOUND_METHOD_ZH.md. All exclusion counts
are conditional real effective-weight bounds with a separate anchor-error
allowance. They are not universal F32 admission or full-model certificates.
"""
from pathlib import Path
from fractions import Fraction as F
from math import isqrt, sqrt
import hashlib
import json
import struct
import time

HERE = Path(__file__).resolve().parent
READOUT = HERE / "actual_laya"
UPSTREAM = HERE / "scorer1_inputs"
BINS = 256
L = F(5, 4)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(root):
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    for item in manifest["files"]:
        raw = (root / item["name"]).read_bytes()
        if len(raw) != item["bytes"] or digest(raw) != item["sha256"]:
            raise ValueError("input changed: " + item["name"])
    return digest((root / "SOURCE_MANIFEST.json").read_bytes())


def values(raw, fmt="f"):
    return [F.from_float(v[0]) for v in struct.iter_unpack("<" + fmt, raw)]


def norm2(xs):
    return sum((x*x for x in xs), F(0))


def f32_norm2(raw):
    """Exact sum of squares through common 2^-149 integer representation."""
    total = 0
    for (word,) in struct.iter_unpack("<I", raw):
        exponent = (word >> 23) & 255
        if exponent == 255:
            raise ValueError("nonfinite F32")
        significand = word & 0x7fffff
        if exponent:
            significand += 1 << 23
            significand <<= exponent - 1
        total += significand * significand
    return F(total, 1 << 298)


def upper_sqrt(x):
    if x < 0:
        raise ValueError("negative squared radius")
    scale = 1 << 60
    top = x.numerator * scale * scale
    den = x.denominator
    n = isqrt(top // den)
    if n*n*den < top:
        n += 1
    q = F(n, scale)
    if q*q < x:
        raise ArithmeticError("square-root envelope failed")
    return q


def safetensors(raw):
    n = struct.unpack("<Q", raw[:8])[0]
    header = json.loads(raw[8:8+n])
    return {key: (item, raw[8+n+item["data_offsets"][0]:8+n+item["data_offsets"][1]])
            for key, item in header.items() if key != "__metadata__"}


def main():
    started = time.perf_counter()
    input_hashes = {"readout": verify(READOUT), "upstream": verify(UPSTREAM)}
    features = json.loads((UPSTREAM / "FEATURES.json").read_text())
    labels = json.loads((READOUT / "CPU_INPUTS.json").read_text())["targets"]
    if len(labels) != 32 or len(features["rows"]) != 32:
        raise ValueError("exact old PRICE32 population")
    p1_raw = (UPSTREAM / "parent-scorer.1-effective.bin").read_bytes()
    b1_raw = (UPSTREAM / "parent-scorer-1.base.weight.bin").read_bytes()
    p3_raw = (UPSTREAM / "parent-scorer.3-effective.bin").read_bytes()
    if p1_raw[4*768*4:] != b1_raw[4*768*4:]:
        raise ValueError("scorer1 edits outside original four rows")
    a1_raw = (UPSTREAM / "parent-scorer-1.A.bin").read_bytes()
    b_lora1_raw = (UPSTREAM / "parent-scorer-1.B.bin").read_bytes()
    a3_raw = (READOUT / "parent-scorer-3.A.bin").read_bytes()
    b_lora3_raw = (READOUT / "parent-scorer-3.B.bin").read_bytes()
    parent = safetensors((UPSTREAM / "parent-adapter.safetensors").read_bytes())
    expected = {"model.scorer.1.A": a1_raw, "model.scorer.1.B": b_lora1_raw,
                "model.scorer.3.A": a3_raw, "model.scorer.3.B": b_lora3_raw}
    if set(parent) != set(expected) or any(parent[k][1] != raw for k, raw in expected.items()):
        raise ValueError("captured four parent adapter words mismatch")
    a1, b1 = values(a1_raw), values(b_lora1_raw)
    a3, b3 = values(a3_raw), values(b_lora3_raw)[0]
    if len(a1) != 1536 or len(b1) != 8 or len(a3) != 768:
        raise ValueError("original rank/shape")
    delta1_parent = [sum((b1[2*i+k]*a1[768*k+j] for k in range(2)), F(0))
                     for i in range(4) for j in range(768)]
    delta3_parent = [b3*x for x in a3]
    base3 = values((READOUT / "parent-scorer-3.base.weight.bin").read_bytes())
    v = [x+y for x,y in zip(base3, delta3_parent)]
    p1n, p3n = f32_norm2(p1_raw), f32_norm2(p3_raw)
    base1n = f32_norm2(b1_raw)
    act_parent_n = norm2(values((UPSTREAM / "base-act_head.2.weight.f16.bin").read_bytes(), "e"))
    r1sq, r3sq = p1n / 40000, p3n / 40000
    global_sq = (p1n + p3n + act_parent_n) / 160000
    r1, r3, global_r = upper_sqrt(r1sq), upper_sqrt(r3sq), upper_sqrt(global_sq)
    v_norm, v_I = upper_sqrt(norm2(v)), upper_sqrt(norm2(v[:4]))
    effective_rounding1 = [x-(y+d) for x,y,d in zip(values(p1_raw[:4*768*4]), values(b1_raw[:4*768*4]), delta1_parent)]
    effective_rounding3 = [x-y for x,y in zip(values(p3_raw),v)]
    global_cells = []
    for k in range(BINS):
        left, right = r3*k/BINS, r3*(k+1)/BINS
        if left*left <= global_sq:
            first_upper = min(r1, upper_sqrt(global_sq-left*left))
            global_cells.append((left,right,first_upper))
    rows = []
    for i in range(32):
        target = labels[i]["target_class"]
        saved = features["rows"][i]
        if labels[i]["index"] != i or saved["index"] != i or any(labels[i][key] != saved[key] for key in ("training_row_id","price_input_id")):
            raise ValueError("row/label identity join")
        h = values((READOUT / f"row-{i:02d}-parent-scorer3-input.f32.bin").read_bytes())
        x = values((UPSTREAM / f"row-{i:02d}-scorer1-input.f32.bin").read_bytes())
        z = values((READOUT / f"row-{i:02d}-parent-logits.f32.bin").read_bytes())
        if len(h) != 7*768 or len(x) != 7*768 or len(z) != 7:
            raise ValueError("frozen row shape")
        predicted = max(range(7), key=lambda j:z[j])
        competitor = max((j for j in range(7) if j != target), key=lambda j:z[j])
        hy, hc = h[768*target:768*(target+1)], h[768*competitor:768*(competitor+1)]
        xy, xc = x[768*target:768*(target+1)], x[768*competitor:768*(competitor+1)]
        dh = [a-b for a,b in zip(hy,hc)]
        d2 = norm2(dh)
        k2 = norm2(xy)+norm2(xc)+2*abs(sum((a*b for a,b in zip(xy,xc)),F(0)))
        D, K = upper_sqrt(d2), upper_sqrt(k2)
        m0 = sum((a*b for a,b in zip(v,dh)), F(0))
        layer_upper = r3*D+L*r1*K*(v_I+r3)
        cells = [right*D+L*first*K*(v_I+right) for left,right,first in global_cells]
        joint_upper = max(cells)
        if joint_upper > layer_upper:
            raise ArithmeticError("global coupling cannot enlarge this outer bound")
        full_margin_upper = m0 + joint_upper
        per_layer_margin_upper = m0 + layer_upper
        epsilon_sum_limit = -full_margin_upper/(v_norm+r3)
        rows.append({"index":i,"target":target,"raw_prediction":predicted,"competitor":competitor,
            "native_observed_target_minus_competitor":float(z[target]-z[competitor]),
            "saved_anchor_exact_margin":str(m0),"saved_anchor_exact_margin_decimal":float(m0),
            "D_squared_exact":str(d2),"K_squared_exact":str(k2),
            "single_scorer3_gain_upper":float(r3*D),
            "per_layer_joint_gain_upper":float(layer_upper),
            "global_coupled_gain_upper":float(joint_upper),
            "global_coupled_gain_upper_exact":str(joint_upper),
            "per_layer_margin_upper":float(per_layer_margin_upper),
            "global_coupled_margin_upper":float(full_margin_upper),
            "global_coupled_margin_upper_exact":str(full_margin_upper),
            "conditional_excluded_with_zero_anchor_error":bool(predicted!=target and full_margin_upper<0),
            "per_layer_conditional_excluded_with_zero_anchor_error":bool(predicted!=target and per_layer_margin_upper<0),
            "maximum_anchor_error_norm_sum_for_strict_exclusion":float(epsilon_sum_limit) if epsilon_sum_limit>0 else None,
            "maximum_anchor_error_norm_sum_exact":str(epsilon_sum_limit) if epsilon_sum_limit>0 else None,
            "native_candidate_margin_error_also_must_fit_remaining_gap":True})
    wrong=[r for r in rows if r["target"]!=r["raw_prediction"]]
    excluded=[r for r in wrong if r["conditional_excluded_with_zero_anchor_error"]]
    result={"schema":"hepta.actual-price32-joint-scorer-necessary-bound.v1",
      "status":"CONDITIONAL_REAL_EFFECTIVE_WEIGHT_BOUND_ONLY",
      "method_sha256":digest((HERE/"JOINT_SCORER_BOUND_METHOD_ZH.md").read_bytes()),
      "script_sha256":digest(Path(__file__).read_bytes()),"input_manifest_sha256":input_hashes,
      "source_identity":{"model_py_sha256":digest((HERE/"source_copies/model.py").read_bytes()),
                         "resident_model_py_sha256":digest((HERE/"source_copies/resident_model.py").read_bytes()),
                         "common_py_sha256":digest((HERE/"source_copies/common.py").read_bytes())},
      "rows":32,"raw_parent_correct":32-len(wrong),"wrong_rows":len(wrong),
      "per_layer_only_conditionally_excluded_wrong_rows":sum(r["per_layer_conditional_excluded_with_zero_anchor_error"] for r in wrong),
      "global_coupled_conditionally_excluded_wrong_rows":len(excluded),
      "global_coupled_inconclusive_wrong_indices":[r["index"] for r in wrong if not r["conditional_excluded_with_zero_anchor_error"]],
      "minimum_excluded_negative_margin_absolute":min(-r["global_coupled_margin_upper"] for r in excluded) if excluded else None,
      "minimum_excluded_anchor_error_norm_sum_tolerance":min(r["maximum_anchor_error_norm_sum_for_strict_exclusion"] for r in excluded) if excluded else None,
      "nominal_budget":{"relative_per_layer":"1/200","relative_global":"1/400",
                        "parent_scorer1_norm2_exact":str(p1n),"parent_scorer1_norm":sqrt(float(p1n)),
                        "base_scorer1_norm2_exact":str(base1n),"base_scorer1_norm":sqrt(float(base1n)),
                        "parent_scorer3_merged_norm2_exact":str(p3n),"parent_scorer3_merged_norm":sqrt(float(p3n)),
                        "base_ACT2_norm2_exact":str(act_parent_n),"base_ACT2_norm":sqrt(float(act_parent_n)),
                        "r1_squared_exact":str(r1sq),"r1":float(r1),"r3_squared_exact":str(r3sq),"r3":float(r3),
                        "global_squared_exact":str(global_sq),"global_radius":float(global_r),
                        "global_ACT_parent_basis":"Source-derived B=0 initialization and exact four-scorer-only parent artifact; no captured parent ACT effective tensor.",
                        "global_ACT_parent_binding_is_source_derived_not_a_captured_tensor":True},
      "actual_parent_factor_diagnostics":{"A1_norm":sqrt(float(norm2(a1))),"B1_norm":sqrt(float(norm2(b1))),
                        "BA1_norm":sqrt(float(norm2(delta1_parent))),"BA1_norm2_exact":str(norm2(delta1_parent)),
                        "A3_norm":sqrt(float(norm2(a3))),"B3_exact":str(b3),"BA3_norm":sqrt(float(norm2(delta3_parent))),
                        "BA3_norm2_exact":str(norm2(delta3_parent)),"ideal_v_norm":float(v_norm),
                        "ideal_v_first4_norm":float(v_I),"ideal_v_first4_norm2_exact":str(norm2(v[:4])),
                        "merged_parent_W1_vs_exact_base_plus_BA_norm":sqrt(float(norm2(effective_rounding1))),
                        "merged_parent_W3_vs_exact_base_plus_BA_norm":sqrt(float(norm2(effective_rounding3))),
                        "outside_first4_W1_bytes_equal_base":True,"four_parent_adapter_tensors_match_capture":True},
      "global_derivative_bound_exact":"5/4","global_budget_interval_cells":BINS,
      "support":{"scorer1_rows":[0,1,2,3],"scorer1_candidate_BA_rank_at_most":2,
                 "scorer1_difference_rank_at_most":4,"scorer3_single_shared_row":True},
      "limitations":[
        "All numbers concern the old exposed 32 training rows; no future or independent sample is read.",
        "Exact real candidate changes are bounded relative to exact unmerged parent BA; saved F32 merged P is only the nominal norm denominator.",
        "Zero anchor error is a mathematical comparison point, not a proven equality of captured h and an ideal full scorer1/GELU path.",
        "The error-norm-sum allowance covers the entire parent linear/LoRA/GELU capture chain; native candidate margin arithmetic error must additionally fit the gap.",
        "Rounded merged admission, arbitrary candidate factor magnitudes, CPU/GPU kernels, future inputs, encoder edits and Hepta Neuron/NDU global quality are not universally certified.",
        "Global tightening uses the documented zero ACT B initialization with the scorer-only parent; its ACT reference was not independently captured in FEATURES.",
        "A row not excluded by this upper bound remains inconclusive, not proven repairable."
      ],"new_model_calls":0,"new_candidates":0,"new_gradient_calls":0,"new_labels":0,
      "diagnostic_arithmetic_only":True,"rows_detail":rows,"wall_seconds":time.perf_counter()-started}
    (HERE/"joint_scorer_necessary_bound.json").write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("rows_detail","limitations","source_identity","actual_parent_factor_diagnostics")},sort_keys=True))


if __name__ == "__main__":
    main()
