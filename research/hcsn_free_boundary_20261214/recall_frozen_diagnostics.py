"""Post hoc frozen-checkpoint diagnostics; no edits, retraining or selection."""
import argparse
import hashlib
import json
from pathlib import Path

import torch

import recall_benchmark as benchmark


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError("new evidence path required")
    here=Path(__file__).resolve().parent
    original_path=here/"recall_results_v1.json"
    original=json.loads(original_path.read_text())
    config=original["protocol"]
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    result={"scope":__doc__,"diagnostic_declared_after_observing_v1_failure":True,"runs":[]}
    for record in original["runs"]:
        if record["budget"]!="steps" or record["arm"] not in ("financial_endogenous_bp","financial_endogenous_ridge","gru_bp"):continue
        torch.manual_seed(record["seed"])
        model=benchmark.RecallModel(record["arm"],config)
        model.load_state_dict({k:torch.tensor(v["values"]).reshape(v["shape"])
                               for k,v in record["final_state"].items()})
        assert benchmark.packed_state(model)[1]==record["final_state_sha256"]
        data=benchmark.datasets(record["seed"],config)
        x,y=data["test"]
        interval_only=x.clone();interval_only[...,2]*=2
        xlong,ylong=data["long"]
        length_only=xlong.clone();length_only[...,2]/=2
        cases={"test":(x,y),"interval_only":(interval_only,y),
               "length_only":(length_only,ylong),"joint":(xlong,ylong)}
        metrics={}
        with torch.no_grad():
            train_features=model.features(data["train"][0])
            for name,(values,target) in cases.items():
                features=model.features(values)
                prediction=features@model.readout
                marked=values[...,0][values[...,1].bool()].reshape(-1,2)
                metrics[name]={"mse":float((prediction-target).square().mean()),
                    "max_abs_prediction":float(prediction.abs().max()),
                    "marked_observation_oracle_mse":float((marked-target).square().mean()),
                    "feature_centroid_shift":float(torch.linalg.vector_norm(features.mean(0)-train_features.mean(0)))}
            gram=train_features.T@train_features+config["ridge_lambda_squared_sum"]*torch.eye(train_features.shape[1])
            head_norm=float(torch.linalg.matrix_norm(model.readout,ord=2))
            condition=float(torch.linalg.cond(gram))
        reconstruction=max(abs(metrics["test"]["mse"]-record["metrics"]["test"]["mse"]),
                           abs(metrics["joint"]["mse"]-record["metrics"]["long"]["mse"]))
        result["runs"].append({"seed":record["seed"],"arm":record["arm"],"metrics":metrics,
            "readout_spectral_norm":head_norm,"training_ridge_condition":condition,
            "original_metric_reconstruction_error":reconstruction})
    result["checks"]={"nine_original_checkpoints":len(result["runs"])==9,
        "original_metrics_reconstructed":all(r["original_metric_reconstruction_error"]<1e-12 for r in result["runs"])}
    result["sources"]={str(p.relative_to(benchmark.ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [Path(__file__),Path(benchmark.__file__),original_path,here/"recall_protocol.json",benchmark.KERNEL]}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
