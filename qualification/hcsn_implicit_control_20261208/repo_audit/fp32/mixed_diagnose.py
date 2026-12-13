"""Fixed-checkpoint precision ladder; no fitting or normalization recalibration."""
import argparse
import json
from pathlib import Path
import time
import numpy as np

from primal import FinitePrecisionPrimal,REFERENCE,SHAPES
from diagnose import convert,load_reference,sha256
from mixed import MixedPrimal,MODES


def compare_mixed(params,inputs,pricing,labels=None,batch_size=256,reference_root=REFERENCE):
    reference=load_reference(reference_root)
    net=reference.Network(pricing=pricing)
    pieces=[];phis=[]
    for start in range(0,len(inputs),batch_size):
        out=net.forward(params,inputs[start:start+batch_size])
        pieces.append(out["prediction"]);phis.append(out["features"])
    logits64,phi64=np.concatenate(pieces),np.concatenate(phis)
    records=[]
    arrays={"fp64_logits":logits64,"fp64_features":phi64}
    geometry=Path(reference_root)/"upstream/varpro_pilot/source/geometry.npz"
    for mode in ("all_fp32",)+MODES:
        net=(FinitePrecisionPrimal(pricing=pricing,geometry_path=geometry) if mode=="all_fp32"
             else MixedPrimal(mode,pricing=pricing,geometry_path=geometry))
        output=[];features=[]
        max_mass=0.;minimum=0.;stored_final_mass=0.
        started=time.perf_counter()
        for start in range(0,len(inputs),batch_size):
            result=net.forward(params,inputs[start:start+batch_size])
            output.append(result["prediction"]);features.append(result["features"])
            max_mass=max(max_mass,result["mass_error"])
            minimum=min(minimum,result["minimum_state"])
            stored_final_mass=max(stored_final_mass,float(np.max(abs(result["final_state"].astype(np.float64).sum(-1)-1))))
        elapsed=time.perf_counter()-started
        logits,phi=np.concatenate(output),np.concatenate(features)
        delta=logits.astype(np.float64)-logits64
        feature_error=phi.astype(np.float64)-phi64
        chosen64=logits64.argmax(1);chosen=logits.argmax(1)
        row=dict(mode=mode,maximum_logit_error=float(abs(delta).max()),
                 mean_logit_error=float(abs(delta).mean()),argmax_changed_fraction=float(np.mean(chosen!=chosen64)),
                 feature_error_max=float(abs(feature_error).max()),
                 feature_error_over_original_scale_max=float(np.max(abs(feature_error)/params["scale"])),
                 maximum_step_mass_error_using_execution_dtype=max_mass,
                 final_stored_state_mass_error_measured_in_fp64=stored_final_mass,
                 minimum_state=minimum,unoptimized_diagnostic_seconds=elapsed)
        if labels is not None:
            row.update(fp64_accuracy=float(np.mean(chosen64==labels)),accuracy=float(np.mean(chosen==labels)))
        records.append(row)
        arrays[mode+"_logits"]=logits
        arrays[mode+"_features"]=phi
    return dict(pricing=pricing,examples=len(inputs),rows=records,
                interpretation="Precision allocation on fixed checkpoint and original FP64 normalization; no retraining or recalibration; diagnostic timing includes unoptimized duplicate work",
                source_sha256={name:sha256(Path(__file__).with_name(name)) for name in
                               ("primal.py","mixed.py","mixed_diagnose.py","diagnose.py")}),arrays


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--checkpoint",type=Path,required=True)
    parser.add_argument("--pricing",choices=("live","frozen"),required=True)
    parser.add_argument("--reference-root",type=Path,default=REFERENCE)
    parser.add_argument("--data",type=Path,default=REFERENCE/"data/pendigits_u8.npz")
    parser.add_argument("--split",choices=("train","test"),default="train")
    parser.add_argument("--pretest-seal",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise ValueError("Use a fresh output directory")
    if args.split=="test":
        if args.pretest_seal is None:raise ValueError("Test requires the completed pretest seal")
        seal=json.loads(args.pretest_seal.read_text())
        if seal.get(args.checkpoint.name)!=sha256(args.checkpoint):raise ValueError("Candidate hash does not match seal")
    with np.load(args.checkpoint,allow_pickle=False) as data:
        params={k:data[k].copy() for k in SHAPES}
    with np.load(args.data,allow_pickle=False) as data:
        inputs,labels=convert(data[args.split])
    report,arrays=compare_mixed(params,inputs,args.pricing,labels,reference_root=args.reference_root)
    report.update(checkpoint_sha256=sha256(args.checkpoint),data_sha256=sha256(args.data),split=args.split)
    args.output.mkdir(parents=True)
    (args.output/"REPORT.json").write_text(json.dumps(report,indent=2)+"\n")
    np.savez_compressed(args.output/"PREDICTIONS.npz",**arrays,labels=labels)
    print(json.dumps(report["rows"],indent=2))


if __name__=="__main__":main()
