"""Exact frozen-coefficient amplitude bounds; no model calls or fitting."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

INPUTS = {
    "field": ("cloud_fit_v1/run_v1/FIELD.npz", "14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c"),
    "candidate": ("theory/real_dense_v1/run_v1/CANDIDATES.npz", "e6d46c38ec0a88f7f6240236b22f835b1ca46bf47fb6c852d24160758e4e2429"),
    "fit_result": ("theory/real_dense_v1/run_v1/RESULTS.json", "f905a194c48b4695737f08a0361b55caa02833f93e6350a3f9c11e101701afc2"),
    "head_bound": ("theory/fitted_neighborhood_v1/HEAD_NORM_BOUNDS_V2.json", "9e5ec640c6ecf5c6f67d639b3661b25c2f93ed260a102315454875af49a7f9a4"),
}
ARRAY_SHA = "c1eb003c71960bb5da58512f1a02819f5f01017935ba2505a4f0e4ae451e37c9"
HEAD_RAW_SHA = "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6"


def digest(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def rec(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator),
            "approximate_f64": float(x)}


def minimum_n(G):
    denominator = 100*G
    def passed(n):
        return 20*pow(denominator-1, n) <= pow(denominator, n)
    lo, hi = 0, 1
    for _ in range(20):
        if passed(hi):
            break
        hi *= 2
    else:
        raise ArithmeticError("fixed sample-size arithmetic budget exceeded")
    while hi-lo > 1:
        m = (lo+hi)//2
        if passed(m):
            hi = m
        else:
            lo = m
    return {"minimum_n": hi, "denominator": denominator,
            "selected_n_passes": passed(hi), "previous_n_fails": not passed(hi-1),
            "old_5092_sufficient_at_this_G": passed(5092),
            "new_observed_samples": 0, "existing_iid_arrays_read": 0}


def calculate(root, manifest_sha):
    source = Path(__file__).parent
    manifest_path = source/"SOURCE_MANIFEST.json"
    if digest(manifest_path) != manifest_sha:
        raise ValueError("source manifest mismatch")
    manifest = json.loads(manifest_path.read_text())
    source_before = {}
    for row in manifest["files"]:
        path = source/row["path"]
        value = digest(path)
        if value != row["sha256"] or path.stat().st_size != row["size_bytes"]:
            raise ValueError("source mismatch")
        source_before[row["path"]] = value
    hashes = {k:digest(root/entry[0]) for k,entry in INPUTS.items()}
    for k,entry in INPUTS.items():
        if hashes[k] != entry[1]:
            raise ValueError("frozen input mismatch: "+k)
    fit = json.loads((root/INPUTS["fit_result"][0]).read_text())
    if fit["complete"] is not True or fit["scientific_success"] is not False:
        raise ValueError("the original failed primary result must remain unchanged")
    head = json.loads((root/INPUTS["head_bound"][0]).read_text())
    hr = head["maximum_row_norm_upper"]
    maximum_head_norm = Q(int(hr["numerator"]), int(hr["denominator"]))
    checks = {
        "head_completed": head["completed"] is True,
        "head_shape_dtype": head["head_shape"] == [50304,128] and head["head_dtype"] == "float32",
        "loaded_head_identity": head["head_raw_sha256"] == HEAD_RAW_SHA,
        "head_field_identity": head["input_source_sha256"]["field"] == INPUTS["field"][1],
        "head_parent_rows_match": head["parent_rows_match"] is True,
        "head_norm_upper_lt_two": 0 < maximum_head_norm < 2,
    }
    with np.load(root/INPUTS["field"][0], allow_pickle=False) as a:
        centers, r2, qbar = a["centers"], a["radii2"], a["norms2"]
    with np.load(root/INPUTS["candidate"][0], allow_pickle=False) as a:
        v = a["dense_mixed"]
    if (centers.shape != (33,128) or centers.dtype != np.dtype("<f4")
            or r2.shape != (33,) or r2.dtype != np.dtype("<f8")
            or qbar.shape != (33,) or qbar.dtype != np.dtype("<f8")
            or v.shape != (33,50304) or v.dtype != np.dtype("<f8")
            or not v.flags.c_contiguous or not all(np.isfinite(a).all() for a in (centers,r2,qbar,v))):
        raise ValueError("array shape, dtype or finiteness mismatch")
    raw_sha = hashlib.sha256(memoryview(v).cast("B")).hexdigest()
    if raw_sha != ARRAY_SHA:
        raise ValueError("archived dense_mixed array mismatch")
    exact_centers = [[Q(float(x)) for x in row] for row in centers]
    rho = [sum((x*x for x in row),Q()) for row in exact_centers]
    r2, qbar = list(map(lambda x:Q(float(x)), r2)), list(map(lambda x:Q(float(x)), qbar))
    vmin = [Q(float(x)) for x in np.min(v,axis=1)]
    vmax = [Q(float(x)) for x in np.max(v,axis=1)]
    nonzero = np.abs(v[v != 0])
    minimum_nonzero = Q(float(np.min(nonzero))) if nonzero.size else Q()
    u, u32, eta64, eta32 = Q(1,2**53), Q(1,2**24), Q(1,2**1074), Q(1,2**149)
    gs, gd = 128*u/(1-128*u), 130*u/(1-130*u)
    gh32 = 256*u32/(1-256*u32)
    head_upper = 512*(1+gh32)+512*eta32/(1-256*u32)
    expanded = [r/(1-gd) for r in r2]
    rows, real_bounds, native_pre_store, absolute_pre_store = [],[],[],[]
    checks["minimum_nonzero_coefficient_ge_2m256"] = minimum_nonzero >= Q(1,2**256)
    checks["head_logit_upper_lt_513"] = head_upper < 513
    for i,(rr,rad,radex,qq,mn,mx) in enumerate(zip(rho,r2,expanded,qbar,vmin,vmax)):
        qminus, qplus = rr*(1-gs), rr*(1+gs)
        real_gain = (rr+rad/4)/qq
        runtime_gain = (1+gs)*(1+u)**6/qminus*(rr+radex/4+3*u*(3*rr+radex)/2)
        osc, absv = mx-mn, max(-mn,mx)
        rb, nb, ab = real_gain*osc, runtime_gain*osc, runtime_gain*absv
        conditions = {
            "positive_geometry": min(rr,rad,qq,qminus)>0,
            "geometry_magnitude_range": all(Q(1,2**32)<=x<=2**32 for x in (rr,rad,qq)),
            "saved_normalizer_enclosed": qminus<=qq<=qplus,
            "expanded_radius_lt_half_norm": 4*radex<rr,
            "active_hidden_norm_lt_256": 2*(rr+radex)<256**2,
            "coefficient_extrema_straddle_zero": mn<0<mx,
            "absolute_coefficient_le_64": absv<=64,
            "runtime_gain_lt_four": runtime_gain<4,
            "absolute_correction_lt_256": ab<256,
        }
        rows.append({"cell":i, "coefficient_min":rec(mn),"coefficient_max":rec(mx),
                     "coefficient_oscillation":rec(osc),"real_reference_gain_upper":rec(real_gain),
                     "native_gain_and_vector_rounding_upper":rec(runtime_gain),
                     "real_reference_oscillation_upper":rec(rb),
                     "native_pre_store_oscillation_upper":rec(nb),
                     "native_pre_store_absolute_coordinate_upper":rec(ab),
                     "checks":conditions})
        real_bounds.append(rb);native_pre_store.append(nb);absolute_pre_store.append(ab)
    failures=[];pairs=0
    for i in range(33):
        for j in range(i+1,33):
            d2=sum(((a-b)**2 for a,b in zip(exact_centers[i],exact_centers[j])),Q())
            gap=d2-expanded[i]-expanded[j]
            if not (gap>0 and gap*gap>4*expanded[i]*expanded[j]):
                failures.append([i,j])
            pairs+=1
    coordinate_ceiling=math.ceil(max(absolute_pre_store))
    M=Q(513+coordinate_ceiling)
    store_error=M*u+eta64+(M+1)*u32+eta32
    checks["addition_envelope_valid"]=M*u+eta64<1
    effective=[b+2*store_error for b in native_pre_store]
    G=max(1,math.ceil(max(effective)))
    checks["bounded_global_integer_G"]=1<=G<=512
    for row,b in zip(rows,effective):
        row["native_effective_oscillation_upper"]=rec(b)
        row["checks"]["oscillation_le_global_G"]=b<=G
    input_after={k:digest(root/entry[0]) for k,entry in INPUTS.items()}
    source_after={n:digest(source/n) for n in source_before}
    passed=(all(checks.values()) and all(all(row["checks"].values()) for row in rows)
            and not failures and pairs==528 and hashes==input_after and source_before==source_after)
    ndesign=minimum_n(G) if checks["bounded_global_integer_G"] else None
    return {
        "schema":"pft.fixed-dense-field.amplitude.v1", "completed":True,
        "all_exact_arithmetic_checks_passed":passed,
        "source_manifest_sha256":manifest_sha, "source_before":source_before,"source_after":source_after,
        "input_before":hashes,"input_after":input_after,
        "candidate_key":"dense_mixed","candidate_array_sha256":raw_sha,"coefficient_shape":list(v.shape),
        "coefficient_dtype":str(v.dtype),"coefficient_bytes":int(v.nbytes),
        "old_designated_primary_scientific_success":False,
        "old_primary_replaced":False,"new_candidate_fit":False,
        "minimum_nonzero_coefficient":rec(minimum_nonzero),"global_checks":checks,
        "rows":rows,"expanded_pairs_checked":pairs,"expanded_pair_failures":failures,
        "maximum_coefficient_oscillation":rec(max(b-a for a,b in zip(vmin,vmax))),
        "maximum_real_reference_oscillation_upper":rec(max(real_bounds)),
        "maximum_native_pre_store_absolute_coordinate_upper":rec(max(absolute_pre_store)),
        "coordinate_ceiling_for_addition_envelope":coordinate_ceiling,
        "per_coordinate_two_stage_store_error_upper":rec(store_error),
        "maximum_native_effective_oscillation_upper":rec(max(effective)),
        "global_native_oscillation_integer_upper":G,
        "old_scalar_G17_reused":False,
        "G17_covers_new_computed_upper":max(effective)<=17,
        "iid_zero_hit_design_arithmetic_only":ndesign,
        "implementation_scope":"conditional finite F32 hidden/centers, standard F64 gain/vector/add and F32 bias-free head/output contract in PROOF_ZH.md",
        "model_forward_calls":0,"new_corpus_reads":0,"iid_arrays_read":0,
        "candidate_fits":0,"coefficient_writes":0,"new_actual_model_evaluation":False,
        "actual_runtime_quality_and_distribution_acceptance_proved":False,
    }


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--family",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--manifest-sha256",required=True)
    a=ap.parse_args()
    if a.output.exists():
        raise SystemExit("output exists; this operation never overwrites or retries")
    t0,c0=time.perf_counter(),time.process_time()
    try:
        result=calculate(a.family,a.manifest_sha256)
    except Exception as e:
        result={"schema":"pft.fixed-dense-field.amplitude.v1","completed":False,
                "all_exact_arithmetic_checks_passed":False,"error_type":type(e).__name__,
                "source_manifest_sha256":a.manifest_sha256,"automatic_retry":False}
    result["wall_seconds"]=time.perf_counter()-t0
    result["cpu_seconds"]=time.process_time()-c0
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2);f.write("\n")
    ok=result["all_exact_arithmetic_checks_passed"]
    print(json.dumps({"completed":result["completed"],"passed":ok,
                      "G":result.get("global_native_oscillation_integer_upper"),
                      "result_sha256":digest(a.output)}))
    return 0 if ok else 1


if __name__=="__main__":
    raise SystemExit(main())
