"""Array-only checkpoints for model, critic, Adam and the sampling stream."""

import hashlib
import json

import numpy as np
import torch


def named_parameters(model, critic):
    return {**{"model." + name: value for name, value in model.named_parameters()},
            **{"critic." + name: value for name, value in critic.named_parameters()}}


def optimizer_contract(optimizer, parameters):
    reverse = {id(value): name for name, value in parameters.items()}
    contract = []
    for group in optimizer.param_groups:
        record = {key: value for key, value in group.items() if key != "params"}
        record["names"] = [reverse[id(value)] for value in group["params"]]
        contract.append(record)
    return json.loads(json.dumps(contract, sort_keys=True))


def buffer_contract(model):
    return {name: dict(shape=list(value.shape), dtype=str(value.dtype),
                       sha256=hashlib.sha256(value.detach().cpu().numpy().tobytes()).hexdigest())
            for name, value in model.named_buffers()}


def save_checkpoint(path, model, critic, optimizer, sampling, batches, step, seed):
    parameters = named_parameters(model, critic)
    metadata = dict(schema="hepta.ndu.selected-checkpoint.v1", step=step, seed=seed,
                    optimizer=optimizer_contract(optimizer, parameters), buffers=buffer_contract(model))
    arrays = {"metadata": np.frombuffer(json.dumps(metadata, sort_keys=True).encode(), dtype=np.uint8),
              "sampling": sampling.get_state().cpu().numpy(), "batches": batches}
    for name, parameter in parameters.items():
        arrays["parameter::" + name] = parameter.detach().cpu().numpy()
        state = optimizer.state[parameter]
        if set(state) != {"step", "exp_avg", "exp_avg_sq"}:
            raise ValueError("Unexpected Adam state fields")
        for field, value in state.items():
            arrays[field + "::" + name] = value.detach().cpu().numpy()
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def restore_checkpoint(path, model, critic, optimizer, sampling):
    parameters = named_parameters(model, critic)
    with np.load(path, allow_pickle=False) as source:
        arrays = {name: source[name].copy() for name in source.files}
    metadata = json.loads(arrays["metadata"].tobytes())
    if metadata["schema"] != "hepta.ndu.selected-checkpoint.v1":
        raise ValueError("Wrong checkpoint schema")
    if metadata["optimizer"] != optimizer_contract(optimizer, parameters):
        raise ValueError("Changed optimizer hyperparameters or parameter ownership")
    if metadata["buffers"] != buffer_contract(model):
        raise ValueError("Changed fixed model coordinates or costs")
    expected = {"metadata", "sampling", "batches"}
    expected.update(field + "::" + name for name in parameters
                    for field in ("parameter", "step", "exp_avg", "exp_avg_sq"))
    if set(arrays) != expected:
        raise ValueError("Checkpoint array inventory differs")
    batches = arrays["batches"]
    if (batches.dtype != np.int64 or batches.ndim != 2 or np.any(batches < 0)
            or type(metadata["step"]) is not int or type(metadata["seed"]) is not int
            or not 0 <= metadata["step"] <= len(batches)):
        raise ValueError("Invalid saved batch schedule or cursor")
    if arrays["sampling"].dtype != np.uint8 or arrays["sampling"].ndim != 1:
        raise ValueError("Invalid sampling RNG encoding")
    trial_sampling = torch.Generator()
    trial_sampling.set_state(torch.from_numpy(arrays["sampling"]))
    for name, parameter in parameters.items():
        for field in ("parameter", "step", "exp_avg", "exp_avg_sq"):
            value = arrays[field + "::" + name]
            shape = () if field == "step" else tuple(parameter.shape)
            dtype = np.float32 if field == "step" else np.float64
            if value.shape != shape or value.dtype != dtype or not np.isfinite(value).all():
                raise ValueError("Invalid checkpoint state array")
        if float(arrays["step::" + name]) != metadata["step"]:
            raise ValueError("Adam clock differs from completed update count")
    with torch.no_grad():
        for name, parameter in parameters.items():
            parameter.copy_(torch.from_numpy(arrays["parameter::" + name]))
            optimizer.state[parameter] = {field: torch.from_numpy(arrays[field + "::" + name])
                                          for field in ("step", "exp_avg", "exp_avg_sq")}
    sampling.set_state(torch.from_numpy(arrays["sampling"]))
    return metadata, batches


def compare_checkpoints(first, second, tolerance=0.0):
    with np.load(first, allow_pickle=False) as source:
        left = {name: source[name] for name in source.files}
    with np.load(second, allow_pickle=False) as source:
        right = {name: source[name] for name in source.files}
    if set(left) != set(right):
        raise ValueError("Checkpoint inventories differ")
    mismatches, maximum = [], 0.0
    for name in left:
        if left[name].shape != right[name].shape or left[name].dtype != right[name].dtype:
            mismatches.append(name)
            continue
        if left[name].dtype.kind == "f":
            error = float(np.max(np.abs(left[name] - right[name])))
            maximum = max(maximum, error)
            equal = bool(np.isfinite(left[name]).all() and np.isfinite(right[name]).all() and error <= tolerance)
        else:
            equal = np.array_equal(left[name], right[name])
        if not equal:
            mismatches.append(name)
    return dict(passed=not mismatches, mismatches=mismatches, max_absolute_error=maximum,
                arrays=len(left), tolerance=tolerance)
