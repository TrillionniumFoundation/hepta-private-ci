# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Observe the exact original norm inputs, restore private state, then seal bytes.

Definitions only; no torch import, model construction or input read at import.
"""
from __future__ import annotations
import json,math,struct,sys,time
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from fullnorm_common import need,sha,wire,create,finite_image,LAYERS
from pocket_scorer3_bytes import FixedPlan,A_NAME,FACTOR_NAMES
from original_parent_budget import OriginalParentBudgetProbe

@dataclass(frozen=True)
class CapturedImages:
    selection: str
    plan_binding_json: bytes
    parent_raw: tuple
    candidate_raw: tuple
    original_norm_json: bytes
    observation_json: bytes

def capture_same_original_images(torch,context,oracle,plan,*,deadline,counters):
    need(type(plan) is FixedPlan,"EXACT_ORIGINAL_FIXED_PLAN")
    need(time.monotonic()<deadline-8,"CAPTURE_RESTORE_RESERVE")
    # Reuse only its exact source/shape/parent/base/factor checks. Its historical
    # verify_native_a method is not called: this stage installs saved bytes, not
    # a newly native-patched A, and labels that distinction explicitly.
    probe=OriginalParentBudgetProbe(torch,context,oracle,plan)
    need(tuple(probe.adapters)==tuple(n for n,_,_ in LAYERS)
         and tuple(probe.parents)==tuple(n for n,_,_ in LAYERS),
         "ORIGINAL_ORDERED_THREE_LAYER_DOMAIN")
    model=context["modules"]["model"];resident=context["modules"]["resident_model"]
    norm=model.TradingDecisionCell.norm_report
    need(int.from_bytes(struct.pack("<d",model.PROFILE["per_layer_relative_limit"]),"little")==0x3f747ae147ae147b
      and int.from_bytes(struct.pack("<d",model.PROFILE["global_relative_limit"]),"little")==0x3f647ae147ae147b,
      "EXACT_ORIGINAL_BINARY64_THRESHOLDS")
    row_code=model.RowLoRALinear.full_effective_weight.__code__
    act_code=resident.MaskedActionLinear.full_effective_weight.__code__
    receiver=SimpleNamespace(adapters=probe.adapters,parent_effective=probe.parents)
    expected={}
    for i,(name,shape,n) in enumerate(LAYERS):
        a=probe.adapters[name]
        method=a.full_effective_weight
        code=row_code if i<2 else act_code
        need(method.__self__ is a and method.__func__.__code__ is code,
             "EXACT_UNMODIFIED_ORIGINAL_EFFECTIVE_METHOD")
        expected[id(a)]=(name,shape,n,code,a)
    parents=tuple(oracle.tensor_bytes(probe.parents[n]) for n,_,_ in LAYERS)
    for (name,shape,n),raw in zip(LAYERS,parents):
        finite_image(raw,n)
        d=plan.binding["parent_effective_anchors"][name]
        need(len(raw)==d["bytes"] and sha(raw)==d["sha256"],
             "FULL_ORIGINAL_PARENT_RAW_ANCHOR")
    need(sys.getprofile() is None,"CAPTURE_REQUIRES_NO_OTHER_PROFILE_OBSERVER")
    need(type(counters) is dict and not counters,"FRESH_SHARED_CAPTURE_COUNTERS")
    counters.update({"original_norm_attempts":0,"original_norm_returns":0,
      "effective_entries":0,"effective_returns":0,"saved_A_install_attempts":0,
      "saved_A_install_completed":0,"restore_attempts":0,"restore_completed":0})
    counts=counters
    active={};norm_frame=None;captured={};order=[]
    def observe(frame,event,arg):
        nonlocal norm_frame
        if event not in ("call","return"):return
        name=frame.f_code.co_name
        if name not in ("norm_report","full_effective_weight"):return
        if frame.f_code is norm.__code__:
            need(frame.f_locals.get("self") is receiver,"EXACT_NORM_RECEIVER")
            if event=="call":
                need(norm_frame is None and counts["original_norm_attempts"]==1,
                     "ONE_DIRECT_ORIGINAL_NORM_CALL")
                norm_frame=frame
            else:
                need(norm_frame is frame,"NORM_RETURN_FRAME_IDENTITY")
                norm_frame=None
            return
        if frame.f_code not in (row_code,act_code):return
        obj=frame.f_locals.get("self");item=expected.get(id(obj))
        need(item is not None and item[4] is obj and item[3] is frame.f_code
             and frame.f_back is norm_frame and norm_frame is not None,
             "DIRECT_ORIGINAL_NORM_EFFECTIVE_CHILD_ONLY")
        layer,shape,n,_,_=item;key=id(frame)
        if event=="call":
            need(layer not in captured and key not in active,"NO_DUPLICATE_EFFECTIVE_CALL")
            need(counts["effective_entries"]<3 and layer==LAYERS[counts["effective_entries"]][0],
                 "ORIGINAL_LAYER_CALL_ORDER")
            counts["effective_entries"]+=1;active[key]=layer
            return
        need(active.pop(key,None)==layer and arg is not None,"COMPLETE_EFFECTIVE_RETURN")
        need(isinstance(arg,torch.Tensor) and arg.dtype==torch.float32
             and arg.device.type=="cpu" and tuple(arg.shape)==shape
             and arg.is_contiguous() and not arg.requires_grad,
             "ACTUAL_ORIGINAL_F32_RETURN_TENSOR")
        raw=oracle.tensor_bytes(arg)
        finite_image(raw,n)
        need(len(raw)==4*n,"COMPLETE_RETURN_BYTES")
        captured[layer]=raw;order.append(layer);counts["effective_returns"]+=1
        # No replacement return: Python's profiler ignores this value. We have
        # not called full_effective_weight or norm_report a second time.
    report=None;restored=False
    probe.last_restore_verified=False
    try:
        need(probe.factor_bytes()==probe.initial_factors
             and probe.immutable_bytes()==probe.base_bytes
             and probe.a.data_ptr()==probe.pointer,"UNCHANGED_PRIVATE_RECEIVER")
        probe._check_parent_anchors()
        counts["saved_A_install_attempts"]+=1
        with torch.no_grad():
            probe.a.copy_(context["tensor"](plan.selected_a,(1,768)))
        counts["saved_A_install_completed"]+=1
        need(oracle.tensor_bytes(probe.a)==plan.selected_a
             and probe.a.data_ptr()==probe.pointer,"EXACT_SAVED_A_PRIVATE_INSTALL")
        counts["original_norm_attempts"]+=1
        sys.setprofile(observe)
        try:
            report=norm(receiver)
            counts["original_norm_returns"]+=1
        finally:sys.setprofile(None)
        need(not active and norm_frame is None and len(captured)==3
             and counts["effective_entries"]==counts["effective_returns"]==3
             and order==[n for n,_,_ in LAYERS],"THREE_COMPLETE_SAME_CALL_INPUTS")
        need(set(report["layers"])==set(captured)
             and type(report["within_profile"]) is bool
             and math.isfinite(report["global_relative_l2"]),
             "ORIGINAL_REPORT_DOMAIN")
        for name,_,_ in LAYERS:
            row=report["layers"][name]
            need(all(type(row[k]) in (int,float) and math.isfinite(row[k])
                     for k in ("delta_squared","base_squared","relative_l2"))
                 and row["base_squared"]>0 and row["delta_squared"]>=0,
                 "ORIGINAL_FINITE_POSITIVE_PARENT_REPORT")
        need(tuple(oracle.tensor_bytes(probe.parents[n]) for n,_,_ in LAYERS)==parents,
             "PARENT_BYTES_UNCHANGED_DURING_ORIGINAL_READ")
    finally:
        sys.setprofile(None)
        counts["restore_attempts"]+=1
        with torch.no_grad():
            probe.a.copy_(context["tensor"](plan.before_a,(1,768)))
        counts["restore_completed"]+=1
        need(probe.a.data_ptr()==probe.pointer
             and probe.factor_bytes()==probe.initial_factors
             and probe.immutable_bytes()==probe.base_bytes,
             "PRIVATE_EXACT_FACTOR_BASE_BIAS_RESTORE")
        probe._check_parent_anchors()
        need(tuple(oracle.tensor_bytes(probe.parents[n]) for n,_,_ in LAYERS)==parents,
             "PRIVATE_EXACT_PARENT_RESTORE")
        for item in expected.values():
            method=item[4].full_effective_weight
            need(method.__self__ is item[4] and method.__func__.__code__ is item[3],
                 "ORIGINAL_METHODS_NOT_REPLACED")
        need(model.TradingDecisionCell.norm_report is norm,"ORIGINAL_NORM_FUNCTION_NOT_REPLACED")
        restored=True;probe.last_restore_verified=True
    need(restored and report is not None and time.monotonic()<deadline,
         "CAPTURE_RESTORED_AND_COMPLETED_BEFORE_DEADLINE")
    observation={"schema":"hepta.full-image-exact-norm582.same-image-observation.v1",
      "counts":counts,"layer_order":order,"original_norm_unchanged":True,
      "same_call_full_effective_tensor_returns":True,
      "parent_before_after_raw_identical":True,"private_A_pointer_unchanged":True,
      "all_six_factors_base_bias_parent_restored":True,
      "source_of_A":"ALREADY_SAVED_SELECTED_ADAPTER_NOT_A_NEW_NATIVE_PATCH",
      "concurrent_private_tensor_mutation_excluded":True,
      "observer_recomputes_effective":False,"NN_constructors":0,
      "forward_calls":0,"new_HIA_native_calls":0,"production_applied":False}
    return CapturedImages(plan.name,plan.binding_json,parents,
           tuple(captured[n] for n,_,_ in LAYERS),wire(report),wire(observation))

def persist_capture(capture,out,*,deadline):
    need(type(capture) is CapturedImages and time.monotonic()<deadline,
         "EXACT_CAPTURE_RETURN")
    root=Path(out);root.mkdir(mode=0o700,exist_ok=False)
    files=[]
    for role,images in (("parent",capture.parent_raw),("candidate",capture.candidate_raw)):
        for (layer,shape,n),raw in zip(LAYERS,images):
            need(time.monotonic()<deadline,"CAPTURE_OUTPUT_DEADLINE")
            finite_image(raw,n)
            name=layer.replace(".","_")+"."+role+".f32le"
            d=create(root/name,raw)
            files.append(dict(d,role=role,layer=layer,shape=list(shape),words=n,
                              dtype="<f4",layout="C_CONTIGUOUS_LITTLE_ENDIAN_RAW_WORDS"))
    original=create(root/"ORIGINAL_NORM_REPORT.json",capture.original_norm_json)
    observation=create(root/"SAME_IMAGE_OBSERVATION.json",capture.observation_json)
    result={"schema":"hepta.full-image-exact-norm582.capture.v1",
      "selection":capture.selection,"fixed_plan":json.loads(capture.plan_binding_json),
      "images":files,"total_original_F32_image_bytes":4728832,
      "original_norm_report":original,"same_image_observation":observation,
      "restored_before_any_HIA_call":True,"original_cpu_gate_accepted":
          json.loads(capture.original_norm_json)["within_profile"],
      "same_image_is_not_forward_equivalence":True,"production_adoption_count":0}
    descriptor=create(root/"CAPTURE.json",wire(result))
    need(time.monotonic()<deadline,"CAPTURE_FINAL_FSYNC_DEADLINE")
    return result,descriptor
