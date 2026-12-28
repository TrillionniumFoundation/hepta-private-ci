"""Exact arithmetic for the new bound; no scalable native experiment is run."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

if not __debug__:
    raise RuntimeError("unoptimized verification required")
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.hcsn.direct_stem_20261227.hia_renewal.circuit_mixer import (
    Q, circuit_version, identity_peers,
)

started, cpu = time.perf_counter_ns(), time.process_time_ns()
alpha, epsilon, target = F(3, 4), F(1, Q), F(1, 16)
kappa = (1-alpha)**2*target-(1-alpha)*epsilon
assert kappa == F(262143, 67108864)
cells = circuit_version(identity_peers()).cells
gains = tuple(max(F(c.coefficients[0]+c.coefficients[1], Q),
                  F(c.coefficients[3], Q)) for c in cells)
assert all(0 < gain <= alpha for gain in gains)
table = []
for count in (4, 8, 16, 32):
    serial = kappa/(count+2)
    actual = tuple(gain/F(4096) for gain in gains)
    assert (max(actual) <= serial) == (count <= 16)
    if count == 32:
        assert all(value > serial for value in actual)
    assert max(actual) <= kappa/6
    table.append(dict(N=count, serial_H=count, serial_nu_max=str(serial),
                      per_profile_one_edge_drift=[str(x) for x in actual],
                      serial_all_proposals_pass=count <= 16,
                      atomic_batch_B=count//4, atomic_batch_H=4,
                      atomic_batch_nu_max=str(kappa/6)))
probes = []
for horizon, words in ((4, 8192), (8, 8192), (16, 4096), (32, 2048)):
    one, limit = gains[0]*F(words, Q), kappa/(horizon+2)
    assert one <= limit < 2*one
    probes.append(dict(H=horizon, words=words, pair_drift=str(one),
                       aggregate_drift=str(2*one), nu_max=str(limit)))
assert alpha/F(4096) <= kappa/21 and alpha/F(4096) > kappa/22
assert alpha/Q == kappa/87381 and alpha/Q > kappa/87382
h = F(1, 1024)
gate_difference, input_difference = F(3, 8)+3*h/4, 2*h
assert gate_difference/input_difference == F(1539, 8)
paths = [
    Path(__file__), Path(__file__).parent/"STRUCTURED_BOUND.md",
    Path(__file__).parent/"NEXT_PROTOCOL.json",
    ROOT/"tools/hcsn/direct_stem_20261227/hia_renewal/circuit_mixer.py",
    ROOT/"tools/hcsn/direct_stem_20261227/hia_renewal/edit_admission.py",
    ROOT/"tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py",
    ROOT/"research/cell_federation/circuit_admission/affine_admission.py",
]
result = dict(schema="hcsn-structured-bound-arithmetic-v1", passed=True,
              evidence_layer="exact bound arithmetic and four local preparations",
              source_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in paths}, kappa=str(kappa), cases=table, aggregate_probes=probes,
              state_dependent_gate_ratio=str(gate_difference/input_difference),
              native_calls=0, large_circuits_constructed=0, scalable_performance_trials=0,
              online_cell_births_tested=0, prior_four_cell_threshold_changed=False,
              cpu_ns=time.process_time_ns()-cpu, wall_ns=time.perf_counter_ns()-started,
              model_tokens=None, external_costs_complete=False)
print(json.dumps(result, sort_keys=True))
