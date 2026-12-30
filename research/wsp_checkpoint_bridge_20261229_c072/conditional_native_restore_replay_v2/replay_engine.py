"""Known historical replay only: a real HIA reject selects one native restore."""
import hashlib
import os
from pathlib import Path
import re
import resource
import signal
import stat
import struct
import sys
import time
import traceback

from replay_support import (BINARY, BINARY_SHA, CANDIDATE_SHA, CHILD_SHA, CONFIG, CONFIG_SHA,
                            INPUTS, OUTPUT, STATE, TASK, WORKSPACE, Journal, canonical,
                            digest, file_record, parsed, require, resource_gate,
                            same_config_processes, save, unchanged_identity)
from native_transport import Stdio, tool_value
from historical_quality import HistoricalHIA, bind_history

KNOWN_HISTORICAL_REPLAY = True
SOURCE = INPUTS / 'SOURCE_ADAPTER.safetensors'
PARSER_LIMIT_TARGETS = {'RLIMIT_AS': 805306368, 'RLIMIT_CPU': 25,
                        'RLIMIT_NOFILE': 64, 'RLIMIT_CORE': 0, 'RLIMIT_FSIZE': 67108864}


def parser_limit_snapshot():
    return {name: list(resource.getrlimit(getattr(resource, name)))
            for name in PARSER_LIMIT_TARGETS}


def require_parser_hard_limit_compatibility(snapshot):
    for name, allowed in PARSER_LIMIT_TARGETS.items():
        hard = snapshot[name][1]
        require(hard == resource.RLIM_INFINITY or hard >= allowed,
                'PARSER_INHERITED_HARD_LIMIT_INCOMPATIBLE_' + name)


def deadline_handler(_signum, _frame):
    raise RuntimeError('INTERNAL_150_SECOND_DEADLINE')


def private_directory(path):
    st = path.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and
            stat.S_IMODE(st.st_mode) == 0o700 and path.resolve(strict=True) == path,
            'PRIVATE_REAL_DIRECTORY_REQUIRED')


