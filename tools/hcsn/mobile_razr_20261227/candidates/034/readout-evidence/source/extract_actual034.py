#!/usr/bin/env python3
"""Read one completed, explicitly pinned 034 Notes capture; never fit or deploy.

Reuse the canonical B1 effect/dispatch/owner joins and scalar-F32 replay. Only
the original episode identities are parameterized. Historical sample counts
remain strict: a different execution shape requires a separate source review.
"""
import argparse
import ast
import collections
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import types

sys.dont_write_bytecode = True
ROOT = Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
DRIVER = ROOT / 'controller-business034-r1/notes-r1/controller/ordinary_task_driver034_notes_wireless.py'
DRIVER_SHA = '2fab1ed197ecdaec174f2a2216d4f31c34c28ffe3fb21f13675e03134aca4cc2'
BINDING = DRIVER.parent.parent / 'PRODUCT-BINDING.json'
BINDING_SHA = '267cb89fa129402961790789509fa54fdf882b599d9afd2bf19fbdf35d028146'
APK_SHA = 'd44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f'
APK = ROOT / 'release568766034-r1/sign-r1/hepta-local-0.568766034.0-hcsn-local-bg.apk'
BASE_SHA = '8295b55c00e9cbec39ee41e2358d53d3561faab52252deaf830e5dfd2a70b195'
CONTRACT = Path('/home/qq/hepta-razr-7981e29f-npu-grouped-r1/phone_training_contract.py')
CONTRACT_SHA = 'f4f4a671325c35a0e22e12a619839d12a68ba86ca80b2a761c58ab2b8f13a9a4'
STEM_SHA = '101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6'
HEAD_SHA = '936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929'
JNI_SHA = '5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca'
ARTIFACT_SHA = '507eb77856deeb1cf47a7df6d67f7502a3b3a96fd4c159f1163258081d3ae1d7'
PROFILE = 'hepta-leased-stem-htp-fp32-f64-state316-notally'
READONLY_REPLAY = False


def need(ok, code):
    if not ok:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       indent=2, allow_nan=False) + '\n').encode()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def strict(raw):
    def nonfinite(_):
        raise ValueError('NONFINITE_JSON')
    value = json.loads(raw, object_pairs_hook=unique_object, parse_constant=nonfinite)
    need(type(value) is dict, 'JSON_OBJECT_REQUIRED')
    return value


def read(path, expected_sha=None, maximum=32 * 1024 * 1024):
    path = Path(path)
    info = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(info.st_mode)
         and info.st_nlink == 1 and 0 < info.st_size <= maximum,
         'CANONICAL_BOUNDED_REGULAR_INPUT')
    raw = path.read_bytes()
    need(len(raw) == info.st_size, 'INPUT_SIZE_CHANGED')
    if expected_sha is not None:
        need(type(expected_sha) is str and re.fullmatch('[0-9a-f]{64}', expected_sha)
             and sha(raw) == expected_sha, 'INPUT_SHA256_MISMATCH')
    return raw


def ref(path, raw=None):
    path = Path(path)
    raw = read(path) if raw is None else raw
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def read_ref(value, parent=None):
    need(type(value) is dict and set(('path', 'bytes', 'sha256')) <= value.keys(),
         'FROZEN_SOURCE_REFERENCE')
    path = Path(value['path'])
    need(parent is None or path.parent == parent, 'SOURCE_OUTSIDE_CAPTURE_ENTRY')
    raw = read(path, value['sha256'])
    need(type(value['bytes']) is int and len(raw) == value['bytes'], 'SOURCE_BYTES_MISMATCH')
    return raw


def load_pinned_module(path, digest, name):
    raw = read(path, digest)
    value = types.ModuleType(name)
    value.__file__ = str(path)
    sys.modules[name] = value
    exec(compile(raw, str(path), 'exec'), value.__dict__)
    return value


