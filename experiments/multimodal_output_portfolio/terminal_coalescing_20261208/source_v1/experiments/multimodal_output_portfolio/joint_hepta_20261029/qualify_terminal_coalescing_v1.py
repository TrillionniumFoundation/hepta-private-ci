"""Actual paired neural-policy qualification for the independent terminal law.

All 288 requests use a fresh qualification namespace. The original executor
is retained as the paired reference. No weights, optimizer, frozen TRAIN/TEST,
or old replay owner are modified. Failed or partial runs remain inspectable.
"""

import argparse
from dataclasses import asdict
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import sys
import time
import traceback
import unittest

import torch

from .budget_v3 import ACTIONS, UNIT, ServiceBudget
from .execution_aux_v3 import auxiliary_snapshot_digest
from .mechanism_data import batch
from .model import tensor_digest
from .model_v3 import ControlContext
from .sampled_branch_worker_v3 import _verify_actual_record
from .sampled_execution_contract_v3 import RestorationObserver, model_execution_snapshot
from .sampled_media_cv_training_registry_v5 import load_model, read_registry
from .sampled_media_cv_training_worker_v5 import runtime_identity
from .sampled_random_streams_v3 import SampledSeedPlan
from .sampled_runtime_v3 import execute_sampled
from .terminal_coalescing_plan_v1 import (
    ACTION_LOSS_COEFFICIENTS,
    COUPLING_RESULT,
    COUPLING_RUNNER,
    GRADIENT_CONTEXTS,
    INHERITED_SOURCE,
    NAMESPACE,
    NEW_MODULES,
    PRIOR_QUALIFICATION,
    REGISTRY,
    cases,
    identity,
    model_population,
    protocol,
)
from .terminal_coalescing_policy_v1 import VERIFY, STOP, dominated, policy_laws
from .terminal_coalescing_runtime_v1 import execute_terminal_coalesced


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1048576), b""):
            digest.update(data)
    return digest.hexdigest()


def pinned(path, expected):
    require(sha(path) == expected, "Pinned input changed: " + str(path))
    return json.loads(Path(path).read_bytes())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def verify_source(path, expected):
    path = Path(path)
    manifest = pinned(path, expected)
    require(
        manifest["inherited_manifest_sha256"] == INHERITED_SOURCE,
        "The independent source no longer inherits the declared d78 snapshot",
    )
    inherited = pinned(path.parent / "SOURCE_MANIFEST.json", INHERITED_SOURCE)
    require(len(inherited["files"]) == 110, "Inherited source population changed")
    package_prefix = "experiments/multimodal_output_portfolio/joint_hepta_20261029/"
    expected_files = (
        set(inherited["files"])
        | {"SOURCE_MANIFEST.json"}
        | {package_prefix + name for name in NEW_MODULES}
    )
    require(
        set(manifest["files"]) == expected_files and len(expected_files) == 116,
        "The complete independent source population differs",
    )
    require(
        manifest["files"]["SOURCE_MANIFEST.json"] == INHERITED_SOURCE,
        "The inherited manifest is not retained as an unchanged declared file",
    )
    actual = {
        candidate.relative_to(path.parent).as_posix()
        for candidate in path.parent.rglob("*")
        if candidate.is_file()
    }
    require(
        actual == expected_files | {path.name},
        "The source has missing or undeclared files",
    )
    for name, pin in inherited["files"].items():
        require(manifest["files"].get(name) == pin, "Inherited source pin was replaced")
    for name, pin in manifest["files"].items():
        candidate = path.parent / name
        require(
            not candidate.is_symlink()
            and candidate.resolve().is_relative_to(path.parent.resolve())
            and sha(candidate) == pin,
            "Declared independent source changed: " + name,
        )
    return {
        "manifest_sha256": expected,
        "files": len(manifest["files"]),
        "inherited_files_unchanged": 111,
        "root": str(path.parent.resolve()),
    }


def cpu():
    used = resource.getrusage(resource.RUSAGE_SELF)
    return used.ru_utime + used.ru_stime


