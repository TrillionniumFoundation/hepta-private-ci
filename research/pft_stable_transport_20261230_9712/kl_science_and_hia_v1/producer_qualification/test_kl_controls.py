"""52 new finite synthetic cases. No model, network, original NPZ, or old suite."""
import ast
from contextlib import redirect_stdout
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import zipfile

from qual_common import Harness,identity,write_json,source_copy,rebind_mutant,source_runner,load_module

GROUPS = [
 ["metadata_real_perform_prefix","metadata_policy_typed","metadata_extra_top_key","metadata_missing_eos",
  "metadata_prefix_chain","metadata_protection_overlap","metadata_binary_nonfinite","metadata_segment_shape","metadata_raw_pin"],
 ["proj_uniform_all","proj_feasible","proj_outside_small","proj_ties","proj_one_edit_active",
  "proj_outside_active","proj_outside_coefficient_below_one","proj_permuted_target"],
 ["reject_normalization","reject_target_outside","reject_target_bool","reject_alpha_one","reject_rho_zero",
  "reject_float_mass","reject_bitcap","reject_trace_nonempty","reject_workcap_injection","trace_timing_injection"],
 ["adapter_tiny_log","adapter_exact_lift","adapter_protection_rank","adapter_target_rank","adapter_absolute_anchor"],
 ["margin_one","margin_subnormal_boundary","argmax_tie","edited_signed_zero","outside_signed_zero",
  "retention_kl_bound","measurement_underflow","measurement_kl_direction"],
 ["npz_stage32","npz_patch_format"],
 ["outer_source_admission","outer_retention_identity","outer_late_terminal","outer_no_handle",
  "outer_metadata_budget","outer_invalid_cli","outer_regular_mode"],
 ["fetch_roster","fetch_config_missing","fetch_config_mismatch"]]
CASE_IDS = [x for group in GROUPS for x in group]


class BeforeNumericImport(Exception):
    pass


def metadata_cases(h, ctx):
    def valid():
        fixture = source_copy(ctx.source,ctx.work,"metadata_valid")
        cache,out = fixture.parent/"cache",fixture.parent/"out"
        cache.mkdir();out.mkdir()
        with source_runner(fixture) as module:
            tree = ast.parse((fixture/"science/run_kl_comparison.py").read_bytes())
            perform = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name == "perform")
            lines = [n.lineno for n in ast.walk(perform) if isinstance(n,ast.Import)
                     and any(x.name == "numpy" for x in n.names)]
            h.check(len(lines)==1,"single_real_numeric_boundary")
            seen = []
            result = {"io":{},"cleanup_errors":[],"load_counts":{},"forward_counts":{"attempted":0}}
            def trace(frame,event,arg):
                if event == "line" and frame.f_code is module.perform.__code__ and frame.f_lineno == lines[0]:
                    seen.append(frame.f_lineno)
                    raise BeforeNumericImport()
                return trace
            before = {n:n in sys.modules for n in ("numpy","torch","transformers","tokenizers","safetensors")}
            h.check(not any(before.values()),"no_numeric_package_before_real_prefix")
            sys.settrace(trace)
            try:
                h.expect(lambda:module.perform(SimpleNamespace(source=str(fixture),cache=str(cache),out=str(out),
                    freeze_sha256=identity((fixture/"SOURCE_FREEZE.json").read_bytes())["sha256"]),result),
                    error_type=BeforeNumericImport)
            finally:
                sys.settrace(None)
            h.check(len(seen)==1 and result["metadata_admission_completed_before_numeric_imports"] is True,
                    "real_complete_metadata_before_boundary")
            h.check(not result["cleanup_errors"] and result["source_before"] == result["source_after"],
                    "real_prefix_finally_source_binding")
            h.check(not any(n in sys.modules for n in before) and not result["load_counts"]
                    and result["forward_counts"]["attempted"]==0,"real_prefix_no_numeric_import_or_model")
            return {"io":result["io"],"source_files_checked":len(result["source_before"]),"boundary_line":seen[0]}
    h.case("metadata_real_perform_prefix",valid)
    specs = [
        ("metadata_policy_typed","SCIENTIFIC_FIXED_POLICY"),
        ("metadata_extra_top_key","SCIENTIFIC_PROTOCOL_KEYS"),
        ("metadata_missing_eos","TARGET_EOS_CHAIN"),
        ("metadata_prefix_chain","TARGET_PREFIX_CHAIN_BINDING"),
        ("metadata_protection_overlap","OLD_PREFIX_LEGALITY"),
        ("metadata_binary_nonfinite","CAPSULE_FINITE_F32"),
        ("metadata_segment_shape","CAPSULE_SEGMENT_IDENTITY"),
        ("metadata_raw_pin","FILE_IDENTITY")]
    for label,expected in specs:
        def run(label=label,expected=expected):
            fixture = source_copy(ctx.source,ctx.work,label)
            protocol = json.loads((fixture/"SCIENTIFIC_PROTOCOL.json").read_bytes())
            capsule = json.loads((fixture/"data/CAPSULE.json").read_bytes())
            binary = None
            if label == "metadata_policy_typed":
                protocol["policy"]["maximum_forwards"] = True
            elif label == "metadata_extra_top_key":
                protocol["extra_unapproved_metadata"] = 1
            elif label == "metadata_missing_eos":
                capsule["targets"][0]["target_ids"][-1] = 4797
            elif label == "metadata_prefix_chain":
                capsule["target_prefixes"][0]["input_ids"] += [1]
            elif label == "metadata_protection_overlap":
                capsule["protected_prefixes"][1]["input_ids"] = list(capsule["protected_prefixes"][0]["input_ids"])
            elif label == "metadata_binary_nonfinite":
                binary = bytearray((fixture/"data/CAPSULE_DATA.bin").read_bytes())
                segment = capsule["arrays"]["target_hidden"]
                struct.pack_into("<I",binary,segment["offset"],0x7f800000)
                segment["sha256"] = hashlib.sha256(binary[segment["offset"]:segment["offset"]+segment["bytes"]]).hexdigest()
                binary = bytes(binary)
            elif label == "metadata_segment_shape":
                capsule["arrays"]["protect_hidden"]["shape"] = [16,256]
            if label == "metadata_raw_pin":
                raw = bytearray((fixture/"data/CAPSULE_DATA.bin").read_bytes());raw[-1] ^= 1
                (fixture/"data/CAPSULE_DATA.bin").write_bytes(raw)
                digest = identity((fixture/"SOURCE_FREEZE.json").read_bytes())["sha256"]
            else:
                digest = rebind_mutant(fixture,capsule=capsule,binary=binary,protocol=protocol)
            result = {"io":{}}
            with source_runner(fixture) as module:
                error = h.expect(lambda:module.kl_metadata.load_contract(fixture,digest,result),expected)
            h.check(result["io"].get("read_attempted",0)>0,"metadata_partial_read_counts")
            return {"expected_rejection":error,"io":result["io"],"fixture_only":True}
        h.case(label,run)


