#!/usr/bin/env python3
"""HOST-only functional032 source factory. Never signs, installs or contacts a phone."""
import argparse,ast,copy,difflib,hashlib,json,os,re,stat,sys,types
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
FROZEN_ROOT=Path('/home/qq/hepta-razr-d1b5e200-controller030-r1/source-r1')
PARENT030={'bytes': 110211744, 'sha256': 'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'}
BUILD_PARENT031={'bytes': 110215840, 'sha256': 'bfae992185e38318809f70cf5a29f9c5eefe6339e4ca6df7c204858a8da7f6da'}
SCHEMA='hepta.032-functional-controller-source-factory.v1'
INPUT_SCHEMA='hepta.032-functional-controller-factory-input.v1'
PARENT_BINDING_SHA='40cc7e808c5d1ee5a56a2a5cf331450836fbb02cc68ced0eff86e91e29edc835'
ORIGINAL_CONTROLLER='/home/qq/hepta-razr-daf91a-20261231/release022/controller568766027-r1/runtime/controller'
DRIVER='ordinary_task_driver027_edit1gpu.py'
NEW_DRIVER='ordinary_task_driver032_functional.py'
RENAMES={'ordinary_activation_consumer027.py':'ordinary_activation_consumer032_functional.py',
 'ordinary_start_refusal027_edit1gpu.py':'ordinary_start_refusal032_functional.py',
 'edit1gpu027_scope.py':'edit1gpu032_functional_scope.py',
 'htp316_controller_support.py':'htp316_controller_support032_functional.py'}
REQUEST_KEYS={'build_result','sign_result','signing_input','signed_apk'}
INPUT_KEYS={'schema','variant','actual032','original_controller_dir','out'}
SOURCE_INDEX_SHA = '3a2e3c3f9532207103964720353c8ba471b95b33435dacc9b41f8c688915c876'
GATE_PIN = {'bytes': 15299, 'sha256': '48a64aebf3768298248e8fde05254e859ce2444165345348894a77183889c2b2'}
SIGNED032 = {'bytes': 110232224, 'sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}
PARENT028 = {'bytes': 110207648, 'sha256': 'dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'}
PARENT029 = {'bytes': 110207648, 'sha256': '6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4'}
FUNCTIONAL_SCOPE_EXPECTED = {'added_class_entries': 9, 'added_classes': ['org/trillionnium/hepta/background/BackgroundDisplayBroker$ExplicitUnlaunchedProbe032.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$1.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$ApiEntry.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$Probe.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$Proof.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$State.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup.class', 'org/trillionnium/hepta/background/RetainedProfileCleanupAttempt$ExplicitUnlaunchedWork032.class', 'org/trillionnium/hepta/local/ExplicitReadOnlyErrorEvidence.class'], 'added_methods': 28, 'added_payload_entries': 0, 'business_phone_qualified': False, 'changed_class_entries': 6, 'changed_classes': ['org/trillionnium/hepta/background/BackgroundDisplayBroker.class', 'org/trillionnium/hepta/background/ProfileDisplayCustody.class', 'org/trillionnium/hepta/background/RetainedProfileCleanupAttempt.class', 'org/trillionnium/hepta/local/ExplicitReadOnlyRecoveryClient.class', 'org/trillionnium/hepta/local/ExplicitReadOnlySession$Run.class', 'org/trillionnium/hepta/local/ExplicitReadOnlySession.class'], 'changed_payload_entries': ['AndroidManifest.xml', 'assets/hepta-build-identity.json', 'classes.dex'], 'compiled_manifest_only_version_changed': True, 'main028_class_preserved': True, 'main028_sha256': '685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16', 'model_weights_and_native_payloads_unchanged': True, 'modified_existing_methods': 11, 'new_class_method_count': 65, 'new_model_or_HIA_capability_claimed': False, 'old029_async_scope_preserved': True, 'old030_monitor_completion_preserved': True, 'old031_current_history_preserved': True, 'old_phone_owner_resolved': False, 'original_deadlines_and_watchdogs_preserved': True, 'phone_qualification_inherited_as_new_pass': False, 'prepared_input_overlay_count': 8, 'prepared_input_overlays_preserved': True, 'removed_class_entries': 0, 'removed_payload_entries': 0, 'scope': 'FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE', 'signed_unsigned_payloads_equal': True, 'strict_abi_or_accessor_exemptions': 0, 'unchanged_class_entries': 2824, 'unchanged_existing_methods': 367, 'unchanged_payload_entries': 51}

def need(ok, message):
    if not ok:
        raise ValueError('FUNCTIONAL032_FACTORY_' + message)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {'bytes': len(raw), 'sha256': sha(raw)}


def short(ref):
    return {key: ref[key] for key in ('bytes', 'sha256')}


def valid_ref(value):
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'}
         and type(value['path']) is str and Path(value['path']).is_absolute()
         and type(value['bytes']) is int and value['bytes'] > 0
         and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}', value['sha256']),
         'COMPLETE_POSITIVE_ACTUAL_REFERENCE_REQUIRED')
    return value


