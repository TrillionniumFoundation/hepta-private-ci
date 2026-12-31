"""Exact residual mathematics for admitted stored-source physical L2 objectives.

No numerical solve, no tolerance for protection, and no model acceptance occurs.
Cache provenance must already be admitted through original source verification.
"""
from fractions import Fraction
import math
import numpy as np
import stream_composition as stream
from limits_work import operation,rational_wire,canonical_bytes
from protected_reduction import fp64,array_identity,digest_object
from prior_adapter import require_source_completed
need=stream.need

def _layout(cache):
    stream.validate_assembled(cache)
    groups=tuple(tuple(g) for g in cache["groups"])
    n=sum(map(len,groups))
    need(1<=n<=224 and all(1<=len(g)<=16 for g in groups),"Bounded exact cache coordinates")
    locations=tuple((gi,li) for gi,g in enumerate(groups) for li in range(len(g)))
    return groups,locations

def _element(cache,locations,i,j):
    gi,li=locations[i];gj,lj=locations[j]
    return (cache["blocks"][(gi,gj)][li][lj] if gi<=gj
            else cache["blocks"][(gj,gi)][lj][li])

def _linear(cache,locations,i):
    gi,li=locations[i];return cache["linear"][gi][li]

def candidate_identity(point,n,expected_sha256):
    z=fp64(point,"fixed F64 candidate",1)
    need(z.shape==(n,) and array_identity(z)==expected_sha256,"Frozen candidate identity")
    return tuple(Fraction.from_float(float(x)) for x in z)

def _cache_group(data,prior,locations,z,regularizer,indices,trace):
    with operation(trace,"exact_physical_l2_cached_gradient_group") as w:
        w.check(1<=len(indices)<=16,"Bounded cached-gradient group")
        rows=[];mu_rows=[]
        for i in indices:
            ds=ps=off=Fraction(0)
            for j in range(len(z)):
                sij=_element(data,locations,i,j);mij=_element(prior,locations,i,j)
                ds=w.add(ds,w.mul(sij,z[j]));ps=w.add(ps,w.mul(mij,z[j]))
                if i!=j:
                    w.rational(mij);w.count("absolute_value")
                    off=w.add(off,abs(mij))
            dg=w.sub(ds,_linear(data,locations,i))
            pg=w.sub(ps,_linear(prior,locations,i))
            rows.append((w.add(dg,w.mul(regularizer,pg)),ds,ps))
            mu_rows.append(w.sub(_element(prior,locations,i,i),off))
        return tuple(rows),tuple(mu_rows)

def _cache_scalar_terms(data,prior,locations,z,rows,regularizer,trace):
    with operation(trace,"exact_physical_l2_cached_objective_and_residual") as w:
        norm2=zd=zp=lg=lp=Fraction(0)
        for i,(rho,ds,ps) in enumerate(rows):
            norm2=w.add(norm2,w.mul(rho,rho))
            zd=w.add(zd,w.mul(z[i],ds));zp=w.add(zp,w.mul(z[i],ps))
            lg=w.add(lg,w.mul(z[i],_linear(data,locations,i)))
            lp=w.add(lp,w.mul(z[i],_linear(prior,locations,i)))
        data_q=w.add(w.sub(zd,w.mul(Fraction(2),lg)),data["constant"])
        prior_q=w.add(w.sub(zp,w.mul(Fraction(2),lp)),prior["constant"])
        w.check(data_q>=0 and prior_q>=0,"Source Gram quadratic must be nonnegative")
        objective=w.div(w.add(data_q,w.mul(regularizer,prior_q)),Fraction(2))
        return objective,norm2,prior_q

def _strict_bounds(norm2,regularizer,mu,trace):
    with operation(trace,"positive_gershgorin_exact_error_bounds") as w:
        w.rational(norm2);w.rational(regularizer);w.rational(mu)
        w.check(norm2>=0 and regularizer>0 and mu>0,
                "Positive exact Gershgorin bound required; no epsilon substitution")
        alpha=w.mul(regularizer,mu)
        return {"alpha":alpha,
            "squared_coordinate_error":w.div(norm2,w.mul(alpha,alpha)),
            "half_objective_gap":w.div(norm2,w.mul(Fraction(2),alpha)),
            "squared_physical_error":w.div(norm2,w.mul(regularizer,alpha))}

