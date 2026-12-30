#!/usr/bin/env python3
"""A new, targeted false-rejection control for conservative fixed-point bounds.

This uses the already qualified artifact; no rebuild, corpus replay, real
checkpoint, or public-route assertion is involved.
"""
import ctypes
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
S = 32768
ARTIFACT = 'bb0a3d9065a0c870449f7482868e1c5a4288e456c4aae59bf839c9cf722843f4'


def main():
    path = ROOT / 'qualification/hcsn_column.so'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == ARTIFACT
    shared = ctypes.CDLL(str(path))
    native = shared.hcsn_column_margin
    native.argtypes = [ctypes.c_uint64] * 6
    native.restype = ctypes.c_uint64
    # Receiver 1's influence on column 0 is half a native unit. The whole
    # rational two-cell matrix has zero diagonal and the other column is zero.
    weights = [1, 65535]
    influence = Fraction(1, 2 * S)
    rho = [Fraction(2), Fraction(1)]
    target = Fraction(1, 2)
    real_margins = [rho[0] - weights[1] * influence / weights[0], rho[1]]
    exact_network_admitted = min(real_margins) >= target
    w_packed = weights[0] | (weights[1] << 16)
    column_units = [1 << 16, 0]  # ceil(S * influence) = 1
    native_statuses = [int(native(2, j, w_packed, column_units[j],
                                  int(rho[j] * S), int(target * S))) for j in range(2)]
    quantized_margins = [rho[0] - Fraction(weights[1], S), rho[1]]
    exact_loss = real_margins[0] - quantized_margins[0]
    assert exact_network_admitted and native_statuses == [0, 1]
    assert exact_loss == Fraction(65535, 65536)
    assert quantized_margins[0] == Fraction(1, S)
    result = {'schema': 'hepta.hcsn-column-quantization-budget-control.v1',
        'scope': 'targeted sufficient-gate false rejection; not instability or checkpoint fault',
        'weights': weights, 'scale': S, 'real_influence': str(influence),
        'outward_influence_units': 1, 'requested_margin': str(target),
        'real_margins': list(map(str, real_margins)),
        'outward_quantized_margins': list(map(str, quantized_margins)),
        'exact_margin_loss': str(exact_loss), 'real_network_admitted': exact_network_admitted,
        'native_statuses': native_statuses, 'native_calls': 2,
        'native_hia_executed': True, 'rebuilt': False, 'old_corpus_replayed': False,
        'artifact_sha256': ARTIFACT, 'driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (ROOT / 'quantization_budget_control.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
