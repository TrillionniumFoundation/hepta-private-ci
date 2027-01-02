"""Exact composition of the independently qualified scope033 and HIA R5 donors.

The original actual032 and scope033 validators remain byte-identical. No phone
operations, activation, key access or model changes occur in this module.
"""
import copy
import hashlib
import json
import struct
import types
from pathlib import Path

TASK = Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
PARENT033_CONTRACT = TASK / 'parent033/source-r1/product033_contract.py'
PARENT033_CONTRACT_SHA = 'fc5b910a315bc4d06eb65940f9a94a5390eda0dc5865b0e577ded9870d84a248'
raw = PARENT033_CONTRACT.read_bytes()
if hashlib.sha256(raw).hexdigest() != PARENT033_CONTRACT_SHA:
    raise RuntimeError('unchanged reviewed033 input validator required')
original = types.ModuleType('original033_input_contract')
original.__file__ = str(PARENT033_CONTRACT)
exec(compile(raw, str(PARENT033_CONTRACT), 'exec'), original.__dict__)
for name in ('need', 'sha', 'ref', 'load_module', 'ROOT', 'PARENT', 'UI', 'FIX',
             'MAIN', 'MAIN_SHA', 'OWNER', 'ADDED_METHOD', 'REPLACEMENTS', 'CERT',
             'BUILDER027', 'BUILDER027_SHA', 'BUILD032', 'SIGNED032',
             'normalize_manifest_tree'):
    globals()[name] = getattr(original, name)

VERSION = 568766034
VERSION_NAME = '0.568766034.0-hcsn-local-bg'
SCOPE = 'FUNCTIONAL_SELECTED_HISTORY_SCOPE_AND_HIA_OWNER'
SCOPE_TARGETS = set(original.TARGETS)
TARGETS = SCOPE_TARGETS | {MAIN}
P = 'org/trillionnium/hepta/local/'
ADDED = {P + n + '.class' for n in (
    'HiaScalarInterpreter', 'HiaScalarInterpreter$Program', 'HiaScalarInterpreter$Result',
    'HiaScalarInterpreter$1', 'HiaCompiledScalar', 'HiaRequestIndexPolicy',
    'HiaRuntimeTaskAdmission', 'HiaRuntimeTaskAdmission$Snapshot',
    'HiaRuntimeTaskAdmission$Prepared', 'HiaRuntimeTaskAdmission$1',
    'HiaManualOwnerAdmission')}
EXPECTED_METHODS = {**original.EXPECTED_METHODS,
    MAIN[:-6]: ['beginGeneralTask(Ljava/lang/String;Ljava/lang/String;)Z']}
HIA_ROOT = Path('/home/qq/hepta-razr-d1b5e200-r8-hia-singleton-build-r3')
HIA_RESULT = {'path': str(HIA_ROOT / 'RESULT.json'), 'bytes': 32049,
    'sha256': '8d0c285ab5584acee41349581e18e61b6836fc20f6b238c6afd5154e386c3abb'}
HIA_JAR = {'path': str(HIA_ROOT / 'hepta-032-hia-singleton-r5-candidate.jar'),
    'bytes': 8383278, 'sha256': '489f7a44c68f66a8599c8955a5ceaa1a2dd5be642d032ad1ef97eede86a5bdd7'}
HIA_MAIN_SHA = 'b60e527e6876fe1d192c9292aee08acb0b1653e12649743ea86b94991c01057b'
HIA_MANIFEST = {'path': str(HIA_ROOT / 'source-snapshot/SOURCE-MANIFEST.json'),
    'bytes': 2456, 'sha256': 'c20b1ce1958bf2e0901711200bd649911384f36089a1dfb01768a439e84d7e87'}
HIA_AUDITOR = {'path': str(HIA_ROOT / 'source-snapshot/tools/audit_hia_owner_class.py'),
    'bytes': 10525, 'sha256': '1625239c1df78f8253b6f218861ffaed75bfe46abf6145a507baba47ac3d472d'}

def compose_entries(parent, scope, hia):
    """Reject any change outside the two independently pinned disjoint deltas."""
    need(set(scope) == SCOPE_TARGETS, 'scope donor exact single class')
    need(set(hia) == set(parent) | ADDED and not (set(parent) & ADDED), 'HIA exact eleven additions')
    need({n for n in parent if parent[n] != hia[n]} == {MAIN}, 'HIA changes only MainActivity')
    need(sha(hia[MAIN]) == HIA_MAIN_SHA, 'HIA candidate MainActivity identity')
    need(sha(parent[MAIN]) == MAIN_SHA and len(parent) == 2839, 'actual032 parent identity')
    need(all(hia[n][:4] == b'\xca\xfe\xba\xbe' and struct.unpack('>H', hia[n][6:8])[0] == 52
             for n in ADDED), 'all eleven HIA classes target Java8')
    overlay = {**scope, MAIN: hia[MAIN], **{n: hia[n] for n in ADDED}}
    combined = {**parent, **overlay}
    need(set(combined) == set(parent) | ADDED and len(combined) == 2850, 'combined class inventory')
    need({n for n in parent if parent[n] != combined[n]} == TARGETS, 'combined exact two replacements')
    need(sum(combined[n] == parent[n] for n in parent) == 2837, 'combined unchanged entry count')
    return overlay