def projection_cases(h,ctx):
    import compressed_projection as core
    oracles = [
      ("proj_uniform_all",[F(1,4)]*4,0,F(2),F(1),(F(2,5),F(1,5),F(1,5),F(1,5))),
      ("proj_feasible",[F(7,10),F(1,10),F(1,10),F(1,10)],0,F(2),F(1),(F(7,10),F(1,10),F(1,10),F(1,10))),
      ("proj_outside_small",[F(1,4)]*4,0,F(2),F(1,4),(F(3,8),F(3,16),F(3,16),F(1,4))),
      ("proj_ties",[F(2,5),F(1,5),F(1,5),F(1,5)],0,F(2),F(1),(F(2,5),F(1,5),F(1,5),F(1,5))),
      ("proj_one_edit_active",[F(1,10),F(3,5),F(1,10),F(1,5)],0,F(2),F(1,10),(F(7,15),F(7,30),F(1,10),F(1,5))),
      ("proj_outside_active",[F(1,10),F(1,20),F(1,20),F(4,5)],0,F(2),F(1),(F(3,5),F(1,20),F(1,20),F(3,10))),
      ("proj_outside_coefficient_below_one",[F(1,100),F(1,100),F(1,100),F(97,100)],0,F(2),F(1,4),
       (F(49,150),F(1,100),F(1,100),F(49,75))),
      ("proj_permuted_target",[F(1,4)]*4,2,F(3,2),F(1),(F(2,9),F(2,9),F(1,3),F(2,9)))]
    for label,p,y,a,r,oracle in oracles:
        def run(label=label,p=p,y=y,a=a,r=r,oracle=oracle):
            trace={};answer=core.project_compressed(p,y,a,r,trace=trace)
            h.check(answer["q"]==oracle,"independent_hand_fraction_oracle")
            h.check(sum(answer["q"],F(0))==1 and all(v>0 for v in answer["q"]),"positive_normalized_oracle")
            h.check(trace["completed"]==1 and trace["status"]=="completed" and 0<trace["admitted_work"]<=4096,
                    "projection_actual_success_trace")
            if label=="proj_ties":
                h.check(answer["selected_prefix_size"]==0 and answer["active"]==() and
                        answer["ties"]==(1,2,3),"shortest_tie_prefix")
            return {"q":[str(x) for x in answer["q"]],"active":list(answer["active"]),
                    "prefix_size":answer["selected_prefix_size"],"trace":trace}
        h.case(label,run)


