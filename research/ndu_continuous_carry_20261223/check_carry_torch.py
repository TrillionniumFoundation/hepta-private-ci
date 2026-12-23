"""Three prospective Torch wiring checks for the already frozen carry profile.

Ordinary entry: run_checks(engine, emit). No CLI, source loader, model/data read,
optimizer, RNG, or extra execution harness is introduced. This module does not
call the separate sixteen-check NumPy suite.
"""
import numpy as np
import torch
from carry_reference import CENTER, SCALE, SHAPES, snapshot
from carry_torch import PARAMETER_ORDER, carry
from check_carry import pack
import feedback_step

ATOL, RTOL = 2e-12, 2e-11


def words(value):
    return value.detach().contiguous().clone().numpy()


def tensor(value, requires_grad=False):
    return torch.tensor(np.array(value, copy=True), dtype=torch.float64,
                        device="cpu", requires_grad=requires_grad)


def close(left, right):
    a, b = np.asarray(left), np.asarray(right)
    return bool(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
                and np.all(abs(a-b) <= ATOL + RTOL*np.maximum(abs(a), abs(b))))


def projected_step(engine, state, actions, feedback, remaining, masks, body, weight, bias,
                   *, steps):
    # This native Torch composition is a check fixture, not another physics model.
    n = state.shape[0]
    latent = (state.reshape(n, 16)-CENTER)/SCALE
    action_words = torch.eye(5, dtype=torch.float64)[torch.tensor(actions, dtype=torch.int64)]
    budget_words = torch.eye(3, dtype=torch.float64)[torch.tensor(remaining, dtype=torch.int64)]
    features = torch.cat((latent, action_words, feedback, budget_words, tensor(masks)), dim=1)
    held = torch.tanh(features @ weight + bias).reshape(n, 1)
    final = carry(engine, state, held, body, steps=steps)
    return final, dict(latent=latent, features=features, held_input=held)


def fixture(engine):
    cell = engine.network.cells[0][0]
    drive = cell.equilibrium_drive(CENTER, 6.2594850859985565)
    state = engine.initial_from_encoder(np.linspace(-.1, .1, 32).reshape(2, 16))
    coupling = np.arange(16, dtype=np.float64).reshape(4, 4) % 5 / 256 - 1/128
    body = engine.check_body(dict(
        U_0=np.array([[1], [-1], [2], [-2]])/32, bias_0=np.full(4, drive),
        U_1=coupling, bias_1=np.full(4, drive)-coupling @ np.full(4, CENTER-cell.boundary)))
    return dict(state=state, body=body, weight=np.linspace(-.015, .015, 44),
                bias=np.asarray(.05), feedback0=np.linspace(-.2, .2, 32).reshape(2, 16),
                feedback1=np.linspace(.15, -.1, 32).reshape(2, 16),
                masks=np.ones((2, 4)),
                terminal=snapshot(np.linspace(-.7, .9, 32).reshape(2, 2, 4, 2),
                                  (2, 2, 4, 2), "terminal seed"))


def leaves(values, two=False):
    result = {k: tensor(values[k], True) for k in
              ("state", "feedback0", "weight", "bias")}
    if two:
        result["feedback1"] = tensor(values["feedback1"], True)
    result["body"] = {k: tensor(values["body"][k], True) for k in PARAMETER_ORDER}
    return result


def gradients(loss, operands, two=False):
    names = ["state", "feedback0"] + (["feedback1"] if two else [])
    flat = [operands[k] for k in names]
    names += list(PARAMETER_ORDER) + ["weight", "bias"]
    flat += [operands["body"][k] for k in PARAMETER_ORDER]
    flat += [operands["weight"], operands["bias"]]
    return {k: words(g) for k, g in zip(names, torch.autograd.grad(loss, flat))}


def saved_torch(operands, final, drives, grads):
    return dict(operands={k: ({j: words(t) for j, t in v.items()}
                             if k == "body" else words(v))
                          for k, v in operands.items()},
                final=words(final), drives=[{k: words(t) for k, t in d.items()}
                                           for d in drives], gradients=grads)


