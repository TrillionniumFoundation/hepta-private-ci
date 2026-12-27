"""Batch, stopped-state, checkpoint and explicit numerical-domain contracts."""

import numpy as np
import torch

from .common import MomentProfile
from .numpy_channel import MomentRiskChannel, local_moment
from .qualification_checks import clean, compare, options, verdict
from .torch_channel import TorchMomentRiskChannel


def batch_check(protocol, q):
    spec = protocol["batch_interfaces"]
    profile = next(item for item in protocol["profiles"] if item["name"] == "coarse")
    hump = next(item for item in protocol["cases"] if item["name"] == "hump")
    valley = next(item for item in protocol["cases"] if item["name"] == "valley")
    paths = np.array([hump["boundary"], np.array(valley["boundary"]) + 0.07])
    initials = np.array([0.28, 0.41])
    width = paths.shape[-1]
    parameter = torch.tensor(
        np.r_[paths.ravel(), initials, 0.02, 0.3], requires_grad=True
    )
    boundary, initial = (
        parameter[: 2 * width].reshape(2, width),
        parameter[2 * width : 2 * width + 2],
    )
    drift, sigma = parameter[-2], parameter[-1]
    module = TorchMomentRiskChannel(
        hump["times"], discount=q, **options(protocol, profile)
    )
    upstream = torch.tensor([0.7, -1.1], dtype=torch.float64)
    result = module.evaluate(boundary, initial, drift, sigma)
    batch_values, batch_record = result.value.detach().numpy(), clean(result)
    gradient = torch.autograd.grad((result.value * upstream).sum(), parameter)[
        0
    ].numpy()
    row_values, row_gradient = [], np.zeros_like(gradient)
    for index in range(2):
        row = module(boundary[index], initial[index], drift, sigma)
        row_values.append(float(row.detach()))
        row_gradient += (
            float(upstream[index]) * torch.autograd.grad(row, parameter)[0].numpy()
        )
    numpy_values = [
        MomentRiskChannel(
            hump["times"], b, 0.02, 0.3, discount=q, **options(protocol, profile)
        )
        .evaluate(x - b[0])
        .value
        for b, x in zip(paths, initials, strict=True)
    ]
    checks = {
        "batch_row_values": compare(
            batch_values, row_values, spec["atol"], spec["rtol"]
        ),
        "batch_numpy_values": compare(
            batch_values, numpy_values, spec["atol"], spec["rtol"]
        ),
        "shared_parameter_vjp": compare(
            gradient, row_gradient, spec["atol"], spec["rtol"]
        ),
    }
    with torch.no_grad():
        translation = module(
            boundary + spec["translation"], initial + spec["translation"], drift, sigma
        ).numpy()
        velocity = module(
            boundary + spec["velocity_compensation"] * module.times,
            initial,
            drift + spec["velocity_compensation"],
            sigma,
        ).numpy()
    checks["translation"] = compare(
        translation, batch_values, spec["atol"], spec["rtol"]
    )
    checks["velocity_compensation"] = compare(
        velocity, batch_values, spec["atol"], spec["rtol"]
    )
    repeated = []
    for index in range(2):
        output = module(boundary, initial, drift, sigma)
        derivative = torch.autograd.grad((output * upstream).sum(), parameter)[
            0
        ].numpy()
        repeated.append({"values": output.detach().numpy(), "gradient": derivative})
        checks[f"repeated_backward_{index}"] = compare(
            derivative, gradient, spec["atol"], spec["rtol"]
        )
    return verdict(
        checks,
        q=q,
        paths=paths,
        initials=initials,
        batch=batch_record,
        gradient=gradient,
        rowwise_gradient=row_gradient,
        translation=translation,
        velocity_compensation=velocity,
        repeated=repeated,
    )


