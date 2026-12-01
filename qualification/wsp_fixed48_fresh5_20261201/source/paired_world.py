"""Conditional per-world evaluation of five frozen fit53 research heads.

No sampling, selection, optimizer, source authentication or file publication.
The caller must authenticate the original modules, graph/hidden construction,
sealed heads, numeric profile and whole-world retention before making a claim.
"""
from fractions import Fraction
import hashlib
import json
import math
import struct
import numpy as np
from paired_retention import Prefix

from cohort_contract import ARMS
from policy_guards import derive as derive_guards
BOUNDS = {"IID": Fraction(1263, 500), "OOD": Fraction(3051, 1000)}
DOMAINS = {
    "IID": dict(duration=(.25,.5), drive=(-1,0,1), reliability=(.65,.85),
                read_price=(.03,.12), read_delay=(1,2),
                latency_price=.025, repair_price=.03, failure_probability=.08),
    "OOD": dict(duration=(.25,.75,1.5), drive=(-1,0,1), reliability=(.55,.95),
                read_price=(.01,.18), read_delay=(1,2),
                latency_price=.04, repair_price=.05, failure_probability=.16)}
TERMINAL = (0,4,5)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def array_hash(value, dtype="<f8"):
    return digest(np.ascontiguousarray(value,dtype=dtype).tobytes())


def charge(work,budget,key,count=1):
    work[key]=work.get(key,0)+count
    budget()


def numeric(value):
    if type(value) not in (int,float) or not math.isfinite(value):
        raise ValueError("finite non-boolean source number required")
    return value


def public_contract(public,domain,*,seen_public_pin=None):
    # Only the separately frozen old-world capacity entry may supply this pin.
    # Projection classifies numeric support; graph/public objects remain original.
    if seen_public_pin is not None:
        raw=canonical(public)
        if seen_public_pin!={"bytes":len(raw),"sha256":digest(raw)}:
            raise ValueError("complete original seen-public pin")
        view=dict(public,packets=["not_opened_"+str(i)+".json" for i in range(6)],packet_sha256=["0"*64]*6)
        return public_contract(view,domain)
    if domain not in DOMAINS or type(public) is not dict:
        raise ValueError("one of the two frozen source supports required")
    support=DOMAINS[domain]
    fields={"schema","id","deadline","initial_budget","target_tick","prior_distance",
            "packets","packet_sha256"}|set(support)
    if set(public)!=fields or public["schema"]!="joint-current-at-due-fixed-deadline-v1":
        raise ValueError("complete frozen public schema required")
    if (any(type(public[k]) is not int or public[k]!=v for k,v in
            (("deadline",6),("target_tick",6),("initial_budget",3)))
            or type(public["id"]) is not str or not 0<len(public["id"])<=256):
        raise ValueError("fixed six-tick world identity")
    if numeric(public["prior_distance"]) not in (.125,.375,.75):
        raise ValueError("fixed prior support")
    for key,allowed in support.items():
        if isinstance(allowed,tuple):
            values=public[key]
            if type(values) is not list or len(values)!=6 or any(numeric(v) not in allowed for v in values):
                raise ValueError("outside frozen public support: "+key)
        elif numeric(public[key])!=allowed:
            raise ValueError("fixed public scalar changed: "+key)
    if (public["packets"]!=["not_opened_"+str(i)+".json" for i in range(6)]
            or public["packet_sha256"]!=["0"*64]*6):
        raise ValueError("no external packet authority in supplied own-law study")


