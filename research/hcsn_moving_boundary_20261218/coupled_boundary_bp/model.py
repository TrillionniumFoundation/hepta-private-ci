"""Fixed eight-parameter, two-layer whole-window boundary composition."""

import copy
import math

import numpy as np
import torch
from sparse_cusp_renewal.forward import SparseCuspProfile, evaluate
from sparse_cusp_renewal.torch_bridge import SparseCuspRenewal


class CoupledBoundary(torch.nn.Module):
    """Two operators with an eight-vector p; stop-gradient modes are controls."""

    def __init__(self, protocol):
        super().__init__()
        self.protocol = copy.deepcopy(protocol)
        self.constants = self.protocol["constants"]
        self.profile = SparseCuspProfile(**self.protocol["profile"])
        self.first = SparseCuspRenewal(self.profile)
        self.second = SparseCuspRenewal(self.profile)
        self.p = torch.nn.Parameter(
            torch.tensor(self.protocol["initial_parameters"], dtype=torch.float64)
        )
        self.numpy_vectors = {}
        for name in ("b1", "b2", "u1", "v1", "u2", "v2"):
            array = np.array(self.constants[name], dtype=np.float64, copy=True)
            array.setflags(write=False)
            self.numpy_vectors[name] = array
            self.register_buffer(name, torch.tensor(array.copy(), dtype=torch.float64))
        times = self.profile.times
        weights = np.full(len(times), self.profile.dt)
        weights[[0, -1]] *= 0.5
        weights *= np.cos(2 * np.pi * times / times[-1]) - 0.3 * np.sin(
            4 * np.pi * times / times[-1]
        )
        weights.setflags(write=False)
        self.numpy_weights = weights
        self.register_buffer(
            "signed_weights", torch.tensor(weights.copy(), dtype=torch.float64)
        )

    @staticmethod
    def fixed_feature(value):
        if getattr(value, "requires_grad", False) or np.ndim(value) != 0:
            raise ValueError("the qualification feature is a fixed scalar")
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("the fixed feature must be finite")
        return value

    def output_for(self, parameters, feature, mode="full"):
        if (
            not isinstance(parameters, torch.Tensor)
            or parameters.shape != (8,)
            or parameters.dtype != torch.float64
            or parameters.device.type != "cpu"
            or not bool(torch.isfinite(parameters).all())
        ):
            raise ValueError("eight finite CPU/FP64 parameters are required")
        if mode not in ("full", "detach_messages", "detach_second_margin"):
            raise ValueError("unknown qualification mode")
        p, z, c = parameters, self.fixed_feature(feature), self.constants
        theta1 = (
            self.b1
            + c["layer1_theta_amplitudes"][0] * torch.tanh(p[0] * z + p[1]) * self.u1
            + c["layer1_theta_amplitudes"][1] * torch.tanh(p[2]) * self.v1
        )
        drift1 = c["layer1_drift_base"] + c["layer1_drift_amplitude"] * torch.tanh(
            p[3] * z
        )
        sigma1 = c["layer1_sigma_base"] + c["layer1_sigma_amplitude"] * torch.tanh(
            p[2] * z
        )
        reset1 = c["layer1_reset_base"] + c["layer1_reset_amplitude"] * torch.tanh(p[3])
        absolute1 = (
            c["layer1_absolute_initial_base"]
            + c["layer1_absolute_initial_feature_coefficient"] * z
        )
        margin1 = absolute1 - theta1[0]
        intensity1, count1 = self.first(theta1, margin1, reset1, drift1, sigma1)
        message_count = (count1 - c["count_center"]) / c["message_scale"]
        message_signed = (self.signed_weights @ intensity1) / c["message_scale"]
        if mode == "detach_messages":
            message_count, message_signed = (
                message_count.detach(),
                message_signed.detach(),
            )
        second_argument = (
            p[7]
            + c["layer2_second_message_coefficients"][0] * message_count
            + c["layer2_second_message_coefficients"][1] * message_signed
        )
        theta2 = (
            self.b2
            + c["layer2_theta_amplitudes"][0]
            * torch.tanh(p[4] * z + p[5] * message_count + p[6] * message_signed)
            * self.u2
            + c["layer2_theta_amplitudes"][1] * torch.tanh(second_argument) * self.v2
        )
        absolute2 = (
            c["layer2_absolute_initial_base"]
            + c["layer2_absolute_initial_feature_coefficient"] * z
        )
        theta0_for_margin = (
            theta2[0].detach() if mode == "detach_second_margin" else theta2[0]
        )
        margin2 = absolute2 - theta0_for_margin
        intensity2, count2 = self.second(
            theta2, margin2, c["layer2_reset"], c["layer2_drift"], c["layer2_sigma"]
        )
        output = torch.stack(
            (
                (count2 - c["count_center"]) / c["message_scale"],
                (self.signed_weights @ intensity2) / c["message_scale"],
            )
        )
        if not bool(torch.isfinite(output).all()):
            raise ArithmeticError("coupled outputs are not finite")
        return output

    def forward(self, feature, mode="full"):
        return self.output_for(self.p, feature, mode)

    def batch(self, features):
        return torch.stack([self(feature) for feature in features])

    def numpy_output(self, parameters, feature):
        """NumPy composition for teacher values and finite differences."""
        if getattr(parameters, "requires_grad", False) or not np.isrealobj(parameters):
            raise ValueError("ordinary real NumPy parameter values are required")
        p = np.asarray(parameters, dtype=np.float64)
        if p.shape != (8,) or not np.isfinite(p).all():
            raise ValueError("eight finite NumPy parameters are required")
        z, c, v = self.fixed_feature(feature), self.constants, self.numpy_vectors
        theta1 = (
            v["b1"]
            + c["layer1_theta_amplitudes"][0] * np.tanh(p[0] * z + p[1]) * v["u1"]
            + c["layer1_theta_amplitudes"][1] * np.tanh(p[2]) * v["v1"]
        )
        drift1 = c["layer1_drift_base"] + c["layer1_drift_amplitude"] * np.tanh(
            p[3] * z
        )
        sigma1 = c["layer1_sigma_base"] + c["layer1_sigma_amplitude"] * np.tanh(
            p[2] * z
        )
        reset1 = c["layer1_reset_base"] + c["layer1_reset_amplitude"] * np.tanh(p[3])
        margin1 = (
            c["layer1_absolute_initial_base"]
            + c["layer1_absolute_initial_feature_coefficient"] * z
            - theta1[0]
        )
        first = evaluate(self.profile, theta1, margin1, reset1, drift1, sigma1)
        message_count = (first.mean_count - c["count_center"]) / c["message_scale"]
        message_signed = (self.numpy_weights @ first.intensity) / c["message_scale"]
        second_argument = (
            p[7]
            + c["layer2_second_message_coefficients"][0] * message_count
            + c["layer2_second_message_coefficients"][1] * message_signed
        )
        theta2 = (
            v["b2"]
            + c["layer2_theta_amplitudes"][0]
            * np.tanh(p[4] * z + p[5] * message_count + p[6] * message_signed)
            * v["u2"]
            + c["layer2_theta_amplitudes"][1] * np.tanh(second_argument) * v["v2"]
        )
        margin2 = (
            c["layer2_absolute_initial_base"]
            + c["layer2_absolute_initial_feature_coefficient"] * z
            - theta2[0]
        )
        second = evaluate(
            self.profile,
            theta2,
            margin2,
            c["layer2_reset"],
            c["layer2_drift"],
            c["layer2_sigma"],
        )
        output = np.array(
            [
                (second.mean_count - c["count_center"]) / c["message_scale"],
                (self.numpy_weights @ second.intensity) / c["message_scale"],
            ]
        )
        if not np.isfinite(output).all():
            raise ArithmeticError("NumPy coupled outputs are not finite")
        return output
