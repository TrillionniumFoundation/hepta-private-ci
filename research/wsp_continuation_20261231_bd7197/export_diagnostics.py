"""Read-only replay, finite-law export, and declared post-hoc feature diagnostics."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import time

import torch

import decoder_solver as solver
import run_decoder_experiment as experiment

RESULT_SHA = "64ab7e5fe220a1a56efbd821d42c9315f5b6ef558566513e61c4b75917fec360"


def bounded_scores(data, x, theta):
    return solver.score(x, theta, data["target"], data["lengths"], data["image_y"])


def main(work, actual, output):
    started = time.perf_counter()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    result_path = actual / "RESULT.json"
    if experiment.identity(result_path)["sha256"] != RESULT_SHA:
        raise ValueError("immutable first experiment result")
    original = json.loads(result_path.read_text())
    source_dir = Path(__file__).resolve().parent
    for name, expected in original["experiment_sources"].items():
        if experiment.identity(source_dir/name) != expected:
            raise ValueError("first experiment source changed")
    output.mkdir(parents=True, exist_ok=False)
    predictors, loaded, td, tm, checkpoint_path, count = experiment.setup(work)
    before = tm.value_identity(predictors)
    cache, capture_seconds = experiment.capture(predictors, loaded["datasets"], tm)
    last = predictors["speech"].model.decoder[2]
    parent = torch.cat((last.weight.detach().T, last.bias.detach()[None, :]), dim=0).clone()
    tensors = {"no_edit": parent, "silence": torch.zeros_like(parent)}
    expected_scores = {"no_edit": original["no_edit"], "silence": original["silence"]}
    file_pins = {}
    for candidate in original["candidates"]:
        name = candidate["name"]
        path = actual/"private"/(name+".pt")
        pin = original["private_candidate_files"][path.name]
        if path.is_symlink() or experiment.identity(path) != pin:
            raise ValueError("frozen real candidate identity")
        file_pins[path] = pin
        value = torch.load(path, map_location="cpu", weights_only=True)
        if (set(value) != {"parent_checkpoint_sha256", "weight", "bias"}
                or value["parent_checkpoint_sha256"] != experiment.CHECKPOINT["sha256"]
                or value["weight"].shape != (4096, 64) or value["bias"].shape != (4096,)
                or value["weight"].dtype != torch.float64 or value["bias"].dtype != torch.float64):
            raise ValueError("frozen candidate tensor schema")
        theta = torch.cat((value["weight"].T, value["bias"][None, :]), dim=0)
        solver.finite(theta)
        if float(torch.linalg.vector_norm(theta-parent)) > candidate["details"]["radius"]*(1+1e-10):
            raise ValueError("frozen candidate budget")
        tensors[name] = theta
        expected_scores[name] = candidate["splits"]
    train_mean = cache["train"]["x"].mean(0, keepdim=True)
    diagnostics, cases = {}, []
    maximum_replay_error = 0.
    with torch.no_grad():
        for split, data in cache.items():
            x = data["x"]
            features = x[:, :-1]
            centered = features-features.mean(0)
            singular = torch.linalg.svdvals(centered)
            mass = singular.square()
            nonzero = mass[mass > 0]
            probabilities = nonzero / nonzero.sum() if nonzero.numel() else nonzero
            effective_rank = (float(torch.exp(-(probabilities*probabilities.log()).sum()))
                              if probabilities.numel() else 0.)
            parent_z = x @ parent
            mask = torch.arange(4096)[None, :] < data["lengths"][:, None]
            radius_envelopes = {}
            for fraction in (.01, .1):
                radius = fraction*float(torch.linalg.vector_norm(parent))
                envelope = parent_z.abs()+radius*torch.linalg.vector_norm(x, dim=1)[:, None]
                maximum = float(envelope[mask].max())
                radius_envelopes[str(fraction)] = dict(max_abs_envelope=maximum,
                    all_inside_uniform_slab=maximum <= .5*math.log(2.), outward_rounded=False)
            diagnostics[split] = dict(centered_feature_rms=float(centered.square().mean().sqrt()),
                uncentered_feature_rms=float(features.square().mean().sqrt()),
                centered_singular_values=singular.tolist(), covariance_effective_rank=effective_rank,
                full_parent_ball_envelopes=radius_envelopes, candidates={})
            for name, theta in tensors.items():
                score = bounded_scores(data, x, theta)
                expected = expected_scores[name][split]
                differences = [abs(score[key]-expected[key]) for key in ("speech_mse", "common_f", "common_u")]
                differences += [abs(a-b) for a,b in zip(score["per_example_speech_mse"], expected["per_example_speech_mse"])]
                maximum_replay_error = max(maximum_replay_error, *differences)
                if max(differences) > 1e-12:
                    raise ArithmeticError("fixed candidate replay differs from original result")
                losses = torch.tensor(score["per_example_speech_mse"], dtype=torch.float64)
                y = torch.cat((data["image_y"], -.25-.5*losses))
                solver.finite(y)
                if y.shape != (128,) or not bool(((y >= -2.25) & (y <= -.25)).all()):
                    raise ValueError("fixed 128-atom terminal support")
                values = y.tolist()
                cases.append(dict(case_id=split+"/"+name, parent_case_id=split+"/no_edit",
                    split=split, name=name, values=values, expected_f=score["common_f"],
                    expected_u=score["common_u"],
                    f64le_sha256=hashlib.sha256(struct.pack("<128d", *values)).hexdigest()))
                permutations = {"observed": score,
                    "cyclic_shift_one": bounded_scores(data, x.roll(1, dims=0), theta),
                    "train_mean_feature": bounded_scores(data, train_mean.expand_as(x), theta)}
                diagnostics[split]["candidates"][name] = {variant:{key:value[key] for key in
                    ("speech_mse", "common_f", "common_u")} for variant,value in permutations.items()}
    if (not td.unchanged(loaded) or tm.value_identity(predictors) != before
            or experiment.identity(checkpoint_path) != experiment.CHECKPOINT
            or experiment.identity(result_path)["sha256"] != RESULT_SHA
            or any(experiment.identity(path) != pin for path,pin in file_pins.items())):
        raise RuntimeError("read-only scientific artifact changed")
    experiment.verify_old_source(work)
    sources = {name:experiment.identity(source_dir/name) for name in
               ("export_diagnostics.py", "POSTHOC_DIAGNOSTIC_PROTOCOL_ZH.md")}
    laws = dict(schema="hepta.wsp.actual-hcsn-128-terminal-laws.v1", result_sha256=RESULT_SHA,
        execution_dtype="float64", probability="uniform 1/128", beta=.1, cases=cases,
        original_source_files_verified=count, source_files=sources,
        maximum_replay_abs_error=maximum_replay_error, training_steps=0, new_weight_candidates=0)
    report = dict(schema="hepta.wsp.hcsn-readonly-posthoc-diagnostics.v1",
        status="COMPLETED", first_result_sha256=RESULT_SHA, posthoc=True,
        development_data_previously_exposed=True, pristine_confirmation=False,
        splits=diagnostics, feature_capture_seconds=capture_seconds,
        elapsed_seconds=time.perf_counter()-started, source_files=sources,
        original_inputs_and_all_checkpoint_files_unchanged=True,
        maximum_replay_abs_error=maximum_replay_error, training_steps=0, new_weight_candidates=0)
    experiment.write_json(output/"FINITE_LAWS.json", laws)
    experiment.write_json(output/"DIAGNOSTICS.json", report)
    print(json.dumps(dict(status="COMPLETED", finite_laws=len(cases),
        maximum_replay_abs_error=maximum_replay_error, elapsed_seconds=report["elapsed_seconds"])), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--actual", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.work.resolve(), args.actual.resolve(), args.output.resolve())
