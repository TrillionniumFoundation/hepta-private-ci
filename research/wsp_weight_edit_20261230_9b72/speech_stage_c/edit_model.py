"""Actual parameter edits and complete original speech Predictor replay."""
import hashlib
import struct
import time

from capture_io import encode, require, tensor_bytes, tensor_identity
from edit_scalar_math import BETA, rounded_y_value

EDIT_NAMES = ("speech.decoder.2.weight", "speech.decoder.2.bias")


def identities(torch, refs):
    return {name: tensor_identity(torch, value) for name, value in refs.items()}


def values(torch, image_y, speech_y):
    return rounded_y_value(struct.unpack("<64Q", tensor_bytes(torch, image_y)),
                           struct.unpack("<64Q", tensor_bytes(torch, speech_y)))


def proxy(torch, k, z, data, image_y, terminal, counts):
    counts["proxy_tanh"] += 1
    require(counts["proxy_tanh"] <= 2064, "declared proxy call cap")
    reconstruction = torch.tanh(k * z)
    y, loss = terminal("speech", reconstruction, data["target"], data["lengths"])
    joint = torch.cat((image_y, y))
    p = torch.full_like(joint, 1. / 128)
    mean = torch.sum(p * joint)
    variance = torch.sum(p * (joint - mean).square())
    objective = mean - float(BETA) * (torch.sqrt(1. + variance) - 1.)
    return objective, y, loss, reconstruction


def train_scalar(torch, z, data, image_y, terminal, step, counts, output):
    """Exactly 512 full-batch autodiff updates of one scalar, with fixed eta."""
    started, cpu = time.monotonic(), time.process_time()
    eta = struct.unpack("<d", struct.pack("<Q", step["eta_down_word"]))[0]
    require(eta.as_integer_ratio() == (step["eta_down"].numerator,
                                      step["eta_down"].denominator), "machine step identity")
    trajectory = []
    with torch.enable_grad():
        k = torch.tensor(1., dtype=torch.float64, requires_grad=True)
        for n in range(512):
            output.guard()
            f, _, _, _ = proxy(torch, k, z, data, image_y, terminal, counts)
            counts["scalar_autograd_attempts"] += 1
            gradient, = torch.autograd.grad(f, k)
            counts["scalar_autograd_completed"] += 1
            require(bool(torch.isfinite(f)) and bool(torch.isfinite(gradient)), "finite scalar objective/gradient")
            with torch.no_grad():
                next_k = torch.clamp(k + eta * gradient, 0., 1.)
                require(bool(torch.isfinite(next_k)), "finite projected iterate")
                record = {"step": n, "k_before": float(k), "F_before": float(f),
                          "gradient_before": float(gradient), "k_after": float(next_k),
                          "boundary": bool((next_k == 0) | (next_k == 1))}
                trajectory.append(record)
            k = next_k.detach().requires_grad_(True)
    require(len(trajectory) == 512, "complete fixed 512-step run")
    return float(k.detach()), {"trajectory": trajectory,
           "landmarks": {str(i): trajectory[i] for i in (0, 32, 128)},
           "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu,
           "eta_hex": eta.hex(), "steps": 512,
           "network_parameter_backward_calls": 0, "scalar_autograd_calls": 512}