def verify_pair(old, new, old_directory, new_directory, case):
    original, coalesced = old.record, new.record
    for directory, episode in ((old_directory, old), (new_directory, new)):
        record = episode.record
        _verify_actual_record(directory, record)
        require(
            record["failure"] is None,
            "Retain the failed pair; qualification cannot select successful rows",
        )
        require(
            set(record["artifact_sha256"]) == {"image", "audio", "video", "text"},
            "Incomplete four-media delivery",
        )
        require(
            all(
                record[key + "_snapshot_unchanged"]
                for key in (
                    "parameter",
                    "auxiliary",
                    "source",
                    "model_execution",
                    "observer",
                )
            ),
            "Execution snapshot drift",
        )
        require(
            len(record["core_trace_files"])
            == sum(r["selected_action"] in ACTIONS[:5] for r in record["actions"]),
            "Content transitions and actual core traces differ",
        )
    for name in (
        "parameter_snapshot_sha256",
        "auxiliary_snapshot_sha256",
        "model_execution_snapshot_sha256",
        "observer_snapshot_sha256",
        "model_config_sha256",
        "input_sha256",
        "seeds",
        "initial_rng_sha256",
        "final_rng_sha256",
        "artifact_sha256",
        "emitted_sample_sha256",
        "observed_utility",
    ):
        require(
            original[name] == coalesced[name],
            "Paired content/randomness identity differs: " + name,
        )
    require(
        original["core_trace_files"] == coalesced["core_trace_files"],
        "The paired complete core trace identities differ",
    )
    require(
        tensor_digest(old.terminal_state.context)
        == tensor_digest(new.terminal_state.context)
        and tensor_digest(old.terminal_state.shared)
        == tensor_digest(new.terminal_state.shared)
        and tensor_digest(old.terminal_state.slots)
        == tensor_digest(new.terminal_state.slots)
        and tensor_digest(old.terminal_state.core)
        == tensor_digest(new.terminal_state.core),
        "Terminal content changed after coalescing",
    )
    mapped, old_draws, new_draws, admissible = [], 0, 0, 0
    policy_rng = torch.Generator().manual_seed(original["seeds"]["policy"])
    for index, row in enumerate(coalesced["actions"]):
        reference = original["actions"][index]
        before = original["events"][index + 1]["before"]
        require(
            reference["before_state_sha256"] == row["before_state_sha256"],
            "State metadata changed before the first mapped action",
        )
        require(
            reference["legal_mask"] == row["legal_mask"]
            and reference["control"] == row["control"],
            "Old/new predecision information differs",
        )
        require(
            reference["policy_head_executed"] == row["policy_head_executed"]
            and reference["stochastic_draw"] == row["stochastic_draw"],
            "Policy query/draw schedule differs",
        )
        require(
            tensor_digest(policy_rng.get_state()) == row["policy_rng_before_sha256"],
            "Policy RNG prefix differs",
        )
        old_draws += reference["stochastic_draw"]
        new_draws += row["stochastic_draw"]
        if reference["stochastic_draw"]:
            require(
                row["base_policy_probabilities"]
                == reference["joint_action_probabilities"],
                "The full latent categorical law differs from the original executor",
            )
            probabilities = torch.tensor(
                [reference["joint_action_probabilities"]], dtype=torch.float64
            )
            sampled = int(
                torch.multinomial(probabilities, 1, generator=policy_rng).item()
            )
            require(
                ACTIONS[sampled]
                == reference["selected_action"]
                == row["latent_selected_action"],
                "Owned original categorical draw does not match retained latent action",
            )
        elif row["policy_head_executed"]:
            require(
                ACTIONS[
                    max(
                        range(len(ACTIONS)),
                        key=lambda i: (row["base_policy_probabilities"][i], -i),
                    )
                ]
                == reference["selected_action"]
                == row["latent_selected_action"],
                "Greedy did not map the original argmax",
            )
        else:
            require(
                row["selected_action"] == reference["selected_action"] == "stop",
                "Forced STOP or no-head path differs",
            )
        require(
            tensor_digest(policy_rng.get_state()) == row["policy_rng_after_sha256"],
            "Policy RNG suffix differs",
        )
        gate = row["coalescing_admissible"]
        expected_gate = bool(
            reference["policy_head_executed"]
            and reference["legal_mask"][VERIFY]
            and before["remaining_service_credits"] >= 85
            and (
                index + 1 >= case["context"]["horizon"]
                or before["remaining_service_credits"] - 30 < 80
            )
        )
        require(
            gate == expected_gate,
            "The logged gate differs from the original public decision prefix",
        )
        admissible += gate
        if gate:
            require(
                row["legal_mask"][VERIFY] and before["remaining_service_credits"] >= 85,
                "Gate admits an illegal verification",
            )
            require(
                index + 1 >= case["context"]["horizon"]
                or before["remaining_service_credits"] - 30 < 80,
                "The logged predecision gate does not force post-VERIFY STOP",
            )
            p, q = (
                row["base_policy_probabilities"],
                row["effective_policy_probabilities"],
            )
            require(
                p[:VERIFY] == q[:VERIFY]
                and q[VERIFY] == 0.0
                and abs(q[STOP] - (p[VERIFY] + p[STOP])) <= 2e-15,
                "Pushed-forward probability law was renormalized or altered",
            )
        if row["terminal_VERIFY_mapped"]:
            require(
                gate
                and row["latent_selected_action"]
                == reference["selected_action"]
                == "verify"
                and row["selected_action"] == "stop",
                "Mapped action does not match the predictable rule",
            )
            require(
                index == len(coalesced["actions"]) - 1
                and len(original["actions"]) == index + 2,
                "Mapped terminal branch had an unexpected continuation",
            )
            after = original["actions"][index + 1]
            require(
                after["selected_action"] == "stop"
                and not after["policy_head_executed"]
                and not after["stochastic_draw"]
                and sum(after["legal_mask"]) == 1,
                "The removed original suffix was not an unqueried forced STOP",
            )
            mapped.append(index)
        else:
            require(
                reference["selected_action"] == row["selected_action"]
                and reference["after_state_sha256"] == row["after_state_sha256"],
                "Unmapped state transition differs",
            )
    require(len(mapped) <= 1, "A stopped episode cannot map a second action")
    if not mapped:
        require(
            len(original["actions"]) == len(coalesced["actions"])
            and original["terminal_state_sha256"] == coalesced["terminal_state_sha256"],
            "An unmapped episode changed terminal metadata",
        )
    require(
        sum(row["stochastic_draw"] for row in original["actions"])
        == old_draws
        == new_draws,
        "Policy draw count changed",
    )
    require(
        tensor_digest(policy_rng.get_state()) == original["final_rng_sha256"]["policy"],
        "Rebuilt final policy RNG differs",
    )
    saving = 30 * len(mapped)
    require(
        original["budget"]["spent_service_credits"]
        - coalesced["budget"]["spent_service_credits"]
        == saving,
        "Service ledger did not save exactly the removed VERIFY",
    )
    gain = coalesced["service_only_return"] - original["service_only_return"]
    require(
        abs(gain - saving * UNIT) <= 2e-15,
        "Paired service utility does not match the ledger",
    )
    return {
        "case_id": case["case_id"],
        "case": case,
        "mapped_action_indices": mapped,
        "admissible_decisions": admissible,
        "policy_draws_old": old_draws,
        "policy_draws_new": new_draws,
        "core_transitions_each": len(original["core_trace_files"]),
        "service_credits_saved": saving,
        "service_return_gain": gain,
        "physical_return_difference_observed_only": coalesced["net_with_audit_close"]
        - original["net_with_audit_close"],
        "four_media_and_all_owned_RNG_identical": True,
        "old_trajectory_sha256": sha(old_directory / "TRAJECTORY.json"),
        "new_trajectory_sha256": sha(new_directory / "TRAJECTORY.json"),
    }