def readonly_audit(event, args):
    if not READONLY_REPLAY:
        return
    forbidden = ('subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn',
                 'os.fork', 'os.forkpty', 'socket.', 'os.remove', 'os.rmdir',
                 'os.rename', 'os.mkdir', 'os.link', 'os.symlink', 'os.truncate',
                 'os.chmod', 'os.chown')
    need(not any(event == item or event.startswith(item) for item in forbidden),
         'HOST_REPLAY_FORBIDS_PROCESS_NETWORK_OR_MUTATION')
    if event == 'open':
        mode = args[1] or ''
        flags = args[2]
        need(not any(c in mode for c in 'wax+') and
             not (flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)),
             'HOST_REPLAY_FORBIDS_FILE_WRITE')


sys.addaudithook(readonly_audit)


# These are the complete identity-literal edits. No thresholds, counts, labels,
# checks, return values, or fallback branches are rewritten.
IDENTITY_EDITS = {
    'business_scope': {1044: ('SCOPED_DISPLAY', 1)},
    'post_observation': {3869: ('SCOPED_ANDROID_TASK', 1)},
    'native_audit': {12734: ('SCOPED_PID', 2), 8016: ('SCOPED_TID', 2),
                     897514384: ('SCOPED_DEADLINE', 1)},
    'extract': {1010490: ('SCOPED_TARGET_UID', 1), 3869: ('SCOPED_ANDROID_TASK', 1)},
}


def scoped_core(source, identity):
    raw = read(source, BASE_SHA)
    original = ast.parse(raw)
    changed = copy.deepcopy(original)
    audit = []
    for function in changed.body:
        if not isinstance(function, ast.FunctionDef) or function.name not in IDENTITY_EDITS:
            continue
        edits = IDENTITY_EDITS[function.name]
        seen = collections.Counter()

        class Replace(ast.NodeTransformer):
            def visit_Constant(self, node):
                if type(node.value) is int and node.value in edits:
                    name, _ = edits[node.value]
                    seen[node.value] += 1
                    return ast.copy_location(ast.Name(id=name, ctx=ast.Load()), node)
                return node

        before = ast.dump(function, include_attributes=False)
        Replace().visit(function)
        need(dict(seen) == {old: count for old, (_, count) in edits.items()},
             'CANONICAL_IDENTITY_EDIT_SITE_COUNT')
        audit.append({'function': function.name, 'before_ast_sha256': sha(before.encode()),
                      'after_ast_sha256': sha(ast.dump(function, include_attributes=False).encode()),
                      'identity_sites': sum(seen.values())})
    need(len(audit) == 4 and sum(row['identity_sites'] for row in audit) == 9,
         'EXACT_NINE_DECLARED_IDENTITY_SITES')
    for before, after in zip(original.body, changed.body):
        if not isinstance(before, ast.FunctionDef) or before.name not in IDENTITY_EDITS:
            need(ast.dump(before, include_attributes=False) == ast.dump(after, include_attributes=False),
                 'UNDECLARED_CANONICAL_SOURCE_CHANGE')
    module = types.ModuleType('hepta_actual034_scoped_b1_extractor')
    module.__file__ = str(source)
    exec(compile(ast.fix_missing_locations(changed), str(source), 'exec'), module.__dict__)
    allowed = {'TASK', 'WORKFLOW', 'MODEL_RUN', 'RUNTIME', 'WORKER', 'OWNER', 'GENERATION',
               'TARGET', 'AUTHORIZATION', 'APK', 'BINDING_SHA', 'PREFIX', 'WORKFLOW_MEMBER',
               'SCOPED_DISPLAY', 'SCOPED_ANDROID_TASK', 'SCOPED_PID', 'SCOPED_TID',
               'SCOPED_DEADLINE', 'SCOPED_TARGET_UID'}
    need(set(identity) == allowed, 'EXACT_EPISODE_IDENTITY_FIELDS')
    module.__dict__.update(identity)
    return module, audit