def read(path, maximum=8 * 1024 * 1024):
    path = Path(path)
    a = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(a.st_mode)
         and a.st_nlink == 1 and 0 <= a.st_size <= maximum, 'CANONICAL_BOUNDED_FILE')
    raw = path.read_bytes()
    b = path.lstat()
    need(all(getattr(a, key) == getattr(b, key) for key in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
         and len(raw) == a.st_size, 'INPUT_CHANGED_WHILE_READING')
    return raw


def module(raw, path, name):
    value = types.ModuleType(name)
    value.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), value.__dict__)
    return value


def literal(raw, name):
    matches = [n for n in ast.parse(raw).body if isinstance(n, ast.Assign)
               and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == name]
    need(len(matches) == 1, 'UNIQUE_CONSTANT_' + name)
    return ast.literal_eval(matches[0].value)


def replace_once(text, old, new):
    need(text.count(old) == 1, 'UNIQUE_REPLACEMENT_' + old[:80])
    return text.replace(old, new, 1)


def constant(text, name, value):
    matches = [n for n in ast.parse(text).body if isinstance(n, ast.Assign)
               and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == name]
    need(len(matches) == 1, 'UNIQUE_SOURCE_CONSTANT_' + name)
    return replace_once(text, ast.get_source_segment(text, matches[0]), name + ' = ' + repr(value))


def functions(raw):
    text = raw.decode() if type(raw) is bytes else raw
    lines = text.splitlines(True)
    result = {}
    def walk(nodes, prefix=''):
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                result[prefix + node.name] = ''.join(lines[node.lineno - 1:node.end_lineno])
            elif isinstance(node, ast.ClassDef):
                walk(node.body, prefix + node.name + '.')
    walk(ast.parse(text).body)
    return result


def source_bundle(variant):
    need(variant in ('cohort1','readygo1'),'REVIEWED_TRANSPORT_VARIANT')
    raw=read(FROZEN_ROOT/'SOURCE-INDEX.json')
    need(sha(raw)==SOURCE_INDEX_SHA,'FROZEN_SOURCE_INDEX')
    index=json.loads(raw)
    need(index['schema']=='hepta.functional030.controller-frozen-sources.v1','SOURCE_INDEX_SCHEMA')
    base={}
    for name,expected in index['variants'][variant].items():
        data=read(FROZEN_ROOT/'baselines'/variant/name)
        need(pin(data)==expected,'FROZEN_BASELINE_'+name)
        base[name]=data
    gate_path=Path('/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/source-gate-r1/controller_factory_functional_gate032.py')
    gate=read(gate_path)
    need(pin(gate)==GATE_PIN,'FROZEN_FUNCTIONAL032_GATE')
    return base,gate,gate_path