def preflight(protocol, protocol_sha):
    require(Path(__file__).resolve().parent == TASK and sys.flags.isolated == 1,
            'DECLARED_REMOTE_TASK_AND_ISOLATED_PYTHON_REQUIRED')
    private_directory(TASK)
    private_directory(INPUTS)
    require(protocol['unchanged_native_parser_limits'] == PARSER_LIMIT_TARGETS and
            protocol['harness_RLIMIT_FSIZE_soft_hard_bytes'] == [16777216, 67108864],
            'FROZEN_NATIVE_PARSER_COMPATIBILITY_CONTRACT')
    require(protocol['known_historical_replay'] is True and protocol['replay_attempts'] == 1 and
            protocol['new_model_calls'] == protocol['new_fitting_steps'] ==
            protocol['new_observations'] == 0, 'FROZEN_REPLAY_SCOPE')
    require(protocol['runtime_binary_sha256'] == BINARY_SHA and
            protocol['unchanged_config_sha256'] == CONFIG_SHA and protocol['task_path'] == str(TASK),
            'ORIGINAL_HOST_AND_RUNTIME_CONTRACT')
    require(protocol['outer_limits'] == {'memory_max_bytes': 536870912,
            'cpu_quota_percent': 100, 'timeout_seconds': 180, 'nice': 10} and
            protocol['rpc_timeout_seconds'] == 60, 'ORIGINAL_RESOURCE_CONTRACT')
    snapshots = {'runtime_binary': (BINARY, file_record(BINARY)),
                 'runtime_config': (CONFIG, file_record(CONFIG)),
                 'protocol': (TASK / 'PROTOCOL.json', file_record(TASK / 'PROTOCOL.json', private=True))}
    require(snapshots['runtime_binary'][1]['sha256'] == BINARY_SHA and
            snapshots['runtime_config'][1]['sha256'] == CONFIG_SHA and
            snapshots['protocol'][1]['sha256'] == protocol_sha, 'RUNTIME_OR_PROTOCOL_SHA_CHANGED')
    config = parsed(CONFIG.read_bytes())
    require(config['controller_workspace_roots'] == [str(WORKSPACE)] and
            config['state_dir'] == str(STATE), 'UNCHANGED_EXISTING_CONFIG_ROOTS_REQUIRED')
    for name, expected in protocol['source_files_sha256'].items():
        record = file_record(TASK / name, private=True)
        require(record['sha256'] == expected, 'EXECUTABLE_SOURCE_SHA_CHANGED')
        snapshots['source/' + name] = (TASK / name, record)
    require(set(p.name for p in INPUTS.iterdir()) == set(protocol['input_files']), 'EXACT_INPUT_FILE_SET')
    total = 0
    documents = {}
    for name, expected in protocol['input_files'].items():
        require(Path(name).name == name, 'FLAT_INPUT_NAMES_REQUIRED')
        path = INPUTS / name
        record = file_record(path, private=True)
        require(record['bytes'] == expected['bytes'] and record['sha256'] == expected['sha256'] and
                record['bytes'] <= 1048576, 'STAGED_INPUT_SIZE_OR_SHA_CHANGED')
        total += record['bytes']
        snapshots['input/' + name] = (path, record)
        if name.endswith('.json'):
            documents[name] = parsed(path.read_bytes())
    require(total <= 2097152, 'BOUNDED_TOTAL_INPUT_BYTES')
    fixture = bind_history(documents, protocol)
    source = SOURCE.read_bytes()
    require(len(source) == 9988 and hashlib.sha256(source).hexdigest() == CHILD_SHA,
            'ORIGINAL_CHILD_BYTES_REQUIRED')
    header_bytes = struct.unpack_from('<Q', source)[0]
    require(0 < header_bytes <= len(source) - 8, 'SAFETENSORS_HEADER_BOUNDS')
    header = parsed(source[8:8 + header_bytes])
    tensor = header['model.scorer.3.A']
    require(tensor['dtype'] == 'F32' and tensor['shape'] == [1, 768] and
            [8 + header_bytes + x for x in tensor['data_offsets']] == [6912, 9984],
            'EXACT_A3_TYPE_SHAPE_AND_BYTE_RANGE_REQUIRED')
    template = documents['PATCH_TEMPLATE.private.json']
    require(set(template) == {'path', 'expected_sha256', 'tensor_name', 'edits'} and
            template['expected_sha256'] == CHILD_SHA and template['tensor_name'] == 'model.scorer.3.A' and
            len(template['edits']) == 768, 'FROZEN_PATCH_TEMPLATE_REQUIRED')
    prospective = bytearray(source)
    for index, edit in enumerate(template['edits']):
        require(set(edit) == {'index', 'expected_hex', 'replacement_hex'} and
                type(edit['index']) is int and edit['index'] == index and
                edit['expected_hex'] == source[6912 + index * 4:6916 + index * 4].hex() and
                re.fullmatch('[0-9a-f]{8}', edit['replacement_hex']) is not None,
                'EXACT_FROZEN_ELEMENT_BYTES_REQUIRED')
        replacement = bytes.fromhex(edit['replacement_hex'])
        require((int.from_bytes(replacement, 'little') >> 23) & 255 != 255,
                'FINITE_REPLACEMENT_WEIGHT_REQUIRED')
        prospective[6912 + index * 4:6916 + index * 4] = replacement
    require(hashlib.sha256(prospective).hexdigest() == CANDIDATE_SHA, 'FROZEN_CANDIDATE_COMMITMENT')
    request = dict(template, path=str(SOURCE))
    return snapshots, documents, fixture, source, request


