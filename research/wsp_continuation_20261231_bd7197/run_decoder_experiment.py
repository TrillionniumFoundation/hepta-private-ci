"""One bounded, predeclared experiment on a real private HCSN checkpoint."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import sys
import time
from datetime import datetime, timezone

import torch

import decoder_solver as solver

CHECKPOINT = dict(bytes=2842143, sha256="712e4f2632e4a0efa78ad1b3cf5f2d199baaaff5ddf7a43e20872db5f48701ed")
INPUT_SHA = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"
SOURCE_SHA = "d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee"
SPLITS = ("train", "validation", "test")
EDITABLE = {"speech.decoder.2.weight", "speech.decoder.2.bias"}


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write_json(path, value):
    raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    with path.open("x") as stream:
        stream.write(raw)


def verify_old_source(work):
    path = work / "metadata/SOURCE_FREEZE.json"
    if identity(path)["sha256"] != SOURCE_SHA:
        raise ValueError("original scientific source freeze mismatch")
    files = json.loads(path.read_text())["files"]
    for row in files:
        relative = Path(row["relative_path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("source path containment")
        source = work / "science_repo" / relative
        if source.is_symlink() or identity(source) != dict(bytes=row["bytes"], sha256=row["sha256"]):
            raise ValueError("original scientific source identity: " + str(relative))
    return len(files)


def setup(work):
    source_count = verify_old_source(work)
    repo = work / "science_repo"
    natural = repo / "research/ndu_portfolio_continuation_20261229/natural_inputs"
    sys.path[:0] = [str(natural / "global_ndu_training_round_v1"),
                   str(natural / "content_ndu_gradient_v1"), str(repo)]
    import model_data
    import training_data
    import training_models

    checkpoint_path = work / "results/private/CURRENT.original_ndu.pt"
    if checkpoint_path.is_symlink() or identity(checkpoint_path) != CHECKPOINT:
        raise ValueError("real selected checkpoint mismatch")
    loaded = training_data.load(work / "private_inputs", INPUT_SHA)
    predictors, _ = training_models.pair(loaded, "original", model_data.module_types(repo))
    current = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    if current["accepted_steps"] != 6 or set(current["models"]) != {"image", "speech"}:
        raise ValueError("actual sixth-update original NDU checkpoint")
    for kind, predictor in predictors.items():
        saved = current["models"][kind]
        if saved["head"] is not None:
            raise ValueError("original architecture has no added context head")
        expected = predictor.model.state_dict()
        if set(saved["model"]) != set(expected):
            raise ValueError("complete actual model state")
        for name, value in saved["model"].items():
            if (type(value) is not torch.Tensor or value.dtype != torch.float64
                    or value.shape != expected[name].shape):
                raise ValueError("actual FP64 checkpoint schema")
            solver.finite(value)
        predictor.model.load_state_dict(saved["model"], strict=True)
        for parameter in predictor.model.parameters():
            parameter.requires_grad_(False)
    return predictors, loaded, training_data, training_models, checkpoint_path, source_count


def capture(predictors, datasets, tm):
    started, cache = time.perf_counter(), {}
    last = predictors["speech"].model.decoder[2]
    with torch.no_grad():
        for split in SPLITS:
            data = datasets[split]
            image = data["image"]
            output = predictors["image"].forward(image["source"], None, split)
            image_y, _ = tm.terminal("image", output, image["target"], None)
            features = []
            hook = last.register_forward_pre_hook(lambda _module, args: features.append(args[0].detach().clone()))
            try:
                speech = data["speech"]
                prediction = predictors["speech"].forward(speech["source"], speech["lengths"], split)
            finally:
                hook.remove()
            if len(features) != 1 or features[0].shape != (64, 64):
                raise ValueError("one exact final-layer feature matrix")
            x = torch.cat((features[0], torch.ones((64, 1), dtype=torch.float64)), dim=1)
            cache[split] = dict(x=x, image_y=image_y, prediction=prediction,
                               target=speech["target"], lengths=speech["lengths"])
    return cache, time.perf_counter() - started


def build_candidates(cache, theta):
    train = cache["train"]
    x, target, lengths = (train[key] for key in ("x", "target", "lengths"))
    full = solver.prepare(x, theta, target, lengths)
    bias = solver.prepare(x, theta, target, lengths, bias_only=True, alpha_override=full["alpha"])
    candidates, failures, parent_norm = [], [], float(torch.linalg.vector_norm(theta))
    for index, relative_budget in enumerate((.01, .1)):
        radius, direct_norm = relative_budget * parent_norm, None
        for method in ("direct_ridge", "bias_ridge", "random", "adam_surrogate", "adam_ndu"):
            name = method + "_" + str(round(relative_budget * 100)) + "pct"
            try:
                started = time.perf_counter()
                if method in ("direct_ridge", "bias_ridge"):
                    problem = full if method == "direct_ridge" else bias
                    delta, details = solver.direct(problem, radius)
                    if method == "direct_ridge":
                        direct_norm = float(torch.linalg.vector_norm(delta))
                elif method == "random":
                    if direct_norm is None:
                        raise ValueError("matched-norm direct proposal unavailable")
                    seed = 2026123100 + index
                    generator = torch.Generator().manual_seed(seed)
                    delta = torch.randn(theta.shape, dtype=torch.float64, generator=generator)
                    delta *= direct_norm / torch.linalg.vector_norm(delta)
                    details = dict(seconds=time.perf_counter()-started, seed=seed,
                                   backward_passes=0, optimizer_steps=0)
                else:
                    delta, details = solver.adam(full, x, theta, target, lengths,
                                                train["image_y"], radius, method.removeprefix("adam_"))
                solver.finite(delta)
                norm = float(torch.linalg.vector_norm(delta))
                if norm > radius * (1 + 1e-10):
                    raise ArithmeticError("common parent-centered budget violation")
                details.update(delta_l2=norm, relative_budget=relative_budget, radius=radius,
                               train_surrogate=float(solver.surrogate(full, delta)))
                candidates.append(dict(name=name, delta=delta, details=details))
            except (ValueError, ArithmeticError, RuntimeError) as error:
                failures.append(dict(name=name, phase="proposal", type=type(error).__name__, message=str(error)))
    return candidates, failures, dict(parent_wb_l2=parent_norm, ridge_alpha=full["alpha"],
        full_prepare_seconds=full["prepare_seconds"], bias_prepare_seconds=bias["prepare_seconds"],
        clipped_valid_target_coordinates=full["target_clipped"])


def evaluate(cache, theta):
    return {split: solver.score(data["x"], theta, data["target"], data["lengths"], data["image_y"])
            for split, data in cache.items()}


def replay_and_restore(predictors, datasets, cache, theta, delta, tm, original_identity, original8):
    last = predictors["speech"].model.decoder[2]
    proposed, data = theta + delta, datasets["train"]["speech"]
    rollback = {}
    try:
        with torch.no_grad():
            last.weight.copy_(proposed[:-1].T)
            last.bias.copy_(proposed[-1])
            changed = tm.value_identity(predictors)
            names = sorted(name for name in changed if changed[name] != original_identity[name])
            if not set(names) <= EDITABLE:
                raise RuntimeError("protected parameter or buffer changed")
            output = predictors["speech"].forward(data["source"][:8], data["lengths"][:8], "candidate8")
            expected = torch.tanh(cache["train"]["x"][:8] @ proposed)
            solver.finite(output, expected)
            error = float((output-expected).abs().max())
            if error > 1e-12:
                raise ArithmeticError("actual full-model replay differs from cached feature path")
            rollback.update(changed_names=names, full_forward_examples=8, cached_max_abs_error=error)
    finally:
        with torch.no_grad():
            last.weight.copy_(theta[:-1].T)
            last.bias.copy_(theta[-1])
            if tm.value_identity(predictors) != original_identity:
                raise RuntimeError("whole model byte restoration failed")
            restored = predictors["speech"].forward(data["source"][:8], data["lengths"][:8], "restored8")
            if not torch.equal(restored, original8):
                raise RuntimeError("parent output byte parity failed after restoration")
        rollback.update(all_model_tensor_bytes_restored=True, parent_output_exact=True,
                        production_crash_recovery_test=False)
    return rollback


def run(work, output):
    started = time.perf_counter()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    output.mkdir(parents=True, exist_ok=False)
    private = output / "private"
    private.mkdir(mode=0o700)
    predictors, loaded, td, tm, checkpoint_path, source_count = setup(work)
    original_identity = tm.value_identity(predictors)
    cache, feature_seconds = capture(predictors, loaded["datasets"], tm)
    last = predictors["speech"].model.decoder[2]
    theta = torch.cat((last.weight.detach().T, last.bias.detach()[None, :]), dim=0).clone()
    if theta.shape != (65, 4096):
        raise ValueError("fixed actual speech last layer")
    for data in cache.values():
        solver.finite(data["x"], data["prediction"], theta)
        if float((torch.tanh(data["x"] @ theta)-data["prediction"]).abs().max()) > 1e-12:
            raise ValueError("unmodified real checkpoint feature cache mismatch")
    train = loaded["datasets"]["train"]["speech"]
    with torch.no_grad():
        original8 = predictors["speech"].forward(train["source"][:8], train["lengths"][:8], "parent8").clone()
    candidates, failures, preparation = build_candidates(cache, theta)
    print(json.dumps(dict(event="all_train_only_candidates_built", count=len(candidates), failures=len(failures))), flush=True)
    baseline, silence = evaluate(cache, theta), evaluate(cache, torch.zeros_like(theta))
    rows, private_files = [], {}
    for candidate in candidates:
        name, delta = candidate["name"], candidate["delta"]
        try:
            replay = replay_and_restore(predictors, loaded["datasets"], cache, theta,
                                        delta, tm, original_identity, original8)
            scores = evaluate(cache, theta + delta)
            validation, old = scores["validation"], baseline["validation"]
            accepted = (validation["common_u"] > old["common_u"] + 1e-8
                        and validation["speech_mse"] <= old["speech_mse"]
                        and validation["image_mse"] == old["image_mse"])
            row = dict(name=name, status="evaluated", details=candidate["details"], splits=scores,
                       replay=replay, development_nonregression_gate=accepted,
                       validation_beats_silence=validation["speech_mse"] < silence["validation"]["speech_mse"],
                       promotion_permitted=False)
            path = private / (name + ".pt")
            torch.save(dict(parent_checkpoint_sha256=CHECKPOINT["sha256"],
                            weight=(theta+delta)[:-1].T.contiguous(), bias=(theta+delta)[-1].clone()), path)
            private_files[path.name] = identity(path)
            rows.append(row)
            print(json.dumps(dict(event="candidate_evaluated", name=name, development_gate=accepted)), flush=True)
        except (ValueError, ArithmeticError, RuntimeError) as error:
            failures.append(dict(name=name, phase="replay_or_evaluation", type=type(error).__name__, message=str(error)))
            if tm.value_identity(predictors) != original_identity:
                raise
    if (not td.unchanged(loaded) or identity(checkpoint_path) != CHECKPOINT
            or tm.value_identity(predictors) != original_identity):
        raise RuntimeError("source checkpoint, private inputs or original tensors changed")
    verify_old_source(work)
    source_dir = Path(__file__).resolve().parent
    result = dict(schema="hepta.wsp-real-hcsn-decoder-ablation.v1", status="COMPLETED",
        completed_at_utc=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.perf_counter()-started,
        execution=dict(python=platform.python_version(), torch=torch.__version__, dtype="float64", cpu_threads=1),
        parent_checkpoint=CHECKPOINT, input_manifest_sha256=INPUT_SHA,
        original_source_freeze_sha256=SOURCE_SHA, original_source_files_verified=source_count,
        experiment_sources={name: identity(source_dir/name) for name in
                            ("decoder_solver.py", "run_decoder_experiment.py", "PROTOCOL_ZH.md")},
        feature_capture_seconds=feature_seconds, preparation=preparation,
        no_edit=baseline, silence=silence, candidates=rows, failed_candidates=failures,
        private_candidate_files=private_files, original_tensor_identities=original_identity,
        original_checkpoint_unchanged=True, original_inputs_unchanged=True,
        development_data_previously_exposed=True, pristine_confirmation=False,
        hia_execution=False, production_weight_adoptions=0,
        successful_proposal_backward_passes=sum(c["details"]["backward_passes"] for c in candidates),
        actual_total_backward_passes_known=not any(f["phase"] == "proposal" for f in failures))
    write_json(output / "RESULT.json", result)
    print(json.dumps(dict(event="completed", evaluated=len(rows), failed=len(failures),
                          elapsed_seconds=result["elapsed_seconds"])), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    try:
        run(arguments.work.resolve(), arguments.output.resolve())
    except Exception as error:
        failure = dict(status="FAILED", type=type(error).__name__, message=str(error))
        if arguments.output.is_dir() and not (arguments.output/"FAILURE.json").exists():
            write_json(arguments.output/"FAILURE.json", failure)
        print(json.dumps(failure), flush=True)
        raise
