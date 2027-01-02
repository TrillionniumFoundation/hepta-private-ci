"""One fixed four-OOF output-direction qualification; no model or candidate selection."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

from oof_input_binding import Meter, RIDGES, check_unchanged, decode_json, identity, load_oof
from exact_output_rays import construct_output_rays
from robust_direction_math import A_H, BETA, LAMBDA, bound_direction, encoded

SUPPORT_ORDER = ("original_common_value_guard",)
BASE_CAPS = {
    "target_rows":64, "target_square_terms":262144,
    "output_rays":4, "output_rows":256, "output_words":1048576,
    "target_products":1048576, "output_square_terms":1048576,
    "support_reports":4, "quadratic_points":36, "interval_quotients":32,
}
CAPS = {name+suffix:value for name,value in BASE_CAPS.items()
        for suffix in ("_attempted","_completed")}
MAX_HEARTBEATS = 320
MAX_EVENTS = 128


def control_read(path, expected, meter, cap=131072):
    p = Path(path)
    if p.resolve()!=p or p.is_symlink() or not p.is_file() or not 1<=p.stat().st_size<=cap:
        raise ValueError("bounded canonical control file")
    raw=p.read_bytes();meter["files_read"]+=1;meter["bytes_read"]+=len(raw)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("control file identity")
    return raw


def check_work(work):
    if not set(work)<=set(CAPS):
        raise ValueError("undeclared exact operation")
    if any(type(v) is not int or not 0<=v<=CAPS[k] for k,v in work.items()):
        raise ValueError("declared exact operation budget")


def exact_output_peak(value):
    if isinstance(value,Fraction):
        return max(abs(value.numerator).bit_length(),value.denominator.bit_length())
    if type(value) is int:
        return abs(value).bit_length()
    if isinstance(value,dict):
        return max((exact_output_peak(v) for v in value.values()),default=0)
    if isinstance(value,(tuple,list)):
        return max((exact_output_peak(v) for v in value),default=0)
    return 0


def main():
    p=argparse.ArgumentParser()
    for name in ("inputs-map","inputs-map-sha256","bindings","bindings-sha256",
                 "source-freeze","source-freeze-sha256","output"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    from stdlib_binary64_profile import EXPECTED_PYTHON
    if sys.version.split()[0]!=EXPECTED_PYTHON or "torch" in sys.modules or "numpy" in sys.modules:
        raise ValueError("frozen stdlib-only interpreter")
    sys.set_int_max_str_digits(16384)
    root=Path(a.output);root.mkdir(mode=0o700,parents=False,exist_ok=False)
    (root/"private").mkdir(mode=0o700)
    for directory in (root.parent,root):
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    began=time.monotonic()
    work,input_meter,control_io={},Meter(),{"files_read":0,"bytes_read":0}
    events,heartbeat_count,last_reported_row=[],0,-1
    private_artifacts={}
    bound=rays=polynomial_summary=None
    reports=[]
    inputs_unchanged=False
    error=None
    bindings_raw=inputs_raw=freeze_raw=None
    direction_status=["NOT_COMPLETED"]*4
    output_work={"documents_written":0,"bytes_written":0,"event_rows":0}
    profile_comparisons=0

    def write(name,value):
        raw=(json.dumps(encoded(value),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        if len(raw)>4*1024**2:
            raise ValueError("per-result byte cap")
        with (root/name).open("xb") as f:
            if f.write(raw)!=len(raw):raise OSError("short result write")
            f.flush();os.fsync(f.fileno())
        fd=os.open((root/name).parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        output_work["documents_written"]+=1;output_work["bytes_written"]+=len(raw)
        return identity(raw)

    def event(phase,**detail):
        if len(events)>=MAX_EVENTS:raise ValueError("bounded event stream")
        row={"index":len(events),"phase":phase,"seconds":time.monotonic()-began,**detail}
        raw=(json.dumps(row,sort_keys=True,allow_nan=False)+"\n").encode()
        if len(raw)>16384:raise ValueError("bounded event row")
        with (root/"EVENTS.jsonl").open("ab") as f:
            if f.write(raw)!=len(raw):raise OSError("short event write")
            f.flush();os.fsync(f.fileno())
        if not events:
            fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        output_work["bytes_written"]+=len(raw);output_work["event_rows"]+=1
        events.append(row)

    def heartbeat():
        nonlocal heartbeat_count,last_reported_row
        heartbeat_count+=1
        if heartbeat_count>MAX_HEARTBEATS or time.monotonic()-began>180:
            raise ValueError("finite time and heartbeat budget")
        check_work(work)
        completed=work.get("output_rows_completed",0)
        if (completed!=last_reported_row and completed%8==0) or heartbeat_count%64==0:
            event("exact_output_scan",heartbeat_count=heartbeat_count,work=dict(work))
            last_reported_row=completed

    try:
        event("source_and_binding_identity")
        freeze_raw=control_read(a.source_freeze,a.source_freeze_sha256,control_io)
        freeze=decode_json(freeze_raw)
        if (freeze["schema"]!="hepta.oof-output-direction-execution-source.v1"
                or tuple(freeze["support_order"])!=SUPPORT_ORDER
                or freeze["primary_support"]!=SUPPORT_ORDER[0]
                or freeze["numeric_scope"]!="stored_binary64_as_exact_reals"
                or freeze["output_path"]!="alpha_times_stored_post_tanh_output"
                or freeze["all_four_rays_predeclared"] is not True
                or freeze["select_lambda_or_alpha"] is not False
                or freeze["entry"]!=Path(__file__).name):
            raise ValueError("fixed mathematical execution scope")
        bindings_raw=control_read(a.bindings,a.bindings_sha256,control_io)
        if identity(bindings_raw)!=freeze["files"]["INPUT_BINDINGS.json"]:
            raise ValueError("input bindings in source closure")
        bindings=decode_json(bindings_raw)
        words=bindings["parameter_words"]
        for value,key in ((BETA,"beta_hex"),(A_H,"a_H_hex"),(LAMBDA,"lambda_hex")):
            profile_comparisons+=1
            if value!=Fraction.from_float(float.fromhex(words[key])):
                raise ValueError("unchanged exact common-value parameter")
        if words["a_H_used_for_F_direction"] is not False or words["a_H_used_for_U_direction_enclosure"] is not True:
            raise ValueError("exact derivative roles")
        inputs_raw=control_read(a.inputs_map,a.inputs_map_sha256,control_io)
        input_map=decode_json(inputs_raw)
        if input_map["schema"]!="hepta.oof-output-direction-input-map.v1":
            raise ValueError("fixed private input map")
        event("input_binding_started")
        bound=load_oof(input_map["inputs"],bindings,input_meter)
        event("input_binding_completed",io=input_meter.snapshot())
        event("four_output_rays_started")
        rays,polynomial_summary=construct_output_rays(
            tuple(x.words for x in bound.outputs),bound.pcm_int16,bound.lengths,work,heartbeat)
        check_work(work)
        valid=sum(bound.lengths)
        expected={"target_rows_completed":64,"target_square_terms_completed":valid,
                  "output_rays_completed":4,"output_rows_completed":256,
                  "output_words_completed":4*valid,"target_products_completed":4*valid,
                  "output_square_terms_completed":4*valid}
        if heartbeat_count!=320 or any(work.get(k)!=v for k,v in expected.items()):
            raise ValueError("all shared-target and four-output operations reconcile")
        private_artifacts["EXACT_OOF_RAYS.private.json"]=write("private/EXACT_OOF_RAYS.private.json",{
            "rays":rays,"lengths":bound.lengths,"ridge_order":RIDGES,
            "polynomial_summary":polynomial_summary,
            "input_bindings_identity":identity(bindings_raw),
            "numeric_scope":"stored_binary64_as_exact_reals",
            "no_new_model_or_inverse_root":True})
        event("four_output_rays_completed",work=dict(work))
        for index,(ridge,ray) in enumerate(zip(RIDGES,rays)):
            event("direction_started",index=index,ridge=ridge)
            direction=bound_direction(ray["speech_y_zero"],ray["speech_dy_zero"],SUPPORT_ORDER[0],work)
            # The inherited kernel supplies the derivative enclosure only.
            # Its old fullfit/global-ray metadata is outside this new contract.
            direction.pop("zero_is_global_max_on_declared_ray")
            direction.update(scope="one fixed stored OOF post-tanh output ray at zero",
                             OOF_derivative_computed=True,
                             output_path="alpha_times_stored_post_tanh_output",
                             head_scaling_equivalence_claimed=False,
                             global_simplex_optimality_claimed=False)
            check_work(work)
            reports.append({"index":index,"ridge":ridge,"direction":direction})
            direction_status[index]=direction["decision"]
            event("direction_completed",index=index,ridge=ridge,
                  decision=direction["decision"],work=dict(work))
        if (len(reports)!=4 or work.get("support_reports_completed")!=4
                or work.get("interval_quotients_completed")!=32):
            raise ValueError("all four declared directions completed")
        for key,value in work.items():
            if key.endswith("_attempted") and value!=work.get(key[:-10]+"_completed"):
                raise ValueError("actual attempt/completion equality")
        event("algebra_completed",direction_status=direction_status,work=dict(work))
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc)[:1024],
               "traceback":traceback.format_exc()[-16384:]}
        write("private/ERROR.private.json",error)
        event("failure",error_type=type(exc).__name__,work=dict(work))
    finally:
        if bound is not None:
            try:
                inputs_unchanged=check_unchanged(input_map["inputs"],bindings,bound,input_meter)
                event("input_postcheck_completed",unchanged=inputs_unchanged,io=input_meter.snapshot())
            except BaseException as exc:
                if error is None:
                    error={"type":type(exc).__name__,"message":str(exc)[:1024],
                           "traceback":traceback.format_exc()[-16384:]}
                    write("private/POSTCHECK_ERROR.private.json",error)
                event("input_postcheck_failed",error_type=type(exc).__name__)
        result={
            "schema":"hepta.oof-output-direction-actual.v1",
            "functional_completion":error is None and len(reports)==4 and inputs_unchanged,
            "source_freeze_sha256":a.source_freeze_sha256,
            "input_bindings_identity":None if bindings_raw is None else identity(bindings_raw),
            "inputs_unchanged":inputs_unchanged,"primary_support":SUPPORT_ORDER[0],
            "ridge_order":RIDGES,"direction_status":direction_status,"reports":reports,
            "output_polynomial_summary":polynomial_summary,
            "numeric_scope":"exact-real empirical objective on saved F64 output words",
            "output_path":"alpha_times_stored_post_tanh_output",
            "head_scaling_equivalence_claimed":False,"global_simplex_optimality_claimed":False,
            "alpha_selected":None,"lambda_selected":None,"finite_step_selected":False,
            "new_OOF_direction_computed":error is None and len(reports)==4,
            "finite_weight_edit_performed":False,"weights_written":0,
            "model_calls":0,"tanh_calls":0,"fits_or_svd":0,"ndu_inverse_roots":0,
            "sqrt_or_isqrt_calls":0,"validation_test_numeric_inputs_read":False,
            "old_OOF_summaries_used_for_new_numeric_decision":False,
            "image_atoms_read_or_reconstructed":False,
            "old_validation_test_previously_exposed":True,
            "OOF_previously_used_for_lambda_selection":True,
            "encoder_pretrained_on_original_training_speakers":True,
            "production_adoption_authorized":False,
            "numpy_imported":"numpy" in sys.modules,"torch_imported":"torch" in sys.modules,
            "parameter_word_exact_comparisons":profile_comparisons,
            "work":dict(work),"work_caps":CAPS,"heartbeat_count":heartbeat_count,
            "input_io":input_meter.snapshot(),"control_io":control_io,
            "output_io_before_result":dict(output_work),
            "exact_serialized_result_max_integer_bits":exact_output_peak((reports,rays)),
            "integer_bit_observation_scope":"serialized output objects, not all internal temporaries",
            "private_artifacts":private_artifacts,"seconds":time.monotonic()-began,
            "error":None if error is None else {"type":error["type"]}}
        write("RESULT.json",result)
        print(json.dumps({k:result[k] for k in ("functional_completion","direction_status","seconds")},sort_keys=True),flush=True)
    return 0 if result["functional_completion"] else 1


if __name__=="__main__":
    raise SystemExit(main())