def closed_input(value):
    need(type(value) is dict and set(value)==INPUT_KEYS and value['schema']==INPUT_SCHEMA,'CLOSED_INPUT')
    need(value['variant'] in ('cohort1','readygo1'),'EXPLICIT_TRANSPORT_VARIANT')
    need(type(value['actual032']) is dict and set(value['actual032'])==REQUEST_KEYS,'FOUR_ACTUAL_REFS')
    for row in value['actual032'].values():valid_ref(row)
    need(short(value['actual032']['signed_apk'])==SIGNED032,'EXACT_SIGNED032_NOT_027_OR_028_OR_UNSIGNED')
    need(value['original_controller_dir']==ORIGINAL_CONTROLLER and type(value['out']) is str,'FIXED_ORIGINAL_DEPENDENCY_ROOT')
    return value

def require_proof(proof):
    need(type(proof) is dict and proof.get('schema')=='hepta.functional032.readonly-successor-proof.v1'
         and proof.get('passed') is True,'ACTUAL_FUNCTIONAL_PROOF_REQUIRED')
    need(proof['product']=={'package':'org.trillionnium.hepta.local','version_code':568766032,
         'version_name':'0.568766032.0-hcsn-local-bg','apk':SIGNED032},'ACTUAL_SIGNED032_PRODUCT')
    need(proof['functional_scope']==FUNCTIONAL_SCOPE_EXPECTED,'EXACT_FUNCTIONAL_SCOPE_NOT_UI_ONLY')
    need(short(proof['verification_source'])==GATE_PIN,'ACTUAL_FUNCTIONAL_GATE_SOURCE')
    refs=proof['actual_refs']
    need(REQUEST_KEYS <= set(refs),'ACTUAL_REFERENCE_JOIN')
    for row in refs.values():valid_ref(row)
    need(short(refs['signed_apk'])==SIGNED032,'SIGNED_PRODUCT_JOIN')
    verify=proof['signature_verification']
    need(verify['evidence_source']=='actual_passed_functional032_signer_signed-certificate_command'
         and verify['new_verification_invocation'] is False
         and verify['certificate_sha256']=='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
         and verify['apk_sha256']==SIGNED032['sha256'] and verify['exit_code']==0 and verify['timed_out'] is False
         and verify['sign_result_ref']==refs['sign_result'],'ORIGINAL_ACTUAL_SIGNATURE_EVIDENCE')
    need(all(proof[n]==0 and type(proof[n]) is int for n in ('phone_operations','new_signer_invocations','new_semantic_inspector_invocations'))
         and all(proof[n] is False for n in ('controller_created','private_key_or_credential_files_read','current_phone_idle_verified'))
         and all(proof[n] is True for n in ('installer_original_live_idle_guards_required',
            'instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation','all_observed_inputs_unchanged')),
         'FUNCTIONAL_BUILD_NOT_PHONE_OR_BUSINESS_QUALIFICATION')

def make_binding(original,proof,variant):
    require_proof(proof)
    need(sha(encoded(original))==PARENT_BINDING_SHA,'EXACT_PARENT_NATIVE_BUILD_BINDING')
    value=copy.deepcopy(original)
    value['schema']='hepta.032-functional-controller-product-binding.v1'
    value['controller_protocol']='hepta.ordinary-owned-ui.htp316-032-functional.'+variant+'.v1'
    value['product']=copy.deepcopy(proof['product'])
    value['deployment']['apk_sha256']=SIGNED032['sha256']
    evidence=value['build_evidence']
    evidence['unsigned_build_result']=short(proof['actual_refs']['build_result'])
    evidence['unsigned_build_complete']=short(proof['actual_refs']['build_complete'])
    evidence['build_identity']=short(proof['build_identity_pin'])
    evidence['signed_apk_payloads']=evidence['unsigned_apk_payloads']=short(proof['payload_manifest_pin'])
    verify=proof['signature_verification']
    value['signature_verification']={k:copy.deepcopy(verify[k]) for k in ('stdout','stderr','exit_code','timed_out','apk_sha256')}
    value['signature_verification']['tool']=short(verify['tool'])
    value['functional_successor']={'schema':'hepta.032-functional-native-inheritance.v1',
        'parent_native_product':copy.deepcopy(original['product']),'parent_binding_sha256':PARENT_BINDING_SHA,
        'parent028_apk':PARENT028,'parent029_apk':PARENT029,'parent030_apk':PARENT030,'build_parent031_apk':BUILD_PARENT031,'native_build_evidence_is_inherited':True,'proof':copy.deepcopy(proof)}
    return value