def neural_gradient_check(model, public, directory, case, output):
    record = json.loads((directory / "TRAJECTORY.json").read_bytes())
    state = model.encode(public)
    require(
        tensor_digest(state.tensors()) == record["actions"][0]["before_state_sha256"],
        "Live encoder does not reconstruct the actual initial decision state",
    )
    control = ControlContext(**record["actions"][0]["control"])
    budget = ServiceBudget(case["context"]["credits"]).charge("encode")
    legal = model.action_mask(state, control, budget.mask())
    require(
        dominated(
            remaining=budget.remaining,
            steps=state.steps,
            horizon=control.horizon,
            fresh=state.verify_fresh,
            stopped=state.stopped,
        ),
        "Declared neural gradient case is not in D",
    )
    features = model.features(state, control)
    logits = model.actor(features)
    law = policy_laws(logits, legal, coalesce=True)
    require(
        law.latent_log_probabilities.exp()[0].tolist()
        == record["actions"][0]["joint_action_probabilities"],
        "Live neural logits differ from the actual old categorical law",
    )
    coefficients = logits.new_tensor(ACTION_LOSS_COEFFICIENTS)
    mapped = coefficients.clone()
    mapped[VERIFY] = mapped[STOP]
    old_mask, new_mask = law.latent_legal_mask[0], law.effective_legal_mask[0]
    logp, logq = law.latent_log_probabilities[0], law.effective_log_probabilities[0]
    p, q = logp.exp(), logq.exp()
    objectives = {
        "latent_expectation": (p[old_mask] * mapped[old_mask]).sum(),
        "effective_expectation": (q[new_mask] * coefficients[new_mask]).sum(),
        "effective_score": (
            q[new_mask].detach() * coefficients[new_mask] * logq[new_mask]
        ).sum(),
        "latent_score": (
            p[old_mask].detach() * mapped[old_mask] * logp[old_mask]
        ).sum(),
        "incorrect_unmerged_STOP_score": (
            q[new_mask].detach() * coefficients[new_mask] * logp[new_mask]
        ).sum(),
    }
    named = [
        (name, parameter)
        for name, parameter in model.named_parameters()
        if parameter.requires_grad
    ]
    parameters = [p for _, p in named]
    gradients = {}
    for index, (name, value) in enumerate(objectives.items()):
        gradients[name] = torch.autograd.grad(
            value,
            (*parameters, features, logits),
            allow_unused=True,
            retain_graph=index + 1 < len(objectives),
        )
    reference = gradients["latent_expectation"]
    statistics = {}
    for name, current in gradients.items():
        require(
            all(
                value is None or bool(torch.isfinite(value).all()) for value in current
            ),
            "A full live gradient or raw feature/logit witness is nonfinite",
        )
        groups, largest = {}, 0.0
        for group in ("actor", "generator"):
            indices = [
                i
                for i, (parameter_name, _) in enumerate(named)
                if parameter_name.startswith("actor.") == (group == "actor")
            ]
            used = [current[i] for i in indices if current[i] is not None]
            require(
                all(bool(torch.isfinite(g).all()) for g in used),
                "Nonfinite actual neural gradient",
            )
            groups[group] = {
                "used_tensors": len(used),
                "unused_tensors": len(indices) - len(used),
                "norm": math.sqrt(math.fsum(float(g.square().sum()) for g in used)),
                "nonzero_elements": sum(int(torch.count_nonzero(g)) for g in used),
            }
        for index, (right, actual) in enumerate(zip(reference, current, strict=True)):
            require(
                (right is None) == (actual is None),
                "A score representation changed unused-gradient semantics",
            )
            if right is not None:
                largest = max(largest, float((right - actual).abs().max()))
                if name != "incorrect_unmerged_STOP_score":
                    require(
                        torch.allclose(right, actual, rtol=2e-10, atol=2e-11),
                        "Neural gradient identity failed: " + name + "/" + str(index),
                    )
        statistics[name] = {
            "groups": groups,
            "max_absolute_difference_from_latent_expectation": largest,
            "logit_gradient": current[-1].detach().tolist(),
        }
    require(
        statistics["latent_expectation"]["groups"]["actor"]["nonzero_elements"] > 0
        and statistics["latent_expectation"]["groups"]["generator"]["nonzero_elements"]
        > 0,
        "The actual encoder-to-actor path has no measured gradient",
    )
    wrong_difference = gradients["incorrect_unmerged_STOP_score"][-1] - reference[-1]
    expected_wrong_difference = torch.zeros_like(logits)
    expected_wrong_difference[0, STOP] = p[VERIFY].detach() * coefficients[STOP]
    expected_wrong_difference[0, VERIFY] = -p[VERIFY].detach() * coefficients[STOP]
    require(
        torch.allclose(
            wrong_difference, expected_wrong_difference, rtol=2e-10, atol=2e-11
        ),
        "The wrong-score contrast differs from its exact logit derivative",
    )
    expected_scale = float(expected_wrong_difference.abs().max())
    observed_scale = float(wrong_difference.abs().max())
    residual = float((wrong_difference - expected_wrong_difference).abs().max())
    negative_control = {
        "original_VERIFY_probability": float(p[VERIFY].detach()),
        "expected_wrong_minus_correct_logit_gradient": expected_wrong_difference.tolist(),
        "observed_wrong_minus_correct_logit_gradient": wrong_difference.detach().tolist(),
        "expected_max_absolute_difference": expected_scale,
        "observed_max_absolute_difference": observed_scale,
        "absolute_formula_residual": residual,
        "relative_formula_residual": residual / expected_scale
        if expected_scale > 0
        else None,
        "resolution_threshold": 1e-12,
        "resolved": expected_scale > 1e-12 and observed_scale > 1e-12,
        "unresolved_case_retained_without_reseeding_or_weight_edit": True,
    }
    require(
        all(parameter.grad is None for parameter in model.parameters()),
        "Qualification assigned optimizer gradients",
    )
    trainable_indices = {name: index for index, (name, _) in enumerate(named)}
    parameter_layout = [
        {
            "name": name,
            "shape": list(parameter.shape),
            "dtype": str(parameter.dtype),
            "requires_grad": parameter.requires_grad,
            "numel": parameter.numel(),
        }
        for name, parameter in model.named_parameters()
    ]
    payload = {
        "schema": "hepta.terminal-coalescing-neural-gradient-witness.v1",
        "case": case,
        "logits": logits.detach().clone(),
        "features": features.detach().clone(),
        "parameter_layout": parameter_layout,
        "fixed_action_loss_coefficients": coefficients.detach().clone(),
        "gradients": {
            name: {
                "parameters": {
                    parameter["name"]: None
                    if not parameter["requires_grad"]
                    or values[trainable_indices[parameter["name"]]] is None
                    else values[trainable_indices[parameter["name"]]].detach().clone()
                    for parameter in parameter_layout
                },
                "feature": values[-2].detach().clone(),
                "logit": values[-1].detach().clone(),
            }
            for name, values in gradients.items()
        },
    }
    path = output / (case["case_id"] + ".pt")
    torch.save(payload, path)
    reopened = torch.load(path, weights_only=True, map_location="cpu")
    require(
        tensor_digest(reopened) == tensor_digest(payload),
        "Raw neural gradient witness changed on roundtrip",
    )
    return {
        "case_id": case["case_id"],
        "model_id": case["model_id"],
        "context": case["context"],
        "statistics": statistics,
        "negative_control": negative_control,
        "full_live_parameter_blocks_compared": True,
        "fixed_action_coefficients_not_a_codec_return_gradient": True,
        "raw_witness_path": path.name,
        "raw_witness_sha256": sha(path),
        "raw_witness_bytes": path.stat().st_size,
        "parameter_layout": parameter_layout,
        "raw_full_parameter_vectors_retained": True,
        "frozen_parameter_None_is_explicit_and_distinguished_by_requires_grad": True,
        "optimizer_updates": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--registry", required=True)
    parser.add_argument("--prior-qualification", required=True)
    parser.add_argument("--fixed-coupling-result", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    torch.set_num_threads(1)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    started, began_cpu = time.perf_counter(), cpu()
    result = {
        "schema": "hepta.terminal-coalescing-actual-qualification.v1",
        "status": "failed_retained",
        "attempted_requests": 0,
        "actual_requests": 0,
        "actual_media_files": 0,
        "actual_core_traces": 0,
        "paired_cases": [],
        "neural_gradient_cases": [],
        "optimizer_updates": 0,
        "new_TRAIN_or_TEST": False,
    }
    phase = "source_and_prior_qualification"
    try:
        source = verify_source(args.source_manifest, args.source_sha256)
        prior = pinned(args.prior_qualification, PRIOR_QUALIFICATION)
        coupling = pinned(args.fixed_coupling_result, COUPLING_RESULT)
        actual_runtime = runtime_identity()
        require(
            prior["status"] == "qualified" and prior["runtime"] == actual_runtime,
            "The original actual nine-field numeric runtime differs",
        )
        require(
            coupling["status"] == "qualified"
            and coupling["runner_sha256"] == COUPLING_RUNNER
            and coupling["source_sha256"] == INHERITED_SOURCE
            and coupling["actual_requests"] == 24
            and coupling["actual_media"] == 96
            and coupling["runtime"] == actual_runtime,
            "Prior actual fixed-RNG coupling qualification differs",
        )
        registry = read_registry(
            args.registry, REGISTRY, INHERITED_SOURCE, require_execution_runtime=True
        )
        models = model_population(registry)
        population = cases(models)
        plan = {
            "protocol": protocol(),
            "protocol_sha256": identity(protocol()),
            "source": source,
            "registry_sha256": REGISTRY,
            "runtime": actual_runtime,
            "models": models,
            "cases": population,
            "case_population_sha256": identity(population),
        }
        write(output / "PLAN.json", plan)
        result.update(
            plan_sha256=sha(output / "PLAN.json"),
            source=source,
            runtime=actual_runtime,
            protocol_sha256=identity(protocol()),
            registry_sha256=REGISTRY,
        )
        phase = "six_policy_boundary_checks"
        suite = unittest.defaultTestLoader.loadTestsFromName(
            __package__ + ".test_terminal_coalescing_policy_v1"
        )
        stream = io.StringIO()
        tests = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
        (output / "COMPONENT_TESTS.log").write_text(stream.getvalue())
        result["component_tests"] = {
            "ran": tests.testsRun,
            "failures": len(tests.failures),
            "errors": len(tests.errors),
            "skips": len(tests.skipped),
        }
        require(
            tests.testsRun == 6 and tests.wasSuccessful() and not tests.skipped,
            "A policy boundary component check failed or was skipped",
        )
        (output / "inputs").mkdir()
        (output / "gradients").mkdir()
        entries = {entry["model_id"]: entry for entry in registry["models"]}
        inputs = {}
        for model_descriptor in models:
            model_id = model_descriptor["model_id"]
            phase = "strict_frozen_model_load"
            model, history = load_model(
                args.registry, entries[model_id], INHERITED_SOURCE
            )
            before_model = tensor_digest(model.state_dict())
            before_auxiliary = auxiliary_snapshot_digest(model)
            before_execution = identity(model_execution_snapshot(model))
            require(
                before_model == model_descriptor["model_sha256"],
                "Restored endpoint differs",
            )
            write(
                output / (model_id + "--IMPORT.json"),
                {
                    "model_id": model_id,
                    "registry_sha256": REGISTRY,
                    "packet_sha256": model_descriptor["packet_sha256"],
                    "model_sha256": before_model,
                    "restored_history": history,
                    "history_used_for_qualification_updates": False,
                },
            )
            for case in (row for row in population if row["model_id"] == model_id):
                context = case["context"]
                source_id = context["source_id"]
                if source_id not in inputs:
                    public, target = batch([source_id], NAMESPACE)
                    public = {
                        key: value.double() if value.is_floating_point() else value
                        for key, value in public.items()
                    }
                    inputs[source_id] = (public, target)
                    torch.save(
                        {
                            "public": public,
                            "target": target,
                            "namespace": NAMESPACE,
                            "source_id": source_id,
                        },
                        output / "inputs" / f"source-{source_id:03d}.pt",
                    )
                public, target = inputs[source_id]
                observer = RestorationObserver(
                    target, namespace=NAMESPACE, source_id=source_id
                )
                seeds = SampledSeedPlan(**case["seeds"])
                require(
                    asdict(seeds) == case["seeds"],
                    "Declared owned random streams differ",
                )
                episodes = {}
                phase = "actual_old_new_policy_pair"
                before_global = tensor_digest(torch.get_rng_state())
                for label, executor in (
                    ("old", execute_sampled),
                    ("coalesced", execute_terminal_coalesced),
                ):
                    directory = output / "episodes" / case["case_id"] / label
                    result["attempted_requests"] += 1
                    with torch.no_grad():
                        episode = executor(
                            model,
                            public,
                            observer,
                            directory,
                            seed=seeds.policy_seed,
                            source_id=source_id,
                            initial_credits=context["credits"],
                            horizon=context["horizon"],
                            strategy=case["strategy"],
                            sampled_seed_plan=seeds,
                            resource_observation="logical_zero",
                        )
                    result["actual_requests"] += 1
                    result["actual_media_files"] += len(
                        episode.record["artifact_sha256"]
                    )
                    result["actual_core_traces"] += len(
                        episode.record["core_trace_files"]
                    )
                    episodes[label] = (episode, directory)
                require(
                    tensor_digest(torch.get_rng_state()) == before_global,
                    "A paired runtime consumed global RNG",
                )
                old, old_dir = episodes["old"]
                new, new_dir = episodes["coalesced"]
                phase = "full_pair_content_RNG_and_ledger_verification"
                checked = verify_pair(old, new, old_dir, new_dir, case)
                result["paired_cases"].append(checked)
                write(output / (case["case_id"] + "--PAIR.json"), checked)
                if (
                    case["strategy"] == "dynamic"
                    and context["label"] in GRADIENT_CONTEXTS
                ):
                    phase = "actual_live_encoder_actor_gradient_identity"
                    check = neural_gradient_check(
                        model, public, old_dir, case, output / "gradients"
                    )
                    result["neural_gradient_cases"].append(check)
                    write(output / (case["case_id"] + "--GRADIENT.json"), check)
                require(
                    tensor_digest(model.state_dict()) == before_model,
                    "Frozen endpoint weights changed",
                )
                require(
                    auxiliary_snapshot_digest(model) == before_auxiliary
                    and identity(model_execution_snapshot(model)) == before_execution,
                    "Qualification changed model behavior, auxiliary state or parameter flags",
                )
                require(
                    tensor_digest(torch.get_rng_state()) == before_global,
                    "Qualification neural autograd consumed global RNG",
                )
            del model
        require(
            (
                result["attempted_requests"],
                result["actual_requests"],
                result["actual_media_files"],
                len(result["paired_cases"]),
                len(result["neural_gradient_cases"]),
            )
            == (288, 288, 1152, 144, 24),
            "The registered complete qualification population did not finish",
        )
        verify_source(args.source_manifest, args.source_sha256)
        result["mapping_coverage"] = [
            {
                "model_id": row["case"]["model_id"],
                "strategy": row["case"]["strategy"],
                "context": row["case"]["context"],
                "case_id": row["case_id"],
                "pairs": 1,
                "admissible_decisions": row["admissible_decisions"],
                "mapped_pairs": int(bool(row["mapped_action_indices"])),
            }
            for row in result["paired_cases"]
        ]
        result["negative_control_coverage"] = {
            "fixed_cases": 24,
            "returned_cases": len(result["neural_gradient_cases"]),
            "resolved_cases": sum(
                row["negative_control"]["resolved"]
                for row in result["neural_gradient_cases"]
            ),
            "unresolved_cases_retained": sum(
                not row["negative_control"]["resolved"]
                for row in result["neural_gradient_cases"]
            ),
            "not_a_qualification_failure_when_contrast_is_numerically_unresolved": True,
        }
        result.update(
            status="qualified",
            all_snapshots_unchanged=True,
            natural_zero_mapping_cells_retained=True,
            no_reseeding_or_weight_edit=True,
            dynamic_and_greedy_runtime_not_fixed_schedule_only=True,
            physical_cost_dominance_claimed=False,
            raw_core_media_and_ledgers_verified_for_all_actual_requests=True,
            independent_tar_readback_pending=True,
        )
    except BaseException as error:
        result["failure"] = {
            "phase": phase,
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    result["whole_process_wall_seconds"] = time.perf_counter() - started
    result["whole_process_cpu_seconds"] = cpu() - began_cpu
    result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    files = {
        path.relative_to(output).as_posix(): {
            "bytes": path.stat().st_size,
            "sha256": sha(path),
        }
        for path in sorted(output.rglob("*"))
        if path.is_file()
    }
    write(
        output / "ALL_FILES.json",
        {"files": files, "excluded_terminal_receipt": "RESULTS.json"},
    )
    result["all_files_sha256"] = sha(output / "ALL_FILES.json")
    write(output / "RESULTS.json", result)
    print(
        json.dumps(
            {
                "status": result["status"],
                "results_sha256": sha(output / "RESULTS.json"),
                "actual_requests": result["actual_requests"],
                "actual_media_files": result["actual_media_files"],
                "failure": result.get("failure"),
            },
            allow_nan=False,
        )
    )
    return 0 if result["status"] == "qualified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