def verify_artifact(receipt, expected_sha, expected_kind, source_sha):
    require(receipt.get('schema') == 'hepta.weight.native-artifact-receipt.v1' and
            receipt.get('kind') == expected_kind and receipt.get('sha256') == expected_sha and
            receipt.get('byte_length') == 9988 and receipt.get('source_sha256') == source_sha,
            'NATIVE_ARTIFACT_RECEIPT_IDENTITY')
    require(receipt.get('source_modified') is False and receipt.get('production_eligible') is False and
            receipt.get('behavior_evaluated') is False and type(receipt.get('reused')) is bool,
            'NATIVE_RECEIPT_SCOPE_MUST_REMAIN_UNCHANGED')
    artifact_id = receipt.get('artifact_id')
    require(type(artifact_id) is str and re.fullmatch('wa1_[0-9a-f]{64}', artifact_id) is not None,
            'ACTUAL_NATIVE_ARTIFACT_ID_REQUIRED')
    root = (STATE / 'weight-artifacts-v1').resolve(strict=True)
    path = Path(receipt['artifact_path'])
    manifest = Path(receipt['manifest_path'])
    require(path == root / artifact_id / 'model.safetensors' and
            manifest == root / artifact_id / 'manifest.json' and
            path.resolve(strict=True) == path and manifest.resolve(strict=True) == manifest,
            'ACTUAL_RECEIPT_PATH_MUST_BIND_CONFIGURED_NATIVE_STORE')
    actual = file_record(path, private=True)
    manifest_record = file_record(manifest, private=True)
    require(actual['bytes'] == 9988 and actual['sha256'] == expected_sha, 'ACTUAL_NATIVE_ARTIFACT_BYTES')
    public = {key: receipt[key] for key in ('schema', 'kind', 'artifact_id', 'sha256', 'byte_length',
              'source_sha256', 'source_modified', 'production_eligible', 'behavior_evaluated', 'reused')}
    public.update({'actual_artifact_file': actual, 'manifest_file': manifest_record,
                   'actual_paths_retained_in_private_RPC_response': True,
                   'actual_path_under_unchanged_native_state_root': True})
    return path, public