def graph_contract(graph,domain,exact,work,budget,*,seen_public_pin=None):
    public_contract(graph["public"],domain,seen_public_pin=seen_public_pin)
    n=len(graph["states"])
    charge(work,budget,"preflight_graph_validations_attempted")
    checked=exact.validate(graph,[0]*n,[0]*n)
    work["preflight_graph_validations_completed"]=work.get("preflight_graph_validations_completed",0)+1
    _,order,initial,masks,terminal,edges,probability_error,_=checked
    if graph["states"][initial]["tick"]!=0:
        raise ValueError("initial tick must be zero for the uniform six-tick bound")
    max_fee=Fraction(0)
    for node in order:
        if node%128==0: budget()
        if not all(masks[node][a] for a in TERMINAL):
            raise ValueError("original three legal terminal actions required")
        if any(not -1<=terminal[node][a]<=1 for a in TERMINAL):
            raise ValueError("terminal utility bound")
        for outgoing in edges[node]:
            for _,_,fee in outgoing:
                if fee>=Fraction(1,4):
                    raise ValueError("uniform stored fee bound; never clip or replace world")
                max_fee=max(max_fee,fee)
    for key,shape in (("qstar",(n,6)),("optimal_values",(n,)),("posterior",(n,))):
        arr=np.asarray(graph[key],dtype=np.float64)
        if arr.shape!=shape or not np.isfinite(arr).all():
            raise ValueError("complete finite original graph metadata")
    if np.any(np.asarray(graph["posterior"])<0) or np.any(np.asarray(graph["posterior"])>1):
        raise ValueError("own-law posterior domain")
    return dict(states=n,maximum_stored_fee=exact.pair(max_fee),
                maximum_exact_mass_discrepancy=exact.pair(probability_error),
                source_completeness_authenticated=False)


def pair_fraction(value):
    return Fraction(int(value["numerator"]),int(value["denominator"]))


def evaluate_world(graph,H,heads,head_pins,domain,vg,exact,work,budget=lambda:None,
                   *,prefix=None,sink=None,seen_public_pin=None):
    """Optionally checkpoint to a synchronous sink; no implicit retry or file I/O."""
    retained=Prefix(prefix,sink,graph,H,head_pins,work,vg)
    try:
        retained.emit("WORLD_STARTED")
        result,raw=_evaluate_world(graph,H,heads,head_pins,domain,vg,exact,work,budget,retained,seen_public_pin)
        retained.data["result"]=result
        retained.emit("WORLD_COMPLETED")
        return result,raw
    except BaseException as error:
        retained.failed(error)
        raise


