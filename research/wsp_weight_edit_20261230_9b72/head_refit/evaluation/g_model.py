"""Install exact host-generated full affine payloads and replay the original Predictor."""
import hashlib
import struct
import time

from capture_io import encode, require, tensor_bytes, tensor_identity
from edit_scalar_math import rounded_y_value

EDIT_NAMES = ("speech.decoder.2.weight", "speech.decoder.2.bias")
METHODS = ("zero", "constant", "direct", "GD128", "GD512", "permuted")


def identities(torch, refs):
    return {name: tensor_identity(torch, value) for name, value in refs.items()}


def values(torch, image_y, speech_y):
    return rounded_y_value(struct.unpack("<64Q", tensor_bytes(torch, image_y)),
                           struct.unpack("<64Q", tensor_bytes(torch, speech_y)))


def require_exclusive_selected_storage(torch, refs):
    require(all(name in refs for name in EDIT_NAMES), "both exact selected tensors exist")
    for name in EDIT_NAMES:
        value = refs[name]
        require(value.device.type == "cpu" and value.dtype == torch.float64 and value.is_contiguous()
                and value.storage_offset() == 0 and value.untyped_storage().nbytes() == value.numel() * value.element_size(),
                "selected tensors own complete contiguous CPU storage")
        pointer = value.untyped_storage().data_ptr()
        require(all(other == name or item.untyped_storage().data_ptr() != pointer for other, item in refs.items()),
                "selected storage has no selected or unselected parameter alias")


def install(torch, refs, payload, expected_ids, counts):
    require_exclusive_selected_storage(torch, refs)
    require(len(payload) == 2129920, "complete two-tensor full affine payload")
    w = torch.frombuffer(bytearray(payload[:2097152]), dtype=torch.float64).reshape(4096, 64)
    b = torch.frombuffer(bytearray(payload[2097152:]), dtype=torch.float64)
    require(bool(torch.isfinite(w).all()) and bool(torch.isfinite(b).all()), "finite admitted candidate parameters")
    counts["parameter_edit_attempts"] += 1
    with torch.no_grad():
        refs[EDIT_NAMES[0]].copy_(w); refs[EDIT_NAMES[1]].copy_(b)
    require(identities(torch, refs) == expected_ids, "all selected and unselected parameters equal frozen candidate identities")
    require(b"".join(tensor_bytes(torch, refs[n]) for n in EDIT_NAMES) == payload, "loaded candidate bytes exact")
    counts["parameter_edits_completed"] += 1


def restore(torch, refs, saved, original_ids, original_state, counts):
    counts["restore_attempts"] += 1
    with torch.no_grad():
        for name in EDIT_NAMES:
            refs[name].copy_(saved[name])
    require(identities(torch, refs) == original_ids, "all original speech parameter bytes restored")
    require(all(id(p) == original_state[name][0] and p.requires_grad == original_state[name][2]
                and p.dtype == original_state[name][3] and p.device == original_state[name][4]
                and p.grad is None for name, p in refs.items()), "parameter references and flags preserved")
    require(all(p._version == original_state[name][1] for name, p in refs.items() if name not in EDIT_NAMES),
            "all unselected versions unchanged")
    counts["restores_completed"] += 1
    return {name: p._version for name, p in refs.items() if name in EDIT_NAMES}


def replay(torch, predictor, refs, data, generation, h_reference, modules, counts, output):
    state = {name: (id(p), p._version, p.requires_grad, p.dtype, p.device) for name, p in refs.items()}
    frozen = identities(torch, refs)
    input_ids = {key: tensor_identity(torch, data[key]) for key in ("source", "target", "lengths")}
    rng = torch.get_rng_state().clone()
    linear, tanh = predictor.model.decoder[2], predictor.model.decoder[3]
    require(not linear._forward_hooks and not tanh._forward_hooks, "empty observation hooks")
    observed, hs, zs, ys, losses, reconstructions = {}, [], [], [], [], []

    def observe_linear(module, args, value):
        require(not observed and len(args) == 1 and args[0].shape == (8, 64)
                and value.shape == (8, 4096), "one original Linear per batch")
        observed.update(h=args[0].detach().clone(), z=value.detach().clone(), zref=value)

    def observe_tanh(module, args, value):
        require(set(observed) == {"h", "z", "zref"} and len(args) == 1
                and args[0] is observed["zref"], "actual Linear to Tanh link")
        observed["reconstruction"] = value

    handles = [linear.register_forward_hook(observe_linear), tanh.register_forward_hook(observe_tanh)]
    started, cpu = time.monotonic(), time.process_time()
    try:
        with torch.no_grad():
            for start in range(0, 64, 8):
                output.guard()
                require(not torch.is_inference_mode_enabled(), "versioned no_grad execution")
                require(all((id(p), p._version, p.requires_grad, p.dtype, p.device) == state[name]
                            and p.grad is None for name, p in refs.items()), "fixed generation")
                require(not any(m.training for m in predictor.modules()), "eval mode")
                counts["predictor_attempts"] += 1
                require(counts["predictor_attempts"] <= 2080, "fixed complete-model call cap")
                v = predictor.forward(data["source"][start:start + 8], data["lengths"][start:start + 8], generation)
                counts["predictor_completed"] += 1
                require(set(observed) == {"h", "z", "zref", "reconstruction"}
                        and v is observed["reconstruction"], "actual Predictor output identity")
                for a in (observed["h"], observed["z"], v):
                    require(a.dtype == torch.float64 and a.device.type == "cpu"
                            and not a.requires_grad and bool(torch.isfinite(a).all()), "finite actual FP64")
                if h_reference is not None:
                    require(tensor_bytes(torch, observed["h"]) == tensor_bytes(torch, h_reference[start:start + 8]),
                            "actual upstream h exactly matches unchanged full-model baseline")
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
                    and p.grad is None for name, p in refs.items()), "replay preserves all parameters and versions")
    require(input_ids == {key: tensor_identity(torch, data[key]) for key in input_ids}
            and torch.equal(rng, torch.get_rng_state()), "replay preserves inputs and RNG")
    return {"h": torch.cat(hs), "z": torch.cat(zs), "y": torch.cat(ys), "mse": torch.cat(losses),
            "reconstruction": torch.cat(reconstructions), "wall_seconds": time.monotonic() - started,
            "CPU_seconds": time.process_time() - cpu}