HARD_LOCK_HELPER='''INSTRUMENTATION_UNKNOWN_CLEANUP = Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/INSTRUMENTATION-UNKNOWN-CLEANUP.json')


def require_instrumentation_cleanup_known():
    try:
        INSTRUMENTATION_UNKNOWN_CLEANUP.lstat()
    except FileNotFoundError:
        return
    raise RuntimeError('INSTRUMENTATION_UNKNOWN_CLEANUP_HARD_LOCK')

'''

FUNCTIONAL_SUCCESSOR_VALIDATOR = "\ndef require_functional_successor(value):\n    successor=value['functional_successor']\n    need(type(successor) is dict and set(successor)=={'schema','parent_native_product','parent_binding_sha256',\n         'parent028_apk','parent029_apk','parent030_apk','build_parent031_apk','native_build_evidence_is_inherited','proof'}\n         and successor['schema']=='hepta.032-functional-native-inheritance.v1'\n         and successor['parent_binding_sha256']=='40cc7e808c5d1ee5a56a2a5cf331450836fbb02cc68ced0eff86e91e29edc835'\n         and successor['native_build_evidence_is_inherited'] is True,'EXACT_FUNCTIONAL_SUCCESSOR')\n    need(successor['parent_native_product']=={'package':APP_PACKAGE,'version_code':568766027,\n         'version_name':'0.568766027.0-hcsn-local-bg','apk':{'bytes':110207648,\n         'sha256':'7a465f43e4a677e1f1f563c0eeb3a5204182affc8d82c21c0ef34d738c873e50'}}\n         and successor['parent028_apk']=={'bytes':110207648,\n         'sha256':'dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'}\n         and successor['parent029_apk']=={'bytes': 110207648, 'sha256': '6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4'}\n         and successor['parent030_apk']=={'bytes': 110211744, 'sha256': 'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'}\n         and successor['build_parent031_apk']=={'bytes': 110215840, 'sha256': 'bfae992185e38318809f70cf5a29f9c5eefe6339e4ca6df7c204858a8da7f6da'},'EXACT_PARENT_LINEAGE')\n    proof=successor['proof']\n    need(hashlib.sha256(encoded(proof)).hexdigest()=='__PROOF_SHA__'\n         and proof['schema']=='hepta.functional032.readonly-successor-proof.v1' and proof['passed'] is True,\n         'FROZEN_ACTUAL_FUNCTIONAL_PACKAGE_PROOF')\n    need(proof['product']==value['product'] and proof['functional_scope']['scope']=='FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE'\n         and value['product']['apk']=={'bytes': 110232224, 'sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'},'ACTUAL_FUNCTIONAL032_PRODUCT')\n    def short_ref(ref):\n        need(type(ref) is dict and set(ref)=={'path','bytes','sha256'}\n             and type(ref['path']) is str and ref['path'].startswith('/'),'ABSOLUTE_ACTUAL_REFERENCE')\n        return pin({key:ref[key] for key in ('bytes','sha256')})\n    refs=proof['actual_refs'];evidence=value['build_evidence'];verify=proof['signature_verification']\n    need(short_ref(refs['signed_apk'])==value['product']['apk']\n         and short_ref(refs['build_result'])==evidence['unsigned_build_result']\n         and short_ref(refs['build_complete'])==evidence['unsigned_build_complete']\n         and short_ref(proof['payload_manifest_pin'])==evidence['signed_apk_payloads'],'ACTUAL032_EVIDENCE_JOIN')\n    identity=proof['build_identity_pin']\n    need(set(identity)=={'entry','bytes','sha256'} and identity['entry']=='assets/hepta-build-identity.json'\n         and pin({k:identity[k] for k in ('bytes','sha256')})==evidence['build_identity'],'FUNCTIONAL_BUILD_IDENTITY')\n    need(all(verify[k]==value['signature_verification'][k] for k in ('stdout','stderr','exit_code','timed_out','apk_sha256'))\n         and short_ref(verify['tool'])==value['signature_verification']['tool'],'EXACT_ORIGINAL_SIGNATURE_EVIDENCE')\n\n"