from prior_data_bridge import require_completed_data
from prior_adapter import PROFILE as PRIOR_PROFILE
RESIDUAL_PROFILE="pft.stored-data-affine-physical-l2-residual.v1"

def combined_contract(data_contract,prior_contract,regularizer,candidate_sha256):
    """Freeze the stored-coordinate objective, not an exact H^T B identity."""
    stream._check_limits()
    need(data_contract["schema"]==stream.PROFILE
         and prior_contract["schema"]==PRIOR_PROFILE
         and prior_contract["stage"]=="global_source_contract","Complete data/prior contracts")
    need(type(regularizer) is Fraction and regularizer>0
         and prior_contract["regularizer"]==rational_wire(regularizer),"One global regularizer")
    need(type(candidate_sha256) is str and len(candidate_sha256)==64
         and all(c in "0123456789abcdef" for c in candidate_sha256),"Frozen candidate SHA")
    source=prior_contract["source_identity"];binding=data_contract["binding"]
    need(all(binding[k]==source[k] for k in ("parent","graph","features","protection","basis")),
         "Data and physical prior must share parent/graph/features/protection/B")
    need(binding["variable_metric"]==source["reference_metric"],
         "Original rounded metric identity differs")
    objective={"profile":stream.PROFILE,"arrays":data_contract["projection_array_ids"],
        "reference_global_problem":source["reference_global_problem"],"physical_prior_applied":False}
    need(binding["objective"]==digest_object(objective),"Original global problem identity differs")
    for key in ("coordinates","groups","pair_order","primal_axis"):
        need(canonical_bytes(data_contract[key])==canonical_bytes(prior_contract[key]),
             "Data/prior coordinate contract differs")
    n=data_contract["coordinates"]
    need(type(n) is int and 1<=n<=224,"Bounded stored-coordinate objective")
    return {"schema":RESIDUAL_PROFILE,"data_contract_sha256":digest_object(data_contract),
        "prior_contract_sha256":digest_object(prior_contract),"candidate_sha256":candidate_sha256,
        "regularizer":rational_wire(regularizer),"coordinates":n,
        "source_identity":source,"projection_array_ids":data_contract["projection_array_ids"],
        "physical_array_ids":prior_contract["source_array_ids"],
        "objective":"one_half_sum_w_Az_minus_r_squared_plus_lambda_half_Bz_minus_p_plus_offset_squared",
        "target_semantics":"stored coordinate target; any affine offset shift belongs to bound source preparation",
        "metric_semantics":"exact Gram of stored B; no assumption B_transpose_B_equals_I",
        "exact_protection_claimed":False,"affine_data_target_shift_verified":False,
        "raw_feature_objective_equality_claimed":False,"quality_acceptance_performed":False}

def _admit_combined(data_contract,prior_contract,regularizer,point,contract,admitted_sha):
    n=data_contract["coordinates"]
    expected=combined_contract(data_contract,prior_contract,regularizer,array_identity(point))
    need(canonical_bytes(expected)==canonical_bytes(contract)
         and digest_object(expected)==admitted_sha,"Externally frozen objective/candidate differs")
    return candidate_identity(point,n,contract["candidate_sha256"])

