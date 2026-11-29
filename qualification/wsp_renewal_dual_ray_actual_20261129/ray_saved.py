"""Reconstruct saved affine words and reuse the already certified necessity filter.

No graph Bellman/occupancy pass, neural call, numerical solve or new direction.
The caller authenticates both original owned jobs and complete artifact archives.
"""
from fractions import Fraction
import hashlib
import io
import json
import numpy as np
import dual_ray
import safe_q


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def array_hash(value):
    return digest(np.asarray(value,dtype="<f8").tobytes(order="C"))


def count(work,budget,key,n=1):
    work[key]=work.get(key,0)+n
    budget()


def proof(value):
    return {key:(dual_ray.packed(value[key]) if isinstance(value[key],Fraction) else value[key])
        for key in ("lower_bound","original_ball_objective_bound","recorded_constraint_ball_excluded")}


def vectors(raw,keys,work,budget):
    count(work,budget,"saved_npz_bytes_read",len(raw))
    with np.load(io.BytesIO(raw),allow_pickle=False) as archive:
        if set(archive.files)!=set(keys):raise ValueError("complete saved vector keys")
        out={key:archive[key].copy() for key in keys}
    if any(v.dtype!=np.dtype("<f8") or v.ndim!=1 or not np.isfinite(v).all() for v in out.values()):
        raise ValueError("saved one-dimensional finite F64 vectors")
    return out


def rebuild(identities,hidden,work,budget):
    if not 1<=len(identities)<=dual_ray.MAX_ROWS:raise ValueError("original bounded row extent")
    matrix=np.zeros((len(identities),147),dtype="<f8")
    for index,row in enumerate(identities):
        count(work,budget,"recorded_affine_rows_attempted")
        if (set(row)!={"world_index","node","winner","rival","strict_tie_margin_required"}
                or any(type(row[k]) is not int for k in ("world_index","node","winner","rival"))
                or type(row["strict_tie_margin_required"]) is not bool):
            raise ValueError("complete original row identity")
        world,node,winner,rival=(row[k] for k in ("world_index","node","winner","rival"))
        if (not 0<=winner<6 or not 0<=rival<6 or winner==rival
                or (winner in (0,4,5) and rival in (0,4,5))
                or row["strict_tie_margin_required"]!=(winner>rival)):
            raise ValueError("original mutable rival and tie identity")
        h=hidden[world]
        if h.dtype!=np.dtype("<f8") or h.ndim!=2 or h.shape[1]!=49 or not 0<=node<len(h):
            raise ValueError("original hidden slice extent")
        values=h[node]
        if not np.isfinite(values).all() or np.any(np.abs(values)>1) or values[48]!=1:
            raise ValueError("original finite augmented hidden row")
        # Original policy_cell uses slice ASSIGNMENT. Accumulation would erase -0.
        if winner not in (0,4,5):matrix[index,(winner-1)*49:winner*49]=values
        if rival not in (0,4,5):
            matrix[index,(rival-1)*49:rival*49]=-values
            count(work,budget,"reconstructed_unary_negations",49)
        count(work,budget,"recorded_affine_rows_completed")
        count(work,budget,"affine_words_materialized",147)
    return matrix


