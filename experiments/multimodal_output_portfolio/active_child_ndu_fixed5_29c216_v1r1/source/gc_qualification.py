"""Fixed loaded-object qualification: five actual N2 forwards, one five-column reverse."""
import math
import numpy as np
import modal_proposals as proposals
import saved_checkpoint
from natural400_common import owned,seal
import gc_contract as C
import gc_forward
import gc_objective
import gc_terminal
import gc_reverse

def directions(owner,control):
    out={}
    for i,(name,value) in enumerate(proposals.arrays(owner,control).items()):
        words=np.fromiter((C.DIRECTION_SCALE*(1.0 if (j+3*i)%7<3 else -1.0)
                           for j in range(value.size)),dtype="<f8",count=value.size)
        out[name]=owned(words.reshape(value.shape))
    gain=owned(np.asarray([1.,-1.,1.,-1.],dtype="<f8")*C.DIRECTION_SCALE)
    return {"parameters":out,"gain":gain,"step":C.STEP,
        "identity":seal("active-child-fixed-directions",tuple(out.items())+(("gain",gain),)),
        "chosen_before_any_endpoint_or_target_evaluation":True}

def endpoint(base,owner,control,direction,sign,source_sha,retain):
    ds={k:owned(sign*v) for k,v in direction["parameters"].items()}
    C.keep(retain,"gc.owner_endpoint.request",{"owner":owner,"control":control,
        "directions":ds,"step":C.STEP,"source_sha256":source_sha})
    try:
        value=proposals.propose(base,owner,control,ds,step=C.STEP,
            proposal_source="preregistered_finite_direction",proposal_source_sha256=source_sha,
            retain=lambda v:C.keep(retain,"gc.original_owner_proposal",v))
    except BaseException as exc:
        C.failure(retain,"gc.owner_endpoint.failure",exc,{"sign":sign})
        raise
    C.keep(retain,"gc.owner_endpoint.return",value)
    if any(x["clipped_words"] for x in value["changes"]):
        raise ValueError("A clipped finite-difference endpoint is retained and rejected; no direction adjustment")
    return value["actuator"],value["critic"]

def _compare(plus,minus,analytic):
    fd=(plus-minus)/(2*C.STEP);error=abs(fd-analytic)
    tolerance=C.FD_ATOL+C.FD_RTOL*max(abs(fd),abs(analytic))
    return {"plus":plus,"minus":minus,"analytic":analytic,"central_difference":fd,
        "step":C.STEP,"absolute_error":error,"tolerance":tolerance,
        "signal":abs(plus-minus),"relative_check_dominated_by_absolute_floor":
            C.FD_ATOL>=C.FD_RTOL*max(abs(fd),abs(analytic)),
        "passed":math.isfinite(error) and error<=tolerance,
        "not_a_uniform_or_rigorous_derivative_certificate":True}

