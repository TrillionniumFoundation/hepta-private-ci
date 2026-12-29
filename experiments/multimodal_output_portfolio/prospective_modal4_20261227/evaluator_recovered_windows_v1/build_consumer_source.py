"""Create-only source/metadata assembly, with AST parsing but no candidate imports."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
OLD = BASE / 'root_n7_cpu_port_v1/candidate_v2'
ACTUAL = BASE / 'root_n7_select_actual_v1/actual_recovery'
NEW = HERE / 'consumer_source'
RECOVERY_SHA = 'ce2abc2d1b6a965cf6029eb82c3f794351eb5fc0beca927f2de7a55e98dd3dcf'
ORIGINAL_SHA = 'd7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError('Full create-only source readback')


def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError('One exact source edit: ' + before[:120])
    return text.replace(before, after, 1)


def tool(raw):
    value = json.loads(raw)
    if 'content' in value:
        if value.get('isError'):
            raise ValueError('Actual normal tool error')
        value = value.get('structuredContent') or json.loads(value['content'][0]['text'])
    return value


def main():
    old_raw = (OLD / 'frozen_source/SOURCE_MANIFEST.json').read_bytes()
    if pin(old_raw)['sha256'] != ORIGINAL_SHA:
        raise ValueError('Original complete CPU N7 source')
    old = json.loads(old_raw)['files']
    mf_raw = (ACTUAL / 'SOURCE_MANIFEST.json').read_bytes()
    if pin(mf_raw)['sha256'] != RECOVERY_SHA:
        raise ValueError('Actual recovery29 manifest')
    mf = json.loads(mf_raw)['files']
    lineage_raw = (ACTUAL / 'metadata/RECOVERY_LINEAGE.json').read_bytes()
    lineage = json.loads(lineage_raw)
    report = json.loads((HERE / 'METADATA_REVIEW.json').read_bytes())
    plan_raw = (BASE / 'root_n7_public_plan_actual_v1/originals/PREPARATION_PLAN.json').read_bytes()
    supplemental = {'metadata/window_recovery/PREPARATION_PLAN.original.json': plan_raw}
    normals = {}
    for phase in [*(('window_%02d' % i) for i in range(7)), 'collect', 'select', 'head', 'preflight']:
        if phase in ('select', 'head'):
            original = BASE / 'root_n7_select_actual_v1/discovered_actual/root_continuation_93254713_v1' / phase
            expected = lineage['original_selection' if phase == 'select' else 'original_head']
        elif phase == 'preflight':
            original = BASE / 'repo_audit_n7_window_recovery_v3/evidence/concurrent_component/actual'
            expected = lineage['preflight']
        else:
            original = ACTUAL / 'normals' / phase
            expected = report['normal_jobs'][phase]
        records = {}
        for key in ('request', 'start', 'status', 'logs'):
            raw = (original / ('NORMAL_' + key.upper() + '.json')).read_bytes()
            expected_pin = expected['normal_originals'][key] if 'normal_originals' in expected else expected['originals'][key]
            if pin(raw) != {k: expected_pin[k] for k in ('bytes', 'sha256')}:
                raise ValueError('Exact normal source original: ' + phase + ':' + key)
            name = 'metadata/window_recovery/normal/' + phase + '/' + key + '.original.json'
            supplemental[name] = raw
            records[key] = {'name': name, **pin(raw)}
        request = json.loads(supplemental[records['request']['name']])
        normals[phase] = {'job_id': expected['job_id'], 'normal_key': expected['normal_key'],
                          'request': request, 'records': records}
    phases = {}
    for phase, value in report['normal_jobs'].items():
        raw = (ACTUAL / ('first_' + phase + '.RECEIPT.json')).read_bytes()
        receipt = json.loads(raw)
        name = 'metadata/window_recovery/receipts/' + phase + '.original.json'
        supplemental[name] = raw
        phases[phase] = {'phase': receipt['phase'], 'ordinal': receipt['ordinal'],
                         'root': value['root'], 'job_id': value['job_id'], 'normal_key': value['normal_key'],
                         'receipt': {'name': name, **pin(raw)}, 'archive': receipt['archive']['archive_record'],
                         'result': receipt['archive']['members']['RESULT.json']}
    policy = {'schema': 'ndu.modal4.n7.actual-window-recovery-acceptance.v1',
              'original_source_sha256': lineage['original_source_manifest_sha256'],
              'recovery_source_sha256': RECOVERY_SHA, 'execution_source_reference': 'sha256:' + RECOVERY_SHA,
              'plan': {'name': 'metadata/window_recovery/PREPARATION_PLAN.original.json', **pin(plan_raw)},
              'lineage': pin(lineage_raw), 'normals': normals, 'phases': phases,
              'CPU28_success_claimed': False, 'new_select_HEAD_or_window_authorized': False,
              'existing_failed_CPU28_not_erased': True}
    supplemental['WINDOW_RECOVERY_ACCEPTANCE.json'] = encode(policy)
    supplemental['source/n7_recovered_windows.py'] = (HERE / 'n7_recovered_windows.py').read_bytes()
    for name, expected in mf.items():
        raw = (ACTUAL / name).read_bytes()
        if pin(raw) != expected:
            raise ValueError('Recovery29 exact source: ' + name)
        supplemental['dependencies/window_recovery/' + name] = raw
    supplemental['dependencies/window_recovery/SOURCE_MANIFEST.json'] = mf_raw
    new_root = '/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-recovered-windows-v1'
    members = {}
    changed = []
    patch = []
    for name, expected in old.items():
        before = (OLD / 'frozen_source' / name).read_bytes()
        if pin(before) != expected:
            raise ValueError('Original N7 member: ' + name)
        raw = before
        if name == 'source/n7_contract.py':
            text = before.decode().replace('ndu.modal4.prospective-evaluator.cpu.v1',
                                          'ndu.modal4.prospective-evaluator.cpu-recovered-windows.v1')
            text = text.replace('ndu-modal4-prospective-evaluator-29c21622-cpu-v1', new_root.split('/')[-1])
            text = text.replace('-first-29c21622-cpu-v1', '-first-29c21622-cpu-recovered-windows-v1')
            text = replace(text, 'BRIDGE_SOURCE=', 'WINDOW_RECOVERY_SOURCE=' + repr(RECOVERY_SHA) + '\nBRIDGE_SOURCE=')
            raw = text.encode()
        elif name == 'PLAN.json':
            value = json.loads(before)
            value['root'] = new_root
            for stage in value['stages'].values():
                stage['normal_key'] = stage['normal_key'].replace('-first-29c21622-cpu-v1',
                                                                 '-first-29c21622-cpu-recovered-windows-v1')
            raw = encode(value)
        elif name == 'DEPENDENCIES_PINNED.json':
            value = json.loads(before)
            value['dependencies']['WINDOW_RUNTIME_RECOVERY'] = {
                'prefix': 'dependencies/window_recovery', 'source_manifest_sha256': RECOVERY_SHA,
                'members': len(mf), 'original_plan_and_selection_producer_manifest': lineage['original_source_manifest_sha256'],
                'actual_execution_source_reference': 'sha256:' + RECOVERY_SHA,
                'pre_execution_Git_commit_claimed': False}
            raw = encode(value)
        elif name == 'source/n7_upstream.py':
            text = before.decode()
            text = replace(text, 'from n7_contract import WINDOW_SOURCE',
                           'from n7_contract import WINDOW_SOURCE,WINDOW_RECOVERY_SOURCE\n'
                           'from n7_recovered_windows import source_admission,collected_admission')
            text = replace(text, 'def window_collect(binding,freeze,*,dependency_root):',
                           'def window_collect(binding,freeze,*,source_root,preparation_plan):')
            text = replace(text, "original=Path(binding['original_root']);local=Path(binding['staged_root'])",
                           "original=Path(binding['original_root']);local=Path(binding['staged_root'])\n"
                           "    recovery_context=source_admission(source_root,preparation_plan)")
            text = replace(text, "argument(args,'--source-manifest')!=WINDOW_SOURCE",
                           "argument(args,'--source-manifest')!=WINDOW_RECOVERY_SOURCE")
            text = replace(text, "receipt['source_manifest_sha256']!=WINDOW_SOURCE",
                           "receipt['source_manifest_sha256']!=WINDOW_RECOVERY_SOURCE")
            text = replace(text, 'files=source(dependency_root,WINDOW_SOURCE)', "files=recovery_context['files']")
            text = replace(text, "after!={'source_manifest_sha256':WINDOW_SOURCE,'files':files,'unchanged':True}",
                           "after!={'source_manifest_sha256':WINDOW_RECOVERY_SOURCE,'files':files,'unchanged':True}")
            text = replace(text, "    return public,gpu,{'normal':proof", 
                           "    amendment=collected_admission(recovery_context,binding,proof,receipt,result,after,public,local_root=local)\n"
                           "    return public,gpu,{'normal':proof")
            text = replace(text, "'selection':result['selection'],'source_after':after}",
                           "'selection':result['selection'],'source_after':after,'producer_source_amendment':amendment}")
            text = replace(text, "public,gpu,window=window_collect(binding['window_collect'],freeze,\n"
                                  "        dependency_root=Path(source_root)/'dependencies/window')",
                           "public,gpu,window=window_collect(binding['window_collect'],freeze,\n"
                           "        source_root=source_root,preparation_plan=plan)")
            text = replace(text, "'operator_window_and_historical_CSV_exposure_not_erased':True}",
                           "'operator_window_and_historical_CSV_exposure_not_erased':True,\n"
                           "        'window_producer_source_amendment':window['producer_source_amendment']}")
            raw = text.encode()
        if raw != before:
            changed.append({'name': name, 'before': pin(before), 'after': pin(raw)})
            patch.extend(difflib.unified_diff(before.decode().splitlines(True), raw.decode().splitlines(True),
                         fromfile='original_cpu_v1/' + name, tofile='actual_window_amended/' + name))
        put(NEW / 'frozen_source' / name, raw)
        members[name] = pin(raw)
    for name, raw in supplemental.items():
        if name in members:
            raise ValueError('No original source overlay collision')
        put(NEW / 'frozen_source' / name, raw)
        members[name] = pin(raw)
    if not len(members) <= 256:
        raise ValueError('Inherited finite source-manifest bound')
    ast_names = []
    for name in members:
        if name.endswith('.py'):
            ast.parse((NEW / 'frozen_source' / name).read_bytes(), filename=name)
            ast_names.append(name)
    final_raw = encode({'schema': json.loads(old_raw)['schema'], 'files': members})
    put(NEW / 'frozen_source/SOURCE_MANIFEST.json', final_raw)
    executor_raw = (OLD / 'execution/EXECUTOR_MANIFEST.json').read_bytes()
    for name, expected in json.loads(executor_raw)['files'].items():
        raw = (OLD / 'execution' / name).read_bytes()
        if pin(raw) != expected:
            raise ValueError('Original executor member')
        if name.endswith('.py'):
            ast.parse(raw, filename='execution/' + name)
        put(NEW / 'execution' / name, raw)
    put(NEW / 'execution/EXECUTOR_MANIFEST.json', executor_raw)
    put(HERE / 'N7_MINIMAL_RECOVERY.patch', ''.join(patch).encode())
    review = {'schema': 'repo-audit.n7-actual-window-source-amendment.v1',
              'source_manifest': pin(final_raw), 'original_source_manifest': pin(old_raw),
              'executor_manifest': pin(executor_raw), 'members': len(members),
              'original_members_byte_identical': len(old) - len(changed), 'changed_originals': changed,
              'new_members': sorted(set(members) - set(old)), 'python_AST_only': ast_names,
              'candidate_imports_or_invocations': 0, 'new_model_codec_target_calls': 0,
              'old_plan_source_pin_preserved': True, 'actual_window_source_truthfully_ce2': True,
              'same_frozen_CPU_lock_still_required': True, 'CPU28_failed_before_child_not_relabelled': True,
              'new_G_R_T_S_execution_authority': False}
    put(HERE / 'CONSUMER_SOURCE_STATIC.json', encode(review))
    print(json.dumps({'source_manifest': pin(final_raw), 'executor_manifest': pin(executor_raw),
                      'source_members': len(members), 'AST': len(ast_names),
                      'original_members_unchanged': len(old) - len(changed),
                      'changed': [row['name'] for row in changed]}, sort_keys=True))


if __name__ == '__main__':
    main()