def replay(torch, predictor, refs, data, generation, h_reference, modules, counts, output):
    """Complete upstream/state/decode per batch; hooks observe without replacing."""
    state = {name: (id(p), p._version, p.requires_grad, p.dtype, p.device)
             for name, p in refs.items()}
    frozen = identities(torch, refs)
    input_ids = {key: tensor_identity(torch, data[key]) for key in ("source", "target", "lengths")}
    rng = torch.get_rng_state().clone()
    linear, tanh = predictor.model.decoder[2], predictor.model.decoder[3]
    require(not linear._forward_hooks and not tanh._forward_hooks, "empty observation hooks")
    observed, hs, zs, ys, losses, reconstructions = {}, [], [], [], [], []

    def observe_linear(module, args, value):
        require(not observed and len(args) == 1 and args[0].shape == (8, 64)
                and value.shape == (8, 4096), "one original final Linear per batch")
        observed.update(h=args[0].detach().clone(), z=value.detach().clone(), zref=value)

    def observe_tanh(module, args, value):
        require(set(observed) == {"h", "z", "zref"} and len(args) == 1
                and args[0] is observed["zref"], "original Linear to Tanh identity")
        observed["reconstruction"] = value

    handles = [linear.register_forward_hook(observe_linear), tanh.register_forward_hook(observe_tanh)]
    started, cpu = time.monotonic(), time.process_time()
    try:
        with torch.no_grad():
            for start in range(0, 64, 8):
                output.guard()
                require(not torch.is_inference_mode_enabled(), "versioned no_grad execution")
                require(all((id(p), p._version, p.requires_grad, p.dtype, p.device) == state[name]
                            and p.grad is None for name, p in refs.items()), "fixed generation parameters")
                require(not any(m.training for m in predictor.modules()), "original eval mode")
                counts["predictor_attempts"] += 1
                require(counts["predictor_attempts"] <= 224, "declared complete-model call cap")
                v = predictor.forward(data["source"][start:start + 8],
                                      data["lengths"][start:start + 8], generation)
                counts["predictor_completed"] += 1
                require(set(observed) == {"h", "z", "zref", "reconstruction"}
                        and v is observed["reconstruction"], "actual Predictor output identity")
                for a in (observed["h"], observed["z"], v):
                    require(a.dtype == torch.float64 and a.device.type == "cpu"
                            and not a.requires_grad and bool(torch.isfinite(a).all()), "finite FP64 actual output")
                require(tensor_bytes(torch, observed["h"]) == tensor_bytes(
                    torch, h_reference[start:start + 8]), "actual upstream h exactly matches original stage A")
                y, loss = modules["training_models"].terminal("speech", v, data["target"][start:start + 8],
                                                            data["lengths"][start:start + 8])
                hs.append(observed["h"]); zs.append(observed["z"])
                ys.append(y.clone()); losses.append(loss.clone()); reconstructions.append(v.clone())
                observed.clear()
    finally:
        for handle in handles:
            handle.remove()
    require(identities(torch, refs) == frozen
            and all((id(p), p._version, p.requires_grad, p.dtype, p.device) == state[name]
                    and p.grad is None for name, p in refs.items()), "parameter values/versions unchanged in replay")
    require(input_ids == {key: tensor_identity(torch, data[key]) for key in input_ids}
            and torch.equal(rng, torch.get_rng_state()), "input and RNG preservation")
    return {"h": torch.cat(hs), "z": torch.cat(zs), "y": torch.cat(ys), "mse": torch.cat(losses),
            "reconstruction": torch.cat(reconstructions), "h_identity_pass": True,
            "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu}


def install(torch, refs, saved, k, parent_generation, method, counts):
    require(type(k) is float and 0 <= k <= 1, "finite fixed scalar family")
    counts["parameter_edit_attempts"] += 1
    with torch.no_grad():
        for name in EDIT_NAMES:
            refs[name].copy_(saved[name] * k)
    counts["parameter_edits_completed"] += 1
    actual = identities(torch, refs)
    generation = hashlib.sha256(encode({"parent": parent_generation, "method": method,
        "k_hex": k.hex(), "actual_parameters": actual})).hexdigest()
    return generation, actual


def restore(torch, refs, saved, original_ids, original_state, counts):
    counts["restore_attempts"] += 1
    with torch.no_grad():
        for name in EDIT_NAMES:
            refs[name].copy_(saved[name])
    require(identities(torch, refs) == original_ids, "complete original speech parameter bytes restored")
    require(all(id(p) == original_state[name][0] and p.requires_grad == original_state[name][2]
                and p.dtype == original_state[name][3] and p.device == original_state[name][4]
                and p.grad is None for name, p in refs.items()), "references/grad flags preserved")
    require(all(p._version == original_state[name][1] for name, p in refs.items() if name not in EDIT_NAMES),
            "unselected tensor versions preserved")
    counts["restores_completed"] += 1
    return {name: p._version for name, p in refs.items() if name in EDIT_NAMES}
