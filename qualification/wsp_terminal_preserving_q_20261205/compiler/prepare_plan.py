"""Freeze the terminal-preserving finite menu before any new solve."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REMOTE = Path('/home/qian-qi/.local/state/wsp-terminal-preserving-compiler-20261205-v1')
PRIMARY = Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1')
MAP = Path('/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2')
FEATURE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    old_plan_path = Path('/tmp/neuron_audit_joint_target_map_20261205_v2/PLAN.json')
    old_plan = json.loads(old_plan_path.read_bytes())
    old_inventory_path = Path('/tmp/neuron_audit_joint_evidence_20261205_v1/RAW_EVIDENCE_MANIFEST.json')
    inventory = json.loads(old_inventory_path.read_bytes())
    known = {}
    for source in old_plan['inputs'] + old_plan['sources'] + list(inventory['files'].values()):
        source = {key: source[key] for key in ('path', 'bytes', 'sha256')}
        if source['path'] in known:
            assert source == known[source['path']]
        known[source['path']] = source
    roles = {'prior_map_plan': MAP / 'PLAN.json', 'primary_result': PRIMARY / 'output/RESULT.json',
             'primary_plan': PRIMARY / 'PLAN.json', 'primary_seal': PRIMARY / 'output/SAFE_SET_AND_TARGET_SEAL.json',
             'prior_descriptions': PRIMARY / 'output/CONSTRAINT_DESCRIPTIONS.json.gz',
             'hidden': PRIMARY / 'output/HIDDEN.f64le', 'original': FEATURE / 'artifacts/TRAINED_MODEL.json',
             'parameter_domain': PRIMARY / 'PARAMETER_DOMAIN.json', 'extraction': FEATURE / 'extraction/RESULT.json'}
    roles = {key: str(value) for key, value in roles.items()}
    requested = set(roles.values())
    for ordinal in range(0, 64, 2):
        for kind in ('request', 'response'):
            requested.add(str(FEATURE / f'extraction/{ordinal:02d}.{kind}.json.gz'))
    for name in ['joint_ndu.py', 'independent_ndu.py', 'independent_graph.py', 'safe_algebra.py', 'compile_once.py']:
        requested.add(str(PRIMARY / name))
    old_seal = json.loads(Path('/tmp/neuron_audit_joint_safe_20261205_v1/SAFE_SET_AND_TARGET_SEAL.json').read_bytes())
    for item in old_seal['safe_actions']:
        requested.add(item['path'])
    inputs = [known[path] for path in sorted(requested)]
    assert not any('CANDIDATE' in p['path'] or 'SOLVER' in p['path'] for p in inputs)
    sources = []
    names = ['THEOREM.md', 'PLAN.md', 'FIXED_TARGET_MENU.json', 'PRESEAL_REVIEW.md',
             'compile_once.py', 'shared_math.py', 'prepare_plan.py']
    for name in names:
        source = pin(HERE / name)
        source['path'] = str(REMOTE / name)
        sources.append(source)
    roles['target_menu'] = str(REMOTE / 'FIXED_TARGET_MENU.json')
    plan = {'schema': 'hepta.terminal-preserving.compiler-plan.v1',
            'status': 'SEALED_BEFORE_TERMINAL_PRESERVING_COMPILATION',
            'utc': datetime.now(timezone.utc).isoformat(), 'remote_directory': str(REMOTE),
            'inputs': inputs, 'sources': sources, 'roles': roles,
            'fixed_targets': old_plan['fixed_targets'], 'target_count': 25,
            'structurally_excluded_non_submit_targets': 6, 'candidate_optimizer_calls_maximum': 19,
            'certificate_optimizer_calls_maximum': 19, 'new_model_calls': 0, 'new_draws': 0,
            'blind_results_access': False, 'uses_previous_solution_or_dual': False,
            'final_delta': '1/1048576', 'internal_delta': '1/524288', 'per_q_epsilon': '1/34359738368',
            'increment_linf': 16, 'increment_l1': 128, 'editable_coordinates': 147, 'protected_words': 4177,
            'safe_rule': 'old action union legal SUBMIT4/5 with retained original-policy linear and NDU-C0 lower bounds nonnegative',
            'selection_rule': 'first original target index with exact serialized final-margin qualification after complete fixed menu',
            'negative_certificate_rule': 'one fixed normalized nonnegative dual LP per numeric status2; exact original-delta box correction',
            'solver': {'method': 'highs-ds', 'presolve': True, 'time_limit': 60., 'threads': 1, 'parallel': False,
                       'primal_feasibility_tolerance': 1e-9, 'dual_feasibility_tolerance': 1e-9},
            'limits': {'cpu_soft_seconds': 2400, 'cpu_hard_seconds_including_cleanup': 2430,
                       'wall_seconds': 2700, 'external_timeout_seconds': 2760, 'address_space_bytes': 2 * 1024**3,
                       'initial_free_bytes': 256 * 1024**2, 'evidence_bytes': 128 * 1024**2,
                       'final_reserve_bytes': 16 * 1024**2},
            'old_pin_catalogs': [pin(old_plan_path), pin(old_inventory_path)]}
    raw = (json.dumps(plan, sort_keys=True, separators=(',', ':')) + '\n').encode()
    with (HERE / 'PLAN.json').open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'path': str(HERE / 'PLAN.json'), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'input_count': len(inputs), 'input_bytes': sum(p['bytes'] for p in inputs), 'source_count': len(sources)}))


if __name__ == '__main__':
    main()
