"""TRAIN-only spectra and exact-dual diagnostics; no model replay or optimization."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
from itertools import combinations_with_replacement
import json
import math
import os
from pathlib import Path
import platform
import time
import uuid
import zipfile

import numpy as np
import scipy
from scipy.linalg import qr

ARCHIVE_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
REACH_SHA = "9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"
FEATURES = ["u"+str(i) for i in range(4)] + [
    "u"+"".join(map(str,t)) for t in combinations_with_replacement(range(4),3)]
WORK = dict(svd_factorizations=0, pivoted_qr_factorizations=0)


def f(value):
    return Fraction.from_float(float(value))


def spectral(matrix, include_qr=False):
    WORK["svd_factorizations"] += 1
    u, s, vt = np.linalg.svd(matrix, full_matrices=False)
    ranks = {str(t):int(np.sum(s > t*s[0])) for t in (1e-12,1e-10,1e-8,1e-6,1e-4)}
    record = dict(rows=len(matrix),columns=matrix.shape[1],
        singular_values=s.tolist(), singular_values_per_sqrt_rows=(s/math.sqrt(len(matrix))).tolist(),
        condition_number=float(s[0]/s[-1]) if s[-1]>0 else None,
        machine_default_rank=int(np.sum(s>np.finfo(float).eps*max(matrix.shape)*s[0])),
        relative_threshold_ranks=ranks)
    if include_qr:
        WORK["pivoted_qr_factorizations"] += 1
        _,r,piv=qr(matrix,mode="economic",pivoting=True)
        record["pivoted_qr"]=dict(column_order=piv.tolist(),
            feature_order=[FEATURES[i] for i in piv],
            absolute_diagonal_per_sqrt_rows=(abs(np.diag(r))/math.sqrt(len(matrix))).tolist())
    return record,(u,s,vt)


def exact_witness_diagnostics(rows,h,old,saved,belief,belief_rms):
    indices=saved["constraint_row_indices"]
    signs=saved["constraint_signs"]
    roles=saved["constraint_roles"]
    mu=saved["required_margins"]
    rms=[f(v) for v in saved["rms"]]
    certificate=saved["exact_required_margin_dual"]
    scale=Fraction(certificate["normalization_exact"])
    lam=[f(v)/scale for v in certificate["unscaled_nonnegative_multipliers"]]
    a=[[int(sign)*f(v) for v in h[i]] for i,sign in zip(indices,signs)]
    prior=[f(old[1,j])-f(old[0,j]) for j in range(24)]
    contribution=[value*(f(target)-sum(x*w for x,w in zip(row,prior)))
                  for value,target,row in zip(lam,mu,a)]
    bound=sum(contribution)
    assert bound==Fraction(certificate["lower_bound_exact"])
    projection=[sum(row[j]*value for row,value in zip(a,lam))/rms[j] for j in range(24)]
    assert all(abs(v)<=1 for v in projection)
    grouped={}
    vectors={}
    for role in ("selected_static_truth","correct_static_old_sign","dynamic_old_sign"):
        ids=[k for k,r in enumerate(roles) if r==role]
        mass=sum(lam[k] for k in ids)
        effect=sum(contribution[k] for k in ids)
        vector=[sum(a[k][j]*lam[k] for k in ids)/rms[j] for j in range(24)]
        vectors[role]=np.asarray([float(v) for v in vector])
        grouped[role]=dict(rows=len(ids),nonzero_multipliers=sum(lam[k]>0 for k in ids),
            multiplier_mass=float(mass),rhs_contribution_exact=str(effect),
            rhs_contribution=float(effect),normalized_feature_sum=vectors[role].tolist())
    target=vectors["selected_static_truth"]
    protected=vectors["correct_static_old_sign"]+vectors["dynamic_old_sign"]
    residual=np.asarray([float(v) for v in projection])
    target_norm,protected_norm=float(np.linalg.norm(target)),float(np.linalg.norm(protected))
    largest=sorted(range(len(lam)),key=lambda k:(-lam[k],k))[:8]
    top=[dict(row_index=indices[k],row_id=rows[indices[k]]["row_id"],
        seed=rows[indices[k]]["seed"],mirror=rows[indices[k]]["mirror"],
        kind=rows[indices[k]]["kind"],role=roles[k],target_sign=signs[k],
        required_margin=mu[k],multiplier=float(lam[k]),
        rhs_contribution=float(contribution[k])) for k in largest]
    added_projection=sum(value*int(sign)*f(belief[i]) for value,sign,i in zip(lam,signs,indices))
    ratio=abs(added_projection)/f(belief_rms)
    extended_factor=max(Fraction(1),ratio)
    extended_bound=bound/extended_factor
    return dict(
        exact_witness_rechecked=True,exact_lower_bound=str(bound),
        groups=grouped,top_eight_multipliers=top,
        total_multiplier_mass=float(sum(lam)),nonzero_multipliers=sum(v>0 for v in lam),
        target_feature_sum_l2=target_norm,protected_feature_sum_l2=protected_norm,
        target_protection_cosine=float(target@protected/(target_norm*protected_norm)),
        combined_feature_sum_linf=max(abs(float(v)) for v in projection),
        combined_feature_sum_l2=float(np.linalg.norm(residual)),
        relative_group_cancellation=float(np.linalg.norm(residual)/(target_norm+protected_norm)),
        added_stored_belief_column=dict(
            training_rms=belief_rms,exact_old_dual_column_ratio=str(ratio),
            old_dual_column_ratio=float(ratio),old_witness_invalid_for_added_column=ratio>1,
            rescaled_valid_dual_lower_bound_exact=str(extended_bound),
            rescaled_valid_dual_lower_bound=float(extended_bound),
            budget_four_still_excluded_by_this_rescaled_witness=extended_bound>4,
            feasibility_of_extended_model_claimed=False,
            extension_metric="Original RMS-weighted L1 plus S_b*abs(new coefficient); new prior coefficient zero."))


def projection_diagnostic(belief,decomposition):
    u,s,_=decomposition
    result={}
    for label,threshold in (("machine",np.finfo(float).eps*max(u.shape)),
                            ("relative_1e-8",1e-8)):
        rank=int(np.sum(s>threshold*s[0]))
        projected=u[:,:rank]@(u[:,:rank].T@belief)
        residual=belief-projected
        result[label]=dict(rank=rank,residual_l2=float(np.linalg.norm(residual)),
            relative_residual_l2=float(np.linalg.norm(residual)/np.linalg.norm(belief)),
            maximum_absolute_residual=float(np.max(abs(residual))),
            interpretation="Numerical in-sample column-space projection, not a trained classifier or exact non-representability proof.")
    return result


def analyze(name,rows,old,candidate,saved):
    h=np.asarray([r["features"][name] for r in rows],dtype=np.float64)
    rms=np.asarray(saved["rms"],dtype=np.float64)
    assert np.array_equal(rms,np.sqrt(np.maximum(np.mean(h*h,axis=0),1e-12)))
    x=h/rms
    dynamic=np.asarray([r["kind"]!="static" for r in rows])
    constrained=np.asarray(saved["constraint_row_indices"])
    spectra={}
    decompositions={}
    for label,ids in (("all_train",np.arange(len(rows))),
                      ("dynamic_protection",np.flatnonzero(dynamic)),
                      ("fixed_target_and_protection",constrained)):
        spectra[label]={}
        spectra[label]["raw"],_=spectral(h[ids])
        spectra[label]["rms"],decompositions[label]=spectral(x[ids],include_qr=True)
    pair_rows=[]
    mirror_error=0.
    for seed in sorted({r["seed"] for r in rows}):
        ids=[i for i,r in enumerate(rows) if r["seed"]==seed]
        assert len(ids)==2 and {rows[i]["mirror"] for i in ids}=={-1,1}
        mirror_error=max(mirror_error,float(np.max(abs(h[ids[0]]+h[ids[1]]))))
        pair_rows.extend(i for i in ids if rows[i]["mirror"]==1)
    spectra["one_positive_row_per_mirror_pair"],_=spectral(x[pair_rows])
    centered=h-h.mean(axis=0)
    lengths=np.linalg.norm(centered,axis=0)
    correlation=(centered.T@centered)/np.outer(lengths,lengths)
    ordered=sorted(((i,j) for i in range(24) for j in range(i+1,24)),
                   key=lambda ij:(-abs(correlation[ij]),ij))
    correlations=[dict(left=FEATURES[i],right=FEATURES[j],
        pearson_correlation=float(correlation[i,j])) for i,j in ordered[:8]]
    _,s,vt=decompositions["fixed_target_and_protection"]
    effective=candidate[1].astype(float)-candidate[0].astype(float)
    prior=old[1].astype(float)-old[0].astype(float)
    delta_beta=rms*(effective-prior)
    update_norm=float(np.linalg.norm(delta_beta))
    coordinates=vt@delta_beta
    weak=[]
    for k in (23,22,21):
        vector=vt[k].copy()
        anchor=int(np.argmax(abs(vector)))
        if vector[anchor]<0: vector=-vector
        top=sorted(range(24),key=lambda j:(-abs(vector[j]),j))[:6]
        weak.append(dict(rank_descending=k+1,singular_value_per_sqrt_rows=float(s[k]/math.sqrt(len(constrained))),
            vector=vector.tolist(),top_loadings=[dict(feature=FEATURES[j],coefficient=float(vector[j])) for j in top]))
    update=dict(normalized_delta_beta=delta_beta.tolist(),normalized_l1=float(np.linalg.norm(delta_beta,1)),
        normalized_l2=update_norm,coordinates_in_constraint_right_singular_basis=coordinates.tolist(),
        weakest_k_l2_energy_fraction={str(k):float(np.sum(coordinates[-k:]**2)/update_norm**2) for k in (1,3,6)},
        rms_train_output_change_over_update_l2=float(np.linalg.norm(x@delta_beta)/math.sqrt(len(rows))/update_norm))
    belief=np.asarray([r["scores"]["unknown_bayes"] for r in rows],dtype=np.float64)
    belief_rms=float(np.sqrt(max(float(np.mean(belief*belief)),1e-12)))
    old_values=h@old.astype(float).T
    old_prediction=np.where(old_values[:,1]-old_values[:,0]>0,1,-1)
    belief_prediction=np.where(belief>0,1,-1)
    labels=np.asarray([r["label"] for r in rows])
    groups={}
    for kind in ("static","markov","forced"):
        ids=np.asarray([r["kind"]==kind for r in rows])
        groups[kind]=dict(rows=int(ids.sum()),
            independent_pairs=len({rows[i]["seed"] for i in np.flatnonzero(ids)}),
            old_prior_correct=int(np.sum(old_prediction[ids]==labels[ids])),
            belief_correct=int(np.sum(belief_prediction[ids]==labels[ids])),
            belief_changed_old_predictions=int(np.sum(old_prediction[ids]!=belief_prediction[ids])),
            old_correct_lost=int(np.sum((old_prediction[ids]==labels[ids])&(belief_prediction[ids]!=labels[ids]))),
            old_errors_repaired=int(np.sum((old_prediction[ids]!=labels[ids])&(belief_prediction[ids]==labels[ids]))))
    signed_belief=np.asarray(saved["constraint_signs"])*belief[constrained]
    required=np.asarray(saved["required_margins"])
    failures=np.flatnonzero(signed_belief<required)
    failed_roles={role:sum(saved["constraint_roles"][i]==role for i in failures)
                  for role in ("selected_static_truth","correct_static_old_sign","dynamic_old_sign")}
    return dict(spectra=spectra,training_rms=rms.tolist(),
        mirror_pairs=len(pair_rows),maximum_mirror_odd_residual=mirror_error,
        eight_strongest_absolute_column_correlations=correlations,
        three_weakest_constraint_directions=weak,actual_saved_update=update,
        dual=exact_witness_diagnostics(rows,h,old,saved,belief,belief_rms),
        belief_column_projection=projection_diagnostic(belief,decompositions["all_train"]),
        stored_belief_scores=dict(training_families=groups,
            failed_strict_constraint_rows=len(failures),failed_constraint_roles=failed_roles,
            all_strict_target_and_protection_constraints_hold=not len(failures),
            scope="Already saved TRAIN baseline scores, not a newly fitted or deployed F32 field."))


def main(training_archive,reachability_result,reachability_fields,output_file,source_commit):
    started=time.perf_counter()
    if len(source_commit)!=40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("A full published diagnostic source commit is required")
    raw=Path(training_archive).read_bytes()
    reach_raw=Path(reachability_result).read_bytes()
    fields_raw=Path(reachability_fields).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA
    assert hashlib.sha256(reach_raw).hexdigest()==REACH_SHA
    reach=json.loads(reach_raw)
    assert reach["status"]=="completed" and reach["actual_lp_call_attempts"]==2
    assert hashlib.sha256(fields_raw).hexdigest()==reach["field_archive_sha256"]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        train=archive.read("results/TRAIN_EPISODES.jsonl.gz")
        priors=archive.read("results/FIELDS.npz")
    rows=[json.loads(line) for line in gzip.decompress(train).splitlines()]
    assert len(rows)==384 and all(r["split"]=="train" for r in rows)
    here=Path(__file__).resolve().parent
    result=dict(schema="hepta.hcsn.training-conditioning-and-belief-diagnostic.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        versions=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),
        source_commit=source_commit,
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
                       for name in ("conditioning.py","CONDITIONING_PLAN_ZH.md")},
        input_archive_sha256=ARCHIVE_SHA,reachability_result_sha256=REACH_SHA,
        reachability_fields_sha256=hashlib.sha256(fields_raw).hexdigest(),
        reachability_execution_id=reach["execution_id"],feature_names=FEATURES,
        lp_calls=0,core_forward_calls=0,bayes_filter_replays=0,new_seeds=0,
        new_classification_fields_created=False,
        data_members_decoded=["results/TRAIN_EPISODES.jsonl.gz","results/FIELDS.npz"],
        decoded_calibration_or_heldout=False,old_test_is_observed_design_context=True,
        scope="Exploratory diagnostics of the same stored TRAIN matrix; no budget change, refit, candidate selection or unseen-task claim.",
        representations={})
    with np.load(io.BytesIO(priors),allow_pickle=False) as old, np.load(io.BytesIO(fields_raw),allow_pickle=False) as fields:
        for name in ("hcsn","ewma"):
            assert np.array_equal(old[name+"_prior"],fields[name+"_prior"])
            result["representations"][name]=analyze(name,rows,old[name+"_prior"],fields[name+"_probe"],reach["probes"][name])
    result.update(factorization_counts=WORK,elapsed_seconds=time.perf_counter()-started,
                  both_existing_exact_witnesses_rechecked=True)
    target=Path(output_file)
    with target.open("x") as handle:
        handle.write(json.dumps(result,indent=2,allow_nan=False)+chr(10))
    print(json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--training-archive",required=True)
    parser.add_argument("--reachability-result",required=True)
    parser.add_argument("--reachability-fields",required=True)
    parser.add_argument("--output-file",required=True)
    parser.add_argument("--source-commit",required=True)
    args=parser.parse_args()
    main(args.training_archive,args.reachability_result,args.reachability_fields,args.output_file,args.source_commit)
