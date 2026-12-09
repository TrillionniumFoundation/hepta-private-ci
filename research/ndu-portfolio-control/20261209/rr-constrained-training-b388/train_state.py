"""Full original Adam/model checkpoint, augmented with the exact detached dual state."""

import torch

from admission import read, require, sha, write
from risk_bridge import next_multiplier
from study_plan import prefix


def dual_state(run, completed, multiplier, p):
    require(isinstance(multiplier, float) and 0 <= multiplier <= p["dual_max"], "Invalid multiplier")
    if run["arm"] != "cv_dual_risk":
        require(multiplier == next_multiplier(run["arm"], 0.0, 0.0, p), "Fixed-arm multiplier changed")
    return {"arm": run["arm"], "completed_updates": completed, "multiplier": multiplier,
            "multiplier_hex": multiplier.hex(), "risk_cap": p["risk_cap"],
            "dual_rate": p["dual_rate"], "dual_max": p["dual_max"]}


def initial_dual(run, p):
    return dual_state(run, 0, 1.0 if run["arm"] in ("cv_fixed_risk", "cv_dual_risk") else 0.0, p)


def checkpoint(experiment, path, model, optimizer, run, cases, pins, dual, p):
    require(cases == prefix(p, run, len(cases)) and all(param.grad is None for param in model.parameters()),
            "Checkpoint requires the entire original contiguous prefix and cleared gradients")
    require(dual == dual_state(run, len(cases), dual["multiplier"], p), "Dual state does not match the model prefix")
    experiment.validate_optimizer(model, optimizer, run["learning_rate"])
    require(set(experiment.optimizer_step_counts(model, optimizer).values()) == {len(cases)},
            "All55 original Adam counters must equal the complete checkpoint prefix")
    payload = {"schema": p["schema"] + ".checkpoint", "run": run,
               "completed_updates": len(cases), "completed_case_ids": list(cases),
               "model": model.state_dict(), "optimizer": optimizer.state_dict(),
               "buffers": dict(model.named_buffers()), "execution": experiment.validate(model),
               "parameter_order": [name for name, _ in experiment.parameters(model)], "source_pins": pins,
               "frozen_identity": experiment.frozen_identity(model),
               "optimizer_step_counts": experiment.optimizer_step_counts(model, optimizer), "dual_state": dual}
    with path.open("xb") as handle:
        torch.save(payload, handle)
    receipt = {"sha256": sha(path), "tensor_tree_sha256": experiment.digest(payload), "bytes": path.stat().st_size,
               "completed_updates": len(cases), "run_id": run["run_id"], "model_sha256": experiment.digest(model.state_dict()),
               "optimizer_sha256": experiment.digest(optimizer.state_dict()), "optimizer_step_counts": payload["optimizer_step_counts"],
               "dual_state": dual}
    write(path.with_suffix(".json"), receipt)
    return receipt


def restore(experiment, path, expected, run, completed, pins, p):
    model, optimizer, cases = experiment.restore(path, expected, run, completed, pins)
    payload = torch.load(path, map_location="cpu", weights_only=True)
    require(cases == prefix(p, run, completed)
            and payload["dual_state"] == dual_state(run, completed, payload["dual_state"]["multiplier"], p),
            "Original model/Adam restored, but registered case prefix or full dual state differs")
    require(set(experiment.optimizer_step_counts(model, optimizer).values()) == {completed},
            "All55 restored Adam counters must equal the complete original prefix")
    return model, optimizer, cases, payload["dual_state"]


def predecessor(directory, job, pins):
    require(directory is not None and not (directory / "FAILED.json").exists(), "Missing or failed original predecessor")
    result, receipt = read(directory / "RESULTS.json"), read(directory / "FINAL.json")
    require(result["status"] == "complete_registered_NDU_training_block" and result["job_id"] == job["previous"]
            and result["source_pins"] == pins and result["actual_optimizer_updates"] == 15
            and result["final_receipt_sha256"] == sha(directory / "FINAL.json")
            and result["final_checkpoint_sha256"] == receipt["sha256"] == sha(directory / "FINAL.pt"),
            "Predecessor model, complete prefix or evidence changed")
    return directory / "FINAL.pt", receipt
