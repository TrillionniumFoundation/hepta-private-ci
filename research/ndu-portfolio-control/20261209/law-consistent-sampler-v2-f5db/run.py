"""Frozen zero-update qualification; actual retained CPU-f64 samples, no stubs."""

import argparse
from dataclasses import fields, is_dataclass, replace
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import torch

from backend import Backend
from law_consistent_sampler import CommonPrimal, GradientRequest as G, GradientUnavailable, tensor_tree_digest


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Recorder:
    def __init__(self, directory):
        self.directory = directory
        self.rows = []

    def __call__(self, kind, ordinal, primal, identity):
        arrays = {}

        def visit(value, name):
            if torch.is_tensor(value):
                arrays[name] = value.detach().cpu().contiguous().numpy().copy()
            elif is_dataclass(value):
                for field in fields(value):
                    visit(getattr(value, field.name), name + "." + field.name)
            elif isinstance(value, dict):
                for key, child in value.items():
                    visit(child, name + "." + str(key))
            elif isinstance(value, (tuple, list)):
                for index, child in enumerate(value):
                    visit(child, name + "." + str(index))

        visit(primal, "primal")
        path = self.directory / f"primal-{len(self.rows):03d}.npz"
        with path.open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        with np.load(path, allow_pickle=False) as stored:
            require(set(stored.files) == set(arrays), "Primal retention lost an array")
            for name, array in arrays.items():
                require(stored[name].dtype == array.dtype and stored[name].shape == array.shape
                        and stored[name].tobytes() == array.tobytes(), "Primal readback differs")
        self.rows.append({"kind": kind, "path_ordinal": ordinal, "file": path.name,
                          "file_sha256": file_sha(path), "primal_sha256": identity,
                          "arrays": len(arrays), "readback_exact": True})


def parameters():
    return tuple(torch.tensor([value], dtype=torch.float64, requires_grad=True)
                 for value in (0.2, 1.1, 0.35, 0.7, 0.8, 0.0))


def noise(gaussian=0.1, uniform=0.8):
    return {"gaussian": torch.tensor([gaussian], dtype=torch.float64),
            "uniform": torch.tensor([uniform], dtype=torch.float64)}


def smooth_core_probe(output, state, log_masses):
    value = output.square().sum()
    for layer in state:
        for key in sorted(layer):
            value = value + layer[key].square().sum()
    for mass in log_masses:
        value = value + 0.3 * mass.sum()
    return value


