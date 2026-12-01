"""Exact derived coordinate-budget checks; no optimizer, forward or new data."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,os,sys

def sha(b):return hashlib.sha256(b).hexdigest()
def main(parent,out):
    rr=parent/"wait50_root_independent_v1/result"
    manifest_raw=(rr/"MANIFEST.json").read_bytes()
    assert sha(manifest_raw)=="27a29fd885b5138b3c1937f871ff3ae22b3f6037941efebbbbef30abae0937a2"
    mm=json.loads(manifest_raw)
    raw=(rr/"FEATURE_MOMENTS.private.json").read_bytes()
    assert sha(raw)==mm["FEATURE_MOMENTS.private.json"]["sha256"]
    doc=json.loads(raw)
    br=parent/"wait50_disjunction_v1/result"
    bmraw=(br/"MANIFEST.json").read_bytes()
    assert sha(bmraw)=="3146ac6a74b765c894f52b8dcb78fe9012257d61addedf51579fbe2f6a337672"
    bm=json.loads(bmraw);pr=(br/"PREPARATION.json").read_bytes()
    assert sha(pr)==bm["PREPARATION.json"]["sha256"];prep=json.loads(pr)
    # Radius identity independently recomputed by the prior source-bound verifier.
    r2=F("299732900221546776066747731729961943/664613997892457936451903530140172288")
    b2=F("699003682183862757804943546356149821265/5444517870735015415413993718908291383296")
    remain=r2-b2
    assert r2==F(prep["original_joint_radius_squared"])
    assert b2==F(prep["fixed_B_squared_update"])
    assert remain==F(prep["remaining_Q_radius_squared"])
    features=doc["features"];causal=doc["causal44_block"]["names"]
    ranked=sorted(causal,key=lambda k:(-F(features[k]["moment_norm_squared_exact"]),k))
    gap=F(doc["gap_exact"]);relaxed=F(doc["roundoff_relaxed_gap_exact"])
    rows=[];cum=F(0)
    for k in ranked:
        m2=F(features[k]["moment_norm_squared_exact"]);cum+=m2
        rows.append({"feature":k,"moment_norm_squared_exact":str(m2),
            "single_coordinate_exact_radius_exclusion":remain*m2<gap*gap,
            "single_coordinate_original_Q_roundoff_relaxed_exclusion":remain*m2<relaxed*relaxed,
            "cumulative_top_k":len(rows)+1,"top_k_moment_norm_squared_exact":str(cum),
            "top_k_necessary_coefficient_norm":math.sqrt(float(gap*gap/cum)),
            "top_k_excluded_by_exact_remaining_radius":remain*cum<gap*gap,
            "top_k_excluded_with_original_Q_roundoff_relaxation":remain*cum<relaxed*relaxed})
    result={"schema":"hepta-derived-causal-coordinate-budget-v1","status":"EXACT_DERIVED_ARITHMETIC_COMPLETE",
        "joint_radius_squared_exact":str(r2),"fixed_B_delta_squared_exact":str(b2),
        "remaining_radius_squared_exact":str(remain),"remaining_radius":math.sqrt(float(remain)),
        "all44_single_raw_coordinate_paths_excluded":all(r["single_coordinate_exact_radius_exclusion"] for r in rows),
        "all44_single_raw_coordinate_paths_original_Q_roundoff_relaxed_excluded":
            all(r["single_coordinate_original_Q_roundoff_relaxed_exclusion"] for r in rows),
        "first_top_k_not_excluded":next((r["cumulative_top_k"] for r in rows if not r["top_k_excluded_by_exact_remaining_radius"]),None),
        "ranking":rows,"no_solver_no_forward":True,
        "scope":"Necessary bounds only for fixed H/B and an added linear skip on these unscaled44 coordinates, initialized zero and charged to the same Euclidean word budget. Not a proof for changed body, arbitrary normalized composite feature, or an unqualified new floating evaluator. Two coordinates not excluded does not establish feasibility."}
    with out.open("x") as f:json.dump(result,f,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
    print(json.dumps({k:v for k,v in result.items() if k!="ranking"}),flush=True)
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
