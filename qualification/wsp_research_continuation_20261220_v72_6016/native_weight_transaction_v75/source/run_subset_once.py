# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One isolated native 1024-word artifact patch, explicit refusal, native inverse.

This client performs byte validation only. It neither evaluates the partial
candidate nor activates a live model. The existing Runtime owns publication.
"""
from pathlib import Path
import fcntl
import hashlib
import json
import os
import queue
import re
import stat
import struct
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).absolute().parent
BASE = Path('/tmp/wsp0b80-runtime-admission-20261221-v1')
CONFIG = BASE / 'runtime-config.json'
STATE = BASE / 'controller-state'
EXPECTED_ROOT = BASE / 'rank4_subset1024_wsp601614_v75'
MAX_LINE = 2 * 1024 * 1024
MAX_STDOUT = 16 * 1024 * 1024


def need(condition, code):
    if not condition:
        raise ValueError(code)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=False, allow_nan=False) + '\n').encode()


def strict_loads(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('NONFINITE_JSON')
    return json.loads(body, object_pairs_hook=unique, parse_constant=invalid)


def no_symlink_components(path):
    need(path.is_absolute() and '..' not in path.parts, 'ABSOLUTE_UNAMBIGUOUS_PATH')
    for item in (path, *path.parents):
        need(not item.is_symlink(), 'NO_SYMLINK_COMPONENT')


def identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns,
            st.st_ctime_ns, st.st_mode, st.st_nlink, st.st_uid)


def regular(path, cap, expected=None):
    path = Path(path)
    no_symlink_components(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, 'BOUNDED_REGULAR_FILE')
        body = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(len(body) == before.st_size and identity(before) == identity(after)
         == identity(path.lstat()), 'STABLE_COMPLETE_FILE')
    if expected is not None:
        need(len(body) == expected['bytes'] and sha(body) == expected['sha256'],
             'PINNED_FILE_IDENTITY')
    return body


def exclusive(path, body):
    no_symlink_components(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(body)
        while view:
            count = os.write(fd, view)
            need(count > 0, 'COMPLETE_EXCLUSIVE_WRITE')
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    need(regular(path, len(body)) == body, 'EXCLUSIVE_WRITE_READBACK')


def save(name, value):
    exclusive(ROOT / name, encoded(value))


def append_complete(stream, body):
    view = memoryview(body)
    while view:
        count = stream.write(view)
        need(count is not None and count > 0, 'COMPLETE_APPEND')
        view = view[count:]
    os.fsync(stream.fileno())


def safetensors_header(body):
    need(len(body) >= 8, 'SAFETENSORS_PREFIX')
    length = struct.unpack('<Q', body[:8])[0]
    need(0 < length <= 1048576 and 8 + length <= len(body), 'SAFETENSORS_HEADER_BOUND')
    return strict_loads(body[8:8+length]), 8 + length


class MCP:
    """Derivative of the retained, successful roundtrip's stdio client.

    Requests have no automatic retry. Unknown replies never trigger an inverse.
    Cleanup closes stdin normally and never sends SIGTERM or SIGKILL.
    """
    def __init__(self, executable_fd):
        self.sequence = 0
        self.responses = queue.Queue()
        self.transcript = (ROOT / 'MCP_TRANSCRIPT.jsonl').open('xb', buffering=0)
        self.stdout_file = (ROOT / 'MCP_STDOUT.jsonl').open('xb', buffering=0)
        self.stderr_file = (ROOT / 'MCP_STDERR.log').open('xb', buffering=0)
        self.child = subprocess.Popen(
            ['/proc/self/fd/' + str(executable_fd), 'mcp', '--path', str(ROOT),
             '--runtime-config', str(CONFIG)], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=self.stderr_file,
            pass_fds=(executable_fd,), cwd=ROOT)
        self.raw_bytes = 0
        def reader():
            try:
                while True:
                    line = self.child.stdout.readline(MAX_LINE + 1)
                    if not line:
                        self.responses.put(None)
                        return
                    self.raw_bytes += len(line)
                    need(len(line) <= MAX_LINE and line.endswith(b'\n')
                         and self.raw_bytes <= MAX_STDOUT, 'BOUNDED_MCP_STDOUT')
                    append_complete(self.stdout_file, line)
                    self.responses.put(line)
            except BaseException as exc:
                self.responses.put(exc)
        self.reader = threading.Thread(target=reader, daemon=True)
        self.reader.start()

    def send(self, value):
        body = encoded(value)
        need(len(body) <= MAX_LINE, 'BOUNDED_MCP_REQUEST')
        append_complete(self.transcript, encoded({'direction':'request', 'message':value}))
        self.child.stdin.write(body)
        self.child.stdin.flush()

    def request(self, method, params, deadline_seconds=30):
        self.sequence += 1
        ident = self.sequence
        self.send({'jsonrpc':'2.0', 'id':ident, 'method':method, 'params':params})
        deadline = time.monotonic() + deadline_seconds
        for _ in range(64):
            remaining = deadline - time.monotonic()
            need(remaining > 0, 'MCP_REPLY_DEADLINE')
            line = self.responses.get(timeout=remaining)
            need(line is not None, 'MCP_CLOSED_BEFORE_REPLY')
            if isinstance(line, BaseException):
                raise line
            response = strict_loads(line)
            append_complete(self.transcript, encoded({'direction':'response', 'message':response}))
            if response.get('id') != ident:
                continue
            need('error' not in response and 'result' in response, 'MCP_PROTOCOL_REJECTION')
            return response['result']
        raise ValueError('MCP_NOTIFICATION_BOUND')

    def call(self, name, args, seconds):
        result = self.request('tools/call', {'name':name, 'arguments':args}, seconds)
        need(result.get('isError') is not True, 'MCP_TOOL_REJECTION_' + name)
        texts = [item['text'] for item in result.get('content', []) if item.get('type') == 'text']
        need(len(texts) == 1, 'MCP_SINGLE_TEXT_RESULT')
        return strict_loads(texts[0])

    def close(self):
        result = {'pid':self.child.pid, 'forced_signal_sent':False,
                  'exit_code':None, 'exit_observed':False}
        try:
            self.child.stdin.close()
            try:
                result['exit_code'] = self.child.wait(timeout=20)
                result['exit_observed'] = True
            except subprocess.TimeoutExpired:
                result['exit_wait_expired'] = True
            self.reader.join(timeout=2)
            result['stdout_reader_joined'] = not self.reader.is_alive()
        except BaseException as exc:
            result['close_error_type'] = type(exc).__name__
        self.transcript.close()
        if not self.reader.is_alive():
            self.stdout_file.close()
        self.stderr_file.close()
        return result


def verify_manifest(receipt, request, expected_bytes, source_sha, kind, parent_id):
    ident = receipt['artifact_id']
    need(re.fullmatch(r'wa1_[0-9a-f]{64}', ident) is not None, 'NATIVE_ARTIFACT_ID')
    directory = STATE / 'weight-artifacts-v1' / ident
    model = directory / 'model.safetensors'
    manifest = directory / 'manifest.json'
    need(receipt['artifact_path'] == str(model) and receipt['manifest_path'] == str(manifest),
         'NATIVE_RETURNED_STORE_PATHS')
    body = regular(model, 16364)
    raw_manifest = regular(manifest, 512 * 1024)
    metadata = strict_loads(raw_manifest)
    need(body == expected_bytes and receipt['sha256'] == sha(expected_bytes)
         and receipt['source_sha256'] == source_sha and receipt['byte_length'] == 16364,
         'NATIVE_COMPLETE_BYTES')
    need(receipt['kind'] == kind and receipt['source_modified'] is False
         and receipt['production_eligible'] is False and receipt['behavior_evaluated'] is False,
         'NATIVE_MECHANISM_SCOPE')
    need(metadata['schema'] == 'hepta.weight.native-artifact.v1'
         and metadata['artifact_id'] == ident and metadata['kind'] == kind
         and metadata['parent_artifact_id'] == parent_id
         and metadata['source_path'] == request['path']
         and metadata['source_sha256'] == source_sha
         and metadata['target_sha256'] == sha(expected_bytes), 'NATIVE_MANIFEST_BINDINGS')
    patch = metadata['patch']
    need(patch['tensor_name'] == request['tensor_name'] and patch['dtype'] == 'F32'
         and patch['tensor_file_offset'] == 936 and patch['tensor_byte_length'] == 12288
         and patch['source_size_bytes'] == 16364, 'NATIVE_TENSOR_MAPPING')
    want = [{'index':e['index'], 'file_offset':936 + 4*e['index'],
             'expected_hex':e['expected_hex'], 'replacement_hex':e['replacement_hex']}
            for e in request['edits']]
    need(patch['changes'] == want, 'NATIVE_ALL_1024_CHANGES')
    return body, raw_manifest, {'artifact_id':ident, 'model_sha256':sha(body),
                                'manifest_sha256':sha(raw_manifest)}


def main():
    started_wall, started_cpu = time.monotonic_ns(), time.process_time_ns()
    os.umask(0o077)
    need(ROOT == EXPECTED_ROOT and len(sys.argv) == 3 and sys.argv[1] == '--protocol-sha256',
         'FROZEN_ENTRY_AND_ARGUMENTS')
    no_symlink_components(ROOT)
    root_stat = ROOT.lstat()
    need(stat.S_ISDIR(root_stat.st_mode) and root_stat.st_uid == os.geteuid()
         and root_stat.st_mode & 0o777 == 0o700, 'OWN_PRIVATE_ISOLATED_ROOT')
    protocol_raw = regular(ROOT / 'PROTOCOL.json', 65536)
    need(sha(protocol_raw) == sys.argv[2], 'EXPECTED_PROTOCOL_DIGEST')
    protocol = strict_loads(protocol_raw)
    files = {}
    for item in protocol['files']:
        name = item['path']
        need(name not in files and not Path(name).is_absolute() and '..' not in Path(name).parts,
             'FROZEN_RELATIVE_FILE')
        files[name] = regular(ROOT / name, 262144, item)
    need('run_subset_once.py' in files and files['run_subset_once.py'] == regular(Path(__file__).absolute(), 262144),
         'ACTUAL_RUNNER_SOURCE')
    config = regular(CONFIG, 65536, protocol['existing_config'])
    cfg = strict_loads(config)
    need(str(BASE) in cfg['controller_workspace_roots'] and cfg['state_dir'] == str(STATE),
         'EXISTING_CONFIG_ROOT_AND_STATE')
    baseline = files['inputs/BASELINE_RANK4.safetensors']
    full_candidate = files['inputs/FULL_CANDIDATE_REFERENCE.safetensors']
    expected = files['inputs/EXPECTED_SUBSET1024.safetensors']
    header, offset = safetensors_header(baseline)
    candidate_header, candidate_offset = safetensors_header(full_candidate)
    need(offset == candidate_offset == 672 and baseline[:offset] == full_candidate[:offset]
         and header == candidate_header, 'UNCHANGED_HEADER_AND_SHAPES')
    name = 'model.scorer.1.A'
    need(header[name] == {'dtype':'F32', 'shape':[4,768], 'data_offsets':[264,12552]},
         'EXACT_EXISTING_RANK4_TENSOR')
    need(len(baseline) == len(full_candidate) == len(expected) == 16364, 'WHOLE_FILE_SIZE')
    request = strict_loads(files['PATCH_REQUEST.json'])
    need(request['path'] == str(ROOT / 'inputs/BASELINE_RANK4.safetensors')
         and request['expected_sha256'] == sha(baseline) and request['tensor_name'] == name,
         'EXACT_PATCH_SOURCE')
    need([e['index'] for e in request['edits']] == list(range(1024)), 'ONE_PATCH_FIRST_1024_ONLY')
    constructed = bytearray(baseline)
    for edit in request['edits']:
        pos = 936 + 4*edit['index']
        old, new = baseline[pos:pos+4], full_candidate[pos:pos+4]
        need(old != new and old.hex() == edit['expected_hex'] and new.hex() == edit['replacement_hex'],
             'EXACT_SOURCE_CANDIDATE_WORDS')
        need(all(int.from_bytes(word, 'little') & 0x7f800000 != 0x7f800000
                 for word in (old, new)), 'FINITE_F32_WORDS')
        constructed[pos:pos+4] = new
    need(bytes(constructed) == expected and expected != full_candidate,
         'PARTIAL_ARTIFACT_EXACT_BYTE_CONSTRUCTION')
    save('RUN_ONCE_CLAIM.json', {'schema':'hepta.rank4-subset-run-once.v1',
         'protocol_sha256':sha(protocol_raw), 'pid':os.getpid(),
         'maximum_patch_calls':1, 'maximum_restore_calls':1, 'automatic_retry':False})
    lock = os.open(ROOT / 'RUN_ONCE_CLAIM.json', os.O_RDONLY | os.O_NOFOLLOW)
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    out = {'schema':'hepta.rank4-subset-native-roundtrip-result.v1', 'status':'FAILED',
           'protocol_sha256':sha(protocol_raw), 'scope':'ISOLATED_1024_ELEMENT_PARTIAL_ARTIFACT',
           'patch_state':'NOT_SENT', 'restore_state':'NOT_SENT',
           'native_patch_calls':0, 'native_restore_calls':0, 'native_inspect_calls':0,
           'selected_elements':1024, 'full_candidate_elements':3072,
           'quality_qualified':False, 'scientific_evaluation_performed':False,
           'full_candidate_residual_reused_as_subset_evaluation':False,
           'production_eligible':False, 'live_model_owner_commit':False,
           'client_active_file_created':False, 'runtime_configuration_modified':False,
           'model_forward_calls':0, 'fit_steps':0, 'hia_evaluate_calls':0,
           'automatic_retry':False, 'runtime_source_commit_attested':False,
           'runtime':protocol['runtime'], 'baseline_sha256':sha(baseline),
           'full_candidate_reference_sha256':sha(full_candidate),
           'partial_candidate_sha256':sha(expected), 'byte_exact_native_restore':False}
    runtime_fd = None
    server = None
    stage = 'runtime_identity'
    try:
        path = Path(protocol['runtime']['executable'])
        no_symlink_components(path)
        runtime_fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        before = os.fstat(runtime_fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == protocol['runtime']['bytes'], 'RUNTIME_DESCRIPTOR')
        h = hashlib.sha256()
        remaining = before.st_size
        while remaining:
            chunk = os.read(runtime_fd, min(1048576, remaining))
            need(bool(chunk), 'RUNTIME_COMPLETE_STREAM')
            h.update(chunk)
            remaining -= len(chunk)
        need(os.read(runtime_fd, 1) == b'', 'RUNTIME_SIZE_STABLE')
        need(h.hexdigest() == protocol['runtime']['sha256']
             and identity(before) == identity(os.fstat(runtime_fd)) == identity(path.lstat()),
             'PINNED_UNCHANGED_RUNTIME_IMAGE')
        os.lseek(runtime_fd, 0, os.SEEK_SET)
        stage = 'initialize_and_contracts'
        server = MCP(runtime_fd)
        initialize = server.request('initialize', {'protocolVersion':'2026-07-28', 'capabilities':{},
             'clientInfo':{'name':'wsp601614-rank4-subset1024-roundtrip', 'version':'1'}})
        save('INITIALIZE_RESPONSE.json', initialize)
        server.send({'jsonrpc':'2.0','method':'notifications/initialized','params':{}})
        listed = server.request('tools/list', {})
        wanted = strict_loads(files['EXPECTED_TOOL_CONTRACTS.json'])
        names = {item['name'] for item in wanted}
        got = [item for item in listed['tools'] if item['name'] in names]
        need(len(got) == len(wanted) == 3 and {x['name']:x for x in got} == {x['name']:x for x in wanted},
             'EXACT_OLD_QUALIFIED_TOOL_CONTRACTS')
        save('ACTUAL_TOOL_CONTRACTS.json', got)
        stage = 'native_inspection'
        inspect_request = {'path':request['path'], 'collection':'tensors', 'hash':'full', 'offset':0, 'limit':64}
        save('INSPECT_REQUEST.json', inspect_request)
        out['native_inspect_calls'] = 1
        inspection = server.call('rea_inspect_model', inspect_request, 30)
        save('INSPECT_RECEIPT.json', inspection)
        need(inspection['source']['full_sha256'] == sha(baseline)
             and inspection['source']['size_bytes'] == 16364
             and inspection['result']['total'] == 6, 'NATIVE_BASELINE_INSPECTION')
        row = next(item for item in inspection['result']['rows'] if item['name'] == name)
        need(row['dtype'] == 'F32' and row['shape'] == ['4','768']
             and row['elements'] == '3072' and row['byte_length'] == 12288
             and row['file_offset'] == 936, 'NATIVE_RANK4_TENSOR_EXTENT')
        stage = 'native_patch'
        save('PATCH_INTENT.json', {'protocol_sha256':sha(protocol_raw), 'request':request,
             'expected_target_sha256':sha(expected), 'quality_qualification':False})
        out.update(patch_state='SENT_OUTCOME_NOT_YET_VERIFIED', native_patch_calls=1)
        patched = server.call('weight_artifact_patch', request, 340)
        save('PATCH_RECEIPT.json', patched)
        out['patch_state'] = 'REPLY_RECEIVED_NOT_YET_VERIFIED'
        patched_bytes, patched_manifest, patch_binding = verify_manifest(patched, request, expected,
                sha(baseline), 'patch', None)
        exclusive(ROOT / 'PATCH_MANIFEST.raw.json', patched_manifest)
        exclusive(ROOT / 'NATIVE_PARTIAL.safetensors', patched_bytes)
        out.update(patch_state='VERIFIED', native_patch_binding=patch_binding)
        save('PATCH_COMPLETION.json', patch_binding)
        stage = 'reject_unqualified_partial_edit'
        decision = {'schema':'hepta.rank4-partial-edit-refusal.v1', 'protocol_sha256':sha(protocol_raw),
            'artifact_id':patched['artifact_id'], 'baseline_sha256':sha(baseline),
            'partial_candidate_sha256':sha(expected), 'selected_elements':1024,
            'quality_qualified':False, 'eligible_for_adoption':False,
            'scientific_evaluation_performed':False,
            'reasons':['UNQUALIFIED_PARTIAL_EDIT','NO_SCIENTIFIC_EVALUATION','NO_NDU_OR_PRODUCTION_QUALIFICATION'],
            'full_candidate_failure_is_planning_context_only':True,
            'full_candidate_residual_reused_as_subset_evaluation':False,
            'server_enforced_quality_gate':False, 'decision_owner':'frozen_agent_client'}
        save('DECISION.json', decision)
        out['decision'] = decision
        stage = 'native_restore'
        restore_request = {'artifact_id':patched['artifact_id']}
        save('RESTORE_INTENT.json', {'protocol_sha256':sha(protocol_raw), 'request':restore_request,
             'expected_target_sha256':sha(baseline), 'patch_completion':patch_binding})
        out.update(restore_state='SENT_OUTCOME_NOT_YET_VERIFIED', native_restore_calls=1)
        restored = server.call('weight_artifact_restore', restore_request, 340)
        save('RESTORE_RECEIPT.json', restored)
        out['restore_state'] = 'REPLY_RECEIVED_NOT_YET_VERIFIED'
        reverse = {'path':patched['artifact_path'], 'tensor_name':name, 'edits':[{'index':e['index'], 'expected_hex':e['replacement_hex'],
                   'replacement_hex':e['expected_hex']} for e in request['edits']]}
        restored_bytes, restored_manifest, restore_binding = verify_manifest(restored, reverse,
                baseline, sha(expected), 'restore', patched['artifact_id'])
        exclusive(ROOT / 'RESTORE_MANIFEST.raw.json', restored_manifest)
        exclusive(ROOT / 'NATIVE_RESTORED.safetensors', restored_bytes)
        save('RESTORE_COMPLETION.json', restore_binding)
        out.update(restore_state='VERIFIED', native_restore_binding=restore_binding,
                   byte_exact_native_restore=True)
        stage = 'final_source_and_candidate_readback'
        for item in protocol['files']:
            need(regular(ROOT/item['path'],262144,item) == files[item['path']], 'FROZEN_INPUT_UNCHANGED')
        need(regular(Path(patched['artifact_path']),16364) == expected
             and regular(CONFIG,65536) == config, 'CANDIDATE_AND_CONFIG_UNCHANGED')
        out.update(status='COMPLETED_REJECTED_PARTIAL_AND_NATIVE_RESTORED', source_unchanged=True,
                   native_candidate_unchanged=True, nonselected_bytes_preserved=True,
                   full3072_native_transaction_performed=False, complete_rank4_baseline_restored=True)
    except BaseException as exc:
        out['failure'] = {'stage':stage, 'type':type(exc).__name__, 'code':str(exc)[:300]}
        out['failure_policy'] = 'NO_RETRY_NO_NEW_MUTATION_PRESERVE_ORIGINAL_INTENTS_AND_REPLIES'
    finally:
        if server is not None:
            out['server_cleanup'] = server.close()
            if out['status'].startswith('COMPLETED') and not (
                    out['server_cleanup']['exit_observed'] and out['server_cleanup']['exit_code'] == 0
                    and out['server_cleanup'].get('stdout_reader_joined') is True):
                out['status'] = 'ARTIFACT_ROUNDTRIP_VERIFIED_SERVER_EXIT_UNRESOLVED'
        if runtime_fd is not None:
            os.close(runtime_fd)
        os.close(lock)
        out.update(client_cpu_ns=time.process_time_ns()-started_cpu,
                   client_wall_ns=time.monotonic_ns()-started_wall)
        save('RESULT.json', out)
    print(json.dumps({'status':out['status'], 'native_patch_calls':out['native_patch_calls'],
          'native_restore_calls':out['native_restore_calls'],
          'byte_exact_native_restore':out['byte_exact_native_restore'], 'quality_qualified':False},
          sort_keys=True), flush=True)
    return 0 if out['status'] == 'COMPLETED_REJECTED_PARTIAL_AND_NATIVE_RESTORED' else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({'status':'ENTRY_OR_FINAL_RECORD_FAILED','type':type(exc).__name__,
                          'code':str(exc)[:300],'automatic_retry':False},sort_keys=True),flush=True)
        raise SystemExit(1)
