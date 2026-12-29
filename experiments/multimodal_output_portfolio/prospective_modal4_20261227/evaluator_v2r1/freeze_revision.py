"""Create-only N7 representation revision; no candidate import or science."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / 'ndu_modal4_prospective_evaluator_v2'
OLD_SHA = '735052e06ae5cb3217c2960542ff9998d340a84c74dfe051ff1143ff9d2c6b6d'
OLD_ROOT = '/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-20261226-v2'
NEW_ROOT = OLD_ROOT + 'r1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def enc(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
    if path.read_bytes() != raw:
        raise OSError('Complete source readback')
    return pin(raw)


def rebound(value, source_sha=None):
    if type(value) is str:
        if source_sha is not None and value == OLD_SHA:
            return source_sha
        value = value.replace(OLD_ROOT, NEW_ROOT)
        for label in ('generation', 'readback', 'target-install', 'scoring'):
            key = 'ndu-prospective-n7-' + label + '-first-29c21622-v2'
            if value == key:
                value += 'r1'
        return value
    if type(value) is list:
        return [rebound(x, source_sha) for x in value]
    if type(value) is dict:
        return {k: rebound(v, source_sha) for k, v in value.items()}
    return value


def main():
    old_mf = (OLD / 'frozen_source/SOURCE_MANIFEST.json').read_bytes()
    if pin(old_mf)['sha256'] != OLD_SHA:
        raise ValueError('Original V2 frozen source differs')
    old_files = json.loads(old_mf)['files']
    if len(old_files) != 177:
        raise ValueError('Original exact source membership')
    exec_raw = (OLD / 'execution/EXECUTOR_MANIFEST.json').read_bytes()
    old_exec = json.loads(exec_raw)['files']
    old_hand = json.loads((OLD / 'HANDOFF.json').read_bytes())
    pure_path = ROOT / 'pure_abi/first_regression_v1/RESULT.json'
    pure = json.loads(pure_path.read_bytes())
    process_path = ROOT / 'pure_abi/PROCESS.json'
    if not pure['passed'] or pure['completed_cases'] != 8 or json.loads(process_path.read_bytes())['exit_code'] != 0:
        raise ValueError('Actual pure8 must pass before closure')
    files, changed, unchanged, python, diff = {}, [], [], [], []
    for name, expected in old_files.items():
        before = (OLD / 'frozen_source' / name).read_bytes()
        if pin(before) != expected:
            raise ValueError('Original V2 changed: ' + name)
        after = before
        if name == 'source/n7_score.py':
            after = (ROOT / 'proposed_source/n7_score.py').read_bytes()
            text = before.decode().replace('from mm4_public import save\n', 'from mm4_public import save,project\n')
            text = text.replace("digest(mm4_fees.record(row['packet'],fees,price))",
                "digest(project(mm4_fees.record(row['packet'],fees,price)))")
            if after != text.encode():
                raise ValueError('Only explicit two-line public fee projection fix')
        elif name == 'source/n7_contract.py':
            text = before.decode().replace("PROFILE='ndu.modal4.prospective-evaluator.v2'",
                "PROFILE='ndu.modal4.prospective-evaluator.v2r1'").replace(OLD_ROOT, NEW_ROOT)
            for label in ('generation', 'readback', 'target-install', 'scoring'):
                key = 'ndu-prospective-n7-' + label + '-first-29c21622-v2'
                text = text.replace(key + "'", key + "r1'")
            after = text.encode()
        elif name == 'PLAN.json':
            after = enc(rebound(json.loads(before)))
        files[name] = put(ROOT / 'frozen_source' / name, after)
        if after != before:
            changed.append({'name': name, 'before': expected, 'after': files[name]})
            diff.extend(difflib.unified_diff(before.decode().splitlines(True), after.decode().splitlines(True),
                fromfile='V2/' + name, tofile='V2R1/' + name))
        else:
            unchanged.append(name)
        if name.endswith('.py'):
            compile(ast.parse(after.decode(), filename=name), name, 'exec', dont_inherit=True)
            python.append({'name': 'frozen_source/' + name, **files[name]})
    if {r['name'] for r in changed} != {'source/n7_score.py', 'source/n7_contract.py', 'PLAN.json'}:
        raise ValueError('No additional runtime, fee or matrix modifications')
    new_mf = put(ROOT / 'frozen_source/SOURCE_MANIFEST.json', enc({
        'schema': 'ndu.modal4.n7.source.v2r1', 'files': files}))
    for name, expected in old_exec.items():
        raw = (OLD / 'execution' / name).read_bytes()
        if pin(raw) != expected:
            raise ValueError('Unchanged executor bytes')
        put(ROOT / 'execution' / name, raw)
        if name.endswith('.py'):
            compile(ast.parse(raw), name, 'exec', dont_inherit=True)
            python.append({'name': 'execution/' + name, **expected})
    executor_mf = put(ROOT / 'execution/EXECUTOR_MANIFEST.json', exec_raw)
    templates = {}
    for path in sorted((OLD / 'templates_frozen').glob('*.json')):
        value = rebound(json.loads(path.read_bytes()), new_mf['sha256'])
        templates[path.name] = put(ROOT / 'templates_frozen' / path.name, enc(value))
    plan_before = json.loads((OLD / 'frozen_source/PLAN.json').read_bytes())
    plan_after = json.loads((ROOT / 'frozen_source/PLAN.json').read_bytes())
    if plan_after != rebound(plan_before):
        raise ValueError('Unchanged limits and metadata-only path/key revision')
    put(ROOT / 'SOURCE_DIFFS.patch', ''.join(diff).encode())
    revision = {
        'schema': 'ndu.modal4.n7.fee-projection-revision.v2r1',
        'old_original_manifest': {'path': str(OLD / 'frozen_source/SOURCE_MANIFEST.json'), **pin(old_mf)},
        'old_status': 'HOLD_FRACTION_JSON_ABI', 'old_N7_scientific_executions': 0,
        'new_source_manifest': new_mf, 'executor_manifest': executor_mf,
        'same_scientific_members': len(files), 'changed_members': changed,
        'unchanged_members': unchanged, 'unchanged_executor_members': old_exec,
        'new_remote_root': NEW_ROOT, 'compatibility_schema_strings_remain_v2': True,
        'runtime_logic_change': 'Apply the original producer public projection before fee-record digest comparison.',
        'fee_policy_modified': False, 'fixed_models_or_arms_changed': False,
        'named_calls_or_counts_changed': False, 'resource_caps_changed': False,
        'targets_or_G_R_T_S_order_changed': False, 'source_manifest_is_new_identity': True,
        'actual_pure_ABI': {'result': pin(pure_path.read_bytes()), 'process': pin(process_path.read_bytes()), 'cases': 8},
        'new_N7_stage_model_native_codec_or_target_calls': 0,
    }
    put(ROOT / 'REVISION.json', enc(revision))
    static = {'schema': 'ndu.modal4.n7.static-source.v2r1', 'source_manifest': new_mf,
        'executor_manifest': executor_mf, 'source_members': len(files), 'executor_members': len(old_exec),
        'python_AST_and_compile_only': python, 'templates': templates,
        'all174_other_source_members_unchanged': len(unchanged) == 174,
        'candidate_imports_or_calls_by_source_preparation': 0, 'new_data_reads': 0,
        'normal_STARTs': 0, 'AST_not_scientific_qualification': True,
        'pure8_is_representation_contract_only': True}
    static_pin = put(ROOT / 'STATIC_SOURCE_REPORT.json', enc(static))
    for name, expected in old_files.items():
        if pin((OLD / 'frozen_source' / name).read_bytes()) != expected:
            raise ValueError('Original V2 must remain unchanged')
    hand = {'schema': 'ndu.modal4.n7.revision-source-handoff.v2r1',
        'status': 'SOURCE_FROZEN_PURE8_PASS_DELTA_PEER_PENDING', 'root': str(ROOT),
        'source_manifest': {'path': str(ROOT / 'frozen_source/SOURCE_MANIFEST.json'), **new_mf},
        'executor_manifest': {'path': str(ROOT / 'execution/EXECUTOR_MANIFEST.json'), **executor_mf},
        'static_report': {'path': str(ROOT / 'STATIC_SOURCE_REPORT.json'), **static_pin},
        'source_members': len(files), 'executor_members': len(old_exec), 'AST_compile_only': len(python),
        'changed_runtime_logic': ['source/n7_score.py: project raw fee record before digest'],
        'metadata_only_changed_source': ['source/n7_contract.py', 'PLAN.json'],
        'old174_source_and_all3_executor_original_bytes': True, 'fee_policy_or_count_resource_changes': False,
        'old_V2_preserved_and_HOLD': True,
        'actual_declared_matrix': old_hand['actual_declared_matrix'],
        'actual_frozen_four_arms': old_hand['actual_frozen_four_arms'],
        'actual_model_freeze_identity': old_hand['actual_model_freeze_identity'],
        'unchanged_dependencies': old_hand['unchanged_dependencies'],
        'actual_pure_ABI_cases': 8, 'actual_pure_ABI_passed': True,
        'actual_full_N7_success_claim': False, 'new_scientific_STARTs': 0,
        'pending_actual_gates': old_hand['pending_actual_gates'],
        'root_owns_all_publication_and_actual_STARTs': True,
    }
    put(ROOT / 'SOURCE_HANDOFF.json', enc(hand))
    print(json.dumps({'source': new_mf, 'executor': executor_mf, 'AST': len(python),
        'changed': [r['name'] for r in changed], 'unchanged': len(unchanged), 'science_STARTs': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