def run_checks(engine, emit):
    if not callable(emit):
        raise TypeError("A retaining record sink is required")
    f = fixture(engine)
    observations = []

    def retain(name, passed, data):
        emit(name, dict(name=name, passed=bool(passed), data=pack(data)))
        observations.append(dict(name=name, passed=bool(passed)))
        if not passed:
            raise AssertionError(name)

    # 1. Compare every public/physical partial, including the indirect old-state path.
    reference = feedback_step.step(engine, f["state"], np.array([0, 1]), f["feedback0"],
                                   np.array([1, 1]), f["masks"], f["body"], f["weight"],
                                   f["bias"], steps=2)
    bar = feedback_step.pullback(reference, f["terminal"])
    t = leaves(f)
    final, drive = projected_step(engine, t["state"], [0, 1], t["feedback0"], [1, 1],
                                 f["masks"], t["body"], t["weight"], t["bias"], steps=2)
    actual = gradients(torch.sum(final*tensor(f["terminal"])), t)
    expected = dict(state=bar.initial, feedback0=bar.feedback,
                    weight=bar.projection.weight, bias=bar.projection.bias,
                    **bar.physical.parameters)
    comparisons = {k: close(actual[k], expected[k]) for k in expected}
    indirect = bar.initial-bar.physical.initial
    retain("torch_single_feedback_full_vjp",
           close(words(final), reference.final)
           and close(words(drive["held_input"]), reference.projection.output)
           and all(comparisons.values()) and bool(np.any(indirect))
           and bool(np.any(bar.physical.held_input)) and bool(np.any(expected["U_0"])),
           dict(reference=reference, reference_pullback=bar, expected=expected,
                actual=saved_torch(t, final, [drive], actual), comparisons=comparisons,
                indirect_old_state=indirect, terminal=f["terminal"]))

    # 2. A second action consumes the entire first endpoint without detaching/resetting.
    first = reference
    second = feedback_step.step(engine, first.final, np.array([2, 3]), f["feedback1"],
                                np.array([0, 0]), f["masks"], f["body"], f["weight"],
                                f["bias"], steps=2)
    b2 = feedback_step.pullback(second, f["terminal"])
    b1 = feedback_step.pullback(first, b2.initial)
    t = leaves(f, two=True)
    middle, d1 = projected_step(engine, t["state"], [0, 1], t["feedback0"], [1, 1],
                               f["masks"], t["body"], t["weight"], t["bias"], steps=2)
    final, d2 = projected_step(engine, middle, [2, 3], t["feedback1"], [0, 0],
                              f["masks"], t["body"], t["weight"], t["bias"], steps=2)
    actual = gradients(torch.sum(final*tensor(f["terminal"])), t, two=True)
    expected = dict(state=b1.initial, feedback0=b1.feedback, feedback1=b2.feedback,
                    weight=b1.projection.weight+b2.projection.weight,
                    bias=b1.projection.bias+b2.projection.bias,
                    **{k: b1.physical.parameters[k]+b2.physical.parameters[k] for k in SHAPES})
    comparisons = {k: close(actual[k], expected[k]) for k in expected}
    retain("torch_two_feedback_shared_parameter_chain",
           close(words(middle), first.final) and close(words(final), second.final)
           and all(comparisons.values())
           and first.final.tobytes() == second.physical.initial.tobytes(),
           dict(reference=(first, second), reference_pullbacks=(b1, b2), expected=expected,
                actual=saved_torch(t, final, [d1, d2], actual), middle=words(middle),
                comparisons=comparisons, terminal=f["terminal"]))

    # 3. Zero physical steps preserve F64 state. Only native readout/cast AD remains.
    t = leaves(f)
    final, drive = projected_step(engine, t["state"], [0, 1], t["feedback0"], [1, 1],
                                 f["masks"], t["body"], t["weight"], t["bias"], steps=0)
    readout64 = (final.reshape(2, 16)-CENTER)/SCALE
    readout32 = readout64.to(dtype=torch.float32)
    seed32 = torch.tensor(np.linspace(-.6, .8, 32).reshape(2, 16), dtype=torch.float32)
    actual = gradients(torch.sum(readout32*seed32), t)
    terminal = snapshot((words(seed32).astype(np.float64)/SCALE).reshape(2, 2, 4, 2),
                        (2, 2, 4, 2), "cast backward terminal")
    reference0 = feedback_step.step(engine, f["state"], np.array([0, 1]), f["feedback0"],
                                    np.array([1, 1]), f["masks"], f["body"], f["weight"],
                                    f["bias"], steps=0)
    bar0 = feedback_step.pullback(reference0, terminal)
    expected = dict(state=bar0.initial, feedback0=bar0.feedback,
                    weight=bar0.projection.weight, bias=bar0.projection.bias,
                    **bar0.physical.parameters)
    comparisons = {k: close(actual[k], expected[k]) for k in expected}
    expected_readout = engine.readout(f["state"])
    retain("torch_zero_steps_and_native_readout_cast",
           words(final).tobytes() == f["state"].tobytes()
           and close(words(readout64), expected_readout)
           and words(readout32).tobytes() == expected_readout.astype(np.float32).tobytes()
           and all(comparisons.values()) and close(actual["state"], terminal)
           and all(not np.any(v) for k, v in actual.items() if k != "state"),
           dict(reference=reference0, reference_pullback=bar0, expected=expected,
                actual=saved_torch(t, final, [drive], actual), readout64=words(readout64),
                readout32=words(readout32), cotangent32=words(seed32), terminal=terminal,
                comparisons=comparisons,
                scope="Native cast AD convention; not a finite difference of rounded F32 words"))
    result = dict(passed=True, checks=len(observations), observations=observations,
                  physical_profile=engine.profile, cpu_binary64_first_order=True,
                  finite_difference_checks_added=0, numpy_sixteen_check_suite_called=False,
                  actual_model_or_dataset=False, optimizer_called=False,
                  new_torch_wiring_evidence_only=True)
    emit("torch_summary", result)
    return result