def stopped_check(protocol, q):
    profile = next(item for item in protocol["profiles"] if item["name"] == "coarse")
    case = next(item for item in protocol["cases"] if item["name"] == "hump")
    boundary = np.array([case["boundary"]] * 3)
    initials = boundary[:, 0] + [-0.1, 0, 0.18]
    vector = torch.tensor(
        np.c_[boundary, initials, np.full(3, 0.02), np.full(3, 0.3)], requires_grad=True
    )
    module = TorchMomentRiskChannel(
        case["times"], discount=q, **options(protocol, profile)
    )
    result = module.evaluate(
        vector[:, :-3], vector[:, -3], vector[:, -2], vector[:, -1]
    )
    derivative = torch.autograd.grad(result.value.sum(), vector)[0]
    all_stopped = module.evaluate(
        vector[:2, :-3], vector[:2, -3], vector[:2, -2], vector[:2, -1]
    )
    stopped_derivative = torch.autograd.grad(all_stopped.value.sum(), vector)[0]
    numpy_stopped = [
        MomentRiskChannel(
            case["times"], b, 0.02, 0.3, discount=q, **options(protocol, profile)
        ).evaluate(x - b[0])
        for b, x in zip(boundary[:2], initials[:2], strict=True)
    ]
    checks = {
        "mixed_evaluated_mask": result.normalization.evaluated.tolist()
        == [False, False, True],
        "mixed_stopped_values": result.value[:2].tolist() == [1.0, 1.0],
        "mixed_stopped_physical_gradients": derivative[:2].count_nonzero().item() == 0,
        "all_stopped_physical_gradients": stopped_derivative.count_nonzero().item()
        == 0,
        "skipped_normalization_sentinels": result.normalization.survival_slope[:2]
        .count_nonzero()
        .item()
        == 0
        and result.normalization.moment_slope[:2].count_nonzero().item() == 0,
        "numpy_truthfully_precomputed_normalization": all(
            item.normalization.evaluated for item in numpy_stopped
        ),
    }
    return verdict(
        checks,
        q=q,
        result=result,
        physical_gradient=derivative,
        all_stopped=all_stopped,
        all_stopped_gradient=stopped_derivative,
        numpy_stopped=numpy_stopped,
        sentinel_scope="NumPy normalization is already computed; Torch stopped A/C are explicitly unevaluated zero sentinels and are not compared as physical normalizations.",
    )


def rejection(function, exception_type, text=None):
    try:
        function()
    except exception_type as error:
        return {
            "passed": text is None or text in str(error),
            "exception_type": type(error).__name__,
            "message": str(error),
        }
    return {"passed": False, "message": "unexpectedly accepted"}


def rejection_check():
    checks = {}
    for label, q in (
        ("negative", -1),
        ("nan", float("nan")),
        ("infinite", float("inf")),
    ):
        checks[f"q_{label}"] = rejection(
            lambda q=q: MomentProfile([0, 1], q), ValueError
        )
    checks["trainable_q"] = rejection(
        lambda: MomentProfile(
            [0, 1], torch.tensor(0.0, dtype=torch.float64, requires_grad=True)
        ),
        ValueError,
    )
    checks["trainable_times"] = rejection(
        lambda: MomentProfile(
            torch.tensor([0, 1], dtype=torch.float64, requires_grad=True), 0
        ),
        ValueError,
    )
    for times in ([0, 0], [1, 2], [0, float("nan")], [0]):
        checks[f"invalid_times_{times}"] = rejection(
            lambda times=times: MomentProfile(times, 0), ValueError
        )
    for nodes in (8, 513, 192.0):
        checks[f"invalid_nodes_{nodes}"] = rejection(
            lambda nodes=nodes: MomentProfile([0, 1], 0, nodes=nodes), ValueError
        )
    checks["invalid_path"] = rejection(
        lambda: MomentRiskChannel([0, 1], [0], 0, 0.3, discount=0), ValueError
    )
    checks["nonfinite_path"] = rejection(
        lambda: MomentRiskChannel([0, 1], [0, float("nan")], 0, 0.3, discount=0),
        ValueError,
    )
    checks["nonpositive_sigma"] = rejection(
        lambda: MomentRiskChannel([0, 1], [0, 0], 0, 0, discount=0), ValueError
    )
    checks["conditioning_threshold"] = rejection(
        lambda: MomentRiskChannel(
            [0, 1], [0, 0], 0, 0.3, discount=0, minimum_C_over_TA=2
        ),
        ArithmeticError,
        "conditioning",
    )
    plain = MomentProfile([0, 1], 0)
    checks["decay_r"] = rejection(
        lambda: local_moment(plain, 0, 0.18, 1.0, 0.3), ArithmeticError, "decay"
    )
    checks["absolute_tilt"] = rejection(
        lambda: local_moment(plain, 0, 10.0, 0.5, 0.3), ArithmeticError, "tilt"
    )
    checks["Mflat_underflow"] = rejection(
        lambda: local_moment(plain, 0, 30.0, 0.0, 0.3), ArithmeticError, "Mflat"
    )
    boundary = torch.tensor([0.1, 0.1], dtype=torch.float64)
    module = TorchMomentRiskChannel([0, 1], discount=0)
    checks["fp32_boundary"] = rejection(
        lambda: module(boundary.float(), 0.28, 0, 0.3), ValueError, "FP64"
    )
    checks["fp32_physical"] = rejection(
        lambda: module(boundary, torch.tensor(0.28, dtype=torch.float32), 0, 0.3),
        ValueError,
        "FP64",
    )
    checks["non_cpu_boundary"] = rejection(
        lambda: module(
            torch.empty(2, device="meta", dtype=torch.float64), 0.28, 0, 0.3
        ),
        ValueError,
    )
    checks["non_cpu_physical"] = rejection(
        lambda: module(
            boundary, torch.empty((), device="meta", dtype=torch.float64), 0, 0.3
        ),
        ValueError,
    )
    checks["torch_nonfinite_input"] = rejection(
        lambda: module(boundary, float("nan"), 0, 0.3), ValueError
    )
    checks["torch_nonpositive_sigma"] = rejection(
        lambda: module(boundary, 0.28, 0, 0), ValueError
    )
    checks["torch_Mflat_underflow"] = rejection(
        lambda: module(boundary, 30.1, 0, 0.3), ArithmeticError, "Mflat"
    )
    return verdict(checks)


