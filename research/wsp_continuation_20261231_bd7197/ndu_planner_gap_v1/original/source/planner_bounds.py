"""Conditional exact-rational planner ledger; source-only, never an adoption authority.
No I/O, sampling, model, solver, SDK, VM or native operations.
"""
from fractions import Fraction as Q
SCHEMA="hepta.ndu-planner-bound-request.v1"
MAX_ITEMS=4096
MAX_COMPONENT_BITS=256

def need(condition,code):
    if not condition: raise ValueError(code)

def keys(value,wanted,code):
    need(type(value) is dict and set(value)==set(wanted),code)

def digest(value,optional=False):
    if value is None and optional: return None
    need(type(value) is str and len(value)==64 and
         all(c in "0123456789abcdef" for c in value),"EXACT_BINDING_DIGEST")
    return value

def identifier(value):
    need(type(value) is str and 0<len(value)<=120 and
         all(c.isascii() and (c.isalnum() or c in "_-.") for c in value),"FINITE_IDENTIFIER")
    return value

def ratio(value,optional=False,nonnegative=False):
    if value is None and optional: return None
    keys(value,("n_hex","d_hex"),"RATIONAL_FIELDS")
    ns,ds=value["n_hex"],value["d_hex"]
    need(type(ns) is str and type(ds) is str and
         0<len(ns)<=68 and 0<len(ds)<=67,"RATIONAL_TEXT_LENGTH")
    try: n,d=int(ns,16),int(ds,16)
    except (ValueError,TypeError): raise ValueError("RATIONAL_HEX")
    need(hex(n)==ns and hex(d)==ds and d>0 and
         abs(n).bit_length()<=MAX_COMPONENT_BITS and d.bit_length()<=MAX_COMPONENT_BITS,
         "RATIONAL_CANONICAL_COMPONENTS")
    q=Q(n,d)
    need(q.numerator==n and q.denominator==d,"REDUCED_RATIONAL")
    if nonnegative: need(q>=0,"NONNEGATIVE_BOUND")
    return q

def encoded(value):
    if type(value) is Q: return {"n_hex":hex(value.numerator),"d_hex":hex(value.denominator)}
    if type(value) in (tuple,list): return [encoded(x) for x in value]
    if type(value) is dict: return {str(k):encoded(v) for k,v in value.items()}
    return value

def scoped(item,scope):
    need(item["scope_binding"]==scope,"MIXED_OBJECTIVE_OR_POLICY_SCOPE")

def evidence_or_unknown(value,binding):
    digest(binding,optional=True)
    need(value is None or binding is not None,"NUMERIC_PREMISE_WITHOUT_BINDING")

def add_if_known(*items):
    return None if any(x is None for x in items) else sum(items,Q(0))

def maximum_complete(items):
    need(len(items)>0,"NONEMPTY_FINITE_COVER")
    return None if any(x is None for x in items) else max(items)

def difference_if_known(a,b):
    return None if a is None or b is None else a-b

