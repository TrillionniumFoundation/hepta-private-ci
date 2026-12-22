"""Train/validation-only forensics of the partial first classifier run.

No official test array is accessed. Existing checkpoints and training source
are read-only. First-step counterfactuals are transient copies for diagnosis,
not newly trained candidates or an attempt to select a new learning rate.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"fp32"))
from primal import REFERENCE
from diagnose import convert,load_reference,sha256


def ce(logits,target):
    shifted=logits-logits.max(1,keepdims=True)
    return float(np.mean(np.log(np.exp(shifted).sum(1))-np.sum(target*shifted,axis=1)))


def forward_parts(net,p,x,y,batch=256):
    parts=[net.forward(p,x[start:start+batch]) for start in range(0,len(x),batch)]
    logits=np.concatenate([v["prediction"] for v in parts])
    features=np.concatenate([v["features"] for v in parts])
    return dict(prediction=logits,features=features,loss=ce(logits,y),
                mass_error=max(v.get("mass_error",0.) for v in parts))


def summary(out,p,y):
    phi=out["features"];logits=out["prediction"]
    contrast=(p["readout"]-p["readout"].mean(1,keepdims=True))/p["scale"][:,None]
    standardized=(phi-p["center"])/p["scale"]
    centered=(phi-phi.mean(0))/p["scale"]
    singular=np.linalg.svd(centered,compute_uv=False)/np.sqrt(len(phi))
    return dict(cross_entropy=out["loss"],accuracy=float(np.mean(logits.argmax(1)==y.argmax(1))),
                maximum_absolute_logit=float(abs(logits).max()),mass_error=out["mass_error"],
                raw_feature_mean=phi.mean(0).tolist(),raw_feature_std=phi.std(0).tolist(),
                feature_std_over_fixed_scale=(phi.std(0)/p["scale"]).tolist(),
                mean_feature_shift_in_fixed_scale_units=((phi.mean(0)-p["center"])/p["scale"]).tolist(),
                maximum_absolute_standardized_feature=float(abs(standardized).max()),
                standardized_feature_singular_values=singular.tolist(),
                standardized_feature_condition=float(singular[0]/singular[-1]),
                class_contrast_head_linf_amplification=float(np.sum(abs(contrast),axis=0).max()),
                readout_norm=float(np.linalg.norm(p["readout"])))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--results",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--reference-root",type=Path,default=REFERENCE)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    protocol=json.loads((args.results/"PROTOCOL.json").read_text())
    for name in ("classifier.py","train_classifier.py"):
        assert sha256(args.reference_root/name)==protocol["source_sha256"][name]
    data_path=args.reference_root/"data/pendigits_u8.npz"
    assert sha256(data_path)==protocol["source_sha256"]["data/pendigits_u8.npz"]
    model=load_reference(args.reference_root)
    sys.path.insert(0,str(args.reference_root))
    spec=importlib.util.spec_from_file_location("_failure_train_driver",args.reference_root/"train_classifier.py")
    driver=importlib.util.module_from_spec(spec);spec.loader.exec_module(driver)
    with np.load(args.results/"split.npz",allow_pickle=False) as data:
        fit=data["fit"].copy();val=data["validation"].copy()
    assert len(np.intersect1d(fit,val))==0 and len(fit)==protocol["train_count"] and len(val)==protocol["validation_count"]
    with np.load(data_path,allow_pickle=False) as data:
        raw=data["train"].copy()
    train_x,train_labels=convert(raw[fit]);val_x,val_labels=convert(raw[val])
    train_y=np.eye(10)[train_labels];val_y=np.eye(10)[val_labels]
    histories=[]
    for path in sorted(args.results.glob("*_fit.json")):
        history=json.loads(path.read_text())
        histories.append(dict(file=path.name,selected_epoch=history["selected_epoch"],
                              clipped_steps=history["gradient_clipped_steps"],optimizer_steps=history["optimizer_steps"],
                              fit_seconds=history["fit_and_validation_seconds"],history=history["history"]))
    reports=[]
    for seed in (85101,85102):
        ids=np.random.default_rng(seed+1000000).permutation(len(train_x))[:256]
        x,y=train_x[ids],train_y[ids]
        for pricing in ("live","frozen"):
            stem=f"{pricing}_{seed}"
            with np.load(args.results/f"{stem}_initial.npz",allow_pickle=False) as data:
                p={k:data[k].copy() for k in data.files}
            with np.load(args.results/f"{stem}_selected.npz",allow_pickle=False) as data:
                chosen={k:data[k].copy() for k in data.files}
            history=json.loads((args.results/f"{stem}_fit.json").read_text())
            net=model.Network(pricing=pricing)
            out=net.forward(p,x,y,gradient=True)
            keys=tuple(k for k in model.TRAINABLE if pricing!="frozen" or k!="initial_control")
            gradient={k:out["gradient"][k] for k in keys}
            norm=np.sqrt(sum(np.sum(g*g) for g in gradient.values()))
            clipping=min(1.,5/norm)
            delta={k:-.01*(clipping*g)/(abs(clipping*g)+1e-8) for k,g in gradient.items()}
            groups={k:dict(norm=float(np.linalg.norm(g)),maximum=float(abs(g).max()),
                           squared_norm_fraction=float(np.sum(g*g)/norm**2),
                           first_update_norm=float(np.linalg.norm(delta[k])),
                           first_update_maximum=float(abs(delta[k]).max())) for k,g in gradient.items()}
            directional_derivative=float(sum(np.sum(gradient[k]*delta[k]) for k in keys))
            assert directional_derivative<0
            ladder=[]
            for fraction in (1.,.1,.01,.001,.0001,.00001):
                probe={k:v.copy() for k,v in p.items()}
                for k in keys:probe[k]+=fraction*delta[k]
                after=net.forward(probe,x,y)
                shift=(after["features"]-out["features"])/p["scale"]
                ladder.append(dict(fraction_of_protocol_first_update=fraction,cross_entropy=after["loss"],
                                   loss_change=after["loss"]-out["loss"],
                                   maximum_absolute_logit=float(abs(after["prediction"]).max()),
                                   maximum_feature_shift_in_initial_scale=float(abs(shift).max()),
                                   maximum_mean_feature_shift_in_initial_scale=float(abs(shift.mean(0)).max()),
                                   first_order_loss_prediction=out["loss"]+fraction*directional_derivative))
            top=sorted(groups,key=lambda k:groups[k]["norm"],reverse=True)[:3]
            group_probes=[]
            for label,changed in [("head_only",("readout","offset")),
                                  ("hidden_only",tuple(k for k in keys if k not in ("readout","offset"))),
                                  ("input_only",("input",))]+[(k,(k,)) for k in top]:
                probe={k:v.copy() for k,v in p.items()}
                for k in changed:probe[k]+=delta[k]
                after=net.forward(probe,x,y)
                shift=(after["features"]-out["features"])/p["scale"]
                group_probes.append(dict(group=label,cross_entropy=after["loss"],
                                         maximum_feature_shift_in_initial_scale=float(abs(shift).max())))
            initial_val=forward_parts(net,p,val_x,val_y)
            identical=all(np.array_equal(p[k],chosen[k]) for k in p)
            selected_val=initial_val if identical else forward_parts(net,chosen,val_x,val_y)
            parameter_changes={k:float(np.linalg.norm(chosen[k]-p[k])) for k in model.TRAINABLE}
            report=dict(seed=seed,pricing=pricing,selected_epoch=history["selected_epoch"],
                        only_available_epoch40_weights=history["selected_epoch"]==40,
                        selected_exactly_initial=identical,initial_batch_loss=out["loss"],
                        initial_gradient_norm=float(norm),gradient_clipping_factor=float(clipping),
                        gradient_groups=groups,protocol_first_update_norm=float(np.sqrt(sum(np.sum(d*d) for d in delta.values()))),
                        first_update_directional_derivative=directional_derivative,
                        first_update_scale_ladder=ladder,parameter_group_counterfactuals=group_probes,
                        initial_validation=summary(initial_val,p,val_y),selected_validation=summary(selected_val,chosen,val_y),
                        selected_parameter_changes=parameter_changes,
                        initial_reported_validation_ce=history["history"][0]["validation_ce"],
                        selected_reported_validation_ce=next(x["validation_ce"] for x in history["history"] if x["epoch"]==history["selected_epoch"]),
                        first_batch_original_train_indices=fit[ids].tolist(),
                        checkpoint_sha256={kind:sha256(args.results/f"{stem}_{kind}.npz") for kind in ("initial","selected")})
            reports.append(report)
            (args.output/f"{stem}.json").write_text(json.dumps(report,indent=2)+"\n")
            print(json.dumps({"seed":seed,"pricing":pricing,"initial_ce":out["loss"],
                              "first_update_ce":ladder[0]["cross_entropy"],"norm":float(norm),
                              "selected_epoch":history["selected_epoch"]}),flush=True)
    mlp=[]
    for seed in (85101,85102,85103):
        with np.load(args.results/f"mlp_{seed}_initial.npz",allow_pickle=False) as data:
            p={k:data[k].copy() for k in data.files}
        ids=np.random.default_rng(seed+1000000).permutation(len(train_x))[:256]
        net=driver.Mlp();out=net.forward(p,train_x[ids],train_y[ids],gradient=True)
        norm=np.sqrt(sum(np.sum(g*g) for g in out["gradient"].values()));factor=min(1.,5/norm)
        probe={k:v.copy() for k,v in p.items()}
        for k,g in out["gradient"].items():probe[k]-=.01*factor*g/(abs(factor*g)+1e-8)
        after=net.forward(probe,train_x[ids],train_y[ids])
        mlp.append(dict(seed=seed,gradient_norm=float(norm),clipping_factor=float(factor),
                        initial_ce=out["loss"],first_update_ce=after["loss"]))
    result=dict(scope="Partial-run optimization forensics using original fit/validation only; test array not loaded; no altered training run",
                completed_histories=histories,hcsn=reports,mlp_first_step=mlp,
                unavailable_final_epochs="Epoch40 weights are unavailable when selected_epoch != 40; they are not reconstructed from selected weights",
                source_sha256={"diagnose_failure.py":sha256(__file__),
                               "classifier.py":sha256(args.reference_root/"classifier.py"),
                               "train_classifier.py":sha256(args.reference_root/"train_classifier.py"),
                               "protocol":sha256(args.results/"PROTOCOL.json"),"split":sha256(args.results/"split.npz"),
                               "data":sha256(data_path)})
    (args.output/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":main()