def configuration_check():
    module = TorchMomentRiskChannel([0, 1], discount=0)
    boundary = torch.tensor([0.1, 0.1], dtype=torch.float64)
    module.load_state_dict(TorchMomentRiskChannel([0, 1], discount=0).state_dict())
    before = {
        name: getattr(module, name).clone() for name in module._fixed_buffer_names
    }
    checks = {
        "foreign_checkpoint": rejection(
            lambda: module.load_state_dict(
                TorchMomentRiskChannel([0, 1], discount=0.7).state_dict()
            ),
            ValueError,
            "identical",
        )
    }
    checks["foreign_checkpoint_did_not_copy_buffers"] = all(
        torch.equal(before[name], getattr(module, name)) for name in before
    )
    parent = torch.nn.Module()
    parent.add_module("channel", module)
    identical = torch.nn.Module()
    identical.add_module("channel", TorchMomentRiskChannel([0, 1], discount=0))
    parent.load_state_dict(identical.state_dict())
    checks["parent_same_profile"] = all(
        torch.equal(before[name], getattr(module, name)) for name in before
    )
    foreign = torch.nn.Module()
    foreign.add_module("channel", TorchMomentRiskChannel([0, 1], discount=0.7))
    checks["parent_foreign_profile"] = rejection(
        lambda: parent.load_state_dict(foreign.state_dict()), ValueError, "identical"
    )
    checks["parent_rejection_child_buffers_unchanged"] = all(
        torch.equal(before[name], getattr(module, name)) for name in before
    )
    damaged = {
        name: value.clone() if isinstance(value, torch.Tensor) else value
        for name, value in identical.state_dict().items()
    }
    damaged["channel.u_weights"].mul_(1.01)
    checks["parent_damaged_fixed_buffer"] = rejection(
        lambda: parent.load_state_dict(damaged),
        ValueError,
        "incoming fixed profile buffer",
    )
    checks["damaged_rejection_child_buffers_unchanged"] = all(
        torch.equal(before[name], getattr(module, name)) for name in before
    )
    module.times.requires_grad_()
    checks["trainable_time_buffer"] = rejection(
        lambda: module(boundary, 0.28, 0, 0.3), ValueError, "fixed profile buffer"
    )
    module.times.requires_grad_(False)
    module.u_weights.mul_(1.01)
    checks["mutated_time_quadrature"] = rejection(
        lambda: module(boundary, 0.28, 0, 0.3), ValueError, "fixed profile buffer"
    )
    return verdict(
        checks,
        checkpoint_policy="Same fixed profile accepted; different/damaged profile rejected before this child's buffer copying, also under parent recursion. This is not a transaction over other parent modules. All fixed buffers are checked on use.",
    )


def cancellation_fault_check(protocol):
    point = protocol["cancellation_fault_test"]["point"]
    profile = MomentProfile([0, point["h"]], point["q"])
    numpy_check = rejection(
        lambda: local_moment(
            profile,
            0,
            point["x"],
            point["a"],
            point["sigma"],
            correction_weight_scale=4,
        ),
        ArithmeticError,
        "correction fraction",
    )
    module = TorchMomentRiskChannel([0, point["h"]], discount=point["q"])
    args = [
        torch.tensor(point[key], dtype=torch.float64) for key in ("x", "a", "sigma")
    ]
    torch_check = rejection(
        lambda: module._local_moment(0, *args, correction_weight_scale=4),
        ArithmeticError,
        "correction fraction",
    )
    return verdict(
        {"numpy_actual_guard": numpy_check, "torch_actual_guard": torch_check},
        point=point,
        label=protocol["cancellation_fault_test"]["label"],
        correction_weights_multiplier=4,
        source_unchanged=True,
    )
