"""Independent inert saved relations. No forward, tanh, exp, VJP, FD or model replay."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import hashlib,json,os
import am_contract as C
import am_io as io

def saved_projection(label,v):
    """Small relation-only views AFTER complete graph/word/alias validation.

    The originals and their complete typed graphs remain in the input archive.
    Array objects retained here are not coalesced; within-forward aliases survive.
    No numerical function is evaluated by this projection.
    """
    if label=="active.case.inputs":
        q=dict(v);q["owner"]={"identity":v["owner"]["identity"]}
        q["parent"]={"identity":v["parent"]["identity"]};return q
    if label=="active.probe.request":
        q=dict(v);q["args"]=({"identity":v["args"][0]["identity"]},
                                {"identity":v["args"][1]["identity"]});return q
    if label=="active.forward.return":
        q=dict(v);p=dict(v["parent_original"]);t=p["composed"]
        p["composed"]={"identity":t["identity"],"readout_tape":{"identity":t["readout_tape"]["identity"]}}
        q["parent_original"]=p;return q
    if label in {"active.candidate.%d.request"%m for m in range(4)}:
        q=dict(v);q["owner"]={"identity":v["owner"]["identity"]}
        q["cache"]={"identity":v["cache"]["identity"]};return q
    if label=="active.shared_readout_pb.request":
        q=dict(v);q["cache"]={"identity":v["cache"]["identity"]};return q
    return v

class Relations:
    def __init__(self,entries,objects,candidates,comparisons,gate):
        self.entries,self.objects,self.candidates,self.comparisons=entries,objects,candidates,comparisons
        self.gate=gate
    def all(self,label):
        return [(i,self.objects[i]) for i,e in self.entries.items() if e["label"]==label]
    def one(self,label):
        items=self.all(label);self.gate("unique_"+label,len(items)==1,{"count":len(items)})
        return items[0][1]
    def ref(self,ref,label):
        i=ref["sequence"];e=self.entries[i]
        self.gate("receipt_join",ref["durable"] is True and ref["sha256"]==e["sha256"]
          and e["label"]==label,{"sequence":i,"label":label})
        return self.objects.get(i)
    def relation(self):
        import numpy as np
        same=lambda a,b:type(a) is np.ndarray and type(b) is np.ndarray and a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
        def words(a):
            return {"dtype":a.dtype.str,"shape":list(a.shape),"bytes":a.nbytes,"sha256":io.sha(a.tobytes())}
        def zero(a):return type(a) is np.ndarray and a.dtype.str=="<f8" and not np.any(a)
        def first(label,phase):
            values=[(i,self.objects[i]) for i,e in self.entries.items() if e["label"]==label and e["phase"]==phase]
            self.gate("one_phase_"+label,len(values)==1,{"phase":phase,"count":len(values)})
            return values[0]
        result=self.one("ACTIVE.COMPLETE_RESULT")
        counts=Counter(e["label"] for e in self.entries.values())
        expected={"active.forward.return":76,"active.reverse.return":32,"active.case.return":76,
          "active.probe.request":76,"active.probe.return":76,"active.fd.return":20,
          "active.fd.comparison":20,"active.inactive_owner.comparison":4,"active.warmup.ledger":2,
          "active.owner_endpoint.return":12,"active.directional.return":32,
          "gain.parent.endpoint.composed.return":8}
        for m in range(4):
            for k in ("candidate","exp","expm1"):
                expected["active.%s.%d.request"%(k,m)]=38
                expected["active.%s.%d.return"%(k,m)]=38
            expected["active.candidate_pb.%d.request"%m]=16
            expected["active.candidate_pb.%d.return"%m]=16
        expected["active.shared_readout_pb.request"]=30;expected["active.shared_readout_pb.return"]=30
        self.gate("fixed_named_matrix",all(counts[k]==v for k,v in expected.items()),
                  {"expected":expected,"actual":{k:counts[k] for k in expected}})
        self.gate("result_scope",result["passed"] is True and result["matrix"]==C.matrix()
          and result["actual_operator_counts"]=={k:C.matrix()[k] for k in ("forward","reverse","candidate","candidate_pb","readout_pb","exp","expm1")}
          and result["quality_performance_or_end_to_end_training_claim"] is False
          and all(result[k]==0 for k in ("new_target","new_encoder","native","hard_emit_decode")),
          {"matrix":result["matrix"]})
        for label,n in (("active.inputs.ledger",65),("active.checkpoint.ledger",61),("active.warmup.ledger",44)):
            for i,v in self.all(label):
                self.gate("original_recorder",len(v["rows"])==n and not v["failed"]
                  and v["limits"]==v["reserved"]==v["returned_work"],{"sequence":i,"expected":n})
        cases=self.all("active.case.return");by_case={}
        for i,case in cases:
            key=(case["case"],case["mask"],case["row"])
            self.gate("unique_case",key not in by_case,{"key":key});by_case[key]=case
            f=self.ref(case["forward_receipt"],"active.forward.return");phase=self.entries[i]["phase"]
            _,q=first("active.case.inputs",phase);_,pq=first("active.probe.request",phase);_,p=first("active.probe.return",phase)
            modes=C.active_modes(case["mask"]);parent=f["parent_original"]
            self.gate("same_forward_inputs",f["mask"]==case["mask"]==q["mask"]
              and f["owner_identity"]==case["owner_identity"]==q["owner"]["identity"]
              and f["parent_identity"]==case["parent_identity"]==q["parent"]["identity"]==parent["identity"]
              and f["gains"]==q["gains"] and f["duration"]==q["duration"]
              and f["identity"]==case["forward_identity"]==p["forward_identity"]
              and case["probe_value"]==p["value"] and pq["args"][1]["identity"]==f["identity"]
              and pq["args"][0]["identity"]==f["packet_identity"],
              {"case":key,"forward":f["identity"]})
            self.gate("sparse_control_domain",len(f["gains"])==4
              and all((type(f["gains"][m]) is float and C.GAIN_MIN<=f["gains"][m]<=C.GAIN_MAX)
                      if m in modes else f["gains"][m] is None for m in range(4))
              and C.DURATION_MIN<=f["duration"]<=C.DURATION_MAX,{"case":key})
            self.gate("physical_alias",f["output"]["state"] is parent["state"],{"case":key})
            self.gate("whole_budget_cash",f["charge"]==C.forward_work(case["mask"])
              and f["remaining_after"]==C.subtract(f["remaining_before"],f["charge"])
              and f["cash_increment"]==C.cash(case["mask"])
              and f["cash_after"]==f["cash_before"]-f["cash_increment"]==0
              and Fraction(case["cash"]["prefix"])==f["already_paid_prefix"]
              and Fraction(case["cash"]["increment"])==f["cash_increment"]
              and Fraction(case["cash"]["paid_total"])==f["already_paid_prefix"]+f["cash_increment"],
              {"case":key,"active_blocks":len(modes)})
            self.gate("only_active_returns",tuple(x["mode"] for x in f["candidate_returns"])==modes
              and tuple(x["mode"] for x in f["flows"])==modes,{"case":key})
            for m in range(4):
                for role in ("raws","outputs"):
                    a=f["output"][role][m]
                    self.gate("full_output_words",words(a)==case["output_words"][role][m],{"case":key,"mode":m,"role":role})
                    if m not in modes:
                        self.gate("inactive_alias",a is parent[role][m] and same(a,parent[role][m]),
                                  {"case":key,"mode":m,"role":role})
            for flow,cref in zip(f["flows"],f["candidate_returns"]):
                m=flow["mode"];j=cref["receipt"]["sequence"];c=self.candidates[j]
                self.ref(cref["receipt"],"active.candidate.%d.return"%m)
                _,cq=first("active.candidate.%d.request"%m,phase)
                self.gate("actual_candidate_join",c["identity"]==cref["identity"]==flow["candidate_identity"]
                  and c["mode"]==m and c["owner_identity"]==f["owner_identity"]
                  and c["cache_identity"]==f["cache_identity"]==cq["cache"]["identity"]
                  and cq["owner"]["identity"]==f["owner_identity"]
                  and cq["parent_identity"]==f["parent_identity"]
                  and flow["candidate_receipt"]==cref["receipt"] and same(c["selected_raw"],flow["candidate_raw"]),
                  {"case":key,"mode":m,"candidate_entry":j})
                decay=self.ref(flow["exp_receipt"],"active.exp.%d.return"%m)
                negative=self.ref(flow["expm1_receipt"],"active.expm1.%d.return"%m)
                self.gate("saved_exponential_join",decay==flow["decay"] and -negative==flow["alpha"],
                          {"case":key,"mode":m})
                mask=np.zeros(C.SHAPES[m],dtype=bool)
                for k,index in enumerate(flow["indices"]):
                    mask[index]=True
                # One compact gate per mode, not one JSON line per coordinate.
                selected_r=np.asarray([f["output"]["raws"][m][j] for j in flow["indices"]],dtype="<f8")
                selected_o=np.asarray([f["output"]["outputs"][m][j] for j in flow["indices"]],dtype="<f8")
                self.gate("selected_and_untouched_words",same(selected_r,flow["selected_raw"]) and same(selected_o,flow["activated"])
                  and all(f["output"][role][m][~mask].tobytes()==parent[role][m][~mask].tobytes() for role in ("raws","outputs")),
                  {"case":key,"mode":m,"coordinates":len(flow["indices"])})
            events=case["events"]
            self.gate("call_lifecycle",all(e["ordinal"]==k+1 and e["dispatch_intent"] is True and e["entered"] is True
              and e["validated"] is True and type(e["returned"]) is dict for k,e in enumerate(events)),
              {"case":key,"events":len(events)})
            for e in events:
                self.ref(e["request"],e["label"]+".request");self.ref(e["returned"],e["label"]+".return")
            actual=Counter(e["category"] for e in events)
            wanted={"candidate":len(modes),"exp":len(modes),"expm1":len(modes)}
            if case["case"]=="center":wanted.update(candidate_pb=len(modes),readout_pb=int(bool(modes)))
            self.gate("no_hidden_inactive_calls",dict(actual)=={k:v for k,v in wanted.items() if v}
              and case["actual_returned"]==dict(actual),{"case":key,"actual":dict(actual)})
            forward_events=tuple(e for e in events if e["category"] in ("candidate","exp","expm1"))
            self.gate("forward_event_subsequence",f["events"]==forward_events,{"case":key})
            if case["case"]=="center":
                r=self.ref(case["reverse_receipt"],"active.reverse.return");_,rq=first("active.reverse.request",phase)
                rev_events=tuple(e for e in events if e["category"] in ("candidate_pb","readout_pb"))
                self.gate("reverse_actual_event_and_forward_receipt",r["events"]==rev_events
                  and r["forward_receipt"]==rq["forward_receipt"]==case["forward_receipt"],{"case":key})
                self.gate("probe_seeds_join",p["seed"]==1.0
                  and all(same(p[role][m],rq[role][m]) for role in ("raw_bar","output_bar") for m in range(4))
                  and all(same(p["state_bar"][n],rq["state_bar"][n]) for n in C.STATE_NAMES)
                  and r["forward_identity"]==f["identity"]==rq["forward_identity"]
                  and not any(r["remaining_after"].values()),{"case":key})
                local_pbs=[]
                for m in range(4):
                    if m not in modes:
                        self.gate("inactive_reverse_carry",same(r["parent_raw"][m],rq["raw_bar"][m])
                          and same(r["parent_output"][m],rq["output_bar"][m]) and r["gain"][m] is None,
                          {"case":key,"mode":m})
                        arrays=(r["parameters"]["text_weight"],r["parameters"]["text_bias"]) if m==0 else (r["parameters"]["numeric_weights"][m-1],r["parameters"]["numeric_biases"][m-1])
                        self.gate("inactive_parameter_zero",all(zero(a) for a in arrays),{"case":key,"mode":m})
                    else:
                        _,split=first("active.reverse.split.%d"%m,phase)
                        _,pbq=first("active.candidate_pb.%d.request"%m,phase)
                        _,pb=first("active.candidate_pb.%d.return"%m,phase)
                        local_pbs.append(pb)
                        event=[e for e in rev_events if e["category"]=="candidate_pb" and e["mode"]==m]
                        self.gate("candidate_pb_actual_receipts",len(event)==1
                          and event[0]["request"]["sequence"]==first("active.candidate_pb.%d.request"%m,phase)[0]
                          and event[0]["returned"]["sequence"]==first("active.candidate_pb.%d.return"%m,phase)[0]
                          and pbq["candidate_receipt"]==f["flows"][modes.index(m)]["candidate_receipt"]
                          and pbq["forward_identity"]==f["identity"],{"case":key,"mode":m})
                        self.gate("candidate_pb_causal",pbq["candidate_identity"]==f["flows"][modes.index(m)]["candidate_identity"]
                          and same(pbq["raw_bar"],split["candidate_raw_bar"]) and same(pb["head_raw_bar"],split["candidate_raw_bar"])
                          and same(r["parent_raw"][m],split["parent_raw_bar"])
                          and same(r["parent_output"][m],split["parent_output_bar"])
                          and r["gain"][m]==split["gain_bar"],{"case":key,"mode":m})
                self.gate("readout_once",r["shared_readout_pullbacks"]==int(bool(modes)),{"case":key})
                # Only addition of already saved returns, in the producer's mode
                # order. No pullback, tanh, exponential or new reference call.
                summed=np.zeros((1,16),dtype="<f8")
                for pb in local_pbs:summed+=pb["features"]
                self.gate("saved_candidate_feature_sum",same(summed,r["feature_bar"]),{"case":key})
                for name in ("text_weight","text_bias"):
                    target=r["parameters"][name]
                    self.gate("saved_parameter_sum",same(sum((pb[name] for pb in local_pbs),np.zeros_like(target)),target),
                              {"case":key,"parameter":name})
                for name in ("numeric_weights","numeric_biases"):
                    for m,target in enumerate(r["parameters"][name]):
                        self.gate("saved_parameter_sum",same(sum((pb[name][m] for pb in local_pbs),np.zeros_like(target)),target),
                                  {"case":key,"parameter":name,"block":m})
                if modes:
                    rr_i,rr=first("active.shared_readout_pb.request",phase)
                    rp_i,rp=first("active.shared_readout_pb.return",phase)
                    event=[e for e in rev_events if e["category"]=="readout_pb"]
                    self.gate("readout_request_return_causal_join",same(rr["feature_bar"],r["feature_bar"])
                      and rr["forward_identity"]==f["identity"]
                      and rr["cache"]["identity"]==parent["composed"]["readout_tape"]["identity"]
                      and len(event)==1 and event[0]["request"]["sequence"]==rr_i
                      and event[0]["returned"]["sequence"]==rp_i
                      and set(rp["weights"])==set(r["fixed_readout_parameter_diagnostic"])
                      and all(same(v,r["fixed_readout_parameter_diagnostic"][n]) for n,v in rp["weights"].items()),{"case":key})
                    self.gate("saved_physical_carry_plus_readout",all(
                        same(rq["state_bar"][n]+rp["state"][n],r["parent_physical"][n]) for n in C.STATE_NAMES),{"case":key})
                else:
                    self.gate("empty_mask_no_pb",r["fixed_readout_parameter_diagnostic"] is None
                      and r["duration"]==0 and zero(r["feature_bar"])
                      and all(same(r["parent_physical"][n],rq["state_bar"][n]) for n in C.STATE_NAMES),{"case":key})
            elif case["reverse_receipt"] is not None:raise ValueError("Unscheduled reverse")
        expected_cases={("center",m,r) for m in range(16) for r in range(2)}
        expected_cases|={("fd_"+g+s,m,r) for m in C.FD_MASKS for r in range(2) for g in C.GROUPS for s in ("_minus","_plus")}
        expected_cases|={("inactive_owner",m,r) for m in C.FD_MASKS for r in range(2)}
        self.gate("all_76_unique_rows",set(by_case)==expected_cases,{"count":len(by_case)})
        for _,x in self.all("active.fd.comparison"):
            key=(x["mask"],x["row"]);g=x["group"];v=x["returned"]
            plus=by_case[("fd_"+g+"_plus",*key)];minus=by_case[("fd_"+g+"_minus",*key)]
            plus_phase=self.entries[plus["forward_receipt"]["sequence"]]["phase"]
            center_phase=self.entries[by_case[("center",*key)]["reverse_receipt"]["sequence"]]["phase"]
            _,fdq=first("active.fd.request",plus_phase);_,fdr=first("active.fd.return",plus_phase)
            _,analytic=first("active.directional.return",center_phase)
            self.gate("fixed_fd_saved_join",v==fdr and fdq["args"]==(plus["probe_value"],minus["probe_value"],analytic[g])
              and x["plus"]==plus["forward_receipt"] and x["minus"]==minus["forward_receipt"]
              and x["center"]==by_case[("center",*key)]["reverse_receipt"]
              and v["plus"]==plus["probe_value"] and v["minus"]==minus["probe_value"]
              and v["step"]==C.STEP and v["atol"]==C.FD_ATOL and v["rtol"]==C.FD_RTOL
              and v["absolute_error"]<=v["tolerance"] and v["passed"] is True,
              {"mask":key[0],"row":key[1],"group":g,"saved_error":v["absolute_error"],"saved_tolerance":v["tolerance"]})
        for _,x in self.all("active.inactive_owner.comparison"):
            a=by_case[("center",x["mask"],x["row"])];b=by_case[("inactive_owner",x["mask"],x["row"])]
            self.gate("inactive_owner_invariance",a["output_words"]==b["output_words"]
              and x["old_owner"]!=x["new_owner"] and x["all_raw_output_words_equal"] is True and x["no_inactive_calls"] is True,
              {"mask":x["mask"],"row":x["row"]})
        summaries={ (x["case"],x["mask"],x["row"]):x for x in result["cases"] }
        self.gate("complete_result_case_join",set(summaries)==set(by_case) and all(
            all(v==by_case[k][n] for n,v in x.items() if n!="case_receipt") for k,x in summaries.items()),{"count":len(summaries)})
        for label in ("active.paid_parent_fee",):
            for _,x in self.all(label):
                fee=x["original_fees"]
                self.gate("paid_baseline_not_refunded",x["already_paid_parent_cash"]==fee["dynamic_root"]+fee["critic"]+fee["current"][0]+C.PRICE
                  and x["warmup_candidate_blocks"]==5 and x["emission_performed"] is False,{"row":x["row"]})
        return result

