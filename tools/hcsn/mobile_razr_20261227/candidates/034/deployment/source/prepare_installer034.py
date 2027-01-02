#!/usr/bin/env python3
"""Freeze a 032-to-034 installer from the actual successful final032 source.

Only a completed recovery's reviewed verifier and archive pins are accepted.
This generator writes source/binding files and makes no phone calls.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'parent032/install_hcsn_candidate032_functional_final_r1.py'
SOURCE_SHA = 'f5ea3883fab99682aff41142d0a3c1abced6d2836df95eed49ee2df42b4c2d63'
TASK = Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
RELEASE = TASK / 'release568766034-r1'
SCOPE = 'FUNCTIONAL_SELECTED_HISTORY_SCOPE_AND_HIA_OWNER'
PARENT_BINDING = {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/INSTALL-BINDING.json', 'bytes': 12653, 'sha256': '30ae175c2d23526e17a5177bb4cbc80106b1e7df0d65f886ee310da97b6c19fd'}
PARENT_RESULT = {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/install-functional032-r1/RESULT.json', 'bytes': 207423, 'sha256': 'acafe974f91587f92654cf65a064f5d01cb861e15692cfcfd6e5608bb98a5293'}
GATE = {'path': str(TASK / 'source-gate-r1/controller_factory_functional_gate034.py'), 'bytes': 12979, 'sha256': '89e7bb9be0540c42108ca95d568f393a6157d92e99e14a0b3a5961a37235a1c6'}
SIGNED_APK_SHA = 'd44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f'
OLD_APK_SHA = '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'

RECOVERY_FUNCTION = '''def require_current_release(binding,identity):
 # Only the independently verified final archive resolves the original032 owner.
 need(metadata_pin(binding['recovery_verifier'])==RECOVERY_VERIFIER
      and metadata_pin(binding['original_owner_recovery'])==RECOVERY_PROOF,
      'FROZEN_ACTUAL_CALCULATOR032_RECOVERY_REFERENCES_REQUIRED')
 original_source=pinned(RECOVERY_VERIFIER);original_proof=pinned(RECOVERY_PROOF)
 recovered=decode(original_proof)
 api=module(RECOVERY_VERIFIER,'hepta032_actual_calculator_continuation_verifier')
 need(api.SCHEMA==RECOVERY_SCHEMA and str(api.ROOT/'archive-RESULT.json')==RECOVERY_PROOF['path'],
      'ONLY_FINAL_ORIGINAL_CALCULATOR032_ARCHIVE_PROOF')
 import contextlib,io
 capture=io.StringIO()
 with contextlib.redirect_stdout(capture):verified_code=api.verify()
 need(type(verified_code)is int and verified_code==0,'ACTUAL_ORIGINAL_CALCULATOR032_VERIFICATION')
 verified=decode(capture.getvalue().encode('utf-8'))
 need(type(verified)is dict and verified.get('schema')==RECOVERY_SCHEMA+'.verification'
      and verified.get('passed')is True and verified.get('cleanup_known')is True
      and verified.get('old_failure_preserved')is True and verified.get('result')==RECOVERY_PROOF
      and type(verified.get('phone_calls'))is int and verified['phone_calls']==0
      and type(verified.get('physical_inputs'))is int and verified['physical_inputs']==0,
      'COMPLETE_PURE_HOST_RECOVERY_VERIFICATION')
 expected={'hardware_serial':HARDWARE_SERIAL,'phone_boot':identity['boot_id'],
      'apk_sha256':OLD_APK_SHA,'task_id':'d67be830b9f74c21b53f85d96575b074',
      'generation':'a267aa8b-6379-4a5f-a24a-a63fdb6e71cd',
      'once_id':'24409aac7e32bf053600e2f3b9d66246fbda6eaaee865c3ec1ef3c25273955fb',
      'old_owner_pid':16344,'old_owner_start_ticks':95352323,'inner_display_id':1059}
 need(identity['serial']==HARDWARE_SERIAL and identity['boot_id']==EXPECTED_BOOT
      and recovered.get('schema')==RECOVERY_SCHEMA+'.archive' and recovered.get('passed')is True
      and all(type(recovered.get(k))is type(v)and recovered[k]==v for k,v in expected.items()),
      'EXACT_ORIGINAL_OWNER_HARDWARE_BOOT_PRODUCT_AND_SCOPE')
 need(all(recovered.get(k)is True for k in('resources_released','journal_retired','cleanup_known'))
      and all(recovered.get(k)is False for k in('session_state_written','old_failures_rewritten','npu_latch_touched','business_goal_verified','automatic_retry'))
      and all(type(recovered.get(k))is int and recovered[k]==0 for k in('UI_inputs','cleanup_requests_dispatched','wrapper_signals','phone_app_launches')),
      'ACTUAL_RELEASE_AND_ARCHIVE_WITHOUT_REWRITTEN_HISTORY')
 need(recovered.get('source')==RECOVERY_VERIFIER and pinned(RECOVERY_VERIFIER)==original_source
      and pinned(RECOVERY_PROOF)==original_proof,'RECOVERY_SOURCE_AND_PROOF_UNCHANGED')
 return {'schema':'hepta.034.original-calculator032-recovery-handoff.v1','passed':True,
      'verifier_source':RECOVERY_VERIFIER,'actual_archive_result':RECOVERY_PROOF,'verified_original_recovery':verified,
      'current_phone_idle_verified':False,'fresh_installer_idle_and_accessibility_guards_required':True,
      'old_failed_normal_cleanup_rewritten':False,'phone_operations':0}
'''


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def pin_metadata(value):
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'}, 'closed recovery pin')
    need(type(value['path']) is str and Path(value['path']).is_absolute()
         and type(value['bytes']) is int and value['bytes'] > 0
         and type(value['sha256']) is str and len(value['sha256']) == 64
         and all(x in '0123456789abcdef' for x in value['sha256']), 'complete recovery pin')
    return value


def replace_assignment(source, name, expression):
    nodes = [n for n in ast.parse(source).body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    need(len(nodes) == 1, 'one assignment required: ' + name)
    node = nodes[0]
    lines = source.splitlines(keepends=True)
    lines[node.lineno-1:node.end_lineno] = [name + '=' + expression + '\n']
    return ''.join(lines)


def replace_function(source, name, replacement):
    nodes = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name]
    need(len(nodes) == 1, 'one function required: ' + name)
    node = nodes[0]
    lines = source.splitlines(keepends=True)
    lines[node.lineno-1:node.end_lineno] = [replacement]
    return ''.join(lines)


def functions(source):
    result = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef):
            result[node.name] = ast.dump(node, include_attributes=False)
        elif isinstance(node, ast.ClassDef):
            for method in node.body:
                if isinstance(method, ast.FunctionDef):
                    result[node.name + '.' + method.name] = ast.dump(method, include_attributes=False)
    return result


def generate(recovery):
    need(type(recovery) is dict and set(recovery) == {'schema', 'verifier', 'archive'}, 'closed recovery handoff')
    need(recovery['schema'] == 'hepta.calculator032.dormant-and-journal-continuation.v4', 'actual recovery interface')
    verifier = pin_metadata(recovery['verifier'])
    archive = pin_metadata(recovery['archive'])
    need(archive['path'].endswith('/archive-RESULT.json'), 'final archive file required')
    original = SOURCE.read_bytes()
    need(len(original) == 44441 and hashlib.sha256(original).hexdigest() == SOURCE_SHA, 'actual final032 source')
    text = original.decode('utf-8')
    for before, after in (
        ('568766032', '568766034'), ('568766030', '568766032'),
        ('hepta.032.', 'hepta.034.'), ('hepta.hcsn032.', 'hepta.hcsn034.'),
        ('ordinary-package-upgrade032', 'ordinary-package-upgrade034'),
        ('ordinary-package-upgrade030', 'ordinary-package-upgrade032'),
        ('ordinary032', 'ordinary034'), ('actual032', 'actual034'),
        ('actual030', 'actual032'), ('functional032', 'functional034'),
        ('hepta032_', 'hepta034_'), ('SIGNED032_SHA', 'SIGNED034_SHA'),
        ('historical_installed030_verified', 'historical_installed032_verified'),
        ('main028_class_preserved', 'main_original_methods_preserved'),
        ('hepta.034.functional-readonly-lifecycle-build.v1', 'hepta.034.functional-selected-history-scope-build.v1'),
        ('parent[\'installer\'][\'bytes\']==44105', 'parent[\'installer\'][\'bytes\']==44441'),
        ('binding[\'signed_apk\'][\'bytes\']==110232224', 'binding[\'signed_apk\'][\'bytes\']==110240416'),
        ('verify_actual032', 'verify_actual034'),
        ('same-key functional HCSN 030 to 032', 'same-key functional HCSN 032 to 034'),
        ('# Actual030 ->032 lineage;', '# Actual032 ->034 lineage;'),
        ('# Recovery proof is deliberately unset until the original Calculator owner is independently resolved.\n',
         '# Final original032 recovery pins are frozen by this source generator.\n'),
        ('fixed actual029 binding required', 'fixed actual032 binding required'),
    ):
        text = text.replace(before, after)
    assignments = {
        'TASK': 'Path(' + repr(str(TASK)) + ')',
        'RELEASE': "TASK/'release568766034-r1'",
        'OLD_APK_SHA': repr(OLD_APK_SHA),
        'PARENT_INSTALL_BINDING': repr(PARENT_BINDING),
        'PARENT_INSTALL_RESULT': repr(PARENT_RESULT),
        'PARENT_INSTALLER_SHA': repr(SOURCE_SHA),
        'SIGNED034_SHA': repr(SIGNED_APK_SHA),
        'FUNCTIONAL_SCOPE': repr(SCOPE),
        'FUNCTIONAL_GATE': repr(GATE),
        'RECOVERY_VERIFIER': repr(verifier),
        'RECOVERY_PROOF': repr(archive),
    }
    for name, expression in assignments.items():
        text = replace_assignment(text, name, expression)
    text = replace_function(text, 'require_current_release', RECOVERY_FUNCTION)
    text = text.replace('\n\ndef require_gpu_runtime(raw):', '\n\nRECOVERY_SCHEMA=' + repr(recovery['schema']) + '\n\ndef require_gpu_runtime(raw):')
    before, after = functions(original.decode()), functions(text)
    need(set(before) == set(after), 'original function inventory')
    expected_changes = {'Runner.run', 'require_parent_install', 'require_upgrade_metadata',
                        'require_current_release', 'configure_upgrade', 'validate'}
    changed = {name for name in before if before[name] != after[name]}
    need(changed == expected_changes, 'exact six adaptation functions: ' + repr(sorted(changed)))
    need('from __future__' not in text and 'RECOVERY_VERIFIER=None' not in text
         and 'RECOVERY_PROOF=None' not in text and 'PROOF_PENDING' not in text, 'concrete final recovery only')
    compile(text, 'install_hcsn_candidate034_functional_final_r1.py', 'exec')
    return text, {'schema': 'hepta.034.final-installer-source-delta.v1', 'passed': True,
                  'actual_parent_source_sha256': SOURCE_SHA, 'changed_functions': sorted(changed),
                  'unchanged_functions': sorted(set(before)-changed),
                  'recovery_binding': recovery, 'phone_operations': 0, 'installed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recovery', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    need(not args.out.exists() and args.out.parent.is_dir(), 'fresh installer output directory')
    source, audit = generate(json.loads(args.recovery.read_text()))
    args.out.mkdir()
    file = args.out / 'install_hcsn_candidate034_functional_final_r1.py'
    file.write_text(source)
    audit['candidate_source'] = {'path': str(TASK / 'installer-final-r1' / file.name),
                               'bytes': file.stat().st_size,
                               'sha256': hashlib.sha256(file.read_bytes()).hexdigest()}
    (args.out / 'SOURCE-DELTA.json').write_text(json.dumps(audit, indent=2, sort_keys=True) + '\n')
    print(json.dumps(audit))
    return 0


if __name__ == '__main__':
    sys.exit(main())