def directory_originals(core, directory, records=None):
    """No tar is claimed: archive_member is a stable logical member identifier."""
    obj = object.__new__(core.Originals)
    obj.raw, obj.index, obj.json = {}, {}, {}
    if records is None:
        inputs = [(p, read(p), None) for p in sorted(directory.glob('*.json'))]
    else:
        need(type(records) is dict and 1 <= len(records) <= 4096, 'BOUNDED_CAPTURE_FILES')
        inputs = []
        for relative, record in records.items():
            need(type(relative) is str and type(record) is dict, 'ORIGINAL_CAPTURE_RECORD')
            raw = read_ref(record['source'], directory)
            need(len(raw) == record['bytes'] and sha(raw) == record['sha256'],
                 'CAPTURE_RECORD_RAW_IDENTITY')
            if 'original_utf8' in record:
                need(record['original_utf8'].encode() == raw, 'CAPTURE_ORIGINAL_UTF8_IDENTITY')
            if record.get('binary') is True:
                continue
            value = strict(raw)
            need(value == record.get('value'), 'CAPTURE_PARSED_RAW_IDENTITY')
            inputs.append((Path(record['source']['path']), raw, value))
    for path, raw, value in inputs:
        need(path.parent == directory and path.suffix == '.json', 'PRIMARY_JSON_CAPTURE_ONLY')
        name = core.PREFIX + path.name
        need(name not in obj.raw, 'DUPLICATE_PRIMARY_SOURCE')
        obj.raw[name] = raw
        obj.index[name] = {'source': str(path), 'bytes': len(raw), 'sha256': sha(raw)}
        obj.json[name] = strict(raw) if value is None else value
    return obj


def one_schema(records, schema):
    matches = [(relative, record) for relative, record in records.items()
               if type(record.get('value')) is dict and record['value'].get('schema') == schema]
    need(len(matches) == 1, 'ONE_ORIGINAL_' + schema)
    return matches[0]


def identities(data, state, expected_apk):
    files = data['files']
    _, wr = one_schema(files, 'hepta.notally-write-workflow.v1')
    _, rr = one_schema(files, 'hepta.leased316-htp-runtime-binding.v1')
    workflow, runtime = wr['value'], rr['value']
    binding = workflow['binding']
    task = binding['task_id']
    need(task == data['task_id'] == state['general_task_id'] == runtime['task_id'],
         'SAME_CAPTURE_TASK')
    need(runtime['apk_sha256'] == expected_apk and runtime['jni_sha256'] == JNI_SHA
         and runtime['artifact_manifest_sha256'] == ARTIFACT_SHA
         and runtime['model_profile'] == PROFILE and runtime['stem_sha256'] == STEM_SHA
         and runtime['phone_head_sha256'] == HEAD_SHA and runtime['app_uid'] == 10481
         and runtime['target_package'] == state['target_package'] == 'com.philkes.notallyx'
         and binding['target_user'] == state['target_user'] == 10,
         'EXACT_NOTES_PRODUCT_AND_ABI')
    need(runtime['owner_sha256'] == binding['owner_sha256'] == state['instruction_sha256']
         and runtime['runtime_generation'] == binding['runtime_generation']
         and runtime['display_id'] == binding['display_id']
         and runtime['background_generation'] == binding['generation'], 'SAME_RUNTIME_OWNER_SCOPE')
    for key in ('owner_pid', 'owner_tid', 'original_task_deadline_elapsed_ms', 'display_id'):
        need(type(runtime[key]) is int and runtime[key] > 0, 'POSITIVE_RUNTIME_' + key)
    android_task = workflow['children'][0]['returned_receipt']['task_id_android']
    need(type(android_task) is int and android_task > 0, 'OWNED_ANDROID_TASK')
    entry = Path(wr['source']['path']).parent
    prefix = 'session/' + entry.name + '/'
    identity = {'TASK': task, 'WORKFLOW': workflow['workflow_id'],
        'MODEL_RUN': binding['parent_model_run_id'], 'RUNTIME': runtime['runtime_generation'],
        'WORKER': runtime['worker_generation'], 'OWNER': runtime['owner_sha256'],
        'GENERATION': binding['generation'], 'TARGET': binding['target_sha256'],
        'AUTHORIZATION': binding['authorization_sha256'], 'APK': expected_apk,
        'BINDING_SHA': rr['sha256'], 'PREFIX': prefix,
        'WORKFLOW_MEMBER': prefix + Path(wr['source']['path']).name,
        'SCOPED_DISPLAY': runtime['display_id'], 'SCOPED_ANDROID_TASK': android_task,
        'SCOPED_PID': runtime['owner_pid'], 'SCOPED_TID': runtime['owner_tid'],
        'SCOPED_DEADLINE': runtime['original_task_deadline_elapsed_ms'],
        'SCOPED_TARGET_UID': binding['target_uid']}
    return identity, wr, rr


