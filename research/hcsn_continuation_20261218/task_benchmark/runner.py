"""One frozen 480-second science job per declared seed; no automatic retry."""

import argparse
import json
import math
import os
import platform
import time
from pathlib import Path

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import numpy as np
import torch

import model
import ridge
import train_model
from runtime_common import (Budget, BudgetExceeded, file_hash, load_train_validation,
                            new_ledger, save_json, timed, verify_sources)


def run(arguments):
    job_started = time.perf_counter()
    protocol_path = arguments.protocol.resolve()
    protocol = json.loads(protocol_path.read_text())
    if protocol["status"] != "frozen" or arguments.seed not in protocol["training"]["seeds"]:
        raise ValueError("a frozen protocol and one of its declared seeds are required")
    budget = Budget(protocol["execution"]["science_budget_seconds"])
    preparation = None
    prior_seconds = 0.0
    if arguments.preparation_receipt is not None:
        preparation = json.loads(arguments.preparation_receipt.read_text())
        prior_seconds = float(preparation["elapsed_seconds"])
        if (not math.isfinite(prior_seconds) or prior_seconds < 0
                or preparation["package_sha256"] != protocol["data"]["sha256"]):
            raise ValueError("invalid prior dataset preparation receipt")
    budget.started = job_started - prior_seconds
    arguments.output.mkdir(parents=True, exist_ok=False)
    ledger = new_ledger()
    ledger["seconds"]["prior_job_preparation"] = prior_seconds
    summary = {"schema": "hcsn.har.seed-job.v1", "seed": arguments.seed,
               "status": "running", "provider": arguments.provider, "ledger": ledger,
               "protocol_sha256": file_hash(protocol_path), "model_results": [],
               "science_budget_seconds": budget.seconds, "automatic_retries": 0,
               "preparation_receipt": preparation,
               "preparation_receipt_sha256": file_hash(arguments.preparation_receipt) if preparation is not None else None}
    try:
        budget.check()
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is required; CPU training fallback is forbidden")
        torch.set_num_threads(protocol["execution"]["torch_cpu_threads"])
        torch.set_num_interop_threads(1)
        torch.set_default_dtype(torch.float32)
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        torch.cuda.synchronize()
        ledger["seconds"]["runtime_setup"] = time.perf_counter() - job_started
        summary["environment"] = {"python": platform.python_version(), "numpy": np.__version__,
                                  "torch": torch.__version__, "cuda": torch.version.cuda,
                                  "device": torch.cuda.get_device_name(),
                                  "capability": list(torch.cuda.get_device_capability()),
                                  "torch_threads": torch.get_num_threads(),
                                  "cublas_workspace_config": os.environ["CUBLAS_WORKSPACE_CONFIG"],
                                  "sdpa_backend": "MATH", "tf32": False, "amp": False,
                                  "deterministic_algorithms": torch.are_deterministic_algorithms_enabled()}
        with timed(ledger, "identity_and_qualification_check"):
            summary["source_manifest_sha256"] = verify_sources(protocol_path, protocol)
            qualification = json.loads(arguments.qualification.read_text())
            expected = protocol["qualification"]
            required = {"population_float32_cuda", "classifier_float32_cuda"}
            passed = {row["case"] for row in qualification["records"] if row["passed"]}
            if (not qualification["passed"] or not qualification["complete"] or not required <= passed
                    or qualification["model_sha256"] != file_hash(model.__file__)
                    or qualification["protocol_sha256"] != file_hash(protocol_path.parent / expected["protocol"])
                    or qualification["source_manifest_sha256"] != file_hash(protocol_path.parent / expected["source_manifest"])
                    or qualification["torch_version"] != torch.__version__
                    or qualification["cuda_version"] != torch.version.cuda
                    or qualification["cuda_capability"] != list(torch.cuda.get_device_capability())):
                raise ValueError("same-source, same-software CUDA analytic/classifier gate is required")
            summary["qualification_sha256"] = file_hash(arguments.qualification)
            summary["qualification_prior_shared_seconds"] = qualification["elapsed_seconds"]
        budget.check()
        package = arguments.dataset or protocol_path.parent / protocol["data"]["package"]
        with timed(ledger, "data_hash_load_normalization"):
            data, preprocessing = load_train_validation(package, protocol["data"], "cuda")
        with timed(ledger, "preprocessing_record"):
            save_json(arguments.output / "preprocessing.json", preprocessing)
        order = protocol["execution"]["model_order"][str(arguments.seed)]
        summary["declared_model_order"] = order
        save_json(arguments.output / "summary.json", summary)
        for position, name in enumerate(order):
            if budget.elapsed() >= budget.seconds:
                summary["model_results"].extend({"model": remaining, "status": "not-started-budget"}
                                                for remaining in order[position:])
                break
            if name == "ridge":
                result = ridge.fit(arguments.seed, data, protocol, budget, arguments.output / name)
            else:
                result = train_model.fit(name, arguments.seed, data, protocol, budget, arguments.output / name)
            summary["model_results"].append(result)
            with timed(ledger, "between_model_cleanup"):
                torch.cuda.empty_cache()
            summary["elapsed_seconds"] = budget.elapsed()
            save_json(arguments.output / "summary.json", summary)
        summary["status"] = ("complete" if all(row["status"] == "complete" for row in summary["model_results"])
                             else "retained-incomplete-or-failed")
    except Exception as error:
        summary["status"] = "budget-exhausted" if isinstance(error, BudgetExceeded) else "failed"
        summary["error"] = {"type": type(error).__name__, "message": str(error)}
    try:
        summary["frozen_identity_after"] = verify_sources(protocol_path, protocol) == summary.get("source_manifest_sha256")
    except Exception as error:
        summary["frozen_identity_after"] = False
        summary["identity_after_error"] = str(error)
    summary["elapsed_seconds"] = budget.elapsed()
    summary["budget_overrun_seconds"] = max(0.0, budget.elapsed() - budget.seconds)
    save_json(arguments.output / "summary.json", summary)
    print(json.dumps({"seed": arguments.seed, "status": summary["status"],
                      "elapsed_seconds": summary["elapsed_seconds"],
                      "models": [{"model": row["model"], "status": row["status"]}
                                 for row in summary["model_results"]]}), flush=True)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--preparation-receipt", type=Path,
                        help="Charge measured source restore/import/data preparation before run()")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--provider", default="unspecified")
    result = run(parser.parse_args())
    raise SystemExit(0 if result["status"] == "complete" and result["frozen_identity_after"] else 2)
