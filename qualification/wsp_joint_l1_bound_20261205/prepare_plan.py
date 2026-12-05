"""Freeze existing identities and audit sources; does not read solver values."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REMOTE = Path('/home/qian-qi/.local/state/wsp-joint91-l1-bound-20261205-v1')
MAP = Path('/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2')
PRIMARY = Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1')
FEATURE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    previous_path = Path('/tmp/neuron_audit_joint_target_map_20261205_v2/PLAN.json')
    previous = json.loads(previous_path.read_bytes())
    inventory_path = Path('/tmp/neuron_audit_joint_evidence_20261205_v1/RAW_EVIDENCE_MANIFEST.json')
    inventory = json.loads(inventory_path.read_bytes())
    seal = json.loads(Path('/tmp/neuron_audit_joint_safe_20261205_v1/SAFE_SET_AND_TARGET_SEAL.json').read_bytes())
    known = {}
    for item in previous['inputs'] + previous['sources'] + list(inventory['files'].values()):
        item = {key: item[key] for key in ('path', 'bytes', 'sha256')}
        if item['path'] in known:
            assert known[item['path']] == item
        known[item['path']] = item
    roles = {
        'map_plan': MAP / 'PLAN.json', 'map_result': MAP / 'output/RESULT.json',
        'selection': MAP / 'output/SELECTION.json', 'map_seal': MAP / 'output/TARGET_MAP_SEAL.json',
        'target': MAP / 'output/01.TARGET.json', 'solver': MAP / 'output/01.SOLVER.json',
        'candidate': MAP / 'output/01.CANDIDATE_MODEL.json',
        'primary_result': PRIMARY / 'output/RESULT.json',
        'primary_seal': PRIMARY / 'output/SAFE_SET_AND_TARGET_SEAL.json',
        'descriptions': PRIMARY / 'output/CONSTRAINT_DESCRIPTIONS.json.gz',
        'matrix': PRIMARY / 'output/NUMERICAL_LP.npz', 'hidden': PRIMARY / 'output/HIDDEN.f64le',
        'original': FEATURE / 'artifacts/TRAINED_MODEL.json',
        'extraction': FEATURE / 'extraction/RESULT.json',
    }
    roles = {key: str(value) for key, value in roles.items()}
    requested = set(roles.values()) | {str(MAP / 'map_once.py')}
    for ordinal in range(0, 64, 2):
        for kind in ('request', 'response'):
            requested.add(str(FEATURE / f'extraction/{ordinal:02d}.{kind}.json.gz'))
    for item in seal['safe_actions']:
        requested.add(item['path'])
    inputs = [known[path] for path in sorted(requested)]
    assert known[roles['solver']]['sha256'] == 'a7b03e67dac7d2fa6fccc53b369f22104e3606366d715c339d38f2b5085c5411'
    assert known[roles['matrix']]['sha256'] == '1a9ec4d9a680923d6c7c7298753a93ab7c3f8080bd4e3ff0a714fc5c9b6bafc2'
    names = ['audit_once.py', 'PLAN.md', 'THEOREM.md', 'PRESEAL_REVIEW.md', 'prepare_plan.py',
             'prepare_plan.preseal_v1.py', 'PRESEAL_PREPARATION_FAILURE.json']
    sources = []
    for name in names:
        item = pin(HERE / name)
        item['path'] = str(REMOTE / name)
        sources.append(item)
    plan = {'schema': 'hepta.joint91.retained-dual-plan.v1', 'status': 'SEALED_BEFORE_RETAINED_DUAL_AUDIT',
            'utc': datetime.now(timezone.utc).isoformat(), 'remote_directory': str(REMOTE),
            'sources': sources, 'inputs': inputs, 'roles': roles,
            'original_inequality_count': 32094, 'removed_original_target_row_indices': [31795, 31796, 31797, 31798],
            'selected_target_row_indices': [31795, 31796], 'selected_inequality_count': 32092,
            'selected_action_count': 31797, 'fixed_comparison_count': 38212,
            'final_delta': '1/1048576', 'solver_internal_delta': '1/524288', 'per_q_roundoff': '1/34359738368',
            'dual_proposal_rule': 'exact-F64 y_i=min(saved ineqlin.marginals_i,0), all32092, once, no rescale/refinement',
            'upper': '110101985492055091871/9223372036854775808',
            'new_optimizer_calls': 0, 'new_model_calls': 0, 'new_draws': 0, 'blind_results_access': False,
            'limits': {'cpu_soft_seconds': 120, 'cpu_hard_seconds_including_cleanup': 135, 'wall_seconds': 180,
                       'external_timeout_seconds': 210, 'address_space_bytes': 1024**3,
                       'initial_free_bytes': 128 * 1024**2, 'evidence_bytes': 64 * 1024**2,
                       'final_reserve_bytes': 8 * 1024**2},
            'pin_inventory_sources': [pin(previous_path), pin(inventory_path)]}
    raw = (json.dumps(plan, sort_keys=True, separators=(',', ':')) + '\n').encode()
    with (HERE / 'PLAN.json').open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'path': str(HERE / 'PLAN.json'), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'input_count': len(inputs), 'input_bytes': sum(p['bytes'] for p in inputs), 'source_count': len(sources)}))


if __name__ == '__main__':
    main()