def verify_completed_capture(capture, state):
    need(capture.get('passed') is True and capture.get('command') == 'capture'
         and capture.get('operation_lock_acquired') is True, 'PASSED_ACTUAL_CAPTURE_REQUIRED')
    for name in ('main_screen_inputs', 'cover_screen_inputs', 'business_app_inputs',
                 'host_external_model_requests', 'direct_private_mutations'):
        need(type(capture.get(name)) is int and capture[name] == 0, 'CAPTURE_ZERO_' + name)
    need(state.get('apk_sha256') == APK_SHA and state.get('version_code') == 568766034
         and state.get('controller_protocol') == 'hepta.ordinary-owned-ui.htp316-034.fixed-wireless.v1'
         and state.get('controller_product_binding_sha256') == BINDING_SHA
         and state.get('expected_profile') == PROFILE and state.get('expected_compute') == 'npu'
         and state.get('selection_mode') == 'general' and state.get('start_attempted') is True,
         'ACTUAL_034_NOTES_STATE')
    business = capture['business']
    for name in ('goal_verified', 'cleanup_known', 'target_verified', 'runtime_verified'):
        need(business.get(name) is True, 'COMPLETED_CAPTURE_' + name)
    need(business.get('active') is False, 'COMPLETED_CAPTURE_INACTIVE')
    proof = business.get('ordinary_notally_proof')
    need(type(proof) is dict and proof.get('verified') is True and
         proof.get('schema') == 'hepta.leased-stem-htp-notally-controller-completion.v1',
         'ACTUAL_COMPLETE_NOTES_CONSUMER_REQUIRED')
    return business


def replay_complete_consumer(capture, state):
    global READONLY_REPLAY
    read(BINDING, BINDING_SHA)
    READONLY_REPLAY = True
    try:
        driver = load_pinned_module(DRIVER, DRIVER_SHA, 'hepta_actual034_frozen_notes_driver')
        proof = driver.reconcile_business(copy.deepcopy(capture['app_observation']), copy.deepcopy(state))
    finally:
        READONLY_REPLAY = False
    need(proof == capture['business'], 'COMPLETE_CONSUMER_REPLAY_EQUALS_CAPTURE')
    return proof


