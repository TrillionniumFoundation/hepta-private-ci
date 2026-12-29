"""Predeclared functional inclusion qualification: real fast checkpoints, no training."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import traceback

import torch

from .checks import admission, baseline_failure_case, fault_case, generation_case, short_case, switch_case
from .loading import digest, load_baseline, load_types, tensor_digest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def write(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")


def verify(baseline_dir):
    raw=(HERE/"SOURCE_FREEZE.json").read_bytes(); freeze=json.loads(raw)
    spec=json.loads((HERE/"PRE_RUN_PROTOCOL.json").read_text())
    for name,sha in freeze["scientific_sources"].items():
        if digest(REPO/name)!=sha:
            raise ValueError("scientific source changed: "+name)
    for name,expected in spec["private_inputs"].items():
        path=baseline_dir/name
        if path.stat().st_size!=expected["bytes"] or digest(path)!=expected["sha256"]:
            raise ValueError("private checkpoint or metadata identity changed: "+name)
    return spec,hashlib.sha256(raw).hexdigest()


def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--baseline-dir",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True); args=parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=False)
    report=dict(schema="hepta.baseline-preserving-functional-qualification.v1",completed=False,
        all_passed=False,training_steps=0,optimizer_steps=0,learned_controller=False,
        ndu_solver_used=False,natural_quality_evaluated=False,cases=[],baselines=[])
    started=time.perf_counter()
    def record(group,seed,row):
        report["cases"].append(dict(group=group,seed=seed,**row))
        write(args.output_dir/"PARTIAL.json",report)
    try:
        spec,freeze_sha=verify(args.baseline_dir); report["source_freeze_sha256"]=freeze_sha
        torch.set_num_threads(1); torch.set_default_dtype(torch.float32)
        torch.use_deterministic_algorithms(True)
        report["torch"]=torch.__version__; classes=load_types(REPO)
        with torch.inference_mode():
            for seed in spec["seeds"]:
                model,identity=load_baseline(classes,args.baseline_dir,seed,spec)
                before=tensor_digest(model.state_dict())
                for values in spec["short_sequences"]:
                    record("short",seed,short_case(model,values,spec["parallel_vs_stream_tolerance"]))
                for i,prompt in enumerate(spec["generation_prompts"]):
                    for sampling in spec["generation_sampling"]:
                        record("generation",seed,generation_case(model,prompt,spec["generation_steps"],
                            sampling,seed+200000+17*i))
                for i,actions in enumerate(spec["switch_actions"]):
                    record("switch",seed,switch_case(model,classes,identity["config"],seed,
                        spec["switch_tokens"],actions,spec["switch_idle_units"][i]))
                for kind in ("budget","exception","nan","forward_exception"):
                    record("fault",seed,fault_case(model,kind))
                record("baseline_failure",seed,baseline_failure_case(model))
                if seed==spec["seeds"][0]:
                    record("admission",seed,admission(model))
                after=tensor_digest(model.state_dict())
                report["baselines"].append(dict(seed=seed,checkpoint_sha256=spec["private_inputs"][f"fast_baseline_{seed}.pt"]["sha256"],
                    identity=identity,parameters=sum(p.numel() for p in model.parameters()),
                    parameter_sha256_before=before,parameter_sha256_after=after,
                    weights_unchanged=before==after,all_parameters_frozen=all(not p.requires_grad for p in model.parameters())))
        verify(args.baseline_dir)
        counts={g:sum(row["group"]==g for row in report["cases"]) for g in spec["expected_group_records"]}
        report.update(completed=True,group_records=counts,total_individual_cases=45+7,
            source_and_private_inputs_unchanged=True,
            all_passed=(counts==spec["expected_group_records"] and all(r["passed"] for r in report["cases"])
                and all(r["weights_unchanged"] and r["all_parameters_frozen"] for r in report["baselines"])))
    except Exception:
        report["failure"]=traceback.format_exc()
    finally:
        report["elapsed_seconds"]=time.perf_counter()-started
        write(args.output_dir/"QUALIFICATION.json",report)
    print(json.dumps({k:v for k,v in report.items() if k not in ("cases","baselines")}),flush=True)
    raise SystemExit(0 if report["all_passed"] else 1)


if __name__=="__main__":
    main()

