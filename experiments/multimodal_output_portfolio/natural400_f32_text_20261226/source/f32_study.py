"""One eight-row/two-owner precision study. Negative precision outcomes are retained."""
import hashlib
import numpy as np
import memory_codec as memory
from f32_contract import INPUTS, LABELS, OLD_OWNER, NEW_OWNER, PROFILE
from f32_inputs import load_saved_inputs
from f32_rn import cast_f32, check_storage, gate_values, validate_gate
from f32_math import Work, certificate
from f32_inference import matmul_f32, bias_add_f32, argmax_ascii, compose_text, check_return

def _bytes(raw):
    return {"bytes":len(raw),"hex":raw.hex(),"sha256":hashlib.sha256(raw).hexdigest()}

def _summary(c):
    return {key:c[key] for key in (
        "role","exact_logits","margin_pairs","minimum_original_real_margin",
        "minimum_quantized_real_margin","minimum_storage_split_lower","minimum_quantized_lower",
        "minimum_actual_F32_margin","storage_split_conditionally_positive",
        "quantized_conditionally_positive","actual_all_fixed_labels",
        "all_actual_point_residuals_within_conditional_bound","gamma17",
        "underflow_absolute_per_logit","conditional_only","arbitrary_BLAS_proved",
        "full_400_F32_claim","work_after")}

def run(meter):
    meter.phase="f32";meter.case="inputs"
    def load(binding):return load_saved_inputs(binding,meter.snapshot,meter.store.gate)
    data=meter.call("load_saved_inputs",load,INPUTS)
    def storage(original,actual,role):
        return check_storage(original,actual,role,meter.store.gate)
    gates,expected=gate_values()
    actual_gate=meter.call("cast_f32",cast_f32,gates)
    storage_reports=[meter.call("check_storage",storage,gates,actual_gate,"eight_RN_boundaries")]
    gate_result=validate_gate(actual_gate,expected)
    meter.snapshot("f32_storage_gate",{"actual":actual_gate,"expected_u32":expected,"result":gate_result})
    x=data["features"]
    X=meter.call("cast_f32",cast_f32,x)
    storage_reports.append(meter.call("check_storage",storage,x,X,"features"))
    X.flags.writeable=False
    memories=[]
    for i,observation in enumerate(data["observations"]):
        meter.case="observation_"+str(i)
        item=memory.admit(0,observation["text"]["raw"])
        f=observation["text"]
        if (item.mode!=0 or item.raw!=f["raw"] or item.values!=f["values"]
                or item.missing!=f["missing"] or item.sha256!=f["sha256"]):
            raise ValueError("Actual input-only missing mask differs from saved observation")
        memories.append(item)
    outcomes=[];work=Work(meter.store.gate)
    try:
        for role,expected_owner in (("old",OLD_OWNER),("new",NEW_OWNER)):
            meter.case=role
            source=data[role]
            if source["owner"]!=expected_owner:raise ValueError("Fixed owner order")
            W=meter.call("cast_f32",cast_f32,source["weight"])
            storage_reports.append(meter.call("check_storage",storage,source["weight"],W,role+"_weight"))
            B=meter.call("cast_f32",cast_f32,source["bias"])
            storage_reports.append(meter.call("check_storage",storage,source["bias"],B,role+"_bias"))
            W.flags.writeable=False;B.flags.writeable=False
            dot=meter.call("matmul_f32",matmul_f32,X,W)
            check_return(dot,(8,16448),"<f4")
            logits=meter.call("bias_add_f32",bias_add_f32,dot,B)
            check_return(logits,(8,64,257),"<f4")
            winners=meter.call("argmax_ascii",argmax_ascii,logits)
            if winners.shape!=(8,64) or winners.dtype.kind not in "iu":raise ValueError("Actual winner array")
            winners.flags.writeable=False
            request={"role":role,"x64":x,"W64":source["weight"],"b64":source["bias"],
                     "x32":X,"W32":W,"b32":B,"actual_logits":logits,"work_before":work.record()}
            def exact(req):
                if req["work_before"]!=work.record():raise ValueError("Same exact-work account")
                return certificate(req["role"],req["x64"],req["W64"],req["b64"],
                    req["x32"],req["W32"],req["b32"],req["actual_logits"],work,meter.snapshot)
            cert=meter.call("exact_certificate",exact,request)
            payloads=[]
            for i,item in enumerate(memories):
                meter.case=role+"_row_"+str(i)
                actual=meter.call("compose_text",compose_text,item,winners[i])
                original=source["saved_text_payloads"][i]
                payloads.append({"row":i,"fixed_j1_label":LABELS[i],
                    "actual_j1_code":actual["payload"][1],"matches_saved_complete_F64_text":actual["payload"]==original,
                    "actual_F32_text":_bytes(actual["payload"]),"saved_F64_text":_bytes(original),
                    "all_observed_bytes_preserved":True,"missing_count":len(item.missing),
                    "original_fees":data["fees"][i]})
            outcome={"role":role,"owner":expected_owner,"certificate":_summary(cert),
                     "text_rows":tuple(payloads),
                     "complete_text_matches":sum(r["matches_saved_complete_F64_text"] for r in payloads),
                     "all_eight_complete_texts_match":all(r["matches_saved_complete_F64_text"] for r in payloads),
                     "actual_target_accesses":0,
                     "F32_quality_CE_not_recomputed":True,
                     "can_inherit_saved_quality_CE_if_other_original_outputs_retained":all(r["matches_saved_complete_F64_text"] for r in payloads)}
            outcomes.append(outcome)
            meter.snapshot("f32_"+role+"_complete_outcome",outcome)
    finally:
        meter.snapshot("f32_math_work_prefix",work.record())
    return {"schema":PROFILE+".result","data_binding":data["binding"],
        "storage_word_checks":tuple(storage_reports),"storage_RN_gate":gate_result,
        "owners":tuple(outcomes),"math_work":work.record(),
        "same_features_for_both":True,"same_original_fees":True,
        "unchanged_nontext_payload_identities":data["unchanged_nontext_payload_identities"],
        "original_CE_NDU_word":data["binding"]["original_CE_NDU_word"],
        "scope":{"new_text_heads":2,"new_400_encoder_LP":0,"new_other_modalities":0,
                 "new_targets_or_eval":0,"head_training":0,
                 "quality_CE_preservation":"conditional on full text equality and unchanged original other outputs/fees; no new scoring",
                 "fee_semantics":"same declared original static15+setup/copy schedule; this experiment executes text-only work, not full static forward",
                 "no_automatic_owner_or_precision_adoption":True,
                 "finite_saved_input_scope":True,"arbitrary_BLAS_certificate":False}}