def extract_capture(capture_path, capture_sha, source):
    raw = read(capture_path, capture_sha)
    capture = strict(raw)
    directory = capture_path.parent
    need(capture_path.name == 'RESULT.json' and re.fullmatch(r'entry-[0-9]+-capture', directory.name),
         'ORIGINAL_CAPTURE_RESULT_PATH')
    state_raw = read_ref(capture['state'], directory)
    need(Path(capture['state']['path']).name == 'STATE-AFTER.json', 'ORIGINAL_STATE_AFTER')
    state = strict(state_raw)
    verify_completed_capture(capture, state)
    data = capture['app_observation']['general']
    need(data.get('active_present') is False, 'ORIGINAL_ACTIVE_JOURNAL_ABSENT')
    identity, workflow, runtime = identities(data, state, APK_SHA)
    core, audit = scoped_core(source, identity)
    originals = directory_originals(core, directory, data['files'])
    # Full existing consumer receives the original, independently byte-checked
    # capture records. No identity, flag or proof is normalized for this replay.
    replay_complete_consumer(capture, state)
    payload = DRIVER.parent.parent / 'deps/htp316'
    head = read(payload / 'phone-readout-edited.f32le', HEAD_SHA, 7952)
    stem = read(payload / 'leased-stem-java-f64.bin', STEM_SHA, 151768)
    need(len(head) == 7952 and len(stem) == 151768, 'EXACT_MODEL_PAYLOAD_SIZE')
    native, native_index = core.native_audit(originals)
    rows, effects = core.extract(originals, struct.unpack('<1988f', head))
    episode = {'schema': 'hepta.phone.effect-labelled-episode.v1',
        'episode_id': core.TASK, 'workflow_id': core.WORKFLOW, 'model_run_id': core.MODEL_RUN,
        'phone_head_abi': core.PHONE_ABI, 'input_feature_abi': core.FEATURE_ABI,
        'state_abi': core.STATE_ABI, 'candidates': rows, 'independent_effects': effects,
        'heldout_episode_count': 0, 'new_phone_operations': 0}
    contract = load_pinned_module(CONTRACT, CONTRACT_SHA, 'hepta_actual034_training_contract')
    checked = contract.validate_episode(encoded(episode))
    need(checked['positive_coordinates'] == 4 and checked['unknown_coordinates'] == 332,
         'UNCHANGED_EFFECT_LABEL_COUNT')
    partial = {'schema': 'hepta.phone-readout.partial-effect-fit-inputs.v1',
        'phone_head_abi': core.PHONE_ABI, 'original_head_sha256': HEAD_SHA,
        'features': [row['original_candidate']['features71'] for row in rows],
        'targets': [row['targets28'] for row in rows], 'mask': [row['target_mask28'] for row in rows],
        'training_episode_ids': [core.TASK] * len(rows), 'protection': None, 'validation': None,
        'max_stored_update_norm': None, 'complete_checked_edit_request': False,
        'heldout_episode_count': 0, 'fitting_executed': False, 'weights_written': False}
    report = {'schema': 'hepta.actual034.notes-readout-extraction.v1', 'passed': True,
        'capture': ref(capture_path, raw), 'state': capture['state'], 'source': ref(Path(__file__)),
        'canonical_b1_source': ref(source), 'driver': ref(DRIVER), 'product_binding': ref(BINDING),
        'contract': ref(CONTRACT), 'source_identity_parameterization': audit,
        'original_capture_and_complete_consumer_replay_equal': True,
        'episode_id': core.TASK, 'workflow_id': core.WORKFLOW, 'model_run_id': core.MODEL_RUN,
        'apk_sha256': APK_SHA, 'jni_sha256': JNI_SHA, 'stem_sha256': STEM_SHA,
        'phone_head_sha256': HEAD_SHA, 'workflow': workflow['source'], 'runtime_binding': runtime['source'],
        'native_original_audit': native, 'readout_output_f32_bit_matches': 336,
        'candidate_keys': 12, 'positive_coordinates': 4, 'unknown_coordinates': 332,
        'independent_episodes': 1, 'heldout_episode_count': 0,
        'full_recurrent_state_available': False, 'full_recurrent_state_replayed': False,
        'phone_operations': 0, 'fitting_executed': False, 'weights_written': False,
        'source_authority_extended': False, 'deployment_allowed': False,
        'archive_created': False, 'archive_member_field': 'logical stable source identifier only',
        'actual_capture_is_not_new_hardware_precision_proof': True}
    # Recheck the explicitly admitted original after the independent consumer.
    read(capture_path, capture_sha)
    read_ref(capture['state'], directory)
    return episode, partial, native_index, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture-result', type=Path, required=True)
    parser.add_argument('--capture-sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    need(args.out.is_absolute() and args.out.parent.resolve() == args.out.parent,
         'CANONICAL_OUTPUT_PARENT')
    args.out.mkdir(exist_ok=False)
    report = {'schema': 'hepta.actual034.notes-readout-extraction.v1', 'passed': False,
              'phone_operations': 0, 'fitting_executed': False, 'weights_written': False,
              'source_authority_extended': False, 'deployment_allowed': False}
    try:
        episode, partial, native_index, report = extract_capture(
            args.capture_result, args.capture_sha256, Path(__file__).resolve().with_name('extract_leased316_b1.py'))
        report['outputs'] = []
        for name, value in (('EPISODE.json', episode), ('EDITOR-INPUTS.partial.json', partial),
                            ('NATIVE-ORIGINAL-INDEX.json', native_index)):
            path = args.out / name
            with path.open('xb') as stream:
                stream.write(encoded(value))
            report['outputs'].append(ref(path))
    except (ValueError, KeyError, TypeError, AttributeError, RuntimeError, OSError) as error:
        report.update(passed=False, error=type(error).__name__ + ': ' + str(error))
    with (args.out / 'RESULT.json').open('xb') as stream:
        stream.write(encoded(report))
    print(json.dumps({'passed': report['passed'], 'result': ref(args.out / 'RESULT.json'),
                      'phone_operations': 0, 'fitting_executed': False}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