def run(protocol, protocol_sha):
    os.umask(0o077)
    require(Path(__file__).resolve().parent == TASK, 'REMOTE_TASK_PATH_REQUIRED')
    private_directory(TASK)
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    private_directory(OUTPUT)
    journal = Journal()
    started = time.monotonic()
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {'schema': 'hepta.wsp.controlled-historical-conditional-native-restore.v2',
              'status': 'STARTED', 'known_historical_replay': True, 'protocol_sha256': protocol_sha,
              'new_model_calls': 0, 'new_fitting_steps': 0, 'new_observations': 0,
              'new_HIA_compilations': 0, 'native_patch_completed': False,
              'native_restore_completed': False, 'restore_branch_selected': False,
              'production_activation': False, 'active_pointer_created': False,
              'config_or_policy_modified': False, 'trusted_external_execution_receipt': False,
              'MCP_quality_route_implemented': False, 'production_crash_recovery_qualified': False,
              'old_unconditional_restore_replayed_as_conditional': False,
              'automatic_retries': 0, 'current_native_behavior_evaluated_flag_rewritten': False}
    client = None
    error_stream = None
    snapshots = {}
    hia = None
    try:
        signal.signal(signal.SIGALRM, deadline_handler)
        signal.alarm(150)
        result['inherited_limits_before_harness'] = parser_limit_snapshot()
        require_parser_hard_limit_compatibility(result['inherited_limits_before_harness'])
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16777216, 67108864))
        result['inherited_limits_after_harness'] = parser_limit_snapshot()
        require_parser_hard_limit_compatibility(result['inherited_limits_after_harness'])
        require(result['inherited_limits_after_harness']['RLIMIT_CORE'] == [0, 0] and
                result['inherited_limits_after_harness']['RLIMIT_FSIZE'] == [16777216, 67108864],
                'EXACT_OUTER_CORE_AND_FSIZE_LIMITS')
        result['unchanged_native_parser_limits'] = dict(PARSER_LIMIT_TARGETS)
        result['parser_binary_and_own_limits_modified'] = False
        allowed = os.sched_getaffinity(0)
        require(bool(allowed), 'CPU_AFFINITY_UNAVAILABLE')
        os.sched_setaffinity(0, {min(allowed)})
        result['resources_before'] = resource_gate()
        snapshots, documents, fixture, source, request = preflight(protocol, protocol_sha)
        result['before'] = {name: value for name, (_, value) in snapshots.items()}
        result['effective_private_patch_request'] = save('effective_patch_request.private.json', request)
        result['effective_request_canonical_sha256'] = hashlib.sha256(canonical(request)).hexdigest()
        result['patch_template_only_path_rebound'] = True
        hia = HistoricalHIA(journal)
        result['ELF_inventory'] = hia.inventory
        result['ELF_loaded_with_zero_pre_patch_ABI_calls'] = hia.total == 0
        result['same_config_processes_before'] = same_config_processes()
        require(not result['same_config_processes_before'], 'EXISTING_CONFIGURATION_IS_IN_USE')
        journal.event('preflight_passed', binary_sha256=BINARY_SHA, child_sha256=CHILD_SHA,
                       candidate_sha256=CANDIDATE_SHA, known_historical_replay=True)
        fd = os.open(OUTPUT / 'controller.stderr.private',
                     os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        error_stream = os.fdopen(fd, 'wb')
        client = Stdio(error_stream, journal)
        result['loaded_runtime'] = client.pin_loaded_binary()
        require(same_config_processes(exclude=(client.proc.pid,)) == [], 'CONCURRENT_OWNER_OBSERVED')
        init, init_ref = client.rpc('initialize', {'protocolVersion': '2026-07-28', 'capabilities': {},
            'clientInfo': {'name': 'known-historical-conditional-native-restore', 'version': '2'}},
            'initialize')
        require('result' in init and 'error' not in init, 'MCP_INITIALIZATION_FAILED')
        result['initialize_RPC'] = init_ref
        client.send({'jsonrpc': '2.0', 'method': 'notifications/initialized', 'params': {}})
        reply, result['tools_list_RPC'] = client.rpc('tools/list', {}, 'tools_list')
        require('result' in reply and 'error' not in reply and not reply['result'].get('nextCursor'),
                'COMPLETE_NATIVE_CATALOG_REQUIRED')
        tool_rows = reply['result']['tools']
        tools = {entry['name']: entry for entry in tool_rows}
        require(len(tools) == len(tool_rows), 'UNIQUE_NATIVE_TOOL_NAMES_REQUIRED')
        selected = {name: tools[name] for name in ('weight_artifact_patch', 'weight_artifact_restore')}
        require(selected == documents['NATIVE_CAPABILITIES.json'], 'ORIGINAL_NATIVE_CAPABILITIES_CHANGED')
        result['capabilities_match_original_frozen_catalog'] = True
        response, result['patch_RPC'] = client.rpc('tools/call',
            {'name': 'weight_artifact_patch', 'arguments': request}, 'native_patch',
            mutation='weight_artifact_patch')
        patch = tool_value(response)
        candidate_path, result['native_patch_receipt'] = verify_artifact(patch, CANDIDATE_SHA, 'patch', CHILD_SHA)
        candidate = candidate_path.read_bytes()
        require(candidate[:6912] == source[:6912] and candidate[9984:] == source[9984:] and
                all(candidate[6912 + i * 4:6916 + i * 4].hex() == edit['replacement_hex']
                    for i, edit in enumerate(request['edits'])), 'ACTUAL_CANDIDATE_EDIT_SUPPORT')
        unchanged_identity(snapshots['input/SOURCE_ADAPTER.safetensors'][1], SOURCE)
        result['native_patch_completed'] = True
        journal.event('candidate_verified', artifact_id=patch['artifact_id'], sha256=CANDIDATE_SHA,
                       reused=patch['reused'], source_sha256=CHILD_SHA)
        decision = hia.evaluate(fixture)
        result['quality_decision'] = decision
        result['quality_decision_file'] = save('QUALITY_DECISION.public.json', decision)
        require(decision['structurally_valid'], 'FAIL_INVALID_HIA_QUALITY_WORD_NO_RESTORE')
        status = decision['status']
        if status == 0:
            result['restore_branch_selected'] = True
            journal.event('restore_branch_selected', low_byte_status=status,
                           artifact_id=patch['artifact_id'], decision_word_hex=decision['word_hex'])
            response, result['restore_RPC'] = client.rpc('tools/call',
                {'name': 'weight_artifact_restore', 'arguments': {'artifact_id': patch['artifact_id']}},
                'native_restore', mutation='weight_artifact_restore')
            restore = tool_value(response)
            restored_path, result['native_restore_receipt'] = verify_artifact(restore, CHILD_SHA, 'restore', CANDIDATE_SHA)
            require(restored_path.read_bytes() == source, 'ACTUAL_NATIVE_RESTORE_NOT_BYTE_EXACT')
            require(digest(candidate_path) == CANDIDATE_SHA, 'CANDIDATE_CHANGED_DURING_RESTORE')
            result['native_restore_completed'] = True
            journal.event('restore_bytes_verified', artifact_id=restore['artifact_id'],
                           sha256=CHILD_SHA, reused=restore['reused'], exact_bytes=9988)
        elif status == 1:
            journal.event('accept_branch_no_activation_no_restore', decision_word_hex=decision['word_hex'])
            raise RuntimeError('FAIL_UNEXPECTED_ACCEPT_FOR_KNOWN_FIXTURE')
        else:
            raise RuntimeError('FAIL_INVALID_HIA_STATUS_NO_RESTORE')
        require(decision['word_hex'] == '0000000703000000', 'KNOWN_HISTORICAL_OUTCOME_DIFFERS')
        result['process_exit'] = client.close()
        result['native_tool_call_counts'] = dict(client.tool_call_counts)
        client = None
        require(result['process_exit']['normal_eof'] and result['process_exit']['exit_code'] == 0,
                'NORMAL_EOF_EXIT_REQUIRED')
        journal.event('normal_eof', exit_code=0)
        result['status'] = 'PASS_KNOWN_HISTORICAL_CONDITIONAL_RESTORE'
    except Exception as error:
        result['status'] = 'UNKNOWN_PARTIAL_EFFECT' if client is not None and client.pending_mutation else 'FAIL_OR_BLOCKED'
        result['error_type'] = type(error).__name__
        result['error_code'] = str(error) if type(error) is RuntimeError else 'NON_CONTRACT_EXCEPTION'
        result['failure_private'] = save('FAILURE.private.json', {'type': type(error).__name__,
            'message': str(error), 'traceback': traceback.format_exc()})
        journal.event('failure_retained', status=result['status'], error_type=type(error).__name__,
                       pending_mutation=client.pending_mutation if client is not None else None)
    finally:
        signal.alarm(0)
        if client is not None:
            result['native_tool_call_counts'] = dict(client.tool_call_counts)
            result['unresolved_mutation'] = client.pending_mutation
            try:
                result['process_exit'] = client.close()
            except Exception as error:
                result['process_cleanup_error_type'] = type(error).__name__
                if result['status'] != 'UNKNOWN_PARTIAL_EFFECT':
                    result['status'] = 'FAIL_OR_BLOCKED'
        if error_stream is not None:
            error_stream.flush()
            os.fsync(error_stream.fileno())
            error_stream.close()
            result['controller_stderr_private'] = file_record(OUTPUT / 'controller.stderr.private', private=True)
        final_errors = []
        result['after'] = {}
        for name, (path, before) in snapshots.items():
            try:
                result['after'][name] = unchanged_identity(before, path)
            except Exception as error:
                final_errors.append({'check': name, 'error_type': type(error).__name__})
        try:
            result['same_config_processes_after'] = same_config_processes()
            require(not result['same_config_processes_after'], 'SAME_CONFIG_PROCESS_REMAINS')
            result['resources_after'] = resource_gate()
        except Exception as error:
            final_errors.append({'check': 'process_and_resource_gate', 'error_type': type(error).__name__})
        if final_errors:
            result['final_check_failures'] = final_errors
            if result['status'] != 'UNKNOWN_PARTIAL_EFFECT':
                result['status'] = 'FAIL_OR_BLOCKED'
        result['native_HIA_ABI_calls'] = hia.total if hia is not None else 0
        result['native_HIA_ABI_counts'] = dict(hia.counts) if hia is not None else {}
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        result['wall_seconds'] = time.monotonic() - started
        result['driver_peak_RSS_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['child_peak_RSS_KiB'] = usage.ru_maxrss
        result['child_CPU_seconds'] = usage.ru_utime + usage.ru_stime - before_usage.ru_utime - before_usage.ru_stime
        result['CPU_affinity_count'] = len(os.sched_getaffinity(0))
        journal.event('terminal', status=result['status'], native_HIA_ABI_calls=result['native_HIA_ABI_calls'],
                       native_restore_completed=result['native_restore_completed'])
        journal.close()
        result['event_journal'] = file_record(OUTPUT / 'EVENTS.public.ndjson', private=True)
        reference = save('RESULT.public.json', result)
        print(canonical({'status': result['status'], 'result': reference,
                         'known_historical_replay': True,
                         'native_restore_completed': result['native_restore_completed']}).decode())
    return 0 if result['status'] == 'PASS_KNOWN_HISTORICAL_CONDITIONAL_RESTORE' else 1
