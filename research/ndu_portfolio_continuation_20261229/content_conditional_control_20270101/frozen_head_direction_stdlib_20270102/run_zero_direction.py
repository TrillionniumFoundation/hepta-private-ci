"""One frozen train-ray qualification using saved words; no model or weight edit."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

from alpha_input_binding import (
    Meter, check_unchanged, decode_json, identity, load_train)
from exact_train_ray import construct_train_ray
from robust_direction_math import (
    A_H, BETA, LAMBDA, bound_direction, bounded_step_certificate, encoded)

SUPPORT_ORDER = (
    "original_common_value_guard",
    "bounded_sigmoid_MSE_mathematical_contract",
)
CAPS = {
    "float_words_attempted":270336, "float_words_completed":270336,
    "integer_rescalings_attempted":270336, "integer_rescalings_completed":270336,
    "train_rows_attempted":64, "train_rows_completed":64,
    "saved_hidden_logit_coordinates_attempted":262144,
    "saved_hidden_logit_coordinates_completed":262144,
    "exact_dot_terms_scheduled_upper":16777216, "exact_dot_terms_completed":16777216,
    "logit_square_terms_attempted":262144, "logit_square_terms_completed":262144,
    "target_moment_coordinates_attempted":262144, "target_moment_coordinates_completed":262144,
    "support_reports_attempted":2, "support_reports_completed":2,
    "quadratic_points_attempted":18, "quadratic_points_completed":18,
    "interval_quotients_attempted":16, "interval_quotients_completed":16,
    "step_certificates_attempted":2, "step_certificates_completed":2,
}
MAX_HEARTBEATS = 4292
MAX_EVENTS = 160


def control_read(path, expected, meter, cap=131072):
    p = Path(path)
    if p.resolve() != p or p.is_symlink() or not p.is_file() or not 1 <= p.stat().st_size <= cap:
        raise ValueError("bounded canonical control file")
    raw = p.read_bytes()
    meter["files_read"] += 1; meter["bytes_read"] += len(raw)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("control file identity")
    return raw


def check_work(work):
    if not set(work) <= set(CAPS):
        raise ValueError("undeclared algebra counter")
    if any(type(value) is not int or not 0 <= value <= CAPS[key] for key,value in work.items()):
        raise ValueError("declared finite algebra budget")


def exact_output_peak(value):
    """Observe serialized result objects, not all Fraction internal temporaries."""
    if isinstance(value,Fraction):
        return max(abs(value.numerator).bit_length(),value.denominator.bit_length())
    if type(value) is int:
        return abs(value).bit_length()
    if isinstance(value,dict):
        return max((exact_output_peak(x) for x in value.values()),default=0)
    if isinstance(value,(tuple,list)):
        return max((exact_output_peak(x) for x in value),default=0)
    return 0


def main():
    p = argparse.ArgumentParser()
    for name in ("inputs-map","inputs-map-sha256","bindings","bindings-sha256",
                 "source-freeze","source-freeze-sha256","output"):
        p.add_argument("--"+name,required=True)
    a = p.parse_args()
    from stdlib_binary64_profile import EXPECTED_PYTHON
    if sys.version.split()[0] != EXPECTED_PYTHON:
        raise ValueError("frozen exact Python for this one execution")
    if "torch" in sys.modules or "numpy" in sys.modules:
        raise ValueError("stdlib-only mathematical qualification")
    sys.set_int_max_str_digits(16384)
    root = Path(a.output)
    root.mkdir(mode=0o700,parents=False,exist_ok=False)
    private = root/"private"; private.mkdir(mode=0o700)
    for directory in (root.parent,root):
        directory_fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory_fd)
        finally:os.close(directory_fd)
    began = time.monotonic()
    work, input_meter, control_io = {}, Meter(), {"files_read":0,"bytes_read":0}
    events, heartbeat_count, last_reported_row = [], 0, -1
    private_artifacts = {}
    bound = reports = ray = None
    inputs_unchanged = False
    error = None
    output_work = {"documents_written":0,"bytes_written":0,"event_rows":0}
    profile_comparisons = reinterpretations_scheduled = reinterpretations_completed = 0
    def write(name,value):
        raw = (json.dumps(encoded(value),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        if len(raw)>4*1024**2:
            raise ValueError("per-result byte cap")
        with (root/name).open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        directory_fd=os.open((root/name).parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory_fd)
        finally:os.close(directory_fd)
        output_work["documents_written"]+=1; output_work["bytes_written"]+=len(raw)
        return identity(raw)
    def event(phase,**detail):
        if len(events)>=MAX_EVENTS:
            raise ValueError("bounded event stream")
        row={"index":len(events),"phase":phase,"seconds":time.monotonic()-began,**detail}
        raw=(json.dumps(row,sort_keys=True,allow_nan=False)+"\n").encode()
        if len(raw)>16384:
            raise ValueError("bounded event row")
        with (root/"EVENTS.jsonl").open("ab") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        if not events:
            directory_fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory_fd)
            finally:os.close(directory_fd)
        output_work["bytes_written"]+=len(raw);output_work["event_rows"]+=1
        events.append(row)
    def heartbeat():
        nonlocal heartbeat_count,last_reported_row
        heartbeat_count+=1
        if heartbeat_count>MAX_HEARTBEATS or time.monotonic()-began>180:
            raise ValueError("finite heartbeat/time budget")
        check_work(work)
        completed=work.get("train_rows_completed",0)
        if completed!=last_reported_row or heartbeat_count%128==0:
            event("exact_integer_scan",heartbeat_count=heartbeat_count,work=dict(work))
            last_reported_row=completed
    def read_control(path,expected):
        return control_read(path,expected,control_io)
    bindings_raw=inputs_raw=freeze_raw=None
    direction_status="NOT_COMPLETED"
    try:
        event("source_and_binding_identity")
        freeze_raw=read_control(a.source_freeze,a.source_freeze_sha256)
        freeze=decode_json(freeze_raw)
        if (freeze["schema"]!="hepta.zerohead-direction-execution-source.v2"
                or tuple(freeze["support_order"])!=SUPPORT_ORDER
                or freeze["primary_support"]!=SUPPORT_ORDER[0]
                or freeze["numeric_scope"]!="stored_binary64_as_exact_reals"
                or freeze["entry"]!=Path(__file__).name
                or freeze["narrow_support_actual_qualification_enabled"] is not False
                or freeze["narrow_report_is_conditional"] is not True):
            raise ValueError("fixed mathematical execution scope")
        bindings_raw=read_control(a.bindings,a.bindings_sha256)
        if identity(bindings_raw)!=freeze["files"]["INPUT_BINDINGS.json"]:
            raise ValueError("input bindings are in source closure")
        bindings=decode_json(bindings_raw)
        words=bindings["parameter_words"]
        for value,key in ((BETA,"beta_hex"),(A_H,"a_H_hex"),(LAMBDA,"lambda_hex")):
            profile_comparisons += 1
            if value != Fraction.from_float(float.fromhex(words[key])):
                raise ValueError("exact profile word")
        if (words["a_H_used_for_F_direction"] is not False
                or words["a_H_used_for_U_direction_enclosure"] is not True):
            raise ValueError("exact derivative roles")
        inputs_raw=read_control(a.inputs_map,a.inputs_map_sha256)
        input_map=decode_json(inputs_raw)
        if input_map["schema"]!="hepta.zerohead-direction-input-map.v1":
            raise ValueError("fixed private path-map schema")
        event("input_binding_started")
        bound=load_train(input_map["inputs"],bindings,input_meter)
        event("input_binding_completed",io=input_meter.snapshot())
        event("exact_train_ray_started")
        # Reinterpret authenticated IEEE-754 words; no floating arithmetic.
        values=[]
        for array in (bound.hidden,bound.weight,bound.bias):
            reinterpretations_scheduled += len(array.words)
            values.append(array.float_values())
            reinterpretations_completed += len(array.words)
        hidden,weight,bias=values
        speech_y,speech_dy,ray=construct_train_ray(
            hidden,weight,bias,bound.pcm_int16,bound.lengths,work,heartbeat)
        check_work(work)
        valid=sum(bound.lengths)
        expected_heartbeats=196+sum((length+63)//64 for length in bound.lengths)
        expected={
            "float_words_completed":270336,"integer_rescalings_completed":270336,
            "train_rows_completed":64,"saved_hidden_logit_coordinates_completed":valid,
            "exact_dot_terms_completed":64*valid,
            "logit_square_terms_completed":valid,"target_moment_coordinates_completed":valid}
        if heartbeat_count!=expected_heartbeats or any(work.get(k)!=v for k,v in expected.items()):
            raise ValueError("actual fixed-shape affine work reconciliation")
        private_artifacts["EXACT_TRAIN_RAY.private.json"]=write("private/EXACT_TRAIN_RAY.private.json",{
            "speech_zero_atoms":speech_y,"speech_direction_atoms":speech_dy,
            "ray":ray,"lengths":bound.lengths,"input_bindings_identity":identity(bindings_raw),
            "numeric_scope":"stored_binary64_as_exact_reals"})
        event("exact_train_ray_completed",work=dict(work))
        reports=[]
        # Both supports are declared before data execution. Narrow support cannot
        # replace or rescue the original guard's primary outcome.
        for support_key in SUPPORT_ORDER:
            event("support_report_started",support_key=support_key)
            direction=bound_direction(speech_y,speech_dy,support_key,work)
            step=bounded_step_certificate(direction,ray,work)
            check_work(work)
            reports.append({"direction":direction,"mathematical_step_certificate":step,
                "actual_support_qualification_enabled":support_key==SUPPORT_ORDER[0],
                "conditional_mathematical_report":support_key!=SUPPORT_ORDER[0]})
            event("support_report_completed",support_key=support_key,
                  decision=direction["decision"],step_status=step["status"],work=dict(work))
        if (work.get("support_reports_completed")!=2 or work.get("step_certificates_completed")!=2
                or work.get("interval_quotients_completed")!=16):
            raise ValueError("both fixed support reports completed once")
        for key in tuple(work):
            if key.endswith("_attempted"):
                other=key[:-len("_attempted")]+"_completed"
                if other in work and work[key]!=work[other]:
                    raise ValueError("all scheduled mathematical operations completed")
        direction_status=reports[0]["direction"]["decision"]
        if any(r["direction"]["support_key"]!=k for r,k in zip(reports,SUPPORT_ORDER)):
            raise ValueError("unchanged support ordering")
        event("algebra_completed",primary_direction_status=direction_status,work=dict(work))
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
            "schema":"hepta.zerohead-direction-actual.v2",
            "functional_completion":error is None and reports is not None and inputs_unchanged,
            "source_freeze_sha256":a.source_freeze_sha256,
            "input_bindings_identity":None if bindings_raw is None else identity(bindings_raw),
            "inputs_unchanged":inputs_unchanged,
            "primary_support":SUPPORT_ORDER[0],"support_order":SUPPORT_ORDER,
            "narrow_support_actual_qualification_enabled":False,
            "narrow_report_is_conditional":True,
            "direction_status":direction_status,"reports":reports,"ray":ray,
            "numeric_scope":"exact-real empirical objective on saved F64 words, not rounded NumPy/Torch replay",
            "readout_roundoff_or_backbone_real_arithmetic_certified":False,
            "finite_weight_edit_performed":False,"weights_written":0,
            "model_calls":0,"tanh_calls":0,"fits_or_svd":0,"ndu_inverse_roots":0,
            "sqrt_or_isqrt_calls":0,"validation_test_numeric_inputs_read":False,
            "image_atoms_read_or_reconstructed":False,
            "new_OOF_direction_computed":False,
            "old_validation_test_previously_exposed":True,
            "encoder_pretrained_on_original_training_speakers":True,
            "production_adoption_authorized":False,
            "numpy_imported":"numpy" in sys.modules,"torch_imported":"torch" in sys.modules,
            "profile_word_exact_comparisons":profile_comparisons,
            "input_binary64_reinterpretations_scheduled_upper":reinterpretations_scheduled,
            "input_binary64_reinterpretations_completed":reinterpretations_completed,
            "work":dict(work),"work_caps":CAPS,"heartbeat_count":heartbeat_count,
            "input_io":input_meter.snapshot(),"control_io":control_io,
            "output_io_before_result":dict(output_work),
            "exact_serialized_result_max_integer_bits":exact_output_peak((reports,ray)),
            "integer_bit_observation_scope":"serialized output objects; not all Fraction internal temporaries",
            "integer_decimal_serialization_digit_limit":sys.get_int_max_str_digits(),
            "private_artifacts":private_artifacts,
            "seconds":time.monotonic()-began,
            "error":None if error is None else {"type":error["type"]}}
        write("RESULT.json",result)
        print(json.dumps({k:result[k] for k in ("functional_completion","direction_status","seconds")},sort_keys=True))
    return 0 if result["functional_completion"] else 1

if __name__=="__main__":
    raise SystemExit(main())