def render_sources(base, proof, variant, guard_path):
    """Return source bytes only. It cannot create or run a controller."""
    original = literal(base[DRIVER], 'HTP316_BUILD_BINDING')
    binding = make_binding(original, proof, variant)
    digest = sha(encoded(binding))
    product = {'version_code': 568766032, 'version_name': '0.568766032.0-hcsn-local-bg',
               'apk_sha256': proof['product']['apk']['sha256']}
    protocol = 'hepta.ordinary-owned-ui.edit1gpu-032-functional.' + variant + '.v1'
    route = 'hepta.edit1gpu.jd-ctrip-032-functional-' + variant + '-evidence-route.v1'
    start_protocol = 'hepta.ordinary-start-attempt-edit1gpu-032-functional.' + variant + '.v1'
    outputs = {name: raw for name, raw in base.items() if name not in RENAMES and name != DRIVER}
    text = base['htp316_controller_support.py'].decode()
    for name, value in {'PROTOCOL': binding['controller_protocol'], 'BINDING_SCHEMA': binding['schema'],
        'VERSION_CODE': 568766032, 'VERSION_NAME': product['version_name']}.items():
        text = constant(text, name, value)
    text = replace_once(text, '"business_success_claimed"}', '"business_success_claimed", "functional_successor"}')
    text = replace_once(text, '    return value\n\n\ndef product(', '    require_functional_successor(value)\n    return value\n\n' + FUNCTIONAL_SUCCESSOR_VALIDATOR.replace('__PROOF_SHA__', sha(encoded(proof))) + '\ndef product(')
    outputs[RENAMES['htp316_controller_support.py']] = text.encode()
    text = base['ordinary_activation_consumer027.py'].decode()
    text = constant(text, 'APK_SHA', product['apk_sha256'])
    text = replace_once(text, "VERSION_CODE, VERSION_NAME = 568766027, '0.568766027.0-hcsn-local-bg'",
                        "VERSION_CODE, VERSION_NAME = 568766032, '0.568766032.0-hcsn-local-bg'")
    outputs[RENAMES['ordinary_activation_consumer027.py']] = text.encode()
    text = base['ordinary_start_refusal027_edit1gpu.py'].decode()
    for name, value in {'PROTOCOL': start_protocol, 'PRODUCT_VERSION': 568766032, 'PRODUCT_NAME': product['version_name']}.items():
        text = constant(text, name, value)
    outputs[RENAMES['ordinary_start_refusal027_edit1gpu.py']] = text.encode()
    text = base['edit1gpu027_scope.py'].decode()
    for name, value in {'PROTOCOL': protocol, 'ROUTE': route, 'START_PROTOCOL': start_protocol,
                        'PRODUCT': product, 'PRODUCT_SOURCE_SHA': digest}.items():
        text = constant(text, name, value)
    outputs[RENAMES['edit1gpu027_scope.py']] = text.encode()
    text = base[DRIVER].decode()
    for before, after in RENAMES.items():
        text = replace_once(text, repr(before), repr(after))
    guard = literal(text, '_PRECREATE_BUSY_GUARD')
    guard['path'] = str(guard_path)
    values = {'CONTROLLER_PROTOCOL': protocol, 'CONTROLLER_EVIDENCE_ROUTE': route,
        'HTP316_BUILD_BINDING': binding, 'HTP316_BUILD_BINDING_SHA256': digest,
        'HTP316_PRODUCT_BINDING': product, '_PRECREATE_BUSY_GUARD': guard,
        'ACTIVATION_CONSUMER_SHA': sha(outputs[RENAMES['ordinary_activation_consumer027.py']]),
        'HTP316_SUPPORT_PIN': pin(outputs[RENAMES['htp316_controller_support.py']]),
        'EDIT1GPU_SCOPE_PIN': pin(outputs[RENAMES['edit1gpu027_scope.py']]),
        'START_REFUSAL_PIN': pin(outputs[RENAMES['ordinary_start_refusal027_edit1gpu.py']])}
    for name, value in values.items():
        text = constant(text, name, value)
    text = replace_once(text, 'args.version_code == 568766027', 'args.version_code == 568766032')
    for old, new in [('0\\\\.568766027\\\\.0\\\\-hcsn\\\\-local\\\\-bg', '0\\\\.568766032\\\\.0\\\\-hcsn\\\\-local\\\\-bg')]:
        need(text.count(old) == 2, 'EXACT_TWO_MAIN_VERSION_NAME_CHECKS')
        text = text.replace(old, new)
    text = replace_once(text, 'exact explicit 027 product version required', 'exact explicit 032 functional product version required')
    text = replace_once(text, '027 edit1 GPU requires a new ordinary Main virtual display', '032 functional edit1 GPU requires a new ordinary Main virtual display')
    text = replace_once(text, '    def lock_check(self):\n', '    def lock_check(self):\n        require_instrumentation_cleanup_known()\n')
    text = replace_once(text, '\n\nclass Phone:\n', '\n\n' + HARD_LOCK_HELPER + '\nclass Phone:\n')
    outputs[NEW_DRIVER] = text.encode()
    audit = preservation(base, outputs)
    support = module(outputs[RENAMES['htp316_controller_support.py']], ROOT / RENAMES['htp316_controller_support.py'], 'functional032_support_check')
    support.binding(binding, digest)
    for name, raw in outputs.items():
        compile(raw, name, 'exec')
    return outputs, binding, audit


