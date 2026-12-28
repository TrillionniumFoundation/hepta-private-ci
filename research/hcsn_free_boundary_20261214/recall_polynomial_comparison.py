"""Post hoc implementation substitution, with frozen task/optimizer settings.

Only the financial kernel changes to the separately checked degree-16 local
candidate. Original negative results remain immutable. This is not a new model
or an independently preregistered discovery of superior task performance.
"""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import torch

import recall_benchmark as benchmark
import polynomial_contact as candidate


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError("new evidence path required")
    root=Path(__file__).resolve().parents[2]
    here=Path(__file__).resolve().parent
    protocol=here/"recall_protocol.json"
    config=json.loads(protocol.read_text())
    source_files=[Path(__file__),Path(benchmark.__file__),Path(candidate.__file__),protocol,
                  benchmark.KERNEL,here/"polynomial_validation_v1.json"]
    receipt={"scope":__doc__,"protocol":config,"substitution":"degree16 shared-model Taylor channels",
        "torch":torch.__version__,"sources":{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in source_files},"runs":[]}
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    original=benchmark.contact
    benchmark.contact=SimpleNamespace(LOWER=original.LOWER,UPPER=original.UPPER,
        _model=lambda p:candidate.prepare(p,16),_channels=candidate.channels)
    try:
        for index,seed in enumerate(config["seeds"]):
            data=benchmark.datasets(seed,config)
            arms=["financial_endogenous_bp","financial_endogenous_ridge"]
            if index%2:arms.reverse()
            for mode in ["steps","wall"]:
                for arm in arms:
                    run=benchmark.run_one(seed,arm,mode,config,data)
                    receipt["runs"].append(run)
                    args.output.write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
                    print(json.dumps({k:run[k] for k in ["seed","arm","budget","completed_updates","training_seconds","failure","metrics"]}),flush=True)
    finally:
        benchmark.contact=original
    receipt["completed"]=len(receipt["runs"])==12
    args.output.write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":main()