def audit_saved(fit,parent,hidden,members,names,old_parent,necessary_raw,
                necessary_receipt_result,expected,method_sha,work,budget=lambda:None):
    count(work,budget,"saved_ray_parent_attempts")
    raw={key:members[name] for key,name in names.items()}
    if set(raw)!={"system","rhs","vectors","bound","result"}:raise ValueError("original five members")
    for key,value in raw.items():
        if dict(bytes=len(value),sha256=digest(value))!=expected["original_member_pins"][key]:
            raise ValueError("complete original member bytes")
    if dict(bytes=len(necessary_raw),sha256=digest(necessary_raw))!=expected["original_result"]:
        raise ValueError("complete saved necessity result bytes")
    saved=json.loads(necessary_raw)
    if canonical(saved)!=canonical(necessary_receipt_result):
        raise ValueError("complete necessity receipt/result identity")
    old,system,bound=(json.loads(raw[k]) for k in ("result","system","bound"))
    if (old_parent["phase_qualified"] is not True
            or old_parent["raw_result_sha256"]!=digest(raw["result"])
            or canonical(old_parent["raw_result"])!=canonical(old)
            or old["status"]!="EXACT_OUTER_CELL_EXCLUDED" or old["candidate_created"] is not False
            or proof(old["certificate"])!=expected["original"]
            or proof(bound)!=expected["original"]):
        raise ValueError("original complete receipt/full-certificate identity")
    if (parent.dtype!=np.dtype("<f8") or parent.shape!=(4,49) or not np.isfinite(parent).all()
            or type(system["fit"]) is not int or system["fit"]!=fit
            or system["dimensions"]!=147 or system["method_sha256"]!=method_sha
            or system["parent_head_sha256"]!=array_hash(parent)
            or system["rhs_archive"]!=expected["original_member_pins"]["rhs"]):
        raise ValueError("original system/head/method identity")
    binding=expected["binding"]
    if (saved["binding"]!=binding or saved["original"]!=expected["original"]
            or saved["filtered"]!=expected["filtered"]
            or system["rows"]!=binding["rows"] or len(system["identities"])!=binding["rows"]
            or digest(canonical(system["identities"]))!=binding["row_identity_sha256"]):
        raise ValueError("saved complete row/necessity/fraction identity")
    matrix=rebuild(system["identities"],hidden,work,budget)
    data=vectors(raw["vectors"],("point","multipliers"),work,budget)
    rhs=vectors(raw["rhs"],("inner","outer"),work,budget)
    lam=data["multipliers"]; rows=len(matrix)
    if (data["point"].shape!=(147,) or lam.shape!=(rows,) or np.any(lam<0)
            or any(v.shape!=(rows,) for v in rhs.values())
            or array_hash(matrix)!=binding["matrix_sha256"] or array_hash(matrix)!=system["matrix_sha256"]
            or array_hash(rhs["outer"])!=binding["outer_rhs_sha256"]
            or any(array_hash(rhs[k])!=system[k+"_rhs_sha256"] for k in rhs)
            or array_hash(lam)!=binding["multiplier_sha256"]
            or old["work"]["solvers"]["inner"]["returned_vectors_artifact"]!=expected["original_member_pins"]["vectors"]
            or proof(old["work"]["solvers"]["inner"]["outer_bound"])!=expected["original"]):
        raise ValueError("complete reconstructed matrix/RHS/full multiplier identity")
    count(work,budget,"original_fraction_checks_attempted")
    original=proof(safe_q.exact_dual(matrix,rhs["outer"],lam,parent[:3],
        work.setdefault("original_exact_dual",{}),budget))
    if original!=expected["original"]:raise ValueError("original exact full L/ball before filtering")
    count(work,budget,"original_fraction_checks_completed")
    support=[int(i) for i in np.flatnonzero(lam)]
    kept,discarded=saved["retained_rows"],saved["discarded_rows"]
    if (any(type(i) is not int for i in kept+discarded)
            or kept!=sorted(set(kept)) or discarded!=sorted(set(discarded))
            or sorted(kept+discarded)!=support
            or discarded!=expected["discarded_constraint_indices"]
            or len(kept)!=expected["retained_constraint_count"]):
        raise ValueError("exact recorded positive support partition")
    classified={(r["world_index"],r["node"]):r for r in saved["classified_nodes"]}
    if len(classified)!=len(saved["classified_nodes"]):raise ValueError("unique saved classification nodes")
    kept_set=set(kept)
    for i in support:
        identity=system["identities"][i]
        record=classified[(identity["world_index"],identity["node"])]
        mass=record["minimum_hitting_mass"]
        positive=mass is not None and Fraction(int(mass["numerator"]),int(mass["denominator"]))>0
        necessary=record["unique_optimal_action"] is True and positive
        if record["action_necessary"] is not necessary or necessary!=(i in kept_set):
            raise ValueError("original necessity classification/filter mismatch")
        count(work,budget,"saved_classification_rows_reused")
    retained=np.zeros_like(lam);retained[kept]=lam[kept]
    if (array_hash(retained)!=saved["retained_multiplier_sha256"]
            or array_hash(retained)!=expected["retained_multiplier_sha256"]
            or (fit==53 and (kept!=support or saved["positive_control_passed"] is not True))):
        raise ValueError("saved retained words or positive control differs")
    count(work,budget,"retained_direction_words_reconstructed",len(retained))
    ray_expected=dict(matrix_sha256=binding["matrix_sha256"],rhs_sha256=binding["outer_rhs_sha256"],
        multiplier_sha256=expected["retained_multiplier_sha256"],parent_q_sha256=array_hash(parent[:3]),
        fixed_lower_bound=expected["filtered"]["lower_bound"],
        ball_objective_bound=expected["filtered"]["original_ball_objective_bound"])
    result=dual_ray.audit_direction(matrix.tolist(),rhs["outer"].tolist(),retained.tolist(),
        parent[:3].reshape(-1).tolist(),ray_expected,work.setdefault("ray",{}),budget)
    if fit==53 and not result["recorded_constraint_ball_excluded"]:
        raise ValueError("original positive-control exclusion must persist on its ray")
    count(work,budget,"saved_ray_parent_completions")
    return dict(fit=fit,status=("JOINT_ALL_GRAPH_UPPER_EXCLUDED_BY_FIXED_RAY"
        if result["recorded_constraint_ball_excluded"] else "NO_UPGRADE_ALONG_FIXED_RAY"),
        original=original,old_filtered=expected["filtered"],ray=result,
        reused_necessity_result=dict(bytes=len(necessary_raw),sha256=digest(necessary_raw)),
        retained_rows=kept,discarded_rows=discarded,positive_control_passed=True if fit==53 else None,
        original_row_identity_sha256=binding["row_identity_sha256"],
        original_full_fraction_verified_before_filter=True,old_no_rescale_result_unchanged=True,
        source_authenticated=False,necessity_certificate_owner_authenticated=False,
        row_source_authenticated=False,numerical_premises_authenticated=False,
        new_Bellman_DPs=0,new_minimum_hit_DPs=0,new_model_forwards=0,new_numerical_solves=0,
        new_multiplier_direction=False,analytic_scalar_optimization=True,
        original_radius_only=True,new_candidates=0,production_promotions=0)