def run_loaded(base,owner,control,kernel,packets,embeddings,price_policy,adapter,*,
               source_sha,provider_source,retain,set_phase):
    """Caller supplies fresh admitted native session and original N2 source objects."""
    C.sha(source_sha,"new source");C.sha(provider_source,"fixed probe source")
    if type(packets) is not tuple or len(packets)!=2 or type(embeddings) is not tuple or len(embeddings)!=2:
        raise ValueError("Fixed N2 input pair")
    if packets[0].identity==packets[1].identity:raise ValueError("Distinct admitted observations")
    frozen=saved_checkpoint.frozen_words(base,kernel)
    direction=C.call(retain,"gc.fixed_direction",directions,owner,control)
    definitions=tuple(seal("target-free-probe:"+name+":"+provider_source,()) for name in C.COLUMNS)
    provider=gc_terminal.fixed_probe(definitions,provider_source)
    C.keep(retain,"gc.qualification_predeclaration",{"matrix":C.matrix(),
        "before_owner":owner,"before_control":control,"frozen_old23_kernel":frozen,
        "provider_source_sha256":provider_source,"definitions":definitions,
        "packet_identities":tuple(p.identity for p in packets),
        "step":C.STEP,"gains":C.GAINS,"flow_duration":C.DURATION,
        "no_training_or_quality_adoption":True})
    cases={};analytic=None;center_summary=None
    for case in C.CASES:
        set_phase(case)
        case_owner,case_control=owner,control;gains=tuple(float(x) for x in C.GAINS)
        if case.startswith("parameters_"):
            case_owner,case_control=endpoint(base,owner,control,direction,
                -1 if case.endswith("minus") else 1,source_sha,retain)
        elif case.startswith("gain_"):
            sign=-1 if case.endswith("minus") else 1
            gains=tuple(float(g+sign*C.STEP*d) for g,d in zip(gains,direction["gain"]))
        rows=[];live=None;primary=None
        try:
            for i in range(2):
                set_phase(case+"_row"+str(i),packets[i].identity)
                rows.append(gc_forward.generate_row(base,case_owner,case_control,embeddings[i],
                    packets[i],kernel,price_policy,gains=gains,retain=retain,keep_live=(case=="center")))
            set_phase(case+"_objective")
            live=gc_objective.evaluate(base,case_owner,case_control,tuple(rows),adapter,provider,
                definitions=definitions,provider_source=provider_source,retain=retain,keep_live=(case=="center"))
            result={"case":case,"actuator_identity":case_owner.identity,"critic_identity":case_control.identity,
                "row_identities":tuple(r["identity"] for r in rows),"gains":gains,
                "values":tuple(x["value"] for x in live.columns),"definitions":definitions,
                "native_binding":adapter.native_binding,
                "child_flow_identities":tuple(tuple(r["nodes"][k]["flow_identity"] for k in C.KEYS[1:]) for r in rows)}
            C.keep(retain,"gc.complete_case",result);cases[case]=result
            if case=="center":
                set_phase("center_reverse")
                reverse=gc_reverse.consume(live,retain=retain,set_phase=set_phase);live=None
                analytic={}
                for name,point in zip(C.COLUMNS,reverse["columns"]):
                    v=point["value"]
                    analytic[name]={
                        "parameters":math.fsum(float(a)*float(b)
                            for k in proposals.NAMES
                            for a,b in zip(v["parameters"][k].reshape(-1),direction["parameters"][k].reshape(-1))),
                        "gain":math.fsum(float(a)*float(b) for a,b in zip(v["gain_bar"],direction["gain"]))}
                C.keep(retain,"gc.complete_directional_VJP",analytic)
                center_summary={"parameter_shape":reverse["parameter_matrix"].shape,
                    "column_returns":tuple((x["value"]["column"],x["receipt"]) for x in reverse["columns"]),
                    "embedding_returned":True,"encoder_parameter_gradient":None}
                del reverse
            else:
                gc_objective.finish(live);live=None
            saved_checkpoint.require_frozen(base,kernel,frozen)
        except BaseException as exc:
            primary=exc
            C.failure(retain,"gc.qualification_failed_prefix",exc,{"case":case,
                "completed_cases":tuple(cases),"completed_row_identities":tuple(r["identity"] for r in rows),
                "no_retry_or_source_change":True})
            raise
        finally:
            if live is not None:
                gc_objective.finish(live,primary=primary)
            for row in rows:
                for br in row["branches"].values():
                    try:br["primitive"].release()
                    except BaseException as secondary:
                        if primary is None:raise
                        primary.add_note("Final context release failed: "+repr(secondary))
    set_phase("fixed_comparisons")
    comparisons={}
    for c,name in enumerate(C.COLUMNS):
        for group in ("parameters","gain"):
            key=name+"."+group
            v=C.call(retain,"gc.fixed_fd."+key,_compare,
                cases[group+"_plus"]["values"][c],cases[group+"_minus"]["values"][c],analytic[name][group])
            comparisons[key]=v
            if not v["passed"]:
                C.keep(retain,"gc.first_failed_comparison",{"key":key,"returned":v,"completed":tuple(comparisons)})
                raise ValueError("Fixed connected-graph empirical FD gate failed; no replacement direction or retry")
    result={"schema":C.PROFILE,"source_manifest_sha256":source_sha,"cases":cases,
        "center_reverse":center_summary,"direction_identity":direction["identity"],
        "comparisons":comparisons,"matrix":C.matrix(),"passed":all(x["passed"] for x in comparisons.values()),
        "development_rows":2,"new_targets":0,"new_encoder":0,"hard_codec":0,
        "claim":"finite target-free actual-forward/complete-adjoint qualification only",
        "all_negative_results_retained":True,"automatic_adoption":False}
    C.keep(retain,"gc.complete_qualification_result",result)
    return result

