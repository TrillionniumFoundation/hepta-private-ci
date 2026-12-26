# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Fixed development replay; no fitting, confirmation, or production endpoint.

The child reads the owner's actual full checkpoint bytes.  A historical result
is a source identity only, never a fresh quality receipt.  This contract is a
new bounded owner namespace; it does not amend an existing V10 reservation.
"""
from fractions import Fraction
from hashlib import sha256
import json

SCHEMA = 'hepta.wsp.fresh-actor-pmf-owner.v11'
PARENT = {'bytes': 172222, 'sha256': 'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'}
CANDIDATE = {'bytes': 162020, 'sha256': 'a7e7a611a340de372884e12b6225774e0a253b557130bdf9ec590e14fb5173ec'}
PARENT_Q = {'bytes': 1176, 'sha256': '1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d'}
CANDIDATE_Q = {'bytes': 1176, 'sha256': 'ef45ca96080de3d8016fb6a7c044d7929b1ee013d2173759d13ed2b92056631e'}
WORDS = {'bytes': 20766, 'sha256': '9430e1cbaf2e5f35318f5dcd9640e2667cf1a52eeb991b5340b1e205d8f0a2be'}
SOLVE = {'bytes': 18443, 'sha256': '54347f7bba436dd07616dd7c5b786dfc31c32d32a7b315fb1e5593e2c1401e04'}
ENDPOINTS = {
    'guard_rn32_v92': {'candidate': CANDIDATE, 'candidate_Q147': CANDIDATE_Q,
        'origin_result': SOLVE, 'word_source': WORDS, 'word_source_kind': 'V92_saved_word_records'},
    'naive_rn32_v91': {
        'candidate': {'bytes': 162027, 'sha256': '9832dfe478c6ea229095a04de79b2257d6f04c22abd36f9f1a0a9ee4910c6236'},
        'candidate_Q147': {'bytes': 1176, 'sha256': 'ad82a62a88fb75e7949b57e5ed135c20c5daccd41736ed810df9bd93a30e90db'},
        'origin_result': {'bytes': 37494, 'sha256': '2db28d0aac187ac8c723d13b9e58d0fbdc4ec6cca8daace906c44aac08e9b554'},
        'word_source': {'bytes': 34592, 'sha256': 'c8953e032f887f511cf3c7121c65f6602783f5bb3abd6c51d1eef23f4855a43b'},
        'word_source_kind': 'V91_saved_network_words'},
}
DATASET = {'bytes': 485319, 'sha256': '016596d4420ead50bd2b2491b28e34f5b7612675cb5bc26e9bad4dd60b27837f'}
MATERIALS = {'bytes': 5814, 'sha256': '26b4c17cac6026026fe66da39565c1d8204aa0a250d901beefcd50f6e07ffedb'}
RADIUS_SQUARED = '501547100544088579179142412049/1267650600228229401496703205376'
EPSILON = '1/1048576'
LAWS = ('learned', 'independent')
ROLES = ('e6', 'candidate')
WORLD_COUNT, STATE_COUNT, Q_WORDS = 177, 76984, 147
ROOT_INDEX, ROOT_ACTION = 12195, 5
CHILD_LIMITS = {
    'CPU_soft_seconds': 90, 'CPU_hard_seconds': 91,
    'wall_seconds': 120, 'termination_grace_seconds': 2,
    'address_space_bytes': 1073741824, 'file_bytes': 4194304,
    'open_files': 64, 'core_bytes': 0, 'single_CPU': True, 'nice': 15,
    'artifacts_max': 192, 'artifact_bytes_max': 16777216,
    'actual_Actor_predict_calls_max': 153968, 'complete_PMF_calls_max': 708,
    'new_worlds': 0, 'solver_calls': 0, 'gradient_steps': 0,
}
FIXED_COST = {
    'schema': 'hepta.wsp.native-and-fresh-quality-cost.v11',
    'max_pages': 2, 'max_native_calls': 2,
    'max_total_cpu_ms': 108000, 'max_host_cpu_ms': 15000,
    'max_total_wall_ms': 160000, 'per_page_wall_ms': 1000,
    'cleanup_reserve_ms': 5000, 'host_cleanup_cpu_ms': 10,
    'quality_cpu_cap_ms': 91000, 'quality_wall_cap_ms': 120000,
    'quality_kill_grace_ms': 2000, 'quality_tail_reserve_ms': 15000,
    'forward_host_cpu_ms': 2000, 'quality_host_cpu_ms': 8000,
    'inverse_host_cpu_ms': 5000,
}


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def endpoint(name):
    need(type(name) is str and name in ENDPOINTS, 'one of two explicit frozen endpoints')
    return json.loads(wire(ENDPOINTS[name]))


def exact(value):
    need(type(value) is str and len(value) <= 32768, 'bounded exact fraction string')
    out = Fraction(value)
    need(str(out) == value, 'canonical exact fraction')
    return out


def tail95(pool):
    need(sum(pool.values(), Fraction()) == 1, 'unit pooled PMF')
    remaining, total = Fraction(1, 20), Fraction()
    for reward, mass in sorted(pool.items()):
        take = min(remaining, mass)
        total -= reward * take
        remaining -= take
        if remaining == 0:
            return total * 20
    raise RuntimeError('incomplete upper loss tail')


def compare_exact(statistics):
    """Fresh uniform177 mean, expected calls and pooled upper-tail loss gates."""
    need(type(statistics) is dict and set(statistics) == set(LAWS), 'both fixed laws')
    result = {}
    for law in LAWS:
        pair = statistics[law]
        need(type(pair) is dict and set(pair) == set(ROLES), 'fresh parent and candidate')
        for role in ROLES:
            need(set(pair[role]) == {'mean', 'calls', 'pooled_CVaR95_loss'}, 'three exact metrics')
        parent, candidate = [{k: exact(v) for k, v in pair[r].items()} for r in ROLES]
        need(all(-3 <= x['mean'] <= 1 and 1 <= x['calls'] <= 7
                 and -1 <= x['pooled_CVaR95_loss'] <= 3 for x in (parent, candidate)),
             'finite semantic metric domain')
        result[law] = {
            'mean_strictly_improves': candidate['mean'] > parent['mean'],
            'expected_calls_do_not_increase': candidate['calls'] <= parent['calls'],
            'pooled_CVaR95_loss_does_not_increase': candidate['pooled_CVaR95_loss'] <= parent['pooled_CVaR95_loss'],
        }
        result[law]['passed'] = all(result[law].values())
    return result