def _finish(objective,norm2,prior_q,rho,mu,regularizer,budget,emit,route,physical_norm2=None):
    need(type(mu) is Fraction,"Exact Gershgorin lower bound")
    if mu>0:
        bounds,trace=stream.checked_call(budget,_strict_bounds,norm2,regularizer,mu)
        emit({"kind":"strict_error_bounds","work":trace})
        status="POSITIVE_EXACT_GERSHGORIN_BOUND"
    else:
        bounds=None;status="NO_POSITIVE_GERSHGORIN_BOUND"
    return {"schema":RESIDUAL_PROFILE,"route":route,"status":status,
        "half_objective":objective,"squared_gradient_norm":norm2,"gradient":tuple(rho),
        "prior_residual_squared_norm":prior_q,"physical_edit_squared_norm":physical_norm2,
        "gershgorin_lower_bound":mu,"strict_error_bounds":bounds,
        "global_regularizer_applications":1,"unconstrained_coordinate_minimizer_scope":True,
        "exact_protection_claimed":False,"affine_data_target_shift_verified":False,
        "raw_feature_objective_equality_claimed":False,"physical_norm_gate_accepted":False,
        "quality_acceptance_performed":False,"model_loads":0,"model_forwards":0}

def cached_residual(data,data_contract,prior,prior_contract,point,regularizer,
                    contract,admitted_sha,budget,emit):
    require_completed_data(data,data_contract);require_source_completed(prior,prior_contract)
    z=_admit_combined(data_contract,prior_contract,regularizer,point,contract,admitted_sha)
    groups,locations=_layout(data);other,other_locations=_layout(prior)
    need(groups==other and locations==other_locations,"Full common cache layout")
    rows=[];mu_rows=[]
    for start in range(0,len(z),16):
        budget.check(phase="cached_residual",row=start)
        result,trace=stream.checked_call(budget,_cache_group,data,prior,locations,z,
                                        regularizer,tuple(range(start,min(start+16,len(z)))))
        rr,mm=result;rows.extend(rr);mu_rows.extend(mm)
        emit({"kind":"cached_gradient_group","start":start,"rows":len(rr),"work":trace})
    result,trace=stream.checked_call(budget,_cache_scalar_terms,data,prior,locations,z,
                                    tuple(rows),regularizer)
    emit({"kind":"cached_objective","work":trace})
    objective,norm2,prior_q=result
    return _finish(objective,norm2,prior_q,tuple(x[0] for x in rows),min(mu_rows),
                   regularizer,budget,emit,"SOURCE_VERIFIED_GRAM_CACHE")

def _metric_lower_group(prior,locations,indices,trace):
    with operation(trace,"source_verified_metric_gershgorin_group") as w:
        w.check(1<=len(indices)<=16,"Bounded metric row group")
        out=[]
        for i in indices:
            off=Fraction(0)
            for j in range(len(locations)):
                if i!=j:
                    mij=_element(prior,locations,i,j);w.rational(mij)
                    w.count("absolute_value");off=w.add(off,abs(mij))
            out.append(w.sub(_element(prior,locations,i,i),off))
        return tuple(out)

def _source_row_chunk(a,r,weights,z,indices,offset,trace):
    """Full-coordinate row dots precede backprojection; no cross term is dropped."""
    with operation(trace,"exact_source_full_row_matvec_chunk") as w:
        w.check(1<=len(indices)<=32 and 1<=len(z)<=224,"Bounded source row chunk")
        gradient=[Fraction(0) for _ in z];quadratic=editnorm=Fraction(0)
        for row in indices:
            w.check(len(a[row])==len(z),"Full source row width")
            dot=Fraction(0)
            for x,v in zip(a[row],z):dot=w.add(dot,w.mul(x,v))
            residual=w.sub(dot,r[row]);w.rational(weights[row])
            w.check(weights[row]>=0,"Nonnegative original global weights")
            weighted=w.mul(weights[row],residual)
            quadratic=w.add(quadratic,w.mul(residual,weighted))
            for j,x in enumerate(a[row]):
                gradient[j]=w.add(gradient[j],w.mul(x,weighted))
            if offset is not None:
                physical=w.add(dot,offset[row])
                editnorm=w.add(editnorm,w.mul(physical,physical))
        return tuple(gradient),quadratic,editnorm

def _add_source_partial(old,new,trace):
    with operation(trace,"exact_source_partial_vector_sum") as w:
        g,q,n=old;gg,qq,nn=new
        w.check(len(g)==len(gg) and 1<=len(g)<=224,"Bounded host vector sum")
        return tuple(w.add(a,b) for a,b in zip(g,gg)),w.add(q,qq),w.add(n,nn)