def preservation(base, outputs):
    old, new = functions(base[DRIVER]), functions(outputs[NEW_DRIVER])
    need(set(old) | {'require_instrumentation_cleanup_known'} == set(new), 'DRIVER_FUNCTION_INVENTORY')
    need(new['require_instrumentation_cleanup_known'] == functions(HARD_LOCK_HELPER)['require_instrumentation_cleanup_known'], 'EXACT_INSTRUMENTATION_HARD_LOCK')
    allowed = {'activation_api', 'start_refusal_api', 'edit1gpu_scope_api', 'htp316_support_api', 'main', 'Phone.lock_check'}
    changes = []
    for name in old:
        if old[name] != new[name]:
            need(name in allowed, 'UNREVIEWED_DRIVER_FUNCTION_' + name)
            normalized = new[name]
            if name == 'Phone.lock_check':
                normalized = replace_once(normalized, '        require_instrumentation_cleanup_known()\n', '')
            for before, after in RENAMES.items():
                normalized = normalized.replace(repr(after), repr(before))
            normalized = normalized.replace('568766032', '568766027').replace('032 functional', '027')
            need(normalized == old[name], 'BEYOND_IDENTITY_OR_FILENAME_CHANGE_' + name)
            changes.append(name)
    dependencies = {}
    for before, after in RENAMES.items():
        a, b = functions(base[before]), functions(outputs[after])
        added = set(b) - set(a)
        need(set(a) <= set(b) and (added == {'require_functional_successor'} if 'support' in before else not added),
             'DEPENDENCY_FUNCTION_INVENTORY_' + before)
        changed = [name for name in a if a[name] != b[name]]
        need(changed == (['binding'] if 'support' in before else []), 'UNCHANGED_INPUT_AND_BUSINESS_CONSUMERS_' + before)
        dependencies[after] = {'function_count': len(a), 'changed': changed, 'added': sorted(added)}
    required = ['Phone.allow', 'Phone.wire', 'Phone.command', 'Phone.installed', 'Phone.lock_check',
        'physical', 'create', 'release', 'tap', 'load_protocol', 'operation_lock_identity',
        'acquire_operation_lock', 'operation_lock_deadline', 'collect_general_observation']
    for name in required:
        normalized = new[name]
        if name == 'Phone.lock_check':
            normalized = replace_once(normalized, '        require_instrumentation_cleanup_known()\n', '')
        need(name in old and old[name] == normalized, 'ORIGINAL_CRITICAL_GUARD_' + name)
    return {'schema': 'hepta.functional032.controller-source-preservation.v1', 'passed': True,
        'driver_function_count': len(old), 'identity_or_filename_only_changes': changes,
        'required_original_guard_functions': required, 'added_guard': 'INSTRUMENTATION_UNKNOWN_CLEANUP_HARD_LOCK',
        'added_guard_location': 'Phone.lock_check before its unchanged original body', 'dependencies': dependencies,
        'protocol_files_byte_identical': sorted(name for name in base if name.startswith('protocol/')),
        'display_zero_or_one_input_admitted': False, 'old_session_reused': False,
        'business_consumer_authority_extended': False, 'phone_execution_observed': False}


