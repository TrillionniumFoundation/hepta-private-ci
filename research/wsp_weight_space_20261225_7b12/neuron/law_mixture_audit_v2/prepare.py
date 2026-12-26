"""Freeze source/input identities; no new PMF or functional evaluation."""
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import time
import zipfile


def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def main():
    start, wall = time.process_time(), time.monotonic()
    root = Path(__file__).resolve().parent
    names = ['core.py', 'qualification.py', 'actual.py', 'driver.py', 'run_once.py', 'pmf_codec.py',
             'prepare.py', 'MATHEMATICS.zh.md', 'INPUT.private.zip', 'PRIOR_PROTOCOL.json',
             'PRIOR_RESULT.json', 'MIX_Q48.f64le', 'EXECUTION_REVISION.json', 'PREDECESSOR_FREEZE.json']
    for name in names:
        if name.endswith('.py'): ast.parse((root / name).read_text(), filename=name)
    prior = json.loads((root / 'PRIOR_PROTOCOL.json').read_text())
    if pin((root / 'INPUT.private.zip').read_bytes()) != prior['input']: raise ValueError('old input identity')
    raw = (root / 'MIX_Q48.f64le').read_bytes()
    if pin(raw)['sha256'] != '7f662990319438a5ceac963eb49e86db57a1b413c7870fbf61cea044d7beaaa1': raise ValueError('old parameter identity')
    if struct.unpack('<d', raw)[0] != 23357967425323: raise ValueError('old gridpoint identity')
    protocol = {'schema': 'hepta-law-mixture-audit-protocol-v1', 'request_id': 'wsp25-7b12-root-law-mixture-audit-v2',
        'frozen_k': 23357967425323, 'q_denominator': 1 << 48,
        'theta': 'learned root law weight in [0,1]; one unchanged whole law per episode, not kernel mixing',
        'risk_alpha_gamma_call_price': [[19, 20], [1, 4], [1, 100]],
        'original_numeric_policy': prior['numeric_policy'], 'policy_hashes': prior['policy_hashes'],
        'world_sha256': prior['world_sha256'], 'PMFS': prior['PMFS'],
        'labels': ['e6', 'safe', 'global', 'candidate'],
        'comparisons': ['candidate_minus_e6', 'safe_minus_e6', 'global_minus_e6', 'candidate_minus_safe'],
        'method': 'all within-label threshold-line intersections and boundaries; exact extrema and strict feasible interval unions',
        'independent_check': 'sorted fractional worst-tail fill at all partition boundaries and midpoints, four labels',
        'registered_common_threshold_hypothesis': {'candidate_eta': [1, 1], 'q_range': [0, 23357967425323],
            'q_denominator': 1 << 48, 'theta_range': [0, 1], 'candidate_corners': 4, 'E6_eta': [21, 20],
            'E6_endpoints': 2, 'failure': 'report false; retain general envelope audit; no replacement threshold selection'},
        'synthetic': {'endpoint_gate_counterexample': 1, 'tail_queries': 4, 'maximum_CVaR': [58, 39],
            'argmax_theta': [1, 39], 'quantile_tie_fixture': 1, 'strict_interval_cases': 5},
        'finite_bounds': {'PMFs': 6, 'lines_per_label': 8, 'line_pairs': 112, 'partition_points': 114,
            'boundary_midpoint_queries': 227, 'tail_crosschecks': 908, 'prior_endpoint_metric_identity_checks': 24,
            'relative_comparisons': 4, 'common_threshold_checks': 6, 'Fraction_bits': 65536},
        'resources': {'backend': 'local readonly saved-PMF scalar algebra', 'CPU_soft_hard': [20, 24],
            'child_outer_wall': [30, 40], 'AS_bytes': 2 << 30, 'single_file_bytes': 4 << 20, 'automatic_retries': 0},
        'scope': 'old first development world, both exposed laws; no fresh confirmation or owner/gate scope change',
        'new_Actor_DP_gradients_worlds_candidates_entropy_native_solver': [0] * 8,
        'physical_compute_price_and_lottery_overhead': 'unknown',
        'evidence': 'private exact hex-rational certificate; public outward Q48 aggregate records',
        'success': 'all frozen pins, synthetic checks, full partition, all tail crosschecks, 24 old metric identities, certificate/result consistency',
        'phase': 'frozen before new synthetic or actual theta audit'}
    put(root / 'PROTOCOL.json', protocol); names.append('PROTOCOL.json')
    freeze = {'schema': 'hepta-law-mixture-audit-source-freeze-v1',
              'files': {name: pin((root / name).read_bytes()) for name in sorted(names)},
              'python': platform.python_version(), 'new_audit_queries': 0}
    put(root / 'SOURCE_FREEZE.json', freeze)
    archive = root / 'Hepta_Law_Mixture_Audit_Source_v2_20261225_7b12.private.zip'
    with archive.open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
            for name in sorted(names + ['SOURCE_FREEZE.json']):
                info = zipfile.ZipInfo(name, (2026, 12, 25, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o600 << 16; output.writestr(info, (root / name).read_bytes())
        stream.flush(); os.fsync(stream.fileno())
    receipt = {'source_freeze': pin((root / 'SOURCE_FREEZE.json').read_bytes()),
               'protocol': pin((root / 'PROTOCOL.json').read_bytes()), 'source_archive': pin(archive.read_bytes()),
               'files': len(names), 'CPU_seconds': time.process_time() - start,
               'wall_seconds': time.monotonic() - wall, 'new_functional_or_PMF_audit_queries': 0}
    put(root / 'BUILD_RECEIPT.json', receipt); print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__': main()