def _source_pass(a,r,weights,z,offset,budget,emit,label):
    total=(tuple(Fraction(0) for _ in z),Fraction(0),Fraction(0))
    for start in range(0,len(a),32):
        budget.check(phase=label,row=start)
        piece,trace=stream.checked_call(budget,_source_row_chunk,a,r,weights,z,
                    tuple(range(start,min(start+32,len(a)))),offset)
        emit({"kind":"source_row_chunk","source":label,"start":start,"rows":min(32,len(a)-start),
              "work":trace})
        total,trace=stream.checked_call(budget,_add_source_partial,total,piece)
        emit({"kind":"source_gradient_sum","source":label,"start":start,"work":trace})
    return total

def _combine_source_terms(data,prior,regularizer,trace):
    with operation(trace,"one_global_physical_prior_and_source_residual") as w:
        dg,dq,_=data;pg,pq,physicalnorm=prior
        w.check(len(dg)==len(pg),"Common coordinate dimension")
        rho=tuple(w.add(a,w.mul(regularizer,b)) for a,b in zip(dg,pg))
        norm2=Fraction(0)
        for x in rho:norm2=w.add(norm2,w.mul(x,x))
        objective=w.div(w.add(dq,w.mul(regularizer,pq)),Fraction(2))
        return objective,norm2,pq,rho,physicalnorm

def source_matvec_residual(observation,target,weights,basis,physical_prior,offset,
                           data_contract,prior,prior_contract,point,regularizer,
                           contract,admitted_sha,budget,emit):
    """O(rows*q) exact residual; positive mu still uses a verified metric cache.

    This does not regenerate data Gram, solve an optimization problem, or infer
    exact nullspace membership of the stored numerical B.
    """
    from prior_adapter import exact_sources
    require_source_completed(prior,prior_contract)
    z=_admit_combined(data_contract,prior_contract,regularizer,point,contract,admitted_sha)
    m,n=stream.validate_arrays(observation,target,weights)
    ids={k:array_identity(v) for k,v in
         (("observation",observation),("target",target),("global_weights",weights))}
    need(ids==data_contract["projection_array_ids"]
         and (m,n)==(data_contract["observations"],data_contract["coordinates"]),
         "Actual full data arrays differ from frozen contract")
    b=fp64(basis,"physical basis",2);p=fp64(physical_prior,"physical prior",1)
    d=fp64(offset,"physical offset",1)
    need(b.shape==(prior_contract["physical_rows"],n) and p.shape==d.shape==(len(b),),
         "Complete physical-source shapes")
    need({"basis":array_identity(b),"physical_prior":array_identity(p),"offset":array_identity(d)}
         ==prior_contract["source_array_ids"],"Actual B/prior/offset source identity differs")
    a,r,w=stream.rational_sources(observation,target,weights)
    bb,pp,unit=exact_sources(b,p,d)
    dd=tuple(Fraction.from_float(float(x)) for x in d)
    data_result=_source_pass(a,r,w,z,None,budget,emit,"stored_data")
    prior_result=_source_pass(bb,pp,unit,z,dd,budget,emit,"stored_physical_prior")
    result,trace=stream.checked_call(budget,_combine_source_terms,data_result,prior_result,regularizer)
    emit({"kind":"source_objective_and_residual","work":trace})
    _,locations=_layout(prior);mu_rows=[]
    for start in range(0,n,16):
        budget.check(phase="metric_lower_bound",row=start)
        rows,trace=stream.checked_call(budget,_metric_lower_group,prior,locations,
                                      tuple(range(start,min(start+16,n))))
        mu_rows.extend(rows);emit({"kind":"metric_lower_bound","start":start,"work":trace})
    objective,norm2,prior_q,rho,physicalnorm=result
    return _finish(objective,norm2,prior_q,rho,min(mu_rows),regularizer,budget,emit,
                   "EXACT_STORED_SOURCE_MATVEC",physicalnorm)
