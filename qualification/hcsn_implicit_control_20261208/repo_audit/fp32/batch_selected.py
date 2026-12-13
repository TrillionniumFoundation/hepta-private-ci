"""Post-training precision diagnosis of all six sealed HCSN candidates.

This checks the completed protocol, source/data identities and all nine
selected hashes before loading test arrays. It reports every predefined
precision mode, without choosing or retraining a candidate from test scores.
"""
import argparse
import json
from pathlib import Path
import numpy as np

from primal import REFERENCE,SHAPES
from diagnose import convert,head_error_analysis,sha256
from mixed_diagnose import compare_mixed


def cross_entropy(logits,labels):
    shift=logits.astype(np.float64)-np.max(logits,axis=1,keepdims=True)
    return float(np.mean(np.log(np.exp(shift).sum(1))-shift[np.arange(len(labels)),labels]))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--results",type=Path,required=True)
    parser.add_argument("--reference-root",type=Path,default=REFERENCE)
    parser.add_argument("--data",type=Path,default=REFERENCE/"data/pendigits_u8.npz")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise ValueError("Use a fresh diagnostic output directory")
    result=json.loads((args.results/"RESULT.json").read_text())
    protocol=json.loads((args.results/"PROTOCOL.json").read_text())
    seal=json.loads((args.results/"PRETEST_SEAL.json").read_text())
    if result.get("success") is not True:raise ValueError("Training is not recorded as completed")
    if result["protocol"]!=protocol:raise ValueError("Completed result and protocol differ")
    expected={f"{arm}_{seed}_selected.npz" for arm in protocol["arms"] for seed in protocol["seeds"]}
    if set(seal)!=expected:raise ValueError("Pretest seal is not the complete protocol candidate set")
    for name,digest in seal.items():
        if sha256(args.results/name)!=digest:raise ValueError("Selected candidate changed: "+name)
    for name in ("classifier.py","train_classifier.py"):
        if sha256(args.reference_root/name)!=protocol["source_sha256"][name]:
            raise ValueError("Reference does not match the sealed training source: "+name)
    if sha256(args.data)!=protocol["source_sha256"]["data/pendigits_u8.npz"]:
        raise ValueError("Data bytes differ from sealed training protocol")
    with np.load(args.data,allow_pickle=False) as data:
        inputs,labels=convert(data["test"])
    if len(labels)!=protocol["declared_test_count"]:raise ValueError("Unexpected official test size")
    args.output.mkdir(parents=True)
    reports=[]
    for seed in protocol["seeds"]:
        for pricing in ("live","frozen"):
            stem=f"{pricing}_{seed}"
            checkpoint=args.results/f"{stem}_selected.npz"
            with np.load(checkpoint,allow_pickle=False) as stored:
                params={k:stored[k].copy() for k in SHAPES}
            report,arrays=compare_mixed(params,inputs,pricing,labels,reference_root=args.reference_root)
            report.update(seed=seed,checkpoint_sha256=sha256(checkpoint),
                          fp32_head_error_decomposition=head_error_analysis(params,arrays["fp64_features"],arrays["all_fp32_features"],
                                                                           arrays["fp64_logits"],arrays["all_fp32_logits"]))
            report["fp64_cross_entropy"]=cross_entropy(arrays["fp64_logits"],labels)
            for mode in report["rows"]:
                mode["cross_entropy"]=cross_entropy(arrays[mode["mode"]+"_logits"],labels)
                mode["cross_entropy_change_from_fp64"]=mode["cross_entropy"]-report["fp64_cross_entropy"]
                mode["accuracy_change_percentage_points"]=100*(mode["accuracy"]-mode["fp64_accuracy"])
            with np.load(args.results/f"{stem}_test.npz",allow_pickle=False) as cloud:
                if not np.array_equal(cloud["labels"],labels):raise ValueError("Cloud test row labels differ")
                report["local_fp64_vs_cloud_max_logit_error"]=float(np.max(abs(cloud["logits"]-arrays["fp64_logits"])))
                report["local_fp64_vs_cloud_argmax_changes"]=int(np.sum(cloud["logits"].argmax(1)!=arrays["fp64_logits"].argmax(1)))
            (args.output/f"{stem}.json").write_text(json.dumps(report,indent=2)+"\n")
            np.savez_compressed(args.output/f"{stem}.npz",**arrays,labels=labels)
            reports.append(report)
            print(json.dumps({"seed":seed,"pricing":pricing,"completed":True,
                              "fp32_logit_error":report["rows"][0]["maximum_logit_error"],
                              "fp32_accuracy_change_pp":report["rows"][0]["accuracy_change_percentage_points"]}),flush=True)
    summary=dict(scope="Post-training precision diagnosis only; all modes reported, no test-based candidate selection",
                 protocol_sha256=sha256(args.results/"PROTOCOL.json"),seal_sha256=sha256(args.results/"PRETEST_SEAL.json"),
                 data_sha256=sha256(args.data),driver_sha256=sha256(__file__),rows=reports,
                 interpretation="The original FP64 training results remain separate from FP32 or mixed precision inference")
    (args.output/"RESULT.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__=="__main__":main()
