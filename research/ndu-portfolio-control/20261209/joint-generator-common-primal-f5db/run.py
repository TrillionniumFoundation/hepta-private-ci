"""Fixed, zero-update qualification of the real original JointGenerator APIs."""

import argparse
import copy
from dataclasses import replace
import hashlib
import importlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time


HERE = Path(__file__).resolve().parent
MODEL_SEED = 2026120902
EMISSION_SEED = 2026120903
EVIDENCE_LIMIT = 64 * 1024 * 1024


def make_public():
    public = {}
    for name, shape in (("image", (3, 16, 16)), ("audio", (1024,)), ("video", (4, 3, 16, 16))):
        count = 1
        for dimension in shape:
            count *= dimension
        low, high = (-0.7, 0.7) if name == "audio" else (0.1, 0.9)
        public[name] = torch.linspace(low, high, count, dtype=torch.float64).reshape(1, *shape)
        public[name + "_mask"] = torch.ones_like(public[name])
    public["tokens"] = torch.tensor([[3, 1, 4, 1]], dtype=torch.long)
    return public


def make_model(module):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(MODEL_SEED)
        return module.SampledJointGeneratorV3(width=32, depth=1, mode="dual", boundary="direct",
                                              observation="full_public", token_limit=16)


def streams(tail=False):
    values = ((-40.0 if tail else 0.1, 0.5), (-0.2, 0.8))
    return [[{"gaussian": torch.full((1, 32), z, dtype=torch.float64),
              "uniform": torch.full((1, 32), u, dtype=torch.float64)}] for z, u in values]


def owned_program(backend, model, public, innovations, directory, ambient, request):
    recorder = Recorder(directory / "observations")
    with torch.set_grad_enabled(ambient):
        owner = JointGeneratorOwner(backend, model, public, request=request, recorder=recorder)
        state = owner.encode()
        for innovation in innovations:
            state = owner.advance(state, "shared", innovations=innovation)
        state = owner.advance(state, "stop")
        owner.emit(state, seed=EMISSION_SEED, directory=directory / "media")
    representations = []
    if request is G.REQUIRE:
        for index, stage in enumerate(owner.stages):
            if stage.representation is not None:
                representations.append(retain_tree(directory / "representations", f"stage-{index:02d}", stage.representation))
    return owner, recorder.rows, representations


def direct_program(model, public, innovations, codec, directory, grad):
    results, evidence = [], []
    with torch.set_grad_enabled(grad):
        state = model.encode(public)
        results.append(state)
        for innovation in innovations:
            result = model.advance(state, "shared", public, innovations=innovation)
            results.append(result)
            state = result[0]
        stopped = model.advance(state, "stop", public)
        results.append(stopped)
        rng = torch.Generator(device="cpu").manual_seed(EMISSION_SEED)
        results.append((*model.sample(stopped[0], rng, deterministic=False), rng.get_state().clone()))
    if directory is not None:
        for index, result in enumerate(results):
            evidence.append(retain_tree(directory / "results", f"stage-{index:02d}", result))
        observed = codec.quantize_sample({name: value[0].detach().numpy() for name, value in results[-1][0].items()})
        _, hashes = codec.write_observation(observed, directory / "media")
    else:
        hashes = None
    return results, evidence, hashes


def smooth_probe(results):
    """Explicit derivative plumbing probe; it is NOT an NDU training objective."""
    state, emitted = results[-2][0], results[-1]
    value = 0.001 * emitted[2].sum()
    for modality in ("image", "audio", "video"):
        value = value + 0.1 * emitted[1][modality].square().mean()
    value = value + 0.01 * state.shared.square().sum() + 0.01 * state.slots.square().sum()
    for result in results[1:-2]:
        value = value + 0.003 * result[1]["kernel_log_mass"].sum()
    return value


def expect_refusal(function, fragment):
    try:
        function()
        raise AssertionError("A deliberately invalid generator path was admitted")
    except GradientUnavailable as error:
        require(fragment in str(error), "The invalid path failed at a different gate: " + str(error))
        return str(error)


