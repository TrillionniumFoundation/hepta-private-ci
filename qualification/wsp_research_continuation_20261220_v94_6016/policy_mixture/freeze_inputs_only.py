"""Freeze original file identities and an after-only protocol; no PMF decode."""
import ast
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT = ROOT.parents[1] / 'root_wsp_v92_quantization/complete_originals/evaluation'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    source = (ROOT / 'analyze_saved_mixtures_v1.py').read_bytes()
    ast.parse(source)
    names = ['worlds/development_%03d.json.gz' % i for i in range(177)] + ['ALL_COMPARISONS.json.gz']
    inputs = {name: pin((INPUT / name).read_bytes()) for name in names}
    assert len(inputs) == 178 and sum(x['bytes'] for x in inputs.values()) == 265708
    assert inputs['ALL_COMPARISONS.json.gz'] == {'bytes': 68656, 'sha256': '4c689c1b791449cfc9ff98e810bb8ba4c63b57d7a9792665c023ea343d453063'}
    value = {
        'schema': 'root-v94-law-mixture-source-and-input-freeze-v1',
        'source': pin(source), 'proof': pin((ROOT / 'PROOF_ZH.md').read_bytes()),
        'source_builder': pin(Path(__file__).read_bytes()),
        'inputs': inputs, 'original_aggregate': inputs['ALL_COMPARISONS.json.gz'],
        'input_count': 178, 'input_compressed_bytes': 265708,
        'arms': ['target012_quantization_guard_RN32', 'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25'],
        'laws': ['learned', 'independent'], 'weights': ['1/4', '1/2', '3/4'], 'alpha': '19/20',
        'known_development_worlds_equal_weight': 177,
        'resources': {'CPU_soft_hard': [20, 21], 'AS_bytes': 402653184, 'signal_wall_seconds': 30,
                      'cooperative_CPU_wall': [18, 27], 'output_file_bytes': 2097152,
                      'input_compressed_total_cap': 1048576, 'input_decoded_total_cap': 16777216},
        'acceptance': 'only complete RESULT and exact file readback with actual execution exit 0',
        'one_saved_PMF_analysis_no_retry': True,
        'per_world_endpoint_PMFs_to_check': 708,
        'pooled_endpoint_metrics_to_check': 12,
        'fixed_mixtures_to_report': 6,
        'independent_confirmation': False,
        'new_model_or_DP_or_solver_or_gradient_or_parameter_or_random_calls': 0,
        'input_freeze_only_PMF_decodes': 0,
        'public_inputs': 'existing published synthetic development metrics, no actual account or private checkpoint words',
        'hypothesis': 'risk is concave in law mixtures and NDU is bounded by best fixed-law unconstrained endpoint',
        'scope_exclusions': ['hard-constraint feasibility', 'robust multi-law objective', 'state/history-conditioned selector',
                             'weight interpolation', 'coupled simultaneous Call/Put payoff portfolio', 'unseen worlds'],
    }
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (ROOT / 'FREEZE.json').open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert (ROOT / 'FREEZE.json').read_bytes() == raw
    print(json.dumps({'completed': True, 'freeze': pin(raw), 'source': pin(source),
                      'input_files': 178, 'input_bytes': 265708, 'new_science_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