def trace_cases(h,ctx):
    import compressed_projection as core
    specs = [
      ("reject_normalization",[F(1,5)]*4,0,F(2),F(1),"NORMALIZATION"),
      ("reject_target_outside",[F(1,4)]*4,3,F(2),F(1),"EDITABLE_TARGET_REQUIRED"),
      ("reject_target_bool",[F(1,4)]*4,True,F(2),F(1),"EDITABLE_TARGET_REQUIRED"),
      ("reject_alpha_one",[F(1,4)]*4,0,F(1),F(1),"ALPHA_GT_ONE_REQUIRED"),
      ("reject_rho_zero",[F(1,4)]*4,0,F(2),F(0),"OUTSIDE_MAX_FRACTION"),
      ("reject_float_mass",[0.25,F(1,4),F(1,4),F(1,4)],0,F(2),F(1),"EXACT_FRACTION_REQUIRED"),
      ("reject_bitcap",[F(1,1<<8192),F(1,4),F(1,4),F(1,4)],0,F(2),F(1),"FRACTION_BITS")]
    for label,p,y,a,r,code in specs:
        def run(p=p,y=y,a=a,r=r,code=code):
            trace={};error=h.expect(lambda:core.project_compressed(p,y,a,r,trace=trace),code)
            h.check(trace["completed"]==0 and trace["status"]=="failed" and trace["error_code"]==code
                    and trace["admitted_work"]>0,"partial_projection_failure_trace")
            return {"error":error,"trace":trace}
        h.case(label,run)
    def nonempty():
        trace={"keep":"original"}
        h.expect(lambda:core.project_compressed([F(1,4)]*4,0,F(2),F(1),trace=trace),"EMPTY_CALLER_TRACE_REQUIRED")
        h.check(trace=={"keep":"original"},"nonempty_trace_preserved")
        return {"preserved":trace}
    h.case("reject_trace_nonempty",nonempty)
    def workcap():
        before=core.WORK_CAP;trace={}
        try:
            core.WORK_CAP=1
            h.expect(lambda:core.project_compressed([F(1,4)]*4,0,F(2),F(1),trace=trace),"WORK_CAP")
        finally:
            core.WORK_CAP=before
        h.check(trace["admitted_work"]==1 and trace["completed"]==0,"fault_injected_late_work_count")
        return {"fault_injection":"WORK_CAP 4096 to 1, restored; not a production cap exhaustion","trace":trace}
    h.case("reject_workcap_injection",workcap)
    def timing():
        original=core.perf_counter
        def bad_clock():raise OSError("synthetic clock failure")
        trace={}
        try:
            core.perf_counter=bad_clock
            answer=core.project_compressed([F(1,4)]*4,0,F(2),F(1),trace=trace)
        finally:
            core.perf_counter=original
        h.check(answer["q"]==(F(2,5),F(1,5),F(1,5),F(1,5)) and trace["completed"]==1,
                "timing_failure_does_not_change_math")
        h.check(trace["wall_seconds"] is None and len(trace["timing_errors"])==2,"timing_failure_keeps_null")
        return {"fault_injection":"perf_counter OSError only; restored","trace":trace}
    h.case("trace_timing_injection",timing)


def adapter_cases(h,ctx):
    import numpy as np
    import kl_candidate as candidate
    import kl_io
    def counts():
        return {n:0 for n in ("log_attempted","log_returned","protection_svd_attempted","protection_svd_returned",
            "protection_svd_validated","target_svd_attempted","target_svd_returned","target_svd_validated")}
    def tiny_log():
        q=F(1,1<<2000);c=counts();value=candidate.log_fraction(q,c)
        h.check(float(q)==0.0 and math.isfinite(value),"fraction_log_avoids_float_underflow")
        h.check(abs(value+2000*math.log(2))<1e-10 and c["log_attempted"]==c["log_returned"]==2,
                "two_integer_logs_match_power_of_two")
        return {"log_value":value,"counts":c}
    h.case("adapter_tiny_log",tiny_log)
    def lift():
        c=counts();wanted=np.array([[1,2,-1]],dtype=np.float64)
        delta,info=candidate.minimum_lift(np.array([[1,1]],dtype=np.float64),
            np.array([[1,0]],dtype=np.float64),wanted,c)
        oracle=np.array([[0,1],[0,2],[0,-1]],dtype=np.float64)
        h.check(np.array_equal(delta,oracle),"hand_closed_form_minimum_lift")
        h.check(all(c[n]==1 for n in c if "svd" in n),"two_svd_all_completed")
        return {"counts":c,"residuals":info}
    h.case("adapter_exact_lift",lift)
    for label,kd,hd,expected,target_attempted in (
        ("adapter_protection_rank",[[0,0]],[[0,1]],"PROTECTED_FULL_ROW_RANK",0),
        ("adapter_target_rank",[[1,0]],[[1,0]],"TARGET_PROTECTED_FULL_ROW_RANK",1)):
        def run(kd=kd,hd=hd,expected=expected,target_attempted=target_attempted):
            c=counts()
            h.expect(lambda:candidate.minimum_lift(np.array(hd,dtype=np.float64),np.array(kd,dtype=np.float64),
                np.array([[1,0,0]],dtype=np.float64),c),expected)
            h.check(c["protection_svd_attempted"]==c["protection_svd_returned"]==1 and
                    c["target_svd_attempted"]==c["target_svd_returned"]==target_attempted,
                    "rank_failure_keeps_partial_svd_counts")
            return {"counts":c}
        h.case(label,run)
    def anchor():
        H=np.zeros((12,128),dtype=np.float32);K=np.zeros((32,128),dtype=np.float32)
        H[np.arange(12),np.arange(32,44)]=1;K[np.arange(32),np.arange(32)]=1
        old=np.full((3,128),3,dtype=np.float32)
        summary={"edited_unnormalized_hex":[float(1).hex()]*3,"outside_unnormalized_hex":float(1).hex(),
                 "outside_max_unnormalized_hex":float(1).hex(),"shift_hex":float(0).hex()}
        capsule={"edited_rows":[0,2502,4797],"gamma":"5001/5000","alpha_binary64_hex":float(2).hex(),
            "target_prefixes":[{"id":"synthetic_"+str(i),"target_id":(0,2502,4797)[i%3],
                                "binary64_probability_summary":dict(summary)} for i in range(12)],
            "arrays":{"target_native_edited":kl_io.array_record(np.zeros((12,3),dtype=np.float32))}}
        trace={};patch=candidate.construct(H,K,old,capsule,trace=trace)
        expected=np.zeros((12,3));expected[np.arange(12),np.arange(12)%3]=math.log(2)
        actual=H.astype(np.float64)@patch["rows"].astype(np.float64).T
        h.check(np.max(np.abs(actual-expected))<1e-6,"absolute_scores_not_delta_from_native_anchor")
        h.check(np.max(np.abs(actual-(expected+3)))>2.9,"deliberate_native_f64_offset_not_retained")
        h.check(np.array_equal(patch["rows"][:,:32].view(np.uint32),old[:,:32].view(np.uint32)),
                "synthetic_protection_coordinates_unchanged")
        c=trace["counts"]
        h.check(c["projection_attempted"]==c["projection_returned"]==12 and
            c["log_attempted"]==c["log_returned"]==108 and c["f32_cast_attempted"]==c["f32_cast_returned"]==1,
            "synthetic_construct_action_counts")
        h.check(trace["completed"]==1 and not trace["native_global_KL_optimality_claimed"],"synthetic_scope_preserved")
        return {"scope":"synthetic alpha=2 hand oracle; not the production capsule or any model",
            "counts":c,"max_absolute_score_error":float(np.max(np.abs(actual-expected))),
            "array_identities":{name:kl_io.array_record(value) for name,value in patch.items()}}
    h.case("adapter_absolute_anchor",anchor)


