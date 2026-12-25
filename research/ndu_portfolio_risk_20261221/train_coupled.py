"""Nine preregistered selected OCE fits; no model selection or adaptive run extension."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from coupled_training_step import ARMS, failure_snapshot, observed_evaluate, update
from qualify_coupled import identity, verify, write
from selected_state import buffer_contract, named_parameters, optimizer_contract, save_checkpoint
from selected_train import initialization, load_inputs


PLAN = dict(seeds=[7103, 8207, 9301], arms=["iid_loo", "iid_zero", "lhs_zero"],
            steps=600, batch_size=32, draws=4, training_inputs=512, fits=9, updates=5400,
            selected_paths=691200, endpoints=18, midpoint_checkpoint=300, risk_aversion=5,
            learning_rates=[1e-4, 3e-4, 1e-3], main_comparison="lhs_zero-minus-iid_zero")


def tensor_digest(value):
    return hashlib.sha256(value.detach().cpu().numpy().tobytes()).hexdigest()


def parameter_snapshot(path, model, critic, optimizer, sampling, batches):
    named = named_parameters(model, critic)
    arrays = {"parameter::"+name: value.detach().numpy().copy() for name, value in named.items()}
    arrays.update(sampling=sampling.get_state().numpy(), global_torch_rng=torch.get_rng_state().numpy(), batches=batches)
    metadata = dict(optimizer=optimizer_contract(optimizer, named), buffers=buffer_contract(model),
                    adam_state="empty_before_first_update", parameters={n: tensor_digest(p) for n, p in named.items()},
                    sampling_sha256=tensor_digest(sampling.get_state()), global_rng_sha256=tensor_digest(torch.get_rng_state()),
                    batches_sha256=hashlib.sha256(batches.tobytes()).hexdigest())
    if optimizer.state:
        raise AssertionError("Initial Adam state is not empty")
    arrays["metadata"] = np.frombuffer(json.dumps(metadata, sort_keys=True).encode(), dtype=np.uint8)
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    return metadata, {name: value.detach().clone() for name, value in named.items()}


def qualification_gate(root, path):
    result = json.loads((path / "RESULT.json").read_text())
    manifest = json.loads((path / "MANIFEST.json").read_text())
    if not result["passed"] or (path / "FAILED.txt").exists():
        raise ValueError("Qualification did not pass")
    if [row["tests"] for row in result["suites"]] != [38, 7] or any(not row["passed"] for row in result["suites"]):
        raise ValueError("Qualification scope differs")
    for name, expected in manifest.items():
        candidate = path / name
        if Path(name).is_absolute() or ".." in Path(name).parts or identity(candidate) != expected:
            raise ValueError("Saved qualification member differs")
    current, qualified = verify(root), result["identity_before"]
    if (result["identity_after"] != qualified
            or any(current["files"].get(name) != value for name, value in qualified["files"].items())
            or not {"data.npz", "generator.npz", "actor.npz"}.issubset(qualified["files"])):
        raise ValueError("Qualification belongs to different fixed sources or inputs")
    return dict(result=identity(path / "RESULT.json"), manifest=identity(path / "MANIFEST.json"),
                qualification_freeze=qualified["freeze"], training_freeze=current["freeze"],
                additional_training_sources=sorted(set(current["files"])-set(qualified["files"])),
                scope="Saved inner checks; separate root authorization requires the real upstream exit")


def draw_record(step, indices, batch, trace):
    record = dict(step=step, indices=indices.tolist(), leaf=batch["leaf"].tolist(), route=batch["route"].tolist(),
                  inference_macs=batch["inference_macs"].tolist(),
                  reward_hex=[[value.hex() for value in row] for row in batch["reward"].detach().tolist()],
                  original_logp_hex=[[value.hex() for value in row] for row in batch["log_probability"].detach().tolist()],
                  rng_before_hex=trace["rng_before"].numpy().tobytes().hex(),
                  rng_after_hex=trace["rng_after"].numpy().tobytes().hex())
    if "sampling_cells" in batch:
        record["cells"] = batch["sampling_cells"].tolist()
    return record


def fit(root, output, data, generator, actor, seed, arm, batches):
    output.mkdir(exist_ok=False)
    model, critic, optimizer, sampling = initialization(generator, actor, seed)
    parameters = named_parameters(model, critic)
    metadata, initial_parameters = parameter_snapshot(output / "INITIAL_STATE.npz", model, critic, optimizer, sampling, batches)
    initial = observed_evaluate(model, data, critic)
    write(output / "INITIAL_DIAGNOSTIC.json", initial)
    records, totals, trace = [], dict(draw_serialization_ns=0, updates_journal_ns=0, attempts_journal_ns=0, checkpoint_ns=0), {}
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        with (output / "updates.jsonl").open("x") as journal, (output / "attempts.jsonl").open("x") as attempts, \
                (output / "timings.jsonl").open("x") as timings, gzip.open(output / "draws.jsonl.gz", "xt", compresslevel=3) as draws:
            for step, indices in enumerate(batches, 1):
                trace = dict(stage="step_entered")
                stamp = time.perf_counter_ns()
                attempts.write(json.dumps(dict(step=step, stage="started")) + "\n"); attempts.flush()
                totals["attempts_journal_ns"] += time.perf_counter_ns()-stamp
                row, batch = update(model, critic, optimizer, sampling, data, indices, arm, step, trace)
                row.update(seed=seed, arm=arm, step=step, rng_sha256=tensor_digest(sampling.get_state()),
                           leaf_sha256=tensor_digest(batch["leaf"]))
                stamp = time.perf_counter_ns()
                draws.write(json.dumps(draw_record(step, indices, batch, trace), separators=(",", ":")) + "\n")
                draws.flush()
                draw_ns = time.perf_counter_ns()-stamp
                totals["draw_serialization_ns"] += draw_ns
                stamp = time.perf_counter_ns()
                journal.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"); journal.flush()
                journal_ns = time.perf_counter_ns()-stamp
                totals["updates_journal_ns"] += journal_ns
                records.append(row)
                stamp = time.perf_counter_ns()
                attempts.write(json.dumps(dict(step=step, stage="completed_and_logged")) + "\n"); attempts.flush()
                totals["attempts_journal_ns"] += time.perf_counter_ns()-stamp
                timings.write(json.dumps(dict(step=step, draw_serialization_ns=draw_ns, updates_journal_ns=journal_ns)) + "\n")
                timings.flush()
                if step == PLAN["midpoint_checkpoint"]:
                    stamp = time.perf_counter_ns()
                    save_checkpoint(output / "step300.npz", model, critic, optimizer, sampling, batches, step, seed)
                    totals["checkpoint_ns"] += time.perf_counter_ns()-stamp
    except BaseException as error:
        failure = dict(stage=trace.get("stage"), completed_logged_updates=len(records), traceback=traceback.format_exc(),
                       partial_batch_available="batch" in trace)
        try:
            failure_snapshot(output / "FIRST_FAILURE.npz", model, critic, optimizer, sampling, trace, error)
        except BaseException:
            failure["snapshot_failure"] = traceback.format_exc()
        write(output / "FAILED.json", failure)
        raise
    loop_ns, loop_cpu_ns = time.perf_counter_ns()-started, time.process_time_ns()-cpu
    final_save_start = time.perf_counter_ns()
    final_sha = save_checkpoint(output / "step600.npz", model, critic, optimizer, sampling, batches, 600, seed)
    generator_out, actor_out = model.exported()
    np.savez_compressed(output / "generator.npz", **generator_out)
    np.savez_compressed(output / "actor.npz", **actor_out)
    np.savez_compressed(output / "critic.npz", **{n: p.detach().numpy() for n, p in critic.named_parameters()})
    np.savez(output / "FINAL_GLOBAL_RNG.npz", state=torch.get_rng_state().numpy())
    final_save_ns = time.perf_counter_ns()-final_save_start
    final = observed_evaluate(model, data, critic)
    write(output / "FINAL_DIAGNOSTIC.json", final)
    changes = {name: dict(max_absolute=float((p.detach()-initial_parameters[name]).abs().max()),
                          changed=not torch.equal(p.detach(), initial_parameters[name]), sha256=tensor_digest(p))
               for name, p in parameters.items()}
    totals.update({key: sum(row[key] for row in records) for key in
                  ("forward_ns", "sampling_table_ns", "categorical_choice_ns", "forward_excluding_table_and_choice_ns",
                   "backward_ns", "gradient_validation_ns", "optimizer_ns", "state_validation_ns",
                   "generator_actor_forward_macs", "critic_forward_macs", "inference_macs_sum")})
    result = dict(seed=seed, arm=arm, completed=True, updates=len(records), selected_paths=len(records)*32*4,
                  initial=initial["metrics"], final=final["metrics"], initial_state=metadata, parameter_changes=changes,
                  totals=totals, training_loop_ns=loop_ns, training_loop_cpu_ns=loop_cpu_ns,
                  final_save_ns=final_save_ns, final_checkpoint_sha256=final_sha, final_rng_sha256=tensor_digest(sampling.get_state()),
                  diagnostic_wall_ns=initial["wall_ns"]+final["wall_ns"],
                  diagnostic_generator_actor_macs=initial["generator_actor_macs"]+final["generator_actor_macs"],
                  diagnostic_critic_macs=initial["critic_macs"]+final["critic_macs"],
                  selected_update_full_tree_calls=sum(row["full_tree_calls"] for row in records), backward_macs=None)
    if result["updates"] != 600 or result["selected_update_full_tree_calls"]:
        raise AssertionError("Declared selected fit scope changed")
    write(output / "RESULT.json", result)
    write(output / "MANIFEST.json", {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()})
    return result


def run(root, output, qualification, publication):
    before = verify(root)
    gate = qualification_gate(root, qualification)
    output.mkdir(parents=True, exist_ok=False)
    result = dict(schema="hepta.ndu.coupled-selected-training.v1", completed=False, publication=publication,
                  plan=PLAN, qualification=gate, identity_before=before, fits=[], paired=[], evaluation="same 512 training inputs",
                  finite_grid_bias_corrected=False, empirical_variance_measured=False, universal_speedup_claim=False)
    started = time.perf_counter_ns()
    code = 1
    try:
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        data, generator, actor = load_inputs(root)
        if len(data["x"]) != 512 or len(set(data["id"].tolist())) != 512:
            raise ValueError("Expected the frozen 512 distinct training inputs")
        for position, seed in enumerate(PLAN["seeds"]):
            batches = np.random.default_rng(seed).integers(0, 512, size=(600, 32), dtype=np.int64)
            order = ARMS[position:]+ARMS[:position]
            grouped = {}
            for arm in order:
                current = fit(root, output / f"{seed}_{arm}", data, generator, actor, seed, arm, batches)
                grouped[arm] = current
                result["fits"].append(current)
                write(output / "PARTIAL.json", result)
                print(json.dumps(dict(seed=seed, arm=arm, completed=True, final=current["final"])), flush=True)
            first = grouped["iid_loo"]["initial_state"]
            if any(row["initial_state"] != first for row in grouped.values()):
                raise AssertionError("Three arms did not use the same initial parameter/optimizer contract")
            for candidate, reference in (("lhs_zero", "iid_zero"), ("lhs_zero", "iid_loo"), ("iid_zero", "iid_loo")):
                lhs, other = grouped[candidate], grouped[reference]
                result["paired"].append(dict(seed=seed, comparison=candidate+"-minus-"+reference,
                    endpoint_difference={key: lhs["final"][key]-other["final"][key] for key in lhs["final"]},
                    loop_wall_ratio=lhs["training_loop_ns"]/other["training_loop_ns"],
                    scope="Three seed-specific comparisons; no same-path/RNG or general variance reduction claim"))
        result["identity_after"] = verify(root)
        if result["identity_after"] != before or len(result["fits"]) != 9:
            raise AssertionError("Training identity or fit inventory differs")
        result.update(completed=True, updates=sum(f["updates"] for f in result["fits"]),
                      selected_paths=sum(f["selected_paths"] for f in result["fits"]))
        code = 0
    except BaseException:
        result["failure"] = traceback.format_exc()
        (output / "FAILED.txt").write_text(result["failure"])
    result["whole_run_ns_including_setup_diagnostics_saves"] = time.perf_counter_ns()-started
    write(output / "RESULT.json", result)
    write(output / "MANIFEST.json", {str(p.relative_to(output)): identity(p)
                                     for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps(dict(completed=result["completed"], exit_code=code)), flush=True)
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--qualification", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    if len(args.publication) != 40 or any(c not in "0123456789abcdef" for c in args.publication):
        raise ValueError("Fixed publication identity required")
    raise SystemExit(run(Path(__file__).resolve().parent, Path(args.output).resolve(),
                         Path(args.qualification).resolve(), args.publication))