def evaluate_bounds(request):
    """Arithmetic implications conditional on supplied premises; NEVER authorize an edit."""
    keys(request,("schema","scope_binding","objective","family_binding",
         "family_subset_premise_binding","joint_guarantee","coverage","kappa_upper",
         "uniform_payoff_error","cells","candidates","parent_id","child_id",
         "target_class","epsilon_opt","gain_margin"),"REQUEST_FIELDS")
    need(request["schema"]==SCHEMA,"REQUEST_SCHEMA")
    scope=digest(request["scope_binding"])
    family=digest(request["family_binding"])
    digest(request["family_subset_premise_binding"])
    obj=request["objective"]
    keys(obj,("binding","beta","Delta","L","U"),"OBJECTIVE_FIELDS")
    objective_binding=digest(obj["binding"])
    beta,delta,low,high=(ratio(obj[k]) for k in ("beta","Delta","L","U"))
    need(beta>0 and delta>0 and high>low,"POSITIVE_NONDEGENERATE_DUAL_DOMAIN")
    span=high-low
    kappa=ratio(request["kappa_upper"],nonnegative=True)
    need(kappa*kappa>=1+beta*beta*delta,"KAPPA_UPPER_INSUFFICIENT")
    tolerance=ratio(request["epsilon_opt"],nonnegative=True)
    margin=ratio(request["gain_margin"],nonnegative=True)
    target=request["target_class"]
    need(target in ("FULL_FEEDBACK","PROTECTED_PARAMETER_FAMILY"),"TARGET_CLASS")
    parent_id,child_id=identifier(request["parent_id"]),identifier(request["child_id"])
    need(parent_id!=child_id,"DISTINCT_PARENT_CHILD_IDENTITIES")
    joint=request["joint_guarantee"]
    keys(joint,("scope_binding","status","binding","failure_probability"),"JOINT_FIELDS")
    scoped(joint,scope)
    need(joint["status"] in ("ESTABLISHED","UNKNOWN"),"JOINT_STATUS")
    digest(joint["binding"],optional=True)
    risk=ratio(joint["failure_probability"],optional=True,nonnegative=True)
    need(risk is None or risk<1,"JOINT_FAILURE_PROBABILITY")
    joint_known=joint["status"]=="ESTABLISHED"
    if joint_known: need(joint["binding"] is not None and risk is not None,"JOINT_PREMISE_MISSING")
    else: need(joint["binding"] is None and risk is None,"UNKNOWN_JOINT_HAS_NO_BOUND")
    coverage=request["coverage"]
    keys(coverage,("scope_binding","status","binding","cell_ids"),"COVERAGE_FIELDS")
    scoped(coverage,scope)
    need(coverage["status"] in ("ESTABLISHED","UNKNOWN"),"COVERAGE_STATUS")
    digest(coverage["binding"],optional=True)
    cover_known=coverage["status"]=="ESTABLISHED"
    need((coverage["binding"] is not None)==cover_known,"COVERAGE_BINDING_STATUS")
    need(type(coverage["cell_ids"]) is list,"COVERAGE_CELL_IDS")
    declared_ids=[identifier(x) for x in coverage["cell_ids"]]
    need(len(declared_ids)==len(set(declared_ids)),"UNIQUE_COVER_IDS")
    uniform=request["uniform_payoff_error"]
    keys(uniform,("full_feedback","protected_family"),"UNIFORM_PAYOFF_FIELDS")
    eps_uniform={}
    for name in ("full_feedback","protected_family"):
        item=uniform[name]
        keys(item,("scope_binding","value","binding"),"UNIFORM_ERROR_FIELDS")
        scoped(item,scope)
        value=ratio(item["value"],optional=True,nonnegative=True)
        evidence_or_unknown(value,item["binding"])
        eps_uniform[name]=value


    raw_cells=request["cells"]
    need(type(raw_cells) is list and 0<len(raw_cells)<=MAX_ITEMS,"FINITE_CELLS")
    cells=[]
    for item in raw_cells:
        keys(item,("id","scope_binding","nominal_initial_value","bellman_residuals",
             "initial_expectation_error","upper_rounding_error","point_bound_binding",
             "h_lambda","h_b","relaxation_lower","relaxation_upper","relaxation_binding",
             "direct_protected_upper","direct_protected_binding"),"CELL_FIELDS")
        scoped(item,scope)
        cid=identifier(item["id"])
        nominal=ratio(item["nominal_initial_value"],optional=True)
        residuals=item["bellman_residuals"]
        need(residuals is None or (type(residuals) is list and 1<=len(residuals)<=MAX_ITEMS),
             "BELLMAN_TERMINAL_INCLUDED")
        residual_total=None if residuals is None else add_if_known(
            *(ratio(x,optional=True,nonnegative=True) for x in residuals))
        init=ratio(item["initial_expectation_error"],optional=True,nonnegative=True)
        num=ratio(item["upper_rounding_error"],optional=True,nonnegative=True)
        for known in (nominal,residual_total,init,num):
            evidence_or_unknown(known,item["point_bound_binding"])
        full_point=add_if_known(nominal,residual_total,init,num)
        hl=ratio(item["h_lambda"],nonnegative=True)
        hb=ratio(item["h_b"],nonnegative=True)
        cover_error=span*span*hl+beta*span*hb
        gl=ratio(item["relaxation_lower"],optional=True,nonnegative=True)
        gu=ratio(item["relaxation_upper"],optional=True,nonnegative=True)
        for known in (gl,gu): evidence_or_unknown(known,item["relaxation_binding"])
        need(gl is None or gu is None or gl<=gu,"RELAXATION_BOUND_ORDER")
        direct=ratio(item["direct_protected_upper"],optional=True)
        evidence_or_unknown(direct,item["direct_protected_binding"])
        available=[]
        if full_point is not None:
            # Inclusion proves gamma>=0; this does NOT assert gamma==0.
            available.append(full_point if gl is None else full_point-gl)
        if direct is not None: available.append(direct)
        protected_point=min(available) if available else None
        cells.append({"id":cid,"bellman_error_sum":residual_total,
             "proxy_full_point_upper":full_point,
             "proxy_protected_point_upper":protected_point,"cover_error":cover_error,
             "relaxation_lower":Q(0) if gl is None else gl,
             "relaxation_lower_basis":"SET_INCLUSION_ONLY" if gl is None else "SUPPLIED_BOUND",
             "relaxation_upper":gu,"unknown_relaxation_not_set_to_zero":gu is None})
    ids=[x["id"] for x in cells]
    need(len(ids)==len(set(ids)) and set(ids)==set(declared_ids),"COMPLETE_DECLARED_CELL_SET")


    full_proxy=maximum_complete([add_if_known(x["proxy_full_point_upper"],x["cover_error"])
                                for x in cells]) if cover_known else None
    protected_proxy=maximum_complete([add_if_known(x["proxy_protected_point_upper"],x["cover_error"])
                                     for x in cells]) if cover_known else None
    # Difference of two uniformly Lipschitz value functions is 2-Lipschitz.
    gamma_global=maximum_complete([add_if_known(x["relaxation_upper"],2*x["cover_error"])
                                   for x in cells]) if cover_known else None
    eps_full=eps_uniform["full_feedback"]
    eps_protected=eps_uniform["protected_family"]
    protected_sources=[]
    if eps_protected is not None: protected_sources.append(("PROTECTED_UNIFORM",eps_protected))
    if eps_full is not None: protected_sources.append(("FULL_UNIFORM_BY_INCLUSION",eps_full))
    if protected_sources:
        protected_eps_source,protected_eps_used=min(protected_sources,key=lambda x:x[1])
    else: protected_eps_source,protected_eps_used=None,None
    full_transfer=add_if_known(full_proxy,None if eps_full is None else kappa*eps_full)
    protected_transfer=add_if_known(protected_proxy,
                       None if protected_eps_used is None else kappa*protected_eps_used)
    # Independently, beta>=0 and a true uniform support bound give J<=U.
    # This does not fill an unknown model error with zero.
    full_true=high if full_transfer is None else min(high,full_transfer)
    protected_true=high if protected_transfer is None else min(high,protected_transfer)
    full_upper_basis="SUPPORT_ONLY" if full_transfer is None or high<=full_transfer else "DUAL_PLUS_UNIFORM_MODEL"
    protected_upper_basis="SUPPORT_ONLY" if protected_transfer is None or high<=protected_transfer else "DUAL_PLUS_UNIFORM_MODEL"
    raw_candidates=request["candidates"]
    need(type(raw_candidates) is list and 2<=len(raw_candidates)<=MAX_ITEMS,"FINITE_CANDIDATES")
    candidates={}
    for item in raw_candidates:
        keys(item,("id","scope_binding","in_protected_family","feasibility_binding",
             "proxy_interval","numeric_error","payoff_error","value_bound_binding",
             "payoff_error_binding"),"CANDIDATE_FIELDS")
        scoped(item,scope)
        cid=identifier(item["id"])
        need(cid not in candidates and type(item["in_protected_family"]) is bool,
             "UNIQUE_TYPED_CANDIDATE")
        digest(item["feasibility_binding"],optional=True)
        feasible=item["in_protected_family"]
        need(not feasible or item["feasibility_binding"] is not None,"FEASIBILITY_BINDING_MISSING")
        raw=item["proxy_interval"]
        need(raw is None or (type(raw) is list and len(raw)==2),"INTERVAL_TWO_ENDPOINTS")
        if raw is None: lo=hi=None
        else:
            lo,hi=(ratio(x) for x in raw)
            need(lo<=hi,"PROXY_INTERVAL_ORDER")
        eta=ratio(item["numeric_error"],optional=True,nonnegative=True)
        eps=ratio(item["payoff_error"],optional=True,nonnegative=True)
        for known in (lo,hi,eta): evidence_or_unknown(known,item["value_bound_binding"])
        evidence_or_unknown(eps,item["payoff_error_binding"])
        pad=add_if_known(eta,None if eps is None else kappa*eps)
        lower=None if not feasible or lo is None or pad is None else lo-pad
        upper=None if not feasible or hi is None or pad is None else hi+pad
        candidates[cid]={"id":cid,"feasible":feasible,"proxy_lower":lo,"proxy_upper":hi,
                        "numeric_error":eta,"payoff_error":eps,
                        "true_lower_conditional":lower,"true_upper_conditional":upper}


    need(parent_id in candidates and child_id in candidates,"PARENT_CHILD_PRESENT")
    eligible=[x for x in candidates.values() if x["true_lower_conditional"] is not None]
    eligible.sort(key=lambda x:(-x["true_lower_conditional"],x["id"]))
    best=eligible[0] if eligible else None
    best_lower=None if best is None else best["true_lower_conditional"]
    gap_full=difference_if_known(full_true,best_lower)
    gap_protected=difference_if_known(protected_true,best_lower)
    inconsistent=any(x is not None and x<0 for x in (gap_full,gap_protected))
    parent,child=candidates[parent_id],candidates[child_id]
    gain=difference_if_known(child["true_lower_conditional"],parent["true_upper_conditional"])
    target_gap=gap_full if target=="FULL_FEEDBACK" else gap_protected
    optimization_closed=(None if not joint_known or target_gap is None or inconsistent
                         else target_gap<=tolerance)
    strict_gain=(None if not joint_known or gain is None or inconsistent else gain>margin)
    if inconsistent: decision="BOUNDS_INCONSISTENT"
    elif optimization_closed is True and strict_gain is True:
        decision="CONDITIONAL_GAP_CLOSED_AND_STRICT_GAIN"
    elif optimization_closed is True:
        decision="STOP_WITHOUT_THIS_EDIT"
    elif strict_gain is True:
        decision="CONDITIONAL_STRICT_GAIN_OPTIMALITY_NOT_CLOSED"
    else: decision="NEED_MORE_BOUND_OR_NO_STRICT_GAIN"
    return encoded({
       "schema":"hepta.ndu-planner-bound-result.v1",
       "claim_scope":"CONDITIONAL_ON_ALL_SUPPLIED_MATHEMATICAL_PREMISES",
       "scope_binding":scope,"objective_binding":objective_binding,"family_binding":family,
       "target_class":target,"joint_guarantee_established":joint_known,
       "joint_failure_probability":risk,"complete_outer_cover_established":cover_known,
       "cells":cells,"proxy_full_global_upper":full_proxy,
       "proxy_protected_global_upper":protected_proxy,
       "proxy_relaxation_global_upper":gamma_global,
       "proxy_relaxation_upper_unknown":gamma_global is None,
       "uniform_payoff_errors":eps_uniform,
       "protected_uniform_error_used":protected_eps_used,
       "protected_uniform_error_source":protected_eps_source,
       "proxy_to_true_full_transfer_upper":full_transfer,
       "proxy_to_true_protected_transfer_upper":protected_transfer,
       "true_upper_basis":{"full":full_upper_basis,"protected":protected_upper_basis},
       "true_full_global_upper_conditional":full_true,
       "true_protected_global_upper_conditional":protected_true,
       "candidate_bounds":candidates,"best_lower_candidate":None if best is None else best["id"],
       "best_true_lower_conditional":best_lower,
       "full_feedback_gap_upper_conditional":gap_full,
       "protected_family_gap_upper_conditional":gap_protected,
       "specified_child_minus_parent_lower_conditional":gain,
       "epsilon_opt":tolerance,"gain_margin":margin,
       "optimization_gap_closed_conditional":optimization_closed,
       "strict_gain_sufficient_conditional":strict_gain,
       "bounds_inconsistent":inconsistent,"decision":decision,
       "unknown_errors_replaced_by_zero":False,
       "zero_relaxation_lower_is_only_set_inclusion":True,
       "evidence_digest_proves_only_identity_not_premise_truth":True,
       "real_payoff_error_issued":False,"scientific_execution_admitted":False,
       "production_adoption_admitted":False,"AlwaysRestore_changed":False})