def metric_cases(h,ctx):
    import numpy as np
    import kl_metrics as metrics
    J=(0,2502,4797)
    def value(record):
        return F(int(record["numerator"]),int(record["denominator"]))
    def margin_one():
        z=np.zeros(50304,dtype=np.float32);z[J[1]]=1
        r=metrics.logits_metrics(z,J[1])
        h.check(r["margin_at_least_one"] and value(r["margin_exact"])==1 and
                r["compressed_margin_exactly_matches"],"native_exact_margin_one")
        return r
    h.case("margin_one",margin_one)
    def boundary():
        z=np.zeros(50304,dtype=np.float32);z[J[1]]=1;z[1]=np.array([1],dtype=np.uint32).view(np.float32)[0]
        r=metrics.logits_metrics(z,J[1])
        h.check(float(np.float32(z[J[1]]-z[1]))==1.0 and not r["margin_at_least_one"],
                "f32_subtraction_would_falsely_accept")
        h.check(value(r["margin_exact"])==1-F(1,1<<149),"exact_subnormal_margin_gap")
        return r
    h.case("margin_subnormal_boundary",boundary)
    def ties():
        before=np.zeros(50304,dtype=np.float32);before[0]=before[1]=1
        after=before.copy();after[0]=np.nextafter(np.float32(1),np.float32(0))
        r=metrics.measured_retention(before,after)
        h.check(int(np.argmax(before))==0 and r["after_argmax"]==1,"lowest_index_tie_semantics")
        h.check(r["max_difference_at_most_1_over_5000"] and not r["argmax_unchanged"] and not r["passed"],
                "small_difference_does_not_imply_argmax")
        return r
    h.case("argmax_tie",ties)
    def signed():
        before=np.zeros(50304,dtype=np.float32);after=before.copy();after[0]=np.float32(-0.0)
        r=metrics.measured_retention(before,after)
        h.check(r["passed"] and r["changed_edited_logit_bit_patterns"]==1 and
                value(r["max_abs_difference_exact"])==0 and value(r["parent_to_candidate_kl_upper_exact"])==0,
                "edited_signed_zero_numeric_zero_bit_change")
        return r
    h.case("edited_signed_zero",signed)
    def outside():
        before=np.zeros(50304,dtype=np.float32);after=before.copy();after[1]=np.float32(-0.0)
        return h.expect(lambda:metrics.measured_retention(before,after),"NEW_PREFIX_NONEDITED_LOGITS_CHANGED")
    h.case("outside_signed_zero",outside)
    def bound():
        before=np.zeros(50304,dtype=np.float32);after=before.copy()
        after[J[0]]=np.float32(2**-20);after[J[1]]=np.float32(-2**-20)
        r=metrics.measured_retention(before,after)
        h.check(value(r["parent_to_candidate_kl_upper_exact"])==F(1,1<<41),
                "hand_oscillation_squared_over_eight")
        h.check(r["passed"],"pointwise_exact_gate_independent_of_approximate_kl")
        return r
    h.case("retention_kl_bound",bound)
    def underflow():
        z=np.zeros(50304,dtype=np.float32);z[list(J)]=-10000
        work={};r=metrics.approximate_summary(z,work)
        h.check(r["available"] is False and r["is_scientific_acceptance_gate"] is False,
                "underflow_is_measurement_unavailability")
        h.check(work["exp_scalar_arguments"]==50304,"explicit_synthetic_exp_argument_count")
        return {"measurement":r,"work":work}
    h.case("measurement_underflow",underflow)
    def direction():
        p={"binary64_probability_summary":{"edited_unnormalized_hex":[float(x).hex() for x in (7,1,1)],
            "outside_unnormalized_hex":float(1).hex(),"shift_hex":float(0).hex()}}
        work={};r=metrics.four_mass_kl(p,np.zeros(3,dtype=np.float32),work)
        expected=.7*math.log(2.8)+.3*math.log(.4)
        reverse=.25*math.log(.25/.7)+.75*math.log(2.5)
        h.check(r["available"] and abs(r["parent_to_candidate_kl_binary64_approximate"]-expected)<1e-14,
                "parent_to_candidate_direction_hand_value")
        h.check(abs(expected-reverse)>1e-2 and r["is_scientific_acceptance_gate"] is False
                and r["negative_roundoff_not_clamped"],"approximate_kl_not_native_gate")
        return {"measurement":r,"work":work,"independent_hand_value":expected}
    h.case("measurement_kl_direction",direction)


