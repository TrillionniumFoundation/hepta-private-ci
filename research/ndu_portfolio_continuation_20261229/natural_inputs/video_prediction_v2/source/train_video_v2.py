"""Fixed two-seed causal video comparison; seal all choices before test access."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time

import torch

from patch_models import control_prediction, model_factory
from video_metrics import (cloned, initial_qualification, parameters_digest, qualified_selected,
                           save_tensors, score, sha, windows, write_json)

SEEDS = (2993, 2995)
KINDS = ("hcsn", "mlp")
STEPS = 400
CHECKPOINT_STEPS = (0, 50, 100, 200, 400)


def create_model(kind, seed):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        return model_factory(kind)


def checkpoint(model, step, vx, vy, validation_names, folder):
    model.eval()
    metrics, _ = score(model, vx, vy, validation_names)
    filename = f"step_{step:04d}.pt"
    identity = save_tensors(folder / filename, model.state_dict())
    row = dict(step=step, checkpoint=filename, checkpoint_identity=identity, validation=metrics,
               state_dict_digest=parameters_digest(model))
    write_json(folder / f"validation_{step:04d}.json", row)
    print(json.dumps(dict(event="validation", arm=folder.name, step=step, mse=metrics["mse"])), flush=True)
    return row


def train_one(kind, seed, train_data, validation_data, output):
    x, y, train_names = train_data
    vx, vy, validation_names = validation_data
    folder = output / f"{kind}_{seed}"
    folder.mkdir(mode=0o700)
    model = create_model(kind, seed)
    initial = cloned(model.state_dict())
    probe_indices = torch.tensor([0, 17, 34, 51])
    probe_x, probe_y = x[probe_indices], y[probe_indices]
    initial_checks = initial_qualification(model, kind, probe_x)
    write_json(folder / "INITIAL_QUALIFICATION.json", initial_checks)
    if not initial_checks["passed"]:
        raise ValueError("frozen initialization/forward profile gate failed")
    records = [checkpoint(model, 0, vx, vy, validation_names, folder)]
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.001, betas=(0.9, 0.999),
                                 eps=1e-8, weight_decay=0)
    batches = torch.Generator(device="cpu").manual_seed(seed + 100000)
    batch_digest = hashlib.sha256()
    train_seconds = 0.0
    with (folder / "TRAIN_PROGRESS.jsonl").open("x") as journal:
        for step in range(1, STEPS + 1):
            began = time.perf_counter()
            model.train()
            indices = torch.randint(len(x), (8,), generator=batches)
            batch_digest.update(indices.numpy().tobytes())
            optimizer.zero_grad(set_to_none=True)
            prediction = model(x[indices])
            loss = (prediction-y[indices]).square().mean()
            if not bool(torch.isfinite(loss)):
                raise ValueError("nonfinite actual training loss")
            loss.backward()
            grad_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
            optimizer.step()
            if not all(bool(torch.isfinite(p).all()) for p in model.parameters()):
                raise ValueError("nonfinite actual updated parameter")
            elapsed = time.perf_counter() - began
            train_seconds += elapsed
            journal.write(json.dumps(dict(step=step,loss=float(loss.detach()),
                unclipped_grad_norm=float(grad_norm),step_seconds=elapsed,batch_indices=indices.tolist())) + "\n")
            journal.flush()
            if step in CHECKPOINT_STEPS:
                records.append(checkpoint(model, step, vx, vy, validation_names, folder))
    selected = min(records, key=lambda row: (row["validation"]["mse"], row["step"]))
    selected_raw = (folder / selected["checkpoint"]).read_bytes()
    if sha(selected_raw) != selected["checkpoint_identity"]["sha256"]:
        raise ValueError("selected historical checkpoint changed")
    model.load_state_dict(torch.load(io.BytesIO(selected_raw), map_location="cpu", weights_only=True), strict=True)
    model.eval()
    qualification = qualified_selected(model, kind, selected["step"], initial, probe_x, probe_y, folder)
    write_json(folder / "SELECTED_QUALIFICATION.json", qualification)
    row = dict(kind=kind,seed=seed,steps_completed=STEPS,train_windows=len(x),train_captures=len(train_names),
        actual_gradient_update_seconds=train_seconds,batch_sequence_sha256=batch_digest.hexdigest(),
        initial_qualification=initial_checks,checkpoints=records,selected_checkpoint=selected,
        qualification=qualification,selected_state_dict_digest=parameters_digest(model))
    write_json(folder / "TRAINING_RESULT.json", row)
    return row, model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-inputs", required=True)
    parser.add_argument("--input-manifest-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    output = Path(args.output).resolve()
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    private_root = Path(args.private_inputs).resolve()
    manifest_raw = (private_root / "DATA_MANIFEST.json").read_bytes()
    if sha(manifest_raw) != args.input_manifest_sha256:
        raise ValueError("frozen private data manifest")
    manifest = json.loads(manifest_raw)
    if (manifest["schema"] != "hepta.video-v2-private-dataset.v1" or manifest["capture_plan_sha256"] !=
            "7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f"):
        raise ValueError("prepixel source plan")
    train_data = windows(private_root, "train", manifest)
    validation_data = windows(private_root, "validation", manifest)
    if (len(train_data[0]),len(validation_data[0])) != (357,119):
        raise ValueError("frozen train/validation window counts")
    models, records = {}, []
    for seed in SEEDS:
        for kind in KINDS:
            record, model = train_one(kind, seed, train_data, validation_data, output)
            models[f"{kind}_{seed}"] = model
            records.append(record)
    choices = {f"{r['kind']}_{r['seed']}":dict(step=r["selected_checkpoint"]["step"],
        checkpoint=r["selected_checkpoint"]["checkpoint"],
        checkpoint_identity=r["selected_checkpoint"]["checkpoint_identity"],
        state_dict_digest=r["selected_state_dict_digest"],validation_mse=r["selected_checkpoint"]["validation"]["mse"])
        for r in records}
    selection = dict(schema="hepta.video-v2-sealed-selection.v1", choices=choices,
        input_manifest_sha256=args.input_manifest_sha256,test_split_loaded=False,
        all_training_and_qualification_complete=True,selection_rule="lowest validation capture mean; earlier exact tie")
    seal = write_json(output / "SEALED_SELECTION.json", selection)
    # The test file is first opened only after every arm/seed choice is sealed.
    tx, ty, test_names = windows(private_root, "test", manifest)
    if len(tx)!=102 or len(test_names)!=6:
        raise ValueError("frozen test extent")
    test, examples = {}, {}
    for name in ("copy_last", "clipped_constant_velocity"):
        test[name], saved = score(lambda context,name=name:control_prediction(name,context), tx, ty, test_names,
                                  retain_examples=True)
        examples[name] = torch.stack(saved)
    for name, model in models.items():
        if parameters_digest(model) != choices[name]["state_dict_digest"]:
            raise ValueError("postselection parameter change")
        test[name], saved = score(model, tx, ty, test_names, retain_examples=True)
        examples[name] = torch.stack(saved)
        if parameters_digest(model) != choices[name]["state_dict_digest"]:
            raise ValueError("test prediction changed weights")
    example_identity = save_tensors(output / "PRIVATE_TEST_PREDICTION_EXAMPLES.pt", examples)
    comparison = {}
    for kind in KINDS:
        capture_delta = {capture:sum(test[f"{kind}_{seed}"]["capture_mse"][capture] for seed in SEEDS)/len(SEEDS)
                         - test["copy_last"]["capture_mse"][capture] for capture in test_names}
        comparison[kind] = dict(mean_mse_difference_vs_copy=sum(capture_delta.values())/len(capture_delta),
            per_capture_seed_averaged_mse_difference=capture_delta,
            better_captures=sum(value<0 for value in capture_delta.values()),
            worse_captures=sum(value>0 for value in capture_delta.values()),capture_count=len(capture_delta))
    same_batches = all(len({r["batch_sequence_sha256"] for r in records if r["seed"]==seed})==1 for seed in SEEDS)
    result = dict(schema="hepta.video-v2-causal-patch-actual.v1",execution_complete=True,
        qualification_passed=all(r["qualification"]["passed"] for r in records),
        initial_qualification_passed=all(r["initial_qualification"]["passed"] for r in records),
        identical_training_batches_between_arms=same_batches,all_training_steps_completed=1600,
        input_manifest_sha256=args.input_manifest_sha256,selection_seal=seal,training=records,
        test=test,capture_comparisons=comparison,private_test_examples=example_identity,
        state_only_replay_is_fresh_model_not_fresh_os_process=True,
        natural_multimodal_shared_context_claim=False,global_ndu_improvement_claim=False,
        elapsed_seconds=time.perf_counter()-started,
        environment=dict(python=sys.version,torch=torch.__version__,threads=torch.get_num_threads(),
            interop_threads=torch.get_num_interop_threads(),affinity=sorted(os.sched_getaffinity(0)),
            rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    result["passed"] = result["qualification_passed"] and result["initial_qualification_passed"] and same_batches
    identity = write_json(output / "QUALIFICATION.json", result)
    print(json.dumps(dict(passed=result["passed"],report=identity,comparisons=comparison,
                         selected_steps={name:row["step"] for name,row in choices.items()})), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
