"""Compare a sealed FP64 checkpoint with an actual FP32 network forward.

Default CLI uses official training rows. Test evaluation requires the selected
checkpoint's hash to match a supplied pretest seal. No training or model
selection occurs, and output is written to a separate diagnostic directory.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from primal import FinitePrecisionPrimal, REFERENCE, SHAPES


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_reference(root=REFERENCE):
    spec = importlib.util.spec_from_file_location("_fp32_diagnostic_reference",Path(root)/"classifier.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def convert(rows):
    xy = rows[:,:16].astype(np.float64).reshape(-1,8,2)/50.-1.
    change = np.concatenate([np.zeros_like(xy[:,:1]),np.diff(xy,axis=1)],axis=1)
    position = np.broadcast_to(np.linspace(-1,1,8)[None,:,None],(*xy.shape[:2],1))
    return np.repeat(np.concatenate([xy,change,position],axis=-1),2,axis=1),rows[:,-1].astype(int)


def head_error_analysis(params,phi64,phi32,logits64,logits32):
    """Exact-real affine perturbation bound plus measured FP32 head arithmetic.

    All analysis arithmetic is FP64 after the actual FP32 inference completes;
    it is not part of the claimed FP32 execution path.
    """
    c = params["center"]
    scale = params["scale"]
    w = params["readout"]
    bias = params["offset"]
    p32 = {k:v.astype(np.float32).astype(np.float64) for k,v in params.items()}
    phi32 = phi32.astype(np.float64)
    logits32 = logits32.astype(np.float64)
    a = w/scale[:,None]
    a32 = p32["readout"]/p32["scale"][:,None]
    delta_phi = phi32-phi64
    feature_only = delta_phi@a
    center_only = -(p32["center"]-c)@a
    head_parameter = (phi32-p32["center"])@(a32-a)
    offset = p32["offset"]-bias
    ideal32head = (phi32-p32["center"])@a32+p32["offset"]
    arithmetic = logits32-ideal32head
    decomposition = feature_only+center_only+head_parameter+offset+arithmetic
    actual = logits32-logits64
    # FP64 reference computes divide then matmul; the algebraic A form may
    # differ by a final FP64 rounding unit, explicitly measured below.
    exact_reference_head = (phi64-c)@a+bias
    reference_arithmetic = exact_reference_head-logits64
    decomposition += reference_arithmetic
    envelope = (abs(delta_phi)@abs(a)+abs(p32["center"]-c)@abs(a)
                +abs(phi32-p32["center"])@abs(a32-a)+abs(offset)+abs(arithmetic)
                +abs(reference_arithmetic))
    per_class_amplification = np.sum(abs(a),axis=0)
    order = np.argsort(logits64,axis=1)
    chosen, runner_up = order[:,-1],order[:,-2]
    margin = logits64[np.arange(len(logits64)),chosen]-logits64[np.arange(len(logits64)),runner_up]
    maximum_bound = np.max(envelope,axis=1)
    sufficient_unchanged = margin > 2*maximum_bound
    changed = logits64.argmax(1) != logits32.argmax(1)
    assert not np.any(changed&sufficient_unchanged)
    numerical_slack = float(np.max(abs(decomposition-actual)))
    return dict(
        affine_feature_linf_to_logit_linf=float(per_class_amplification.max()),
        affine_feature_linf_to_each_logit=per_class_amplification.tolist(),
        scale_min=float(scale.min()),scale_max=float(scale.max()),
        feature_error_max=float(abs(delta_phi).max()),
        feature_error_by_dimension=np.max(abs(delta_phi),axis=0).tolist(),
        feature_error_over_scale_max=float(np.max(abs(delta_phi)/scale)),
        fixed_head_feature_error_logit_max=float(abs(feature_only).max()),
        center_quantization_logit_max=float(abs(center_only).max()),
        head_weight_scale_quantization_logit_max=float(abs(head_parameter).max()),
        offset_quantization_max=float(abs(offset).max()),
        fp32_head_arithmetic_error_max=float(abs(arithmetic).max()),
        fp64_reference_arithmetic_error_max=float(abs(reference_arithmetic).max()),
        total_logit_error_max=float(abs(actual).max()),
        total_logit_error_mean=float(abs(actual).mean()),
        algebraic_bound_max=float(envelope.max()),
        bound_max_violation=float(np.max(abs(actual)-envelope)),
        decomposition_numerical_slack=numerical_slack,
        argmax_changed_count=int(changed.sum()),
        argmax_changed_fraction=float(changed.mean()),
        margin_sufficient_unchanged_count=int(sufficient_unchanged.sum()),
        fp64_feature_unique_rows=int(len(np.unique(phi64,axis=0))),
        fp32_feature_unique_rows=int(len(np.unique(phi32,axis=0))),
        fp64_feature_standard_deviation=phi64.std(0).tolist(),
        fp32_feature_standard_deviation=phi32.std(0).tolist(),
        fp32_stored_centers=p32["center"].tolist(),
        center_ulp_fp32=np.spacing(params["center"].astype(np.float32)).astype(np.float64).tolist())


def compare(params,inputs,pricing="live",arm="moving_boundary",batch_size=256,reference_root=REFERENCE):
    reference = load_reference(reference_root)
    net64 = reference.Network(pricing=pricing,arm=arm)
    net32 = FinitePrecisionPrimal(pricing=pricing,arm=arm,
                                 geometry_path=Path(reference_root)/"upstream/varpro_pilot/source/geometry.npz")
    out64,out32,features64,features32 = [],[],[],[]
    mass64,mass32,minimum32,state_error,value_error = 0.,0.,0.,0.,0.
    for start in range(0,len(inputs),batch_size):
        x = inputs[start:start+batch_size]
        old,new = net64.forward(params,x),net32.forward(params,x)
        out64.append(old["prediction"])
        out32.append(new["prediction"])
        features64.append(old["features"])
        features32.append(new["features"])
        mass64=max(mass64,old["mass_error"])
        mass32=max(mass32,new["mass_error"])
        minimum32=min(minimum32,new["minimum_state"])
        state_error=max(state_error,float(np.max(abs(new["final_state"].astype(np.float64)-old["final_state"]))))
        value_error=max(value_error,float(np.max(abs(new["final_value_fields"].astype(np.float64)-old["final_value_fields"]))))
    logits64,logits32 = np.concatenate(out64),np.concatenate(out32)
    phi64,phi32 = np.concatenate(features64),np.concatenate(features32)
    report = head_error_analysis(params,phi64,phi32,logits64,logits32)
    report.update(pricing=pricing,arm=arm,examples=len(inputs),internal_steps=inputs.shape[1],
                  fp64_mass_error=mass64,fp32_mass_error=mass32,fp32_minimum_state=minimum32,
                  final_state_max_error=state_error,final_value_field_max_error=value_error,
                  fp32_minimum_renewal_denominator=net32.minimum_renewal_denominator,
                  fp32_mass_satisfies_original_fp64_gate=mass32<=1e-9 and minimum32>=-1e-13,
                  diagnostic_mass_gate=dict(mass_tolerance=1e-4,negative_tolerance=1e-7,
                                            passed=mass32<=1e-4 and minimum32>=-1e-7,
                                            purpose="Diagnostic only; not production acceptance or task-quality evidence"),
                  all_primal_arithmetic_dtype="float32",dtype_audit_counts=net32.audit,
                  source_sha256={"reference_classifier.py":sha256(Path(reference_root)/"classifier.py"),
                                 "primal.py":sha256(Path(__file__).with_name("primal.py")),
                                 "diagnose.py":sha256(__file__)})
    return report,dict(logits_fp64=logits64,logits_fp32=logits32,features_fp64=phi64,features_fp32=phi32)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--checkpoint",type=Path,required=True)
    parser.add_argument("--pricing",choices=("live","frozen"),required=True)
    parser.add_argument("--arm",choices=("moving_boundary","current_control"),default="moving_boundary")
    parser.add_argument("--reference-root",type=Path,default=REFERENCE)
    parser.add_argument("--data",type=Path,default=REFERENCE/"data/pendigits_u8.npz")
    parser.add_argument("--split",choices=("train","test"),default="train")
    parser.add_argument("--pretest-seal",type=Path)
    parser.add_argument("--limit",type=int)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh diagnostic output directory")
    if args.split=="test":
        if args.pretest_seal is None:
            raise ValueError("Test diagnostic requires the completed candidate pretest seal")
        seal=json.loads(args.pretest_seal.read_text())
        if seal.get(args.checkpoint.name)!=sha256(args.checkpoint):
            raise ValueError("Checkpoint does not match pretest seal")
    with np.load(args.checkpoint,allow_pickle=False) as data:
        params={k:data[k].copy() for k in SHAPES}
    with np.load(args.data,allow_pickle=False) as data:
        rows=data[args.split].copy()
    if args.limit is not None:
        if args.limit<1:
            raise ValueError("Positive limit required")
        rows=rows[:args.limit]
    inputs,labels=convert(rows)
    report,arrays=compare(params,inputs,args.pricing,args.arm,reference_root=args.reference_root)
    report.update(checkpoint_sha256=sha256(args.checkpoint),data_sha256=sha256(args.data),split=args.split,
                  fp64_accuracy=float(np.mean(arrays["logits_fp64"].argmax(1)==labels)),
                  fp32_accuracy=float(np.mean(arrays["logits_fp32"].argmax(1)==labels)),
                  interpretation="Precision diagnostic of a fixed sealed checkpoint, without retraining or model selection")
    args.output.mkdir(parents=True)
    (args.output/"REPORT.json").write_text(json.dumps(report,indent=2)+"\n")
    np.savez_compressed(args.output/"PREDICTIONS.npz",**arrays,labels=labels)
    print(json.dumps({k:report[k] for k in ("pricing","examples","fp64_accuracy","fp32_accuracy","total_logit_error_max","argmax_changed_fraction","fp32_mass_error")},indent=2))


if __name__=="__main__":
    main()