def preflight(p, inputs):
    inputs.check(p.file_id(Path(__file__).resolve()))
    inputs.read({'path': str(PARENT033_CONTRACT), 'bytes': 13555, 'sha256': PARENT033_CONTRACT_SHA})
    f = original.preflight(p, inputs)
    result = p.parse(inputs.read(HIA_RESULT))
    need(result['schema'] == 'hepta.hia.owner.actual032.host-build.v1' and result['passed'] is True
         and result['actual032_adapter_compiled'] is True and result['actual_main_activity_patched'] is True
         and result['added_classes'] == 11 and result['unchanged_original_jar_entries'] == 2838
         and result['original_automatic_start_preserved'] is True
         and result['singleton_owner_budget_selection_unchanged'] is True
         and result['phone_calls'] == 0 and result['installed'] is False
         and result['apk_built'] is False and result['android_execution'] is False,
         'successful actual032 HIA qualification required')
    need(ref(result['candidate_jar']) == HIA_JAR
         and ref(result['baseline_input']) == ref(f['parent']['compiled_jar'])
         and result['original_main_sha256'] == MAIN_SHA
         and result['patched_main']['sha256'] == HIA_MAIN_SHA
         and result['source_manifest_sha256'] == HIA_MANIFEST['sha256'], 'same exact parent and HIA sources')
    need(len(result['commands']) == 17
         and all(c['exit_code'] == 0 and c['timed_out'] is False for c in result['commands']),
         'all seventeen original HIA commands completed')
    for command in result['commands']:
        for stream in ('stdout', 'stderr'):
            inputs.check(command[stream])
    for key in ('android_input', 'baseline_input', 'java_executable', 'patched_main', 'independent_method_audit_file'):
        inputs.check(result[key])
    audit = p.parse(inputs.read(result['independent_method_audit_file']))
    need(audit == result['independent_method_audit'] and audit['passed'] is True
         and audit['other_method_info_bytes_preserved'] == 292
         and audit['original_instructions_preserved'] == 250
         and audit['automatic_path_original_instructions_preserved'] is True
         and audit['fields_and_class_metadata_preserved'] is True, 'independent HIA reverse-transform audit')
    manifest = p.parse(inputs.read(HIA_MANIFEST))
    need(manifest['schema'] == 'hepta.hia.owner.host.source-manifest.v1', 'HIA source manifest schema')
    sources = []
    names = set()
    for item in manifest['files']:
        name = Path(item['path'])
        need(not name.is_absolute() and '..' not in name.parts and str(name) not in names, 'HIA source relative identity')
        names.add(str(name))
        pin = {**item, 'path': str(HIA_ROOT / 'source-snapshot' / name)}
        inputs.check(pin)
        sources.append(pin)
    need(len(sources) == 14, 'complete HIA source cohort')
    inputs.check(HIA_AUDITOR)
    hia = p.zip_items(inputs.read(HIA_JAR, 32 * 1024 * 1024))
    overlay = compose_entries(f['classes'], f['donor'], hia)
    need(all(sha(overlay.get(n, f['classes'][n])) == h for n, h in f['lineage032_pins'].items()),
         'all fifteen original032 lifecycle classes preserved')
    hia_delivery = {'result': HIA_RESULT, 'candidate_jar': HIA_JAR,
        'method_audit': ref(result['independent_method_audit_file']), 'source_manifest': HIA_MANIFEST,
        'sources': sources, 'main_sha256': HIA_MAIN_SHA, 'added_classes': sorted(ADDED),
        'fixed_argument': '0', 'singleton_original_owner': True,
        'phone_execution_qualified': False, 'arbitrary_hia_commands_claimed': False}
    f['donor'] = overlay
    f['hia_delivery'] = hia_delivery
    f['hia_method_audit'] = audit
    f['delivery'] = {**f['delivery'], 'schema': 'hepta.034.composed-scope-and-hia-donor.v1',
        'scope': SCOPE, 'scope033_contract': p.file_id(PARENT033_CONTRACT), 'hia': hia_delivery,
        'replaced_classes': sorted(TARGETS), 'added_classes': sorted(ADDED), 'unchanged_original_entries': 2837}
    f['manifest'] = f['manifest'].replace(b'android:versionCode="568766033"', b'android:versionCode="568766034"')
    f['manifest'] = f['manifest'].replace(b'android:versionName="0.568766033.0-hcsn-local-bg"', b'android:versionName="0.568766034.0-hcsn-local-bg"')
    return f