def dependency_closure(base,controller,out):
    observed={}
    def capture(path):
        raw=read(path);observed[str(path)]=pin(raw);return raw
    gp=literal(base[DRIVER],'_PRECREATE_BUSY_GUARD');guard=capture(Path(gp['path']))
    need(pin(guard)==short(gp),'ORIGINAL_PRECREATE_BUSY_GUARD');out['deps/admission/CURRENT_DOMAIN_GUARD.py']=guard
    obsolete=set(RENAMES)|{DRIVER,NEW_DRIVER}
    for path in sorted(controller.glob('*.py')):
        if path.name in obsolete or re.fullmatch(r'ordinary_task_driver.*\.py',path.name):continue
        if path.name not in out:out[path.name]=capture(path)
    for path in sorted((controller/'htp316').glob('*.py')):out['htp316/'+path.name]=capture(path)
    native={}
    for name,expected in literal(base[DRIVER],'HTP316_PAYLOAD_PINS').items():
        raw=capture(controller.parent/'deps/htp316'/name);need(pin(raw)==expected,'ORIGINAL_NATIVE_MODEL')
        native['deps/htp316/'+name]=raw
    required={n.value for n in ast.walk(ast.parse(out[NEW_DRIVER])) if isinstance(n,ast.Constant) and type(n.value) is str
              and re.fullmatch(r'(?:ordinary|hcsn|main_scroll|edit1gpu|htp316)_[A-Za-z0-9_]+\.py',n.value)}
    missing=sorted(n for n in required if n not in out and 'htp316/'+n not in out)
    need(not missing,'MISSING_LAZY_DEPENDENCIES_'+','.join(missing));return observed,native


def recheck(observed):
    for path, expected in observed.items():
        need(pin(read(Path(path))) == expected, 'ORIGINAL_SOURCE_CHANGED_' + Path(path).name)


def output_path(value):
    out = Path(value['out'])
    protected = [ROOT, Path(value['original_controller_dir'])]
    protected += [Path(ref['path']) for ref in value['actual032'].values()]
    need(out.is_absolute() and out.resolve() == out and not out.exists() and out.parent.is_dir(),
         'NEW_CANONICAL_OUTPUT_DIRECTORY')
    need(all(out != p and out not in p.parents and p not in out.parents for p in protected),
         'OUTPUT_OVERLAPS_PROTECTED_INPUT')
    return out


def write(root, relative, raw):
    path = root / relative
    need(not Path(relative).is_absolute() and '..' not in Path(relative).parts, 'OUTPUT_RELATIVE_PATH')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read(path) == raw, 'OUTPUT_READBACK_' + relative)
    return {'path': str(path), **pin(raw)}


def prepare(value):
    closed_input(value)
    out = output_path(value)
    base, gate_raw, gate_path = source_bundle(value['variant'])
    gate = module(gate_raw, gate_path, 'actual_functional032_readonly_gate')
    proof = gate.verify_actual032(value['actual032'])
    outputs, binding, audit = render_sources(base, proof, value['variant'], out / 'controller/deps/admission/CURRENT_DOMAIN_GUARD.py')
    observed, native = dependency_closure(base, Path(value['original_controller_dir']), outputs)
    need(read(gate_path) == gate_raw, 'GATE_CHANGED_AFTER_VERIFICATION')
    recheck(observed)
    return out, base, proof, outputs, native, binding, audit, observed


