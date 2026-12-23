"""Two prospective connection checks; run_checks(engine, emit) is the sole entry.

No old six/three/sixteen-check suite, optimizer, dataset or codec is called.
The second check uses explicitly artificial differentiable linear state rewards.
"""
import numpy as np
import torch
import recursive_ndu as backend
from ndu_torch import Layout, value
from carry_torch import PARAMETER_ORDER, carry
from check_carry import pack
from check_carry_torch import fixture

ATOL, RTOL = 2e-12, 2e-11


def tensor(x, requires_grad=False):
    return torch.tensor(np.array(x, copy=True), dtype=torch.float64,
                        device="cpu", requires_grad=requires_grad)


def words(x):
    return x.detach().contiguous().clone().numpy()


def close(x, y):
    x, y = np.asarray(x), np.asarray(y)
    return bool(x.shape == y.shape and np.isfinite(x).all() and np.isfinite(y).all()
                and np.all(abs(x-y) <= ATOL + RTOL*np.maximum(abs(x), abs(y))))


def mixed_layout():
    E, A, N = backend.Edge, backend.Action, backend.Node
    leaf = N("leaf", -.08, .9, 0., (
        A("a", .2, (E(None, .125, 0., .15), E(None, -.45, 0., -.25))),
        A("b", -.1, (E(None, .1),))))
    branch = N("branch", .04, .8, .7, (
        A("a", -.2, (E("leaf", .2, .6, .1), E(None, -.15, 0., -.15))),
        A("b", .15, (E("leaf", -.05, .4),))))
    root = N("root", .125, 1.2, .35, (
        A("a", .1, (E("leaf", .1, .5, .15), E("branch", -.2, .7, -.2))),
        A("b", -.2, (E("branch", .15, .3), E(None, .25, 0., .25)))))
    return Layout((root, leaf, branch), "root")


def reward_layout():
    E, A, N = backend.Edge, backend.Action, backend.Node
    tail = N("tail", -.01, .9, .4, (
        A("draw", 0., (E(None, 0., 0., .1), E(None, .08, 0., -.15))),))
    root = N("root", .02, 1.1, .65, (
        A("continue", .15, (E("tail", 0., .8),)),
        A("fixed", -.1, (E(None, .03),))))
    return Layout((root, tail), "root")


