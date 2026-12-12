"""Torch adapter for an immutable normalized regenerative kernel."""
import torch


class NormalizedFlux(torch.nn.Module):
    """Immutable stationary kernel; upstream affine-input gradients use BP."""

    def __init__(self, kernel, dtype=torch.float64):
        super().__init__()
        for name in ["log_weights", "slopes", "features"]:
            self.register_buffer(name, torch.tensor(kernel[name], dtype=dtype))

    def forward(self, excitation):
        probabilities = torch.softmax(self.log_weights-excitation[..., None]*self.slopes, dim=-1)
        return probabilities@self.features

    def value_and_input_derivative(self, excitation):
        probabilities = torch.softmax(self.log_weights-excitation[..., None]*self.slopes, dim=-1)
        value = probabilities@self.features
        mixed = probabilities@(self.features*self.slopes[:, None])
        derivative = -(mixed-value*(probabilities@self.slopes)[..., None])
        return value, derivative
