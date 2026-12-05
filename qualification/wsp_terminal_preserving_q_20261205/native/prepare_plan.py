"""Seal one selected terminal proposal and the reader check; metadata only."""
from datetime import datetime, timezone
import ast
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

HERE = Path(__file__).resolve().parent
COMPILER = Path('/tmp/neuron_audit_terminal_preserving_20261205_v1')
PRIOR = Path('/tmp/neuron_audit_joint_native_20261205_v1')
ALLC = Path('/tmp/wsp-fit53-all-cost-20261205-v1')
REMOTE = '/home/qian-qi/.local/state/wsp-terminal-preserving-native-20261205-v1'
REMOTE_COMPILER = '/home/qian-qi/.local/state/wsp-terminal-preserving-compiler-20261205-v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, remote):
    raw = path.read_bytes()
    return {'path': remote, 'bytes': len(raw), 'sha256': sha(raw)}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    with (HERE / name).open('xb') as stream:
        stream.write(raw)
    return raw


def main():
    raw = (COMPILER / 'output/RESULT.json').read_bytes()
    assert sha(raw) == '38f5f91a7d423926d10ffd33fab87bccd5931985c4e9bf4b660b3fc4d5a3c0c7'
    result = json.loads(raw)
    compiler_plan = json.loads((COMPILER / 'PLAN.json').read_bytes())
    construction = json.loads((COMPILER / 'output/CONSTRUCTION_SEAL.json').read_bytes())
    assert result['status'] == 'COMPLETE_EXACT_PROPOSAL_REQUIRES_NATIVE' and result['native_eligible'] and result['inputs_unchanged']
    assert result['candidate_optimizer_calls'] == 19 and result['certificate_optimizer_calls'] == 5
    assert result['target_status_counts'] == {'EXACT_FIXED_TARGET_INFEASIBLE': 5,
        'EXACT_PROPOSAL_REQUIRES_NATIVE': 14, 'EXCLUDED_NON_SUBMIT_TARGET': 6}
    chosen = result['targets'][result['selected_target_index']]
    assert chosen == [x for x in result['targets'] if x['status'] == 'EXACT_PROPOSAL_REQUIRES_NATIVE'][0]
    assert chosen['index'] == 2 and chosen['candidate']['sha256'] == 'b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921'
    assert chosen['exact_gate']['changed_words'] == 61
    prior = json.loads((PRIOR / 'PLAN.json').read_bytes())
    allcost = json.loads((ALLC / 'execution-v2/EXECUTION_PLAN.json').read_bytes())
    inputs = {}

    def add(entry):
        row = {k: entry[k] for k in ('path', 'bytes', 'sha256')}
        if row['path'] in inputs:
            assert inputs[row['path']] == row
        inputs[row['path']] = row

    for p in compiler_plan['inputs'] + compiler_plan['sources'] + construction['safe_actions']:
        add(p)
    for name in ('PLAN.json', 'output/RESULT.json', 'output/CONSTRUCTION_SEAL.json', 'output/SELECTION.json'):
        add(pin(COMPILER / name, REMOTE_COMPILER + '/' + name))
    for k in ('candidate', 'target_constraints', 'exact_slacks'):
        add(chosen[k])
    for p in prior['inputs']:
        if '/artifacts/TRAIN64_PUBLIC/' in p['path'] or p['path'] in (
            '/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts/ENVIRONMENT_REFERENCE.json',
            '/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1/target/release/fit53-fixed-reference-native-reader'):
            add(p)
    for k in ('binary', 'build_receipt', 'compiled_source_manifest'):
        add(allcost[k])
    manifest_raw = (ALLC / 'evidence-build-v2/COMPILED_SOURCE_MANIFEST.json').read_bytes()
    assert sha(manifest_raw) == allcost['compiled_source_manifest']['sha256']
    manifest = json.loads(manifest_raw)
    for rel, p in manifest.items():
        add(dict(p, path=allcost['compiled_source_root'] + '/' + rel))
    names = ['PLAN.md', 'PRESEAL_REVIEW.md', 'native_once.py', 'derive_native.py',
        'prior_joint_native_once.py', 'NATIVE_DERIVATION.patch', 'independent_graph.py',
        'independent_ndu.py', 'joint_ndu.py', 'independent_all_cost.py',
        'independent_finite_primitives.py', 'owned_cleanup.py', 'prepare_plan.py']
    for name in names:
        if name.endswith('.py'):
            ast.parse((HERE / name).read_text())
    plan = {'schema': 'hepta.terminal-preserving.selected-candidate-native-plan.v1',
        'status': 'SEALED_BEFORE_NATIVE', 'frozen_utc': datetime.now(timezone.utc).isoformat(),
        'remote_directory': REMOTE, 'compiler_plan_sha256': sha((COMPILER / 'PLAN.json').read_bytes()),
        'compiler_result_sha256': sha(raw), 'selected_target_index': 2, 'selected_target': chosen['target'],
        'candidate': chosen['candidate'], 'candidate_changed_words': 61, 'protected_neural_words': 4177,
        'linear_calls': 32, 'all_cost_NDU_calls': 32, 'native_states': 29215,
        'original_mask_closure_contexts': 199931, 'all_cost_domain': 'exact fixed-policy suffix comparison knots and query closure',
        'new_optimizer_calls': 0, 'new_draws': 0, 'fresh64_accessed': False, 'blind256_accessed': False,
        'candidate_switch_after_native_result': False, 'full_runtime_owner_qualified': False,
        'all_cost_qualification': {k: allcost[k] for k in (
            'binary', 'build_receipt', 'compiled_source_manifest', 'compiled_source_root',
            'implementation_sha256', 'profile')},
        'inputs': sorted(inputs.values(), key=lambda p: p['path']),
        'sources': [pin(HERE / name, REMOTE + '/' + name) for name in names],
        'limits': {'parent_CPU_soft_seconds': 360, 'parent_CPU_hard_seconds_including_cleanup': 390,
            'wall_seconds': 450, 'external_timeout_seconds': 480, 'parent_address_space_bytes': 2 * 1024**3,
            'child_CPU_seconds_each': 35, 'child_wall_seconds_each': 40, 'child_address_space_bytes': 1024**3,
            'child_output_file_bytes_each': 8 * 1024**2, 'initial_free_bytes': 512 * 1024**2,
            'initial_available_memory_bytes': 4 * 1024**3, 'evidence_bytes': 256 * 1024**2,
            'per_call_final_reserve_bytes': 64 * 1024**2}}
    raw_plan = save('PLAN.json', plan)
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as tar:
        for name in names + ['PLAN.json']:
            b = (HERE / name).read_bytes()
            member = tarfile.TarInfo(name)
            member.size = len(b)
            member.mode = 0o600
            member.mtime = 0
            tar.addfile(member, io.BytesIO(b))
    archive = gzip.compress(stream.getvalue(), mtime=0)
    with (HERE / 'source.tar.gz').open('xb') as f:
        f.write(archive)
    stage = {'remote': REMOTE, 'plan_sha256': sha(raw_plan), 'bytes': len(archive),
        'sha256': sha(archive), 'files': names + ['PLAN.json'], 'base64': base64.b64encode(archive).decode()}
    save('STAGE.json', stage)
    print(json.dumps({k: v for k, v in stage.items() if k != 'base64'}, sort_keys=True))
    print('input_pins', len(inputs), 'input_bytes', sum(p['bytes'] for p in inputs.values()))


if __name__ == '__main__':
    main()
