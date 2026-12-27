"""Freeze a small whole-profile protocol before native or reference execution."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-package', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    pins = json.loads((Path(__file__).parent / 'BASE_PINS.json').read_text())
    for pin in pins['files']:
        if pin['path'] in ('canonical.py', 'prepare_profiles.py'):
            assert hashlib.sha256((args.base_package / pin['path']).read_bytes()).hexdigest() == pin['sha256']
    sys.path.insert(0, str(args.base_package.resolve()))
    from canonical import I64_MAX, I64_MIN, ONE, policy_hash
    from prepare_profiles import default_coverage, h, make, signal
    cases = []

    def add(name, profile, expectation, coverage=None):
        cases.append({'name': name, 'profile': deepcopy(profile),
                      'coverage': deepcopy(default_coverage(profile) if coverage is None else coverage),
                      'tags': [expectation]})

    p = make([signal('parameter:b', 'layer:b', -19), signal('parameter:a', 'layer:a')],
             [('layer:b', 10**12), ('layer:a', 10**12)], [ONE, ONE // 2])
    add('update_unsorted', p, 'UpdateCandidates')
    q = deepcopy(p)
    for key in ('signals', 'norm_layers', 'update_scales'):
        q[key].reverse()
    add('update_permuted', q, 'UpdateCandidates')
    add('clamp_deduplicates', make([signal(e=1000, lo=-3, hi=3)], scales=[ONE, ONE // 2, ONE // 4]), 'UpdateCandidates')
    add('zero_eligible', make(signals=[], scales=[ONE]), 'ZeroEligibleSignals')
    add('policy_disables_scales', make(scales=[]), 'PolicyDisabledUpdates')
    add('trust_region_rejects', make([signal(e=10**6, lo=-10**7, hi=10**7)], scales=[ONE]), 'NoAdmissibleUpdate')
    add('negative_subquantum_zero', make([signal(e=-1, m=1)], scales=[ONE]), 'NoAdmissibleUpdate')
    add('native_overflow_before_zero_eta', make([signal(e=I64_MAX, m=I64_MAX, eta=0, lo=I64_MIN, hi=I64_MAX)], scales=[ONE]), 'Arithmetic')
    add('host_trust_product_overflow', make([signal(e=I64_MAX, lo=I64_MIN, hi=I64_MAX)], scales=[ONE]), 'Arithmetic')
    add('duplicate_scale', make(scales=[ONE, ONE]), 'DuplicateScale')
    for name, empty, field, value in (
        ('nonempty_policy_artifact_substitution', False, 'artifact', h('other-artifact')),
        ('empty_policy_artifact_substitution', True, 'artifact', h('other-artifact')),
        ('empty_policy_window_id_substitution', True, 'window_id', 'window:other'),
        ('empty_policy_window_digest_substitution', True, 'window_digest', h('other-window')),
    ):
        q = make(signals=[] if empty else [signal()])
        policy = q['mutation_policy']
        if field == 'artifact':
            policy['selected_artifact_digest'] = value
        else:
            policy['window'][field] = value
        policy['policy_digest'] = policy_hash(policy)
        add(name, q, 'MutationPolicy(ArtifactMismatch)' if field == 'artifact' else 'MutationPolicy(WindowMismatch)')
    q = make()
    q['selected_artifact_digest'] = h('coherently-new-artifact')
    q['window'] = {'window_id': 'window:new', 'window_digest': h('coherently-new-window')}
    q['mutation_policy']['selected_artifact_digest'] = q['selected_artifact_digest']
    q['mutation_policy']['window'] = deepcopy(q['window'])
    q['mutation_policy']['policy_digest'] = policy_hash(q['mutation_policy'])
    add('coherent_new_context', q, 'UpdateCandidates')
    q = make()
    coverage = default_coverage(q)
    coverage['expected_parameters'].append('parameter:missing')
    add('unexplained_coverage_gap', q, 'MissingCoverageGap', coverage)
    q = make()
    q['mutation_policy']['rules'][0]['surface'] = 'Authority'
    q['mutation_policy']['policy_digest'] = policy_hash(q['mutation_policy'])
    add('protected_parameter_surface', q, 'MutationPolicy(ProtectedSurface)')
    assert len(cases) == 17
    document = {'schema': 'hepta.generator-v3.profiles.v1', 'cases': cases}
    raw = (json.dumps(document, sort_keys=True, separators=(',', ':')) + '\n').encode()
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (args.out / 'PROFILES.json').write_bytes(raw)
    protocol = {'schema': 'hepta.q32.profile-consumer-protocol.v1', 'profiles_sha256': hashlib.sha256(raw).hexdigest(),
                'production_revision': pins['revision'], 'case_count': len(cases),
                'max_native_calls': 32, 'max_total_wall_ms': 60000, 'consumer_replay_case': 'update_unsorted',
                'synthetic_coverage_labels_are_authority': False, 'signatures_created': False,
                'scope': 'finite numeric qualification; no production admission, model change or performance claim',
                'expected_categories': {case['name']: case['tags'][0] for case in cases},
                'cost_policy': 'record all setup/build/Rust/native/replay/verification costs; external discovery/model costs unknown; no net-benefit claim'}
    (args.out / 'PROTOCOL.json').write_text(json.dumps(protocol, indent=2) + '\n')
    print(json.dumps({'profiles_sha256': protocol['profiles_sha256'], 'cases': len(cases), 'bytes': len(raw)}))


if __name__ == '__main__':
    main()
