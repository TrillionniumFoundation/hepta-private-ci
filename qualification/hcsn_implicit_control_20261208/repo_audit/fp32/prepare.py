"""Run port equivalence and train-only initial conditioning diagnostics.

No optimizer, validation criterion, official test arrays or trained checkpoint
is used. This prepares a precision diagnosis before cloud training returns.
"""
import argparse
import json
from pathlib import Path
import numpy as np

from primal import FinitePrecisionPrimal,REFERENCE
from diagnose import compare,convert,load_reference,sha256


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    reference=load_reference()
    x=np.random.default_rng(819).normal(size=(3,16,5))
    port=[]
    for arm in ("moving_boundary","current_control"):
        for pricing in ("live","frozen"):
            params=reference.initialize(85101)
            old=reference.Network(arm=arm,pricing=pricing).forward(params,x)
            new=FinitePrecisionPrimal(arm=arm,pricing=pricing,dtype=np.float64).forward(params,x)
            errors={key:float(np.max(abs(old[key]-new[key]))) for key in
                    ("prediction","features","final_state","final_boundary_state","final_value_fields")}
            assert max(errors.values())<=1e-12
            port.append(dict(arm=arm,pricing=pricing,maximum_errors=errors))
    with np.load(REFERENCE/"data/pendigits_u8.npz",allow_pickle=False) as data:
        train=data["train"].copy()
    rng=np.random.default_rng(20261208851)
    fit=[]
    for label in range(10):
        ids=rng.permutation(np.flatnonzero(train[:,-1]==label))
        fit.extend(ids[len(ids)//5:])
    fit=np.sort(fit)
    calibration,_=convert(train[fit[:256]])
    evaluation,_=convert(train[fit[256:512]])
    reports=[]
    for seed in (85101,85102,85103):
        for pricing in ("live","frozen"):
            params=reference.initialize(seed)
            fields=reference.Network(pricing=pricing).forward(params,calibration)["features"]
            params["center"]=fields.mean(0)
            params["scale"]=np.maximum(fields.std(0),1e-9)
            report,arrays=compare(params,evaluation,pricing)
            report.update(seed=seed,calibration_count=256,evaluation_count=256,
                          normalized_on="first 256 fit rows only; initialization parameters, no optimization",
                          evaluation_on="next 256 fit rows; no official test/validation arrays")
            stem=f"{pricing}_{seed}"
            np.savez_compressed(args.output/f"{stem}_params.npz",**params)
            np.savez_compressed(args.output/f"{stem}_outputs.npz",**arrays)
            (args.output/f"{stem}.json").write_text(json.dumps(report,indent=2)+"\n")
            reports.append(report)
    result=dict(scope="Train-fit-only initialization precision diagnosis, not trained-model accuracy or deployment certification",
                port_equivalence=port,rows=reports,
                source_sha256={"prepare.py":sha256(__file__),"classifier.py":sha256(REFERENCE/"classifier.py"),
                               "data":sha256(REFERENCE/"data/pendigits_u8.npz")},
                output_sha256={p.name:sha256(p) for p in sorted(args.output.glob("*.npz"))})
    (args.output/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps([dict(seed=r["seed"],pricing=r["pricing"],logit_max=r["total_logit_error_max"],
                           feature_error_over_scale_max=r["feature_error_over_scale_max"],
                           head_amplification=r["affine_feature_linf_to_logit_linf"],
                           argmax_changed_fraction=r["argmax_changed_fraction"],
                           mass_error=r["fp32_mass_error"]) for r in reports],indent=2))


if __name__=="__main__":
    main()
