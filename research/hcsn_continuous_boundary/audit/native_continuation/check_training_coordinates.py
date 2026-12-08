"""Independent numerical check for the new anchored training wrapper."""

import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch


def main():
    source = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
    sys.path.insert(0, str(source))
    import train_validation as training
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    began = time.perf_counter()
    generator = torch.Generator().manual_seed(97011)
    x32 = torch.randn((4, 80, 5), generator=generator, dtype=torch.float32) * .4
    x32[:, :, 4] = torch.linspace(-1, 1, 80)
    network = training.Anchored(271, x32, 'cpu')
    reference = training.neuron_fast.Network('qvi', 271, dtype=torch.float32, device='cpu')
    with torch.no_grad():
        parity = float((network(x32) - reference(x32)).abs().max())
    assert parity < 2e-6
    network.double()
    x = x32.double().requires_grad_(True)
    direction_out = torch.randn((4, 10), generator=generator, dtype=torch.float64)
    objective = (network(x) * direction_out).sum() / 4
    named = list(network.named_parameters())
    gradients = torch.autograd.grad(objective, tuple(p for _, p in named) + (x,))
    records = []
    for (name, parameter), gradient in zip(named + [('all_inputs', x)], gradients):
        direction = torch.randn(parameter.shape, generator=generator, dtype=torch.float64)
        direction /= torch.linalg.vector_norm(direction)
        expected = float((gradient * direction).sum())
        saved = parameter.detach().clone()
        values = []
        step = 1e-5
        try:
            for sign in (1, -1):
                with torch.no_grad():
                    parameter.copy_(saved + sign * step * direction)
                    values.append(float((network(x) * direction_out).sum() / 4))
        finally:
            with torch.no_grad():
                parameter.copy_(saved)
        measured = (values[0] - values[1]) / (2 * step)
        error = abs(measured - expected)
        tolerance = 2e-6 * max(1., abs(measured), abs(expected))
        records.append({'parameter_group': name, 'analytic': expected, 'finite_difference': measured,
                        'absolute_error': error, 'tolerance': tolerance,
                        'all_entries_finite': bool(torch.isfinite(gradient).all())})
        assert error < tolerance and torch.isfinite(gradient).all(), name
    result = {'schema': 'hcsn.anchor-directional-check.v1', 'passed': True,
              'initial_fp32_function_error': parity, 'directions': records,
              'elapsed_seconds': time.perf_counter() - began,
              'source_sha256': {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
                                for name in ('train_validation.py', 'neuron_fast.py')},
              'scope': 'One synthetic seed, all seven parameter tensor groups and all-input direction; finite differences of the actual anchored wrapper, including its dynamic anchor gradient. No task data or training.'}
    (source / 'ANCHOR_INDEPENDENT_CHECK.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