def _evaluate_world(graph,H,heads,head_pins,domain,vg,exact,work,budget,retained,seen_public_pin):
    """Original F64 decisions plus independent exact PDI, without authority flags."""
    charge(work,budget,"paired_worlds_attempted")
    if (type(heads) is not dict or type(head_pins) is not dict
            or set(heads)!=set(ARMS) or set(head_pins)!=set(ARMS)):
        raise ValueError("all five predeclared arms required")
    graph_sha=digest(canonical(graph))
    before=dict(vg.WORK)
    contract=graph_contract(graph,domain,exact,work,budget,seen_public_pin=seen_public_pin)
    H=np.asarray(H)
    if (H.dtype!=np.dtype(np.float64) or H.shape!=(contract["states"],49)
            or not np.isfinite(H).all() or np.any(np.abs(H[:,:48])>1)
            or not np.all(H[:,48]==1)):
        raise ValueError("full original tanh hidden cache with exact bias1")
    H_sha=array_hash(H)
    original=np.asarray(heads["KEEP"])
    for name in ARMS:
        rows=np.asarray(heads[name])
        if (rows.dtype!=np.dtype(np.float64) or rows.shape!=(4,49) or not np.isfinite(rows).all()
                or array_hash(rows)!=head_pins[name]):
            raise ValueError("fixed represented head bytes changed: "+name)
        if rows[3].tobytes()!=original[3].tobytes():
            raise ValueError("all arms must preserve the original Belief49 bytes")
    reports,raw=retained.data["reports"],retained.data["raw"]
    certificates,differences=retained.data["exact_certificates"],retained.data["differences"]
    for name in ARMS:
        charge(work,budget,"head_calls_attempted")
        work["head_rows_attempted"]=work.get("head_rows_attempted",0)+len(H)
        retained.emit("HEAD_STARTED",name)
        scores,belief,logits=vg.strict_scores(heads[name],H)
        work["head_calls_completed"]=work.get("head_calls_completed",0)+1
        work["head_rows_completed"]=work.get("head_rows_completed",0)+len(H)
        raw[name]=dict(scores=scores,belief=belief,logits=logits)
        retained.emit("HEAD_COMPLETED",name)
        charge(work,budget,"hard_policy_DPs_attempted")
        occupancy=None if name=="KEEP" else raw["KEEP"]["occupancy"]
        retained.emit("POLICY_STARTED",name)
        report,arrays=vg.evaluate(graph,scores,occupancy)
        work["hard_policy_DPs_completed"]=work.get("hard_policy_DPs_completed",0)+1
        reports[name]=report
        raw[name].update(arrays)
        retained.emit("POLICY_COMPLETED",name)
        utility=report["utility"]
        if type(utility) is not float or not math.isfinite(utility) or not -3<=utility<=2:
            raise ArithmeticError("uniform F64 utility bound failed; no clipping")
        if name!="KEEP":
            charge(work,budget,"exact_certificates_attempted")
            work["exact_policy_DP_started_upper"]=work.get("exact_policy_DP_started_upper",0)+2
            work["exact_occupancy_started_upper"]=work.get("exact_occupancy_started_upper",0)+1
            retained.emit("CERTIFICATE_STARTED",name)
            certificate=exact.certify(graph,raw["KEEP"]["actions"].tolist(),arrays["actions"].tolist())
            work["exact_certificates_completed"]=work.get("exact_certificates_completed",0)+1
            work["exact_policy_DPs_completed"]=work.get("exact_policy_DPs_completed",0)+2
            work["exact_occupancy_completed"]=work.get("exact_occupancy_completed",0)+1
            certificates[name]=certificate
            retained.emit("CERTIFICATE_COMPLETED",name)
            # This precise F64 subtraction, not the exact-DAG difference, is the test observation.
            delta=utility-reports["KEEP"]["utility"]
            if not math.isfinite(delta) or not -BOUNDS[domain]<=Fraction.from_float(delta)<=BOUNDS[domain]:
                raise ArithmeticError("new source-derived paired bound failed")
            differences[name]=dict(value=delta,f64_le_hex=struct.pack("<d",delta).hex(),
                exact_initial_delta=certificate["initial_delta"],
                f64_minus_exact_delta=exact.pair(Fraction.from_float(delta)-
                    pair_fraction(certificate["initial_delta"])))
        retained.emit("ARM_COMPLETED",name)
    # All comparators are fixed; only FIXED48-KEEP enters the primary family.
    comparisons={}
    for comparator in ("EDIT","GD128_FULL","GD128_EIGHTH"):
        delta=reports["FIXED48"]["utility"]-reports[comparator]["utility"]
        if not math.isfinite(delta) or not -BOUNDS[domain]<=Fraction.from_float(delta)<=BOUNDS[domain]:
            raise ArithmeticError("descriptive paired bound")
        exact_delta=pair_fraction(certificates["FIXED48"]["initial_delta"])-pair_fraction(
            certificates[comparator]["initial_delta"])
        comparisons[comparator]=dict(value=delta,f64_le_hex=struct.pack("<d",delta).hex(),
            exact_initial_delta=exact.pair(exact_delta),
            f64_minus_exact_delta=exact.pair(Fraction.from_float(delta)-exact_delta),
            confirmatory_test=False, matched_radius_or_training_budget_claim=False)
    guards=derive_guards(reports,certificates)
    if array_hash(H)!=H_sha or any(array_hash(heads[a])!=head_pins[a] for a in ARMS):
        raise ArithmeticError("immutable input changed during evaluation")
    after=dict(vg.WORK)
    if any(after[k]!=before[k] for k in ("hidden_forward_calls","own_graphs","own_optimal_DPs")):
        raise ArithmeticError("evaluation must not rebuild graph, hidden or optimum")
    result=dict(schema="hepta-fit53-fixed48-five-arm-paired-world-v1",
        domain=domain,arms=list(ARMS),graph_canonical_sha256=graph_sha,
        hidden_f64_sha256=H_sha,head_sha256=dict(head_pins),contract=contract,
        reports=reports,differences=differences,exact_certificates=certificates,
        fixed48_descriptive_comparisons=comparisons,oracle_whole_policy_guards=guards,
        original_work_delta={k:after[k]-before[k] for k in after},
        raw_array_pins={a:{k:array_hash(v,"<i8" if k=="actions" else "<f8")
                          for k,v in raw[a].items()} for a in ARMS},
        primary_differences=["FIXED48"],old_edit_and_both_gd_descriptive_only=True,
        source_and_freshness_authenticated=False,numeric_profile_authenticated=False,
        radius_and_nonhead_authenticated=False,raw_arrays_durably_retained=False,
        candidate_adoption_eligible=False,parameter_writes=0,entropy_draws=0)
    canonical(result)
    budget()
    work["paired_kernel_completed"]=work.get("paired_kernel_completed",0)+1
    return result,raw
