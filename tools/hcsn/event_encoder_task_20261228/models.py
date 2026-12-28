"""Small complete encoders for the fixed observed-window HAR experiment."""
import math
import numpy as np
import torch
from torch import nn
from tools.hcsn.direct_stem_20261227.upstream.config import HCSNConfig
from tools.hcsn.linear_work_scan_20261228.stem import LinearWorkStem


def pool(sequence):
    return torch.cat((sequence.mean(1),
                      torch.sqrt(sequence.var(1, correction=0) + 1e-6),
                      sequence[:, -1]), dim=-1)


def analytic_body(stem):
    """Adapt declared DCT rules to nine inputs; no labels or forwards."""
    config = stem.config
    width = config.width
    row, col = np.arange(width)[:, None], np.arange(width)[None, :]
    basis = np.sqrt(2 / width) * np.cos(np.pi * (row + .5) * col / width)
    basis[:, 0] = 1 / math.sqrt(width)
    d = np.arange(width)
    with torch.no_grad():
        stem.input_projection.weight.copy_(torch.from_numpy(math.sqrt(width) / 8 * basis[:, :config.input_dim]))
        stem.input_projection.bias.zero_()
        for layer, block in enumerate(stem.blocks):
            arrays = {
                "drive": .25 * basis[(row + 17 * layer + 1) % width, (col + 31 * layer + 3) % width],
                "time": .125 * basis[(row + 29 * layer + 5) % width, (width - 1 - col + 11 * layer) % width],
                "gate": .125 * basis[(row + 37 * layer + 7) % width, (col + 23 * layer + 9) % width],
                "out": .001 * basis.T,
            }
            duration = np.roll(np.exp(np.linspace(np.log(.075), np.log(.9), width)), 37 * layer)
            fraction = (duration - config.dt_min) / (config.dt_max - config.dt_min)
            biases = {
                "drive": .25 * np.sin(2 * np.pi * (d + .5 + 13 * layer) / width),
                "time": np.log(fraction / (1 - fraction)),
                "gate": -2 + .5 * np.cos(2 * np.pi * (d + 17 * layer) / width),
                "out": np.zeros(width),
            }
            for site in arrays:
                getattr(block, site).weight.copy_(torch.from_numpy(arrays[site]))
                getattr(block, site).bias.copy_(torch.from_numpy(biases[site]))


class _SurrogateSpike(torch.autograd.Function):
    @staticmethod
    def forward(ctx, voltage):
        ctx.save_for_backward(voltage)
        return (voltage > 0).to(voltage.dtype)

    @staticmethod
    def backward(ctx, output_gradient):
        voltage, = ctx.saved_tensors
        return output_gradient / (1 + 5 * voltage.abs()).square()


class LIFEncoder(nn.Module):
    """Dense two-layer LIF with an explicit approximate threshold gradient."""
    def __init__(self, width):
        super().__init__()
        self.input = nn.Linear(9, width)
        self.layer1 = nn.Linear(width, width)
        self.layer2 = nn.Linear(width, width)

    def forward(self, inputs):
        projected = self.input(inputs)
        first = torch.zeros_like(projected[:, 0])
        second = torch.zeros_like(first)
        outputs = []
        for current in projected.unbind(1):
            first = .9 * first + self.layer1(current)
            spike1 = _SurrogateSpike.apply(first - 1)
            first = first - spike1.detach()
            second = .9 * second + self.layer2(spike1)
            spike2 = _SurrogateSpike.apply(second - 1)
            second = second - spike2.detach()
            outputs.append(spike2)
        return torch.stack(outputs, dim=1)


class TransformerBody(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.input = nn.Linear(9, width)
        layer = nn.TransformerEncoderLayer(width, 4, dim_feedforward=128,
                                           dropout=0., batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, 1, enable_nested_tensor=False)
        positions = torch.arange(128, dtype=torch.float32)[:, None]
        scales = torch.exp(torch.arange(0, width, 2, dtype=torch.float32) * (-math.log(10000.) / width))
        positional = torch.zeros(128, width)
        positional[:, 0::2] = torch.sin(positions * scales)
        positional[:, 1::2] = torch.cos(positions * scales)
        self.register_buffer("position", positional)

    def forward(self, inputs):
        return self.encoder(self.input(inputs) + self.position[None, :inputs.shape[1]])


class Classifier(nn.Module):
    def __init__(self, arm, seed):
        super().__init__()
        torch.manual_seed(seed)
        self.arm = arm
        if arm.startswith("hcsn"):
            self.width = 64
            self.body = LinearWorkStem(HCSNConfig(width=64, layers=2, input_dim=9, heads={}))
            analytic_body(self.body)
        elif arm == "gru":
            self.width = 96
            self.body = nn.GRU(9, 96, batch_first=True)
        elif arm == "transformer":
            self.width = 64
            self.body = TransformerBody(64)
        elif arm == "lif":
            self.width = 128
            self.body = LIFEncoder(128)
        elif arm == "raw_ridge":
            self.width = 9
            self.body = nn.Identity()
        else:
            raise ValueError("unknown experimental arm")
        self.head = nn.Linear(3 * self.width, 6)
        if arm in ("hcsn_frozen_head", "hcsn_ridge", "raw_ridge"):
            self.body.requires_grad_(False)

    def features(self, inputs):
        if self.arm.startswith("hcsn"):
            hidden = self.body(inputs)["hidden"]
        elif self.arm == "gru":
            hidden = self.body(inputs)[0]
        else:
            hidden = self.body(inputs)
        return pool(hidden)

    def forward(self, inputs):
        return self.head(self.features(inputs))

    def parameter_counts(self):
        return {"total": sum(p.numel() for p in self.parameters()),
                "trainable": sum(p.numel() for p in self.parameters() if p.requires_grad),
                "body": sum(p.numel() for p in self.body.parameters()),
                "readout": sum(p.numel() for p in self.head.parameters()),
                "buffers": sum(p.numel() for p in self.buffers())}
