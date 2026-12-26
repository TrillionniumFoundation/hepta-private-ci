"""Retained independent oracles, full warm-state gradients and domain controls."""

import numpy as np
import torch

from . import torch_transport as dense
from . import torch_factorized as factored
from .gpu_qualify import parameters, signed_objective


def array(value):
    return value.detach().cpu().numpy().copy()


def one_oracle(payload, steps, device, backend, compare, arrays):
    config, oracle = payload["config"], payload["oracles"][str(steps)]
    module = dense if backend == "dense" else factored
    tag = f"{backend}_{device}_{steps}"
    vector = torch.tensor(oracle["vector"], dtype=torch.float64, device=device, requires_grad=True)
    params, inputs = parameters(vector, config, steps)
    p = module.profile(config, steps, device)
    result = module.run(p, params, inputs)
    signed_objective(result, p).backward()
    compare(tag + "_gradient", array(vector.grad), oracle["gradient"], gradient=True)
    compare(tag + "_intensity", array(result["intensity"])[0], oracle["intensity"])
    compare(tag + "_boundary", array(result["boundary"])[0], oracle["boundary"])
    for field in ("density", "queue", "count", "boundary"):
        compare(tag + "_terminal_" + field, array(result["state"][field])[0],
                [state[field] for state in oracle["terminal"]])
    arrays[tag + "_diagnostics"] = array(result["diagnostics"])
    second_vector = vector.detach().clone().requires_grad_(True)
    second_params, second_inputs = parameters(second_vector, config, steps)
    cut = steps // 2
    first = module.run(p, second_params, second_inputs[:, :cut])
    second = module.run(p, second_params, second_inputs[:, cut:], state=first["state"])
    joined = torch.cat((first["intensity"], second["intensity"]), dim=1)
    joined_boundaries = torch.cat((first["boundary"], second["boundary"]), dim=1)
    split_values = [array(joined).ravel(), array(joined_boundaries).ravel()]
    whole_values = [array(result["intensity"]).ravel(), array(result["boundary"]).ravel()]
    for field in ("density", "queue", "count", "boundary"):
        split_values.append(array(second["state"][field]).ravel())
        whole_values.append(array(result["state"][field]).ravel())
    compare(tag + "_split_outputs", np.concatenate(split_values), np.concatenate(whole_values))
    signed_objective(second, p, intensity=joined).backward()
    compare(tag + "_split_gradient", array(second_vector.grad), oracle["gradient"], gradient=True)
    batch = payload["batches"][str(steps)]
    batch_vector = vector.detach().clone().requires_grad_(True)
    batch_params, _ = parameters(batch_vector, config, steps)
    batch_input = torch.tensor(batch["inputs"], dtype=torch.float64, device=device, requires_grad=True)
    output = module.run(p, batch_params, batch_input)
    signed_objective(output, p).backward()
    compare(tag + "_batch_intensity", array(output["intensity"]), batch["intensity"])
    compare(tag + "_batch_parameter_gradient", array(batch_vector.grad)[:24],
            batch["shared_gradient"], gradient=True)
    compare(tag + "_batch_input_gradient", array(batch_input.grad), batch["input_gradient"], gradient=True)


def warm_pair(payload, steps, device, compare, arrays):
    config, oracle = payload["config"], payload["oracles"][str(steps)]
    original = torch.tensor(oracle["vector"], dtype=torch.float64, device=device)
    params, inputs = parameters(original, config, steps)
    p = dense.profile(config, steps, device)
    cut = steps // 2
    with torch.no_grad():
        seam = dense.run(p, params, inputs[:, :cut])["state"]
    outcomes = {}
    for name, module in (("dense", dense), ("factorized", factored)):
        vector = original.clone().requires_grad_(True)
        current, signals = parameters(vector, config, steps)
        state = {k: v.detach().clone().requires_grad_(True) if k != "step" else v for k, v in seam.items()}
        output = module.run(p, current, signals[:, cut:], state=state)
        signed_objective(output, p).backward()
        values = [array(output["intensity"]).ravel(), array(output["boundary"]).ravel()]
        values += [array(output["state"][k]).ravel() for k in ("density", "queue", "count", "boundary")]
        outcomes[name] = {"outputs": np.concatenate(values), "vector_gradient": array(vector.grad)}
        for k in ("density", "queue", "count", "boundary"):
            outcomes[name][k + "_gradient"] = array(state[k].grad)
            arrays[f"warm_{device}_{steps}_initial_{k}"] = array(state[k])
    for field in outcomes["dense"]:
        compare(f"warm_{device}_{steps}_{field}", outcomes["factorized"][field],
                outcomes["dense"][field], gradient=field != "outputs")


def guards(payload, emit):
    config, steps = payload["config"], payload["factorized_protocol"]["case_steps"][0]
    vector = torch.tensor(payload["oracles"][str(steps)]["vector"], dtype=torch.float64)
    params, inputs = parameters(vector, config, steps)
    p = dense.profile(config, steps, "cpu")
    with torch.no_grad():
        seam = dense.run(p, params, inputs[:, :1])["state"]

    def reject(name, callback):
        try:
            callback()
        except ValueError as exc:
            emit(name, True, rejection=type(exc).__name__, message=str(exc))
        else:
            emit(name, False, rejection=None)

    bad_vector = vector.clone()
    bad_vector[16] = 2.0
    bad_params, bad_input = parameters(bad_vector, config, steps)
    dense._check_parameters(p, bad_params, bad_input)
    reject("guard_factor_exponent", lambda: factored.run(p, bad_params, bad_input))
    reject("guard_noninteger_delay", lambda: factored.profile({**config, "refractory": 0.2}, steps, "cpu"))
    for kind in ("shape", "dtype", "nonfinite", "negative", "fixed_padding"):
        state = {k: v.clone() if k != "step" else v for k, v in seam.items()}
        if kind == "shape":
            state["queue"] = state["queue"][..., :-1]
        elif kind == "dtype":
            state["density"] = state["density"].float()
        elif kind == "nonfinite":
            state["boundary"][0, 0] = float("nan")
        elif kind == "negative":
            state["density"][0, 0, 0] = -1.0
        else:
            state["queue"][0, 0, 0] = 1.0
        reject("guard_warm_" + kind, lambda: factored.run(p, params, inputs[:, 1:2], state=state))