def run_checks(engine, emit):
    if not callable(emit):
        raise TypeError("A retaining record sink is required")
    observations = []

    def retain(name, passed, data):
        emit(name, dict(name=name, passed=bool(passed), data=pack(data)))
        observations.append(dict(name=name, passed=bool(passed)))
        if not passed:
            raise AssertionError(name)

    # 1. All scalar slots, shared-child adjoints, and shared Torch input aliases.
    layout = mixed_layout()
    original = tensor(layout.initial, True)
    target = layout.index("root", "c")
    source = layout.index("leaf", "r", 0, 0)
    parameters = torch.stack([original[source] if i == target else original[i]
                              for i in range(len(layout.slots))])
    parameters.retain_grad()
    numerical = tuple(float(x) for x in words(parameters))
    reference = backend.forward(layout.nodes(numerical), layout.root)
    seed = .625
    expected_pullback = backend.pullback(reference, seed)
    expected_flat = np.asarray(layout.flatten_pullback(expected_pullback))
    expected_alias = expected_flat.copy()
    expected_alias[source] += expected_flat[target]
    expected_alias[target] = 0.
    actual_value = value(layout, parameters)
    actual_value.backward(tensor(seed))
    k0 = layout.index("leaf", "kappa")
    terminal = list(layout.terminal_beta_indices)
    comparisons = dict(value=close(words(actual_value), reference.value),
                       all_parameter_slots=close(words(parameters.grad), expected_flat),
                       native_alias_sum=close(words(original.grad), expected_alias),
                       terminal_beta_zero=bool(np.all(words(parameters.grad)[terminal] == 0)),
                       kappa_zero_right_sensitivity=bool(words(parameters.grad)[k0] < 0))
    incoming = sum(edge.child == "leaf" for node in layout.template
                   for action in node.actions for edge in action.edges)
    retain("dag_all_parameters_shared_child_and_tensor_alias",
           all(comparisons.values()) and incoming == 3,
           dict(layout=layout, parameters=words(parameters), original=words(original),
                alias_source_slot=source, alias_target_slot=target, root_cotangent=seed,
                reference_tape=reference, reference_pullback=expected_pullback,
                expected_flat=expected_flat, expected_alias=expected_alias,
                actual_value=words(actual_value), actual_flat=words(parameters.grad),
                actual_alias=words(original.grad), comparisons=comparisons,
                terminal_beta_slots=terminal, shared_child_incoming_edges=incoming,
                scope="Parameter sensitivities only; no optimizer updates or free preference fitting"))

    # 2. Two full sixteen-state carry calls, then a two-level recursive NDU.
    f = fixture(engine)
    held0 = np.array([[.12], [-.07]], dtype=np.float64)
    held1 = np.array([[-.08], [.13]], dtype=np.float64)
    weight0 = (np.arange(32, dtype=np.float64)-15).reshape(2, 2, 4, 2)/1024
    weight1 = (17-np.arange(32, dtype=np.float64)).reshape(2, 2, 4, 2)/2048
    state, h0, h1 = tensor(f["state"], True), tensor(held0, True), tensor(held1, True)
    body = {name: tensor(f["body"][name], True) for name in PARAMETER_ORDER}
    middle = carry(engine, state, h0, body, steps=2)
    final = carry(engine, middle, h1, body, steps=2)
    r0 = torch.sum(middle*tensor(weight0))
    r1 = torch.sum(final*tensor(weight1))
    layout2 = reward_layout()
    slot0, slot1 = layout2.index("root", "r", 0, 0), layout2.index("tail", "r", 0, 0)
    parts = [tensor(x) for x in layout2.initial]
    parts[slot0], parts[slot1] = r0, r1
    # All preference/logit/other slots stay constants in this model-chain check.
    parameters2 = torch.stack(parts)
    parameters2.retain_grad()
    actual2 = value(layout2, parameters2)
    actual2.backward()
    actual = dict(state=words(state.grad), held0=words(h0.grad), held1=words(h1.grad),
                  **{name: words(body[name].grad) for name in PARAMETER_ORDER})

    first = engine.step(f["state"], held0, f["body"], steps=2)
    second = engine.step(first.final, held1, f["body"], steps=2)
    reference_rewards = (float(np.sum(first.final*weight0)),
                         float(np.sum(second.final*weight1)))
    numerical2 = list(layout2.initial)
    numerical2[slot0], numerical2[slot1] = reference_rewards
    reference2 = backend.forward(layout2.nodes(numerical2), layout2.root)
    pb = backend.pullback(reference2)
    expected_parameters2 = np.asarray(layout2.flatten_pullback(pb))
    seed1 = expected_parameters2[slot1]*weight1
    second_bar = engine.pullback(second, seed1)
    seed0 = second_bar.initial + expected_parameters2[slot0]*weight0
    first_bar = engine.pullback(first, seed0)
    expected = dict(state=first_bar.initial, held0=first_bar.held_input,
                    held1=second_bar.held_input,
                    **{name: first_bar.parameters[name]+second_bar.parameters[name]
                       for name in PARAMETER_ORDER})
    comparisons2 = {name: close(actual[name], expected[name]) for name in expected}
    comparisons2.update(
        middle=close(words(middle), first.final), final=close(words(final), second.final),
        rewards=close([float(r0.detach()), float(r1.detach())], reference_rewards),
        ndu_value=close(words(actual2), reference2.value),
        ndu_slot_gradients=close(words(parameters2.grad), expected_parameters2))
    retain("two_carry_steps_proxy_rewards_to_recursive_ndu",
           all(comparisons2.values())
           and first.final.tobytes() == second.initial.tobytes()
           and bool(np.any(expected["U_0"])) and bool(np.any(expected["U_1"])),
           dict(initial=f["state"], body=f["body"], held0=held0, held1=held1,
                proxy_weights=(weight0, weight1), reference_transitions=(first, second),
                reference_carry_pullbacks=(first_bar, second_bar),
                reference_rewards=reference_rewards, reference_tape=reference2,
                reference_ndu_pullback=pb, expected=expected,
                expected_ndu_slots=expected_parameters2, actual=actual,
                actual_middle=words(middle), actual_final=words(final),
                actual_rewards=(words(r0), words(r1)), actual_ndu_value=words(actual2),
                actual_ndu_slots=words(parameters2.grad), comparisons=comparisons2,
                scope="Differentiable synthetic state projections; no derivative of discrete codecs or real target quality"))
    result = dict(passed=True, checks=2, observations=observations,
                  original_backend_reused=True, actual_forward_tape_consumed=True,
                  cpu_binary64_first_order=True, artificial_differentiable_rewards=True,
                  old_six_three_sixteen_suites_called=False, finite_difference_checks_added=0,
                  model_or_dataset_loaded=False, optimizer_called=False,
                  kappa_optimized=False, discrete_codec_derivative_claimed=False)
    emit("ndu_torch_summary", result)
    return result