def format_cases(h,ctx):
    import numpy as np
    import kl_io
    def check_format(path,arrays,expected_names,cap):
        c={};kind="stage" if "call_ids" in arrays else "patch"
        report=kl_io.save_npz(path,arrays,c,kind)
        raw=path.read_bytes();h.check(len(raw)<=cap and report["bytes"]==len(raw),"stored_npz_exact_byte_budget")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            h.check(z.namelist()==expected_names,"canonical_npy_member_order")
            for info,key in zip(z.infolist(),arrays):
                h.check(info.compress_type==0 and not info.extra and not info.comment,"no_compression_or_extra")
                data=z.read(info);h.check(data[:8]==b"\x93NUMPY\x01\x00","npy_v1_magic")
                n=struct.unpack("<H",data[8:10])[0];header=ast.literal_eval(data[10:10+n].decode("ascii").strip())
                h.check(10+n<=128 and header["shape"]==arrays[key].shape and header["fortran_order"] is False,
                        "npy_header_shape_and_bound")
                h.check(data[10+n:]==arrays[key].tobytes(order="C"),"npy_payload_bitwise")
            h.check(len(raw)-sum(a.nbytes for a in arrays.values()) <= (698 if kind=="stage" else 706),
                    "independent_zip_plus_npy_overhead_bound")
        return {"record":report,"io":c,"synthetic_npz_writes":1,"synthetic_zip_reads":1,"numpy_load_calls":0}
    def stage():
        arrays={"call_ids":np.arange(1,33,dtype=np.int64),"hidden":np.zeros((32,128),dtype=np.float32),
                "logits":np.zeros((32,50304),dtype=np.float32)}
        return check_format(ctx.work/"STAGE32.synthetic.npz",arrays,
                            ["call_ids.npy","hidden.npy","logits.npy"],32*201736+698)
    h.case("npz_stage32",stage)
    def patch():
        arrays={"row_ids":np.array([0,2502,4797],dtype=np.int64),"rows":np.zeros((3,128),dtype=np.float32),
                "original_rows":np.ones((3,128),dtype=np.float32)}
        return check_format(ctx.work/"PATCH.synthetic.npz",arrays,
                            ["row_ids.npy","rows.npy","original_rows.npy"],3802)
    h.case("npz_patch_format",patch)


def bare_outer_receipt():
    return {"file_io":{},"phases":{},"artifact_errors":[],
        "artifact_scan":{"directory_scans_attempted":0,"directory_scans_completed":0,
                         "lstat_attempted":0,"lstat_returned":0},
        "scientific_completed":False,"scientific_gates_passed":None}