def bellman_policy_loss(request):
    keys(request,("residuals","Q_errors","argmax_losses"),"BELLMAN_LOSS_FIELDS")
    rr,zz,xx=(request[k] for k in ("residuals","Q_errors","argmax_losses"))
    need(all(type(x) is list for x in (rr,zz,xx)) and
         1<=len(rr)<=MAX_ITEMS and len(rr)==len(zz)+1==len(xx)+1,
         "BELLMAN_LOSS_HORIZON")
    r=[ratio(x,optional=True,nonnegative=True) for x in rr]
    z=[ratio(x,optional=True,nonnegative=True) for x in zz]
    x=[ratio(v,optional=True,nonnegative=True) for v in xx]
    if any(v is None for v in r+z+x):
        return {"conditional_loss_upper":None,"missing_uniform_error":True,
                "production_adoption_admitted":False}
    value=2*sum(r,Q(0))+sum((2*a+b for a,b in zip(z,x)),Q(0))
    return encoded({"conditional_loss_upper":value,"missing_uniform_error":False,
                    "scope":"fixed-theta full-feedback expected terminal utility",
                    "production_adoption_admitted":False})

def apriori_regret_bound(request):
    keys(request,("beta","Delta","kappa_upper","grid_errors","inner_errors",
         "implementation_errors","uniform_full_payoff_error","selected_payoff_error",
         "evaluation_errors"),"APRIORI_FIELDS")
    beta,delta,kappa=(ratio(request[k]) for k in ("beta","Delta","kappa_upper"))
    need(beta>0 and delta>0 and kappa>=0 and kappa*kappa>=1+beta*beta*delta,
         "APRIORI_KAPPA_DOMAIN")
    arrays=[]
    for name in ("grid_errors","inner_errors","implementation_errors","evaluation_errors"):
        raw=request[name]
        need(type(raw) is list and 0<len(raw)<=MAX_ITEMS,"APRIORI_FINITE_LISTS")
        arrays.append([ratio(x,optional=True,nonnegative=True) for x in raw])
    g,e,c,eta=arrays
    need(len(g)==len(e)==len(c)==len(eta),"APRIORI_ONE_POLICY_PER_GRID_POINT")
    ef=ratio(request["uniform_full_payoff_error"],optional=True,nonnegative=True)
    es=ratio(request["selected_payoff_error"],optional=True,nonnegative=True)
    if ef is None or es is None or any(x is None for a in arrays for x in a):
        return {"conditional_full_feedback_regret_upper":None,
                "unknown_term_not_set_to_zero":True,"production_adoption_admitted":False}
    value=max(a+b+d for a,b,d in zip(g,e,c))+kappa*(ef+es)+2*max(eta)
    return encoded({"conditional_full_feedback_regret_upper":value,
          "scope":"largest reported proxy point estimate among this fixed candidate set",
          "all_uniform_and_joint_premises_still_required":True,
          "production_adoption_admitted":False})