def create(value, prepared, input_ref):
    out, base, proof, outputs, native, binding, audit, observed = prepared
    recheck(observed)
    # Exclusive creation; failure retains evidence for review, never an implicit retry.
    out.mkdir(mode=0o700, exist_ok=False)
    files = [write(out, 'controller/' + name, raw) for name, raw in sorted(outputs.items())]
    files += [write(out, name, raw) for name, raw in sorted(native.items())]
    (out / 'controller/sessions').mkdir(mode=0o700)
    files.append(write(out, 'PRODUCT-BINDING.json', encoded(binding)))
    files.append(write(out, 'ACTUAL032-PACKAGE-PROOF.json', encoded(proof)))
    files.append(write(out, 'SOURCE-PRESERVATION.json', encoded(audit)))
    files.append(write(out, 'FACTORY-INPUT.private.json', encoded(value)))
    for before, after in {DRIVER: NEW_DRIVER, **RENAMES}.items():
        diff = ''.join(difflib.unified_diff(base[before].decode().splitlines(True), outputs[after].decode().splitlines(True),
                    fromfile='baseline/' + before, tofile='controller/' + after))
        files.append(write(out, 'diffs/' + after + '.patch', diff.encode()))
    recheck(observed)
    report = {'schema': SCHEMA, 'passed': True, 'factory_input': input_ref,
        'variant': value['variant'], 'actual_signed032_apk': value['actual032']['signed_apk'],
        'product_binding_sha256': sha(encoded(binding)), 'controller_protocol': literal(outputs[NEW_DRIVER], 'CONTROLLER_PROTOCOL'),
        'controller_entry': {'path': str(out / 'controller' / NEW_DRIVER), **pin(outputs[NEW_DRIVER])},
        'files': files, 'copied_original_dependencies': [{'path': path, **p} for path, p in sorted(observed.items())],
        'phone_operations': 0, 'installation_operations': 0,
        'instrumentation_unknown_cleanup_hard_lock': True, 'new_signer_invocations': 0,
        'controller_executed': False, 'installed_identity_verified_here': False,
        'current_phone_idle_verified': False, 'all_original_runtime_guards_required': True,
        'old_controller_or_state_modified': False, 'new_empty_session_root': str(out / 'controller/sessions'),
        'general_RSI_or_HIA_capability_claimed': False, 'business_success_claimed': False,
        'signature_evidence_is_existing_passed_signer_record': True, 'automatic_retry': False}
    result = write(out, 'RESULT.json', encoded(report))
    write(out, 'COMPLETE.json', encoded({'schema': SCHEMA + '.complete', 'passed': True,
        'result': result, 'controller_entry': report['controller_entry'], 'phone_operations': 0,
        'controller_executed': False, 'business_success_claimed': False}))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--input-sha256', required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check-only', action='store_true')
    modes.add_argument('--create', action='store_true')
    args = parser.parse_args()
    try:
        need(sys.flags.optimize == 0, 'ORIGINAL_ASSERTIONS_MUST_REMAIN_ENABLED')
        raw = read(args.input)
        need(re.fullmatch('[0-9a-f]{64}', args.input_sha256) and sha(raw) == args.input_sha256, 'EXACT_REVIEWED_INPUT_SHA')
        value = json.loads(raw)
        prepared = prepare(value)
        need(read(args.input) == raw, 'INPUT_CHANGED_DURING_PROOF')
        input_ref = {'path': str(args.input), **pin(raw)}
        if args.check_only:
            report = {'schema': SCHEMA + '.preflight', 'passed': True, 'factory_input': input_ref,
                'actual_signed032_apk': value['actual032']['signed_apk'], 'variant': value['variant'],
                'phone_operations': 0, 'output_created': False, 'business_success_claimed': False}
        else:
            report = create(value, prepared, input_ref)
        print(json.dumps({key: report[key] for key in report if key in ('schema', 'passed', 'variant',
              'phone_operations', 'controller_entry', 'output_created', 'business_success_claimed')}, ensure_ascii=False))
        return 0
    except Exception as error:
        print(json.dumps({'schema': SCHEMA + '.failure', 'passed': False, 'phone_operations': 0,
             'error_type': type(error).__name__, 'error': str(error), 'automatic_retry': False}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