def main(args):
    started = time.monotonic()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    evidence = output.parent / "primals"
    evidence.mkdir(exist_ok=False)
    backend = Backend(args.source, Path(__file__).with_name("BACKEND_SOURCES.json"))
    recorder = Recorder(evidence)
    results = []
    rng_before = tensor_tree_digest(torch.random.get_rng_state())

    # All four combinations use the same fixed public parameters and innovations.
    identities = []
    for ambient in (False, True):
        for request in (G.OMIT, G.REQUIRE):
            path = CommonPrimal(backend, recorder)
            with torch.set_grad_enabled(ambient):
                observed = path.sample(*parameters(), **noise(), request=request)
            require(observed.rejection is None, "Interior scalar representation unexpectedly failed")
            identities.append(observed.primal_sha256)
            results.append({"case": "scalar_mode_parity", "ambient_grad": ambient,
                            "request": request.value, "primal_sha256": observed.primal_sha256})
    require(len(set(identities)) == 1, "Ambient or explicit gradient mode changed the primal")

    # First derivatives on the admitted interior match the untouched v5 backend.
    original = parameters()
    path = CommonPrimal(backend, recorder)
    represented = path.sample(*original, **noise(), request=G.REQUIRE).for_training()
    actual = path.checked_gradients(represented.voltage.square().sum() + 0.3 * represented.log_hit_mass.sum(), original)
    reference_parameters = parameters()
    reference = backend.gradient.sample_interval(*reference_parameters, **noise())
    expected = torch.autograd.grad(reference.voltage.square().sum() + 0.3 * reference.log_hit_mass.sum(), reference_parameters)
    require(tensor_tree_digest(actual) == tensor_tree_digest(expected), "Accepted derivatives changed")
    results.append({"case": "interior_v5_derivative_parity", "coordinates": 6,
                    "actual_derivatives": [float(value) for value in actual], "bitwise_equal": True})

    for fault in ("scalar_parameter_mutation", "nonfinite_scalar_loss"):
        values = parameters()
        path = CommonPrimal(backend, recorder)
        observed = path.sample(*values, **noise(), request=G.REQUIRE)
        loss = observed.for_training().voltage.square().sum()
        if fault == "scalar_parameter_mutation":
            with torch.no_grad():
                values[0].add_(0.001)
        else:
            # Its derivative can be finite despite its invalid primal value.
            loss = loss + float("inf")
        optimizer = torch.optim.Adam(values, lr=1e-3)
        before = tensor_tree_digest((values, optimizer.state_dict()))
        try:
            path.optimizer_step(optimizer, loss)
            raise AssertionError("Invalid scalar candidate reached autograd/update")
        except GradientUnavailable as error:
            expected_reason = "changed after sampling" if fault == "scalar_parameter_mutation" else "finite scalar"
            require(expected_reason in str(error), "Scalar qualification failed at the wrong boundary")
        require(before == tensor_tree_digest((values, optimizer.state_dict())), "Scalar refusal changed Adam")
        results.append({"case": fault, "optimizer_unchanged": True, "rejected_before_autograd": True})

    # Two declared counterexamples: diagnostic/transport rejection after a valid
    # sample. These are retained finite inputs, not random draws or a tail-rate estimate.
    for label, drift, gaussian in (("survivor_tail", 0.35, -40.0), ("saturated_hit", 100.0, 0.1)):
        values = list(parameters())
        values[2] = torch.tensor([drift], dtype=torch.float64, requires_grad=True)
        innovations = noise(gaussian)
        with torch.no_grad():
            old_forward = backend.forward.sample_interval_forward(*values, **innovations)
        old_error = None
        try:
            backend.gradient.sample_interval(*values, **innovations)
        except FloatingPointError as error:
            old_error = str(error)
        require(old_error is not None, "The registered legacy mismatch did not reproduce")
        path = CommonPrimal(backend, recorder)
        observed = path.sample(*values, **innovations, request=G.REQUIRE)
        require(observed.rejection is not None and torch.equal(observed.primal.voltage, old_forward.voltage),
                "Gradient refusal changed the normal output")
        optimizer = torch.optim.Adam(values, lr=1e-3)
        before = tensor_tree_digest((values, optimizer.state_dict()))
        try:
            path.optimizer_step(optimizer, values[0].sum())
            raise AssertionError("An unavailable gradient reached the optimizer")
        except GradientUnavailable:
            pass
        require(before == tensor_tree_digest((values, optimizer.state_dict()))
                and all(value.grad is None for value in values), "Rejected update mutated model or Adam")
        results.append({"case": label, "legacy_inference": "normal", "legacy_gradient": old_error,
                        "new_primal": "normal", "new_gradient": observed.rejection.reason,
                        "voltage": float(observed.primal.voltage), "hit": bool(observed.primal.hit),
                        "optimizer_unchanged": True, "redraws": 0})

    # Unknown errors, even with a known message, must propagate from their true site.
    original_function = backend.gradient.sample_interval
    unknown = FloatingPointError("Nonfinite sampled-kernel result")

    def fail_unknown(*_args, **_kwargs):
        raise unknown

    backend.gradient.sample_interval = fail_unknown
    path = CommonPrimal(backend, recorder)
    count = len(recorder.rows)
    try:
        try:
            path.sample(*parameters(), **noise(), request=G.REQUIRE)
            raise AssertionError("Unknown exception was swallowed")
        except FloatingPointError as error:
            require(error is unknown and path.aborted, "Unknown exception changed identity")
        require(len(recorder.rows) == count + 1, "Primal was not retained before unknown failure")
    finally:
        backend.gradient.sample_interval = original_function
    results.append({"case": "unknown_origin_propagates", "primal_retained_before_error": True})

    def wrong_primal(*values, **innovations):
        result = original_function(*values, **innovations)
        return replace(result, voltage=result.voltage + 1e-12)

    backend.gradient.sample_interval = wrong_primal
    try:
        observed = CommonPrimal(backend, recorder).sample(*parameters(), **noise(), request=G.REQUIRE)
        require(observed.rejection.reason == "primal_bit_mismatch", "Changed represented value was admitted")
    finally:
        backend.gradient.sample_interval = original_function
    results.append({"case": "changed_gradient_primal_rejected", "normal_primal_retained": True})

    # Real recurrent Hepta execution: two steps, width 32, all state coordinates.
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(2026120901)
        core = backend.core.SampledHeptaCore(32, depth=1, mode="dual", boundary_mode="direct")
    x = torch.linspace(-1.0, 1.0, 32, dtype=torch.float64).reshape(1, 32)
    state = core.initial_state(1, content=x)
    streams = [{"gaussian": torch.full_like(x, z), "uniform": torch.full_like(x, u)}
               for z, u in ((0.1, 0.5), (-0.2, 0.8))]
    core_identities = []
    for ambient in (False, True):
        for request in (G.OMIT, G.REQUIRE):
            path = CommonPrimal(backend, recorder)
            previous, value, hashes = state, x, []
            for innovation in streams:
                with torch.set_grad_enabled(ambient):
                    result = path.core_step(core, value, previous, dt=0.5,
                                            innovations=[innovation], request=request)
                require(result.rejection is None, "Registered recurrent interior rejected")
                hashes.append(result.primal_sha256)
                value, previous, _ = result.for_training() if request is G.REQUIRE else result.primal
            core_identities.append(hashes)
    require(all(row == core_identities[0] for row in core_identities), "Recurrent state law depends on gradient mode")
    results.append({"case": "two_step_actual_hepta_parity", "width": 32, "depth": 1,
                    "mode_combinations": 4, "primal_transitions": 8, "bitwise_state_parity": True})

    # Inspect every actual core derivative, honestly retaining absent coordinates.
    # This fixed smooth probe is not a learned NDU objective.
    named = tuple(core.named_parameters())
    previous, value, masses = state, x, []
    for innovation in streams:
        value, previous, auxiliary = core.step(value, previous, dt=0.5, innovations=[innovation])
        masses.append(auxiliary["kernel_log_mass"])
    reference_loss = smooth_core_probe(value, previous, masses)
    reference_gradients = torch.autograd.grad(reference_loss, tuple(parameter for _, parameter in named), allow_unused=True)
    path = CommonPrimal(backend, recorder)
    previous, value, masses = state, x, []
    for innovation in streams:
        observed = path.core_step(core, value, previous, dt=0.5, innovations=[innovation], request=G.REQUIRE)
        value, previous, auxiliary = observed.for_training()
        masses.append(auxiliary["kernel_log_mass"])
    actual_loss = smooth_core_probe(value, previous, masses)
    inspected = torch.autograd.grad(actual_loss, tuple(parameter for _, parameter in named),
                                    allow_unused=True, retain_graph=True)
    require(all((left is None) == (right is None) for left, right in zip(inspected, reference_gradients, strict=True)),
            "A core parameter acquired or lost its derivative graph")
    require(tensor_tree_digest(inspected) == tensor_tree_digest(reference_gradients),
            "Whole recurrent parameter gradients changed")
    used = tuple(parameter for (_, parameter), gradient in zip(named, reference_gradients, strict=True) if gradient is not None)
    gated = path.checked_gradients(actual_loss, used)
    require(tensor_tree_digest(gated) == tensor_tree_digest(tuple(g for g in reference_gradients if g is not None)),
            "Whole-path gate changed admitted complete derivatives")
    results.append({"case": "two_step_all_core_parameter_gradients", "parameter_blocks": len(named),
                    "parameter_scalars": sum(parameter.numel() for _, parameter in named),
                    "parameter_names": [name for name, _ in named],
                    "actually_unused_parameters": [name for (name, _), gradient in
                                                   zip(named, reference_gradients, strict=True) if gradient is None],
                    "all_present_derivatives_bitwise_equal": True,
                    "smooth_probe_includes_final_output_state_and_both_log_masses": True,
                    "optimizer_updates": 0})

    # Complete two-step observed path survives a derivative failure. The entire
    # path is rejected before optimizer assignment, including a later good step.
    path = CommonPrimal(backend, recorder)
    bad = {"gaussian": torch.full_like(x, -40.0), "uniform": torch.full_like(x, 0.8)}
    first = path.core_step(core, x, state, dt=0.5, innovations=[bad], request=G.REQUIRE)
    require(first.rejection is not None, "Registered recurrent tail did not reject its gradient")
    value, previous, _ = first.primal
    second = path.core_step(core, value, previous, dt=0.5, innovations=[streams[1]], request=G.OMIT)
    require(bool(torch.isfinite(second.primal[0]).all()), "The retained primal path did not finish")
    optimizer = torch.optim.Adam(core.parameters(), lr=1e-3)
    before = tensor_tree_digest((core.state_dict(), optimizer.state_dict()))
    try:
        path.optimizer_step(optimizer, next(core.parameters()).sum())
        raise AssertionError("A partial whole-path derivative reached the optimizer")
    except GradientUnavailable:
        pass
    require(before == tensor_tree_digest((core.state_dict(), optimizer.state_dict())), "Whole-path refusal mutated optimizer")
    results.append({"case": "whole_path_update_refusal", "actual_primal_transitions": 2,
                    "normal_terminal_state": True, "optimizer_unchanged": True})

    # Detect mutation after the LAST forward, before autograd or Adam is called.
    path = CommonPrimal(backend, recorder)
    observed = path.core_step(core, x, state, dt=0.5, innovations=[streams[0]], request=G.REQUIRE)
    saved = {name: value.detach().clone() for name, value in core.state_dict().items()}
    with torch.no_grad():
        core.layers[0].drift_bias.add_(0.001)
    optimizer = torch.optim.Adam(core.parameters(), lr=1e-3)
    before = tensor_tree_digest((core.state_dict(), optimizer.state_dict()))
    try:
        path.optimizer_step(optimizer, observed.for_training()[0].sum())
        raise AssertionError("Post-forward parameter mutation reached autograd/update")
    except GradientUnavailable as error:
        require("changed after sampling" in str(error), "Mutation was rejected at the wrong boundary")
    require(before == tensor_tree_digest((core.state_dict(), optimizer.state_dict())), "Mutation refusal changed Adam")
    core.load_state_dict(saved, strict=True)
    results.append({"case": "last_step_parameter_mutation_gate", "optimizer_unchanged": True,
                    "deliberate_fixture_parameter_perturbation_restored": True})

    # Mode affects the transition law without appearing in state_dict.
    path = CommonPrimal(backend, recorder)
    observed = path.core_step(core, x, state, dt=0.5, innovations=[streams[0]], request=G.OMIT)
    weights_before = tensor_tree_digest(core.state_dict())
    core.mode = "ordinary"
    count = len(recorder.rows)
    try:
        path.core_step(core, x, state, dt=0.5, innovations=[streams[0]], request=G.OMIT)
        raise AssertionError("A different transition mode was accepted as the same path")
    except ValueError as error:
        require("changed within" in str(error) and path.aborted, "Configuration mutation was not rejected")
    finally:
        core.mode = "dual"
    require(weights_before == tensor_tree_digest(core.state_dict()) and len(recorder.rows) == count,
            "Mode check executed a changed primal")
    results.append({"case": "between_step_mode_mutation", "weight_bytes_unchanged": True,
                    "changed_primal_executed": False})
    require(tensor_tree_digest(torch.random.get_rng_state()) == rng_before, "An adapter consumed global RNG")
    backend.verify()
    summary = {"schema": "hepta.common-primal.qualification.v2", "status": "complete",
               "environment": {"python": platform.python_version(), "torch": str(torch.__version__),
                               "numpy": str(np.__version__), "platform": platform.platform(),
                               "threads": torch.get_num_threads(), "device": "cpu", "dtype": "float64"},
               "cases": results, "primal_records": recorder.rows,
               "actual_primal_calls": len(recorder.rows), "optimizer_updates": 0,
               "sampling_rng_calls": 0, "explicit_fixture_innovations": True,
               "global_rng_unchanged": True, "semantic_media_generated": 0,
               "totality_proved": False, "ideal_or_machine_gradient_unbiasedness_proved": False,
               "source_sha256": {name: file_sha(Path(__file__).with_name(name)) for name in
                                 ("law_consistent_sampler.py", "backend.py", "BACKEND_SOURCES.json", "run.py")},
               "wall_seconds": time.monotonic() - started}
    output.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": summary["status"], "cases": len(results), "primals": len(recorder.rows),
                      "optimizer_updates": 0, "output_sha256": file_sha(output)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=str(Path(__file__).with_name("frozen_backend")))
    parser.add_argument("--output", required=True)
    main(parser.parse_args())