def outer_cases(h,ctx):
    op=load_module(ctx.actual,"pft_kl_control_outer")
    def admission():
        target=ctx.work/"outer_admission"/"source";target.mkdir(parents=True)
        r=bare_outer_receipt();freeze=op.admit(target,r)
        h.check(freeze==json.loads((ctx.source/"SOURCE_FREEZE.json").read_bytes()),"final_payload_exact_frozen_source")
        h.check(op.snapshot(target,freeze,r,"synthetic_source_check")["SOURCE_FREEZE.json"]["sha256"]==op.FREEZE_SHA,
                "real_admit_then_source_binding")
        h.check(type(op.PAYLOAD_BYTES) is int and op.PAYLOAD_BYTES<=262144 and ctx.actual.stat().st_size<=262144,
                "source_zip_and_actual_py_independent_caps")
        return {"source_archive":r["source_archive"],"source_freeze":r["source_freeze"],"file_io":r["file_io"],
                "source_only_extraction":True}
    h.case("outer_source_admission",admission)
    def retention_identity():
        import kl_io
        task=ctx.work/"outer_identity";inner=task/"science/science";inner.mkdir(parents=True)
        freeze=json.loads((ctx.source/"SOURCE_FREEZE.json").read_bytes())
        policy=json.loads((ctx.source/"EXECUTION_PROTOCOL.json").read_bytes())["phase_resources"]["science"]
        pin=freeze["files"]["phase_bootstrap.py"]
        limits={"profile":policy,"affinity":[0],"nice":15,"actual_rlimits":{
            "CPU":[policy["cpu_soft_seconds"],policy["cpu_hard_seconds"]],
            "AS":[policy["address_space_bytes"]]*2,"FSIZE":[policy["file_bytes"]]*2,"CORE":[0,0],"NOFILE":[128,128]}}
        write_json(task/"science/BOOTSTRAP_RESULT.json",{"phase":"science","status":"entry_completed",
            "entry_exit_code":0,"bootstrap_exit_code":0,"entry_exception":None,"errors":[],"receipt_errors":[],
            "source_before":pin,"source_after":pin,"limits":limits})
        write_json(task/"science/OFFLINE_GUARD.json",{"installed":True,"entry_exit_code":0,"entry_exception":None,
            "source_before":pin,"source_after":pin,"observed_counts":{k:0 for k in
                ("network_attempts","subprocess_attempts","unexpected_weight_open_attempts","input_write_attempts")}})
        io_counts={}
        inputs={"S":32,"exact_forward_position_upper_bound":546,"model_instances_before_freeze":0,"forwards_before_freeze":0}
        actual_record=kl_io.write_json(inner/"RETENTION_INPUTS.json",inputs,io_counts,65536)
        result={"completed":True,"all_new_model_stages_completed":True,"cleanup_errors":[],"parent_restored_bitwise":True,
            "source_before":freeze["files"],"source_after":freeze["files"],"new_patch_unchanged_after":True,
            "candidate_fixed_before_any_new_prefix_output":True,"new_patch_reloads_attempted":1,"new_patch_reloads_completed":1,
            "source_freeze_sha256":op.FREEZE_SHA,"finite_target_and_fitted_protection_passed":False,
            "new32_results_used_for_refit":False,"automatic_retry":False,
            "new32_comparison":{"is_candidate_acceptance_gate":False,"adaptive_selection":False},
            "original_npz_decodes":0,"model_optimizer_or_backprop_calls":0,
            "old_parent_or_v3_teacher_protect_free_calls_repeated":0,
            "load_counts":{a+"_"+b:1 for a in ("config","model_init","model_to_f32_cpu","safetensors_load","strict_state_load")
                           for b in ("attempted","completed")},
            "tokenizer_counts":{a+"_"+b:(1 if a=="init" else 32) for a in ("init","encode","decode")
                                for b in ("attempted","returned","validated")},
            "forward_counts":{"attempted":152,"model_invocations":152,"returned_before_validation":152,"validated":152,
                "processed_token_positions":546,"position_cap":546,
                "by_stage":{name.lower():{k:n for k in ("attempted","returned","invocations","validated")}
                            for name,n in op.STAGE_CAPS.items()}},
            "new_inputs_before_model":{"identity":actual_record,"S":32},
            "native_stage_artifacts":{name.lower():{"bytes":0,"sha256":"0"*64} for name in op.STAGE_CAPS}}
        class ReachedAfterIdentity(Exception):pass
        before_read=op.read
        reached=[]
        def stop_before_arrays(path,cap,receipt,stage):
            if stage=="stage_artifact_binding":
                reached.append(Path(path).name)
                raise ReachedAfterIdentity()
            return before_read(path,cap,receipt,stage)
        def run():
            receipt=bare_outer_receipt()
            receipt["phases"]["science"]={"child_terminal_received":True,"child_exit_code":0,"timed_out":False,
                                         "errors":[],"cleanup_completed":True,"cleanup_errors":[]}
            return op.check_science(task,ctx.source,freeze,receipt,result)
        op.read=stop_before_arrays
        try:
            h.expect(run,error_type=ReachedAfterIdentity)
            h.check(reached==["PARENT_NEW32.npz"],"actual_three_field_writer_record_passes_receiver_gate")
            result["new_inputs_before_model"]["identity"]={**actual_record,"path":"wrong.json"}
            h.expect(run,"OPERATOR_NEW_INPUT_FREEZE")
            result["new_inputs_before_model"]["identity"]={**actual_record,"extra":"forbidden"}
            h.expect(run,"OPERATOR_NEW_INPUT_FREEZE")
            result["new_inputs_before_model"]["identity"]={**actual_record,"bytes":actual_record["bytes"]+1}
            h.expect(run,"OPERATOR_NEW_INPUT_FREEZE")
            h.check(len(reached)==1,"wrong_path_extra_field_and_identity_rejected_before_arrays")
        finally:
            op.read=before_read
        return {"real_write_json_record":actual_record,"io":io_counts,
            "scope":"synthetic prerequisite records, real receiver body; sentinel before any NPZ reads, no child or model",
            "array_read_attempts":0}
    h.case("outer_retention_identity",retention_identity)
    def fake_helper():
        def observe(process,result,waited,stage):
            result.update(child_terminal_received=True,child_exit_code=0,terminal_unknown=False,
                          observed_wait4_usage={"cpu_user_seconds":0.0,"cpu_system_seconds":0.0,"peak_rss_kib":0})
            return True
        def cleanup(process,result):
            result.update(cleanup_completed=True,cleanup_errors=[],terminal_unknown=False)
        def cost(process,result,before,after,wall):
            result.update(complete_child_cost_available=True,whole_child_tree_cpu_seconds=0.0,
                          waited_process_peak_rss_kib=0,whole_child_tree_wall_seconds=wall)
        return SimpleNamespace(observe_terminal=observe,cleanup_child=cleanup,finalize_cost=cost)
    def late():
        task=ctx.work/"outer_late";task.mkdir()
        original_time,original_os,original_subprocess=op.time,op.os,op.subprocess
        ticks=iter((0.0,0.0,61.0,61.0))
        def clock():return next(ticks,61.0)
        op.time=SimpleNamespace(monotonic=clock,sleep=lambda value:None)
        op.os=SimpleNamespace(environ=original_os.environ,wait4=lambda pid,flags:(pid,0,None),WNOHANG=original_os.WNOHANG)
        op.subprocess=SimpleNamespace(Popen=lambda *args,**kwargs:SimpleNamespace(pid=7654321))
        receipt=bare_outer_receipt()
        try:
            record=op.run_phase("fetch",ctx.source,task/"cache",task/"fetch",1000,receipt,fake_helper())
        finally:
            op.time,op.os,op.subprocess=original_time,original_os,original_subprocess
        h.check(record["timed_out"] and record["child_terminal_received"] and record["child_exit_code"]==0,
                "late_zero_exit_is_timeout_not_success")
        h.expect(lambda:op.phase_success("fetch",task,ctx.source,{},receipt),"OPERATOR_PHASE_TERMINAL_NOT_SUCCESSFUL")
        return {"fault_injection":"fake wait4 terminal at observed t=61, no process actually started","record":record}
    h.case("outer_late_terminal",late)
    def no_handle():
        task=ctx.work/"outer_no_handle";task.mkdir();old=op.subprocess
        def fail_start(*args,**kwargs):raise OSError("synthetic Popen did not return a handle")
        op.subprocess=SimpleNamespace(Popen=fail_start)
        try:
            receipt=bare_outer_receipt()
            record=op.run_phase("fetch",ctx.source,task/"cache",task/"fetch",op.time.monotonic()+1000,receipt,fake_helper())
        finally:
            op.subprocess=old
        h.check(record["process_start_attempted"]==1 and record["process_started"]==0 and record["launch_outcome_unknown"],
                "no_handle_is_not_zero_start")
        h.check(record["whole_child_tree_cpu_seconds"] is None and record["waited_process_peak_rss_kib"] is None
                and record["partial_child_work_may_be_unknown"],"no_handle_unknown_costs_are_null")
        return {"fault_injection":"Popen exception before returned handle; no real process","record":record}
    h.case("outer_no_handle",no_handle)

    def budget():
        task=ctx.work/"outer_metadata_budget";out=task/"fetch";out.mkdir(parents=True)
        (out/"STDOUT.private.txt").write_bytes(b"a"*1048576)
        (out/"STDERR.private.txt").write_bytes(b"b"*614400)
        receipt=bare_outer_receipt()
        h.expect(lambda:op.monitor_sizes(task,receipt),"OPERATOR_METADATA_AGGREGATE_CAP")
        before={p.name:identity(p.read_bytes()) for p in out.iterdir()}
        op.pack_results(task,receipt)
        h.check(receipt["complete_evidence_archive"] is False and len(receipt["artifact_errors"])==1,
                "metadata_overflow_cannot_claim_complete_archive")
        h.check(before=={p.name:identity(p.read_bytes()) for p in out.iterdir()},
                "overflow_does_not_delete_or_truncate_logs")
        with zipfile.ZipFile(task/"RESULTS_ARCHIVE.zip") as z:
            manifest=json.loads(z.read("ARCHIVE_CONTENTS.json"))
        h.check(sum(x["included"] for x in manifest["files"])==1 and
                manifest["complete_evidence_archive"] is False,"omission_is_explicit_in_archive_manifest")
        return {"scope":"synthetic stdout/stderr only","inventory":manifest,"results_archive":receipt["results_archive"]}
    h.case("outer_metadata_budget",budget)
    def cli():
        record=ctx.run_cli(ctx.template,ctx.work/"outer_cli")
        h.check(record["child_terminal_received"] and record["child_exit_code"]==1 and not record["timed_out"],
                "real_invalid_template_cli_terminal")
        result=json.loads((ctx.work/"outer_cli"/op.TASK_DIRECTORY/"OPERATOR_RESULT.json").read_bytes())
        h.check(result["status"]=="execution_failed" and result["phases"]=={},
                "real_cli_rejects_source_before_any_phase")
        h.check(result["science_forward_counts"]["attempted"]==0 and result["science_load_counts"]["attempted"]==0
                and result["science_child_start_attempted"] is False,"real_cli_no_model_start")
        h.check(result["errors"][0]["message_prefix"]=="OPERATOR_SOURCE_ARCHIVE_SIZE_DECLARATION",
                "real_cli_preserves_exact_rejection")
        return {"operator_result":identity((ctx.work/"outer_cli"/op.TASK_DIRECTORY/"OPERATOR_RESULT.json").read_bytes()),
                "owned_cli":record,"scope":"unexpanded template intentionally invalid; not the actual scientific request"}
    h.case("outer_invalid_cli",cli)
    def regular_mode():
        before=(op.PAYLOAD,op.PAYLOAD_BYTES,op.PAYLOAD_SHA)
        raw=op.base64.b85decode(op.PAYLOAD.encode())
        buf=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw)) as original, zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as changed:
            for info in original.infolist():
                body=original.read(info)
                if info.filename=="SCIENTIFIC_PROTOCOL.json":
                    info.external_attr=0o600<<16
                changed.writestr(info,body)
        raw=buf.getvalue()
        op.PAYLOAD,op.PAYLOAD_BYTES,op.PAYLOAD_SHA=op.base64.b85encode(raw).decode(),len(raw),identity(raw)["sha256"]
        target=ctx.work/"outer_regular_mode"/"source";target.mkdir(parents=True)
        try:
            h.expect(lambda:op.admit(target,bare_outer_receipt()),"OPERATOR_SOURCE_MEMBER")
        finally:
            op.PAYLOAD,op.PAYLOAD_BYTES,op.PAYLOAD_SHA=before
        h.check(not list(target.iterdir()),"invalid_regular_mode_rejected_before_extraction")
        return {"fault_injection":"one source ZIP member loses S_IFREG; source bytes and normal constants restored"}
    h.case("outer_regular_mode",regular_mode)