def main(args):
    started = time.monotonic()
    torch.set_num_threads(1)
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    evidence_root = output.parent / "generator-evidence"
    evidence_root.mkdir(exist_ok=False)
    backend = Backend(args.source, HERE / "GENERATOR_SOURCES.json")
    module = importlib.import_module(backend.core.__package__ + ".sampled_model_v3")
    codec = importlib.import_module(backend.core.__package__ + ".observable_codec_v3")
    rng_before = tensor_tree_digest(torch.random.get_rng_state())
    model, public, innovations = make_model(module), make_public(), streams()
    input_receipt = retain_tree(evidence_root, "declared-public-and-innovations", (public, innovations))
    cases, paths = [], []

    for ambient in (False, True):
        for request in (G.OMIT, G.REQUIRE):
            label = f"ambient-{int(ambient)}-request-{request.value}"
            owner, primal_rows, represented_rows = owned_program(
                backend, model, public, innovations, evidence_root / label, ambient, request)
            require(all(stage.rejection is None for stage in owner.stages), "The fixed ordinary generator path rejected")
            row = {"case": "actual_joint_generator_mode_parity", "label": label,
                   "ambient_grad": ambient, "request": request.value,
                   "primal_hashes": [stage.primal_sha256 for stage in owner.stages],
                   "full_original_primal_hashes": [stage.primal_complete_sha256 for stage in owner.stages],
                   "media": owner.media_receipt, "budget": owner.budget.receipt(),
                   "original_primals": primal_rows, "original_representations": represented_rows}
            cases.append(row)
            paths.append(owner)
    for owner in paths[1:]:
        require([stage.primal_sha256 for stage in owner.stages] == cases[0]["primal_hashes"],
                "Ambient/explicit gradient mode changed complete generated state or emission RNG")
        require([stage.primal_complete_sha256 for stage in owner.stages] == cases[0]["full_original_primal_hashes"],
                "Ambient/explicit gradient mode changed original forward auxiliaries")
        require(owner.media_receipt["files"] == paths[0].media_receipt["files"], "Real four-media bytes changed")

    reference, reference_evidence, reference_files = direct_program(
        model, public, innovations, codec, evidence_root / "original-forward", False)
    require([tensor_tree_digest(complete_payload(result)) for result in reference]
            == cases[0]["full_original_primal_hashes"], "Owner changed the original direct forward payload")
    require(reference_files == paths[0].media_receipt["files"], "Owner changed original direct media bytes")
    cases.append({"case": "original_direct_forward_complete_parity", "all_payload_bytes_equal": True,
                  "all_media_bytes_equal": True, "original_results": reference_evidence})

    represented, represented_evidence, represented_files = direct_program(
        model, public, innovations, codec, evidence_root / "original-gradient", True)
    candidate = paths[-1]
    actual_results = [stage.for_training() for stage in candidate.stages]
    expected_hashes = [tensor_tree_digest(complete_payload(result)) for result in represented]
    require([tensor_tree_digest(complete_payload(result)) for result in actual_results] == expected_hashes,
            "Owner changed an original gradient representation or its full auxiliaries")
    require(represented_files == reference_files, "Original gradient emission differs from original forward")
    named = tuple(model.named_parameters())
    parameters = tuple(value for _, value in named)
    expected = torch.autograd.grad(smooth_probe(represented), parameters, allow_unused=True)
    actual_loss = smooth_probe(actual_results)
    actual = torch.autograd.grad(actual_loss, parameters, allow_unused=True, retain_graph=True)
    require(all((left is None) == (right is None) for left, right in zip(expected, actual, strict=True)),
            "Full generator graph acquired or lost a parameter")
    require(tensor_tree_digest(expected) == tensor_tree_digest(actual), "Full generator parameter derivatives changed")
    for left, right in zip(expected, actual, strict=True):
        if left is not None:
            require(left.dtype == right.dtype and left.shape == right.shape
                    and left.detach().contiguous().numpy().tobytes() == right.detach().contiguous().numpy().tobytes(),
                    "An actual direct/owner derivative byte changed")
    active = [name for (name, _), value in zip(named, expected, strict=True) if value is not None]
    gated = candidate.checked_gradients(actual_loss, active)
    require(tensor_tree_digest(gated) == tensor_tree_digest(dict(zip(active, (v for v in expected if v is not None), strict=True))),
            "Complete generator gate changed admitted gradients")
    gradients = {"original": retain_gradients(evidence_root / "gradients", "direct", named, expected),
                 "owner": retain_gradients(evidence_root / "gradients", "owner", named, actual),
                 "gated": retain_tree(evidence_root / "gradients", "gated", gated)}
    cases.append({"case": "original_complete_generator_gradient_parity",
                  "all_original_representation_bytes_equal": True, "all_present_derivatives_bitwise_equal": True,
                  "parameter_blocks": len(named), "parameter_scalars": sum(value.numel() for _, value in named),
                  "actually_unused_parameters": gradients["original"]["none_parameters"],
                  "explicit_gate_mask": active, "gradients": gradients,
                  "original_gradient_results": represented_evidence, "optimizer_updates": 0})

    # A numerical derivative failure does not replace any generated state or media.
    bad_streams = streams(tail=True)
    bad_owner, bad_primals, bad_representations = owned_program(
        backend, model, public, bad_streams, evidence_root / "known-gradient-refusal", True, G.REQUIRE)
    require(any(stage.rejection is not None for stage in bad_owner.stages), "The fixed tail did not exercise refusal")
    bad_direct, bad_direct_evidence, bad_files = direct_program(
        model, public, bad_streams, codec, evidence_root / "known-gradient-refusal-direct", False)
    require([stage.primal_complete_sha256 for stage in bad_owner.stages]
            == [tensor_tree_digest(complete_payload(result)) for result in bad_direct],
            "Gradient refusal changed original direct generated payloads")
    require(bad_files == bad_owner.media_receipt["files"], "Gradient refusal changed real output bytes")
    try:
        direct_program(model, public, bad_streams, codec, None, True)
        raise AssertionError("The original gradient path did not reject the fixed tail")
    except FloatingPointError as error:
        old_error = {"type": type(error).__name__, "message": str(error)}
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    before = tensor_tree_digest((model.state_dict(), optimizer.state_dict()))
    reason = expect_refusal(lambda: bad_owner.checked_gradients(next(model.parameters()).sum(), active),
                            "no admitted gradient representation")
    require(before == tensor_tree_digest((model.state_dict(), optimizer.state_dict()))
            and all(value.grad is None for value in model.parameters()), "Refused path modified model or Adam")
    cases.append({"case": "real_generator_tail_still_delivers_four_media", "legacy_gradient_error": old_error,
                  "rejections": [stage.rejection for stage in bad_owner.stages], "whole_path_gate": reason,
                  "original_complete_payload_bytes_equal": True, "original_media_bytes_equal": True,
                  "optimizer_unchanged": True, "redraws": 0, "primals": bad_primals,
                  "representations": bad_representations, "direct_results": bad_direct_evidence})

    # Gates before another action: no content transition or output can hide a mutation.
    for fault in ("budget_replacement", "public_mutation", "action_binding_mutation", "cross_owner_state"):
        recorder = Recorder(evidence_root / fault / "observations")
        owner = JointGeneratorOwner(backend, model, public, request=G.REQUIRE, recorder=recorder)
        state = owner.encode()
        if fault == "budget_replacement":
            owner.budget = replace(owner.budget, initial=owner.budget.initial + 1)
        elif fault == "public_mutation":
            owner.public["tokens"][0, 0] = 4
        elif fault == "action_binding_mutation":
            state.binding["ordinal"] = 1000
        if fault == "cross_owner_state":
            try:
                owner.advance(paths[0].stages[0], "shared", innovations=innovations[0])
                raise AssertionError("A foreign state was admitted")
            except ValueError as error:
                require("current state" in str(error), "A foreign state failed at the wrong boundary")
                reason = str(error)
        else:
            reason = expect_refusal(lambda: owner.advance(state, "shared", innovations=innovations[0]), "changed")
        require(len(owner.stages) == 1 and len(recorder.rows) == 1, "The gate ran an additional primal")
        cases.append({"case": fault, "rejection": reason, "new_content_transitions": 0,
                      "retained_initial_primal": recorder.rows})

    # Recheck the original generator identity and derivative auxiliaries at the final gate.
    for fault in ("final_parameter_mutation", "represented_auxiliary_mutation", "nonfinite_objective", "delivered_file_mutation"):
        local_model = copy.deepcopy(model)
        local_streams = innovations if fault == "represented_auxiliary_mutation" else []
        owner, primals, reps = owned_program(backend, local_model, public, local_streams,
                                            evidence_root / fault, True, G.REQUIRE)
        loss = smooth_probe([stage.for_training() for stage in owner.stages])
        if fault == "final_parameter_mutation":
            with torch.no_grad():
                local_model.emissions["text"].bias.add_(0.25)
            fragment = "changed within the episode"
        elif fault == "represented_auxiliary_mutation":
            with torch.no_grad():
                owner.stages[1].representation[1]["kernel_log_mass"].add_(0.25)
            fragment = "gradient auxiliaries changed"
        elif fault == "delivered_file_mutation":
            original_bundle = evidence_root / fault / "media"
            shutil.copytree(original_bundle, evidence_root / fault / "original-media-before-tamper")
            # Legal alternative ontology text keeps decoding valid while changing the delivered output.
            tokens = owner.stages[-1].primal[0]["text"][0]
            (original_bundle / "text.txt").write_text(f"action={(int(tokens[0]) + 1) % 63};sound={int(tokens[1])}\n")
            fragment = "delivered media bytes changed"
        else:
            loss = loss + float("inf")
            fragment = "finite scalar"
        before = tensor_tree_digest(local_model.state_dict())
        reason = expect_refusal(lambda: owner.checked_gradients(loss, active), fragment)
        require(before == tensor_tree_digest(local_model.state_dict())
                and all(value.grad is None for value in local_model.parameters()), "Rejected gate changed parameters")
        cases.append({"case": fault, "gate_rejection": reason, "parameters_unchanged_by_gate": True,
                      "original_primals": primals, "original_representations": reps})

    require(tensor_tree_digest(torch.random.get_rng_state()) == rng_before, "Global random state changed")
    require(paths[0].model_identity() == paths[0].model_sha
            and all(value.grad is None for value in model.parameters()), "The original model changed during qualification")
    all_files = sorted(path for path in evidence_root.rglob("*") if path.is_file())
    total_bytes = sum(path.stat().st_size for path in all_files)
    require(total_bytes <= EVIDENCE_LIMIT, "Declared retained-evidence size budget exceeded")
    result = {"profile": PROFILE, "qualification_complete": True, "optimizer_updates": 0,
              "scope": "actual four-output small JointGenerator, fixed CPU-float64 paths, no NDU efficacy claim",
              "environment": {"python": platform.python_version(), "torch": torch.__version__,
                              "numpy": np.__version__, "pillow": PIL.__version__, "torch_threads": torch.get_num_threads()},
              "model_seed": MODEL_SEED, "emission_seed": EMISSION_SEED, "global_rng_unchanged": True,
              "fixed_actions": ["shared", "shared", "stop", "emit"], "model_config": model.config,
              "initial_and_final_model_sha256": paths[0].model_sha,
              "declared_inputs": input_receipt, "backend_sources": backend.files,
              "new_sources": {path.name: file_sha(path) for path in HERE.iterdir() if path.suffix in (".py", ".json")},
              "cases": cases, "evidence_bytes": total_bytes, "evidence_limit_bytes": EVIDENCE_LIMIT,
              "evidence_file_count": len(all_files), "wall_seconds": time.monotonic() - started,
              "limitations": ["Not a proof of primitive totality or gradient unbiasedness after numerical admission",
                              "No optimizer update, semantic quality estimate, NDU objective validation, or policy optimality experiment",
                              "Service credits price the logical program; replay and retention incur separately measured physical cost",
                              "Static declared action program; policy/critic parameters absent from this objective remain explicitly None"]}
    write_json(output, result)
    print(json.dumps({"qualification_complete": True, "result": str(output), "result_sha256": file_sha(output),
                      "cases": len(cases), "evidence_bytes": total_bytes, "optimizer_updates": 0}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--common", default=str(HERE.parent / "law-consistent-sampler-v2-f5db"))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    common = Path(args.common).resolve()
    for name, expected in json.loads((HERE / "COMMON_SOURCE.json").read_text())["files"].items():
        if Path(name).name != name or hashlib.sha256((common / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Frozen public helper differs: " + name)
    sys.path.insert(0, str(common))
    import numpy as np
    import PIL
    import torch
    from backend import Backend
    from law_consistent_sampler import GradientRequest as G, GradientUnavailable, tensor_tree_digest
    from generator_owner import JointGeneratorOwner, PROFILE, complete_payload
    from evidence import Recorder, file_sha, require, retain_gradients, retain_tree, write_json
    main(args)