def fetch_cases(h,ctx):
    fetch=load_module(ctx.source/"public_asset_fetch.py","pft_kl_fetch_control")
    def roster():
        expected=[
            {"name":"tokenizer.json","bytes":2114042,"sha256":"870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2"},
            {"name":"tokenizer_config.json","bytes":4834,"sha256":"eee017c5bd133137f45907bd0a6e781e2ccd1a533734b7ed2a2f2f4446659809"},
            {"name":"model.safetensors","bytes":28143920,"sha256":"116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"}]
        h.check(list(fetch.REMOTE)==expected and sum(r["bytes"] for r in fetch.REMOTE)==30262796,
                "fixed_three_asset_exact_roster")
        h.check(fetch.CONFIG["bytes"]==698 and fetch.WALL_SECONDS==60 and fetch.MAX_REDIRECTS==4,
                "local_config_and_original_route_caps")
        return {"remote_assets":len(expected),"successful_body_bytes":30262796,"network_calls":0}
    h.case("fetch_roster",roster)
    for label,exists in (("fetch_config_missing",False),("fetch_config_mismatch",True)):
        def run(label=label,exists=exists):
            task=ctx.work/label;source,cache,out=task/"source",task/"cache",task/"out"
            for p in (source,cache,out):p.mkdir(parents=True)
            if exists:(source/"config.json").write_bytes(b"{}")
            stream=io.StringIO()
            with redirect_stdout(stream):
                code=fetch.main(SimpleNamespace(source=str(source),cache=str(cache),out=str(out)))
            result=json.loads((out/"FETCH_RESULT.json").read_bytes())
            r=result["local_config_copy"]
            h.check(code==1 and result["status"]=="failed" and r["source_read_attempted"]==1,
                    "config_failure_retains_attempt")
            h.check(r["source_read_returned"]==int(exists) and r["source_bytes_read"]==(2 if exists else 0)
                    and r["source_identity_validated"]==r["write_attempted"]==0,
                    "config_failure_preserves_actual_returned_bytes")
            h.check(all(a["acquisition_attempted"]==a["http_open_attempted"]==0 for a in result["assets"]),
                    "config_failure_before_http")
            return {"config_record":r,"errors":result["errors"],"stdout":identity(stream.getvalue().encode()),
                    "actual_network_calls":0}
        h.case(label,run)


def run_tests(ctx):
    h=Harness(CASE_IDS,ctx.event)
    previous=list(sys.path);sys.path.insert(0,str(ctx.source/"science"))
    errors=[]
    try:
        for index,function in enumerate((metadata_cases,projection_cases,trace_cases,adapter_cases,
                                        metric_cases,format_cases,outer_cases,fetch_cases)):
            try:
                function(h,ctx)
            except BaseException as error:
                errors.append({"group":index+1,"name":function.__name__,
                               "type":type(error).__name__,"message":str(error)})
    finally:
        sys.path[:]=previous
    report=h.finish()
    report["groups_planned"]=len(GROUPS)
    report["group_errors"]=errors
    report["passed"]=report["passed"] and not errors
    report["scope"]={"new_finite_cases_only":True,"original_npz_decodes":0,"model_instances":0,
        "forwards":0,"remote_acquisitions":0,"old_suite_runs":0,
        "synthetic_only_construct_calls":1,"production_candidate_construct_calls":0,
        "qualification_numpy_is_not_the_production_official_environment":True,
        "source_fixture_mutations_do_not_modify_frozen_source":True}
    return report
