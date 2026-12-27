"""Prepared two-call owned bias3 route; no CLI or work on import.

An independently frozen launcher must bind the candidate, exact qualified
service archive, original 311/204/121 environment and explicit entry approval.
This module neither selects a candidate nor supplies execution authority.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import time

FUNCTION = 'apply_bias3_with_exact_radius'
SIZES = (56, 32, 32, 3168, 8)
KINDS = ('readbuf', 'readbuf', 'mutbuf', 'mutbuf', 'mutbuf')
SENTINEL = bytes.fromhex('a55ac33c969669a5')
RADIUS_ONE = bytes.fromhex('000000000000f03f')
TABLES = ('hia_owned_lease_owners_v1', 'hia_owned_leases_v1',
          'hia_owned_lease_calls_v1')
QUALIFICATION_NAMES = ('BUILD_RECEIPT.json', 'EVALUATION.json',
    'CORE_VERIFICATION.json', 'ENCODING.json', 'QUALIFICATION_RESULT.json',
    'QUALIFICATION_TERMINAL.json', 'FINAL_GATE_RESULT.json', 'FINAL_GATE_TERMINAL.json',
    'QUALIFICATION_PROTOCOL.json', 'KERNEL_SOURCE.hia')
REFRESH_NAMES = ('CONTEXT_ORIGINAL.json', 'ADMISSION_WORKLOAD.json', 'ADMISSION_EXPECTED.json')
SOURCE_RECEIPTS = ('THRESHOLD_SOURCE_RECEIPT.json', 'EVENT_SELECTION_RECEIPT.json',
                  'RADIUS_RECEIPT.json', 'CANDIDATE_DERIVATION_RECEIPT.json')


def need(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def copy_json(value):
    return json.loads(canonical(value))


def identity(raw):
    need(type(raw) is bytes, 'actual immutable bytes')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def identifier(value):
    need(type(value) is str and re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', value),
         'bounded original identifier')
    return value


def generation(value):
    need(type(value) is str and value.isascii() and
         re.fullmatch(r'[1-9][0-9]{0,19}', value) is not None and
         int(value) <= (1 << 64) - 1, 'canonical positive generation string')
    return value


def finite_words(raw):
    need(type(raw) is bytes and len(raw) % 8 == 0, 'finite word extent')
    return all(((int.from_bytes(raw[k:k + 8], 'little') >> 52) & 2047) != 2047
               for k in range(0, len(raw), 8))


def reverse_packet(packet):
    need(type(packet) is bytes and len(packet) == 56, 'exact three-pair packet')
    return b''.join(packet[k + 8:k + 16] + packet[k:k + 8]
                    for k in (0, 16, 32)) + packet[48:56]


def bind_candidate(contract, evidence):
    need(type(contract) is dict and contract.get('schema') ==
         'hepta.bias3-owned-roundtrip-contract.v1' and contract.get('status') ==
         'frozen_source_and_candidate_bound', 'candidate and entry not frozen')
    required = set(QUALIFICATION_NAMES + SOURCE_RECEIPTS + REFRESH_NAMES +
                   ('PACKET.bin', 'PARENT4.bin', 'CANDIDATE4.bin'))
    need(type(evidence) is dict and set(evidence) == required and
         set(contract['input_pins']) == required, 'exact evidence set')
    for name in sorted(required):
        need(identity(evidence[name]) == contract['input_pins'][name],
             'pinned original input: ' + name)
    packet, parent, candidate = (evidence[n] for n in
                                 ('PACKET.bin', 'PARENT4.bin', 'CANDIDATE4.bin'))
    need((len(packet), len(parent), len(candidate)) == (56, 32, 32) and
         finite_words(packet) and finite_words(parent) and finite_words(candidate),
         'actual finite old/new words')
    need(packet[48:] == RADIUS_ONE and contract['radius_hex'] == RADIUS_ONE.hex(),
         'predeclared radius exactly one; no new radius selection')
    need(parent[24:] == candidate[24:], 'belief word byte preservation')
    for k in range(3):
        need(packet[16 * k:16 * k + 8] == parent[8 * k:8 * k + 8] and
             packet[16 * k + 8:16 * k + 16] == candidate[8 * k:8 * k + 8],
             'full packet/parameter association')
    for name in ('operation_key', 'owner', 'slot', 'acquire_request_id',
                 'forward_request_id', 'inverse_request_id', 'session_id'):
        identifier(contract[name])
    need(contract['slot'].startswith('research.bias3.') and
         contract['forward_request_id'] != contract['inverse_request_id'],
         'new isolated slot and distinct invocation identities')
    need(contract['kernel']['function'] == FUNCTION and contract['core_step_profile'] ==
         'hepta.hia.agent.borrowed-core-budget.research.v1', 'qualified route')
    need(contract['execution_counts'] == {'owned_native_attempts_maximum': 2, 'fresh_contexts_maximum': 1, 'core_admission_requests_maximum': 1, 'emit_requests_maximum': 1, 'encoding_check_requests_maximum': 1, 'evaluation_requests_maximum': 1, 'new_compile_maximum': 2, 'Core_maximum': 2, 'borrowed_native_maximum': 2, 'oracle': 0, 'model': 0, 'PMF': 0, 'TEST': 0, 'checkpoint_writes': 0},
         'one fresh admission plus maximum two actual owned calls')
    for name in SOURCE_RECEIPTS:
        need(type(json.loads(evidence[name])) is dict, 'source receipt object')
    return packet, parent, candidate


def owned_rows(service, owner):
    result = {}
    with service.store.lock:
        for table in TABLES:
            present = service.store.db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
            result[table] = ([dict(row) for row in service.store.db.execute(
                'SELECT * FROM ' + table + ' WHERE owner=? ORDER BY rowid',
                (owner,)).fetchall()] if present else [])
    return result


def check_complete_owned(rows, contract, lease, completed):
    owners, leases, calls = (rows[table] for table in TABLES)
    need(len(owners) == len(leases) == 1 and len(calls) == len(completed),
         'exact owner/acquisition/completed calls')
    need(owners[0]['state'] == 'open' and leases[0]['state'] == 'active' and
         leases[0]['request_id'] == contract['acquire_request_id'] and
         leases[0]['lease'].encode() == canonical(lease), 'original active lease')
    by_id = {row['request_id']: row for row in calls}
    need(len(by_id) == len(calls) and set(by_id) == set(completed), 'no replayed invocation')
    for request_id, (arguments, response) in completed.items():
        row = by_id[request_id]
        expected = {'acquire_request_id': contract['acquire_request_id'],
                    'lease': lease, 'function': FUNCTION, 'arguments': arguments}
        need(row['acquire_request_id'] == contract['acquire_request_id'] and
             row['state'] == 'complete' and row['request'].encode() == canonical(expected) and
             row['result'].encode() == canonical(response) and row['started_ns'] is not None
             and row['completed_ns'] is not None, 'genuine durable owned intent/completion')


def capture_artifact(service, reference, kind, captures):
    need(type(reference) is dict and set(reference) == {'id', 'sha256', 'uri'},
         'original artifact reference')
    raw, metadata = service.store.get(reference, kind=kind)
    need(type(raw) is bytes and identity(raw)['sha256'] == reference['sha256'],
         'retained original artifact bytes')
    saved = copy_json(metadata)
    captures.append((copy_json(reference), kind, raw, saved))
    return raw, saved


def capture_buffers(service, response, lease, initial, captures, write, prefix):
    need(type(response) is dict and response.get('termination_confirmed') is True
         and response.get('status') == 'returned', 'native did not return normally')
    need(response.get('artifact') == lease['artifact'] and
         generation(response.get('generation')) == lease['generation'],
         'returned original artifact and generation')
    values = response.get('values')
    need(type(values) is list and len(values) == 1 and type(values[0]) is int
         and 0 <= values[0] <= 6, 'original patch status')
    buffers = response.get('buffers')
    need(type(buffers) is list and len(buffers) == 5, 'all five buffers captured')
    actual = {}
    for item in buffers:
        need(type(item) is dict and set(item) ==
             {'argument', 'kind', 'byte_length', 'sha256', 'artifact'}, 'buffer schema')
        k = item['argument']
        need(type(k) is int and 0 <= k < 5 and k not in actual, 'unique buffer argument')
        raw, metadata = capture_artifact(service, item['artifact'], 'invocation-buffer', captures)
        need(item['kind'] == KINDS[k] and type(item['byte_length']) is int and
             len(raw) == item['byte_length'] == SIZES[k] and
             item['sha256'] == identity(raw)['sha256'] and metadata ==
             {'lease': lease['id'], 'generation': lease['generation'],
              'artifact': lease['artifact'], 'function': FUNCTION, 'argument': k,
              'termination_confirmed': True}, 'complete buffer provenance and metadata')
        write(prefix + '/buffer_' + str(k) + '.bin', raw)
        write(prefix + '/buffer_' + str(k) + '.metadata.json', metadata)
        actual[k] = raw
    need(actual[0] == initial[0] and actual[1] == initial[1], 'readonly inputs unchanged')
    if values[0] != 0:
        need(actual[2] == initial[2], 'known refusal changed model bytes')
    return values[0], actual


def recheck_artifacts(service, captures):
    for reference, kind, raw, metadata in captures:
        after, after_metadata = service.store.get(reference, kind=kind)
        need(type(after) is bytes and after == raw and
             canonical(after_metadata) == canonical(metadata), 'artifact bytes/metadata changed')


def terminal_ok(value, expected):
    need(value.get('job_id') == expected['job_id'] and
         value.get('launch_nonce') == expected['launch_nonce'] and
         value.get('state') == 'succeeded' and type(value.get('exit_code')) is int
         and value['exit_code'] == 0 and value.get('cancelled') is False and
         value.get('timed_out') is False and all(value.get(k) is True for k in
         ('output_complete', 'output_durable', 'terminal_publication_confirmed')),
         'original qualified complete producer')


def run_bound_roundtrip(contract, evidence, service, output, fresh_context):
    """Future real owned path; caller owns final source gate and DB closure.

    On any exception this function does not call owner.close/release, does not
    retry, and does not invoke inverse. A failed/UNKNOWN original owner must be
    inspected under its original identity. This is not a live model writer.
    """
    packet, parent, candidate = bind_candidate(contract, evidence)
    from hepta.hia_agent_service import HIAAgentService
    from hepta.hia_owned_leases import OwnedSlotLeases
    from tools.hia_agent_native_qualification import ToolClient

    need(type(service) is HIAAgentService, 'actual qualified HIA service type')
    need(service.identities == contract['expected_installation'] and
         all(getattr(service, name) is None for name in ('producer',
         'scalar_call_execution', 'hosted_scalar', 'typed_workspace',
         'complete_pipeline_source', '_slot_ledger', '_candidate_budget', '_slot_result')),
         'original qualified direct backend and ownership path')
    frozen_contract = canonical(contract)
    before_pins = {name: identity(raw) for name, raw in evidence.items()}
    output = Path(output)
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
         and not output.exists(), 'new ordinary output directory')
    output.mkdir(mode=0o700, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    result = {'schema': 'hepta.bias3-owned-roundtrip-component-result.v1',
              'passed': False, 'phase': 'qualified_origin', 'decision': None,
              'adoption_authority': None, 'quality_evaluated': False,
              'production_eligible': False, 'checkpoint_writes': 0,
              'isolated_kernel_slot_adoptions': 0, 'owned_invoke_attempts': 0,
              'complete_owned_records': 0, 'confirmed_native_returns': 0,
              'actual_native_entrypoint_count': 0, 'inverse_attempted': False,
              'cleanup_attempted': False, 'cleanup_confirmed': False,
              'lease_retained_after_failure': None, 'new_Core': 0,
              'new_compile': 0, 'new_borrowed_native': 0, 'fresh_admission_passed': False,
              'new_oracle': 0, 'new_model': 0, 'TEST_reads': 0,
              'no_automatic_retry': True, 'same_live_allocation_claim': False}
    owner = journal = binding = lease = None
    captures, completed = [], {}
    def write(name, value):
        raw = value if type(value) is bytes else canonical(value) + b'\n'
        need(len(raw) <= 8 << 20, 'bounded component receipt')
        path = output / name
        need(not Path(name).is_absolute() and '..' not in Path(name).parts,
             'ordinary fixed artifact name')
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        return identity(raw)
    try:
        write('CONTRACT.json', frozen_contract)
        write('INPUT_PINS_BEFORE.json', before_pins)
        qualified = json.loads(evidence['QUALIFICATION_RESULT.json'])
        qualified_protocol = json.loads(evidence['QUALIFICATION_PROTOCOL.json'])
        need(qualified['protocol'] == before_pins['QUALIFICATION_PROTOCOL.json'] and
             qualified_protocol['new_sources']['BIAS3_PATCH.hia'] ==
             before_pins['KERNEL_SOURCE.hia'] and
             before_pins['KERNEL_SOURCE.hia']['sha256'] == contract['kernel']['source_sha256'] and
             qualified_protocol['expected_research_installation'] ==
             contract['expected_installation'] and qualified_protocol['core_step_profile'] ==
             contract['core_step_profile'], 'qualified source/protocol/installation association')
        gate = json.loads(evidence['FINAL_GATE_RESULT.json'])
        terminal_ok(json.loads(evidence['QUALIFICATION_TERMINAL.json']),
                    contract['qualification_producer'])
        terminal_ok(json.loads(evidence['FINAL_GATE_TERMINAL.json']),
                    contract['qualification_gate_producer'])
        need(qualified.get('passed') is True and qualified.get('phase') == 'complete'
             and qualified.get('Core_top_level_cases') == 60
             and qualified.get('native_top_level_calls') == 60
             and qualified.get('oracle_top_level_cases') == 30
             and not qualified.get('failures') and gate.get('passed') is True
             and gate.get('input_pins_after') is True and
             gate['producer_identity'] == contract['qualification_producer'],
             'same completed thirty-case five-buffer component qualification')
        need({k: gate['complete_output']['records']['RESULT.json'][k]
              for k in ('bytes', 'sha256')} == before_pins['QUALIFICATION_RESULT.json'],
             'closed qualification directory includes original result')
        build, evaluation, core, encoding = (json.loads(evidence[name]) for name in
            ('BUILD_RECEIPT.json', 'EVALUATION.json', 'CORE_VERIFICATION.json', 'ENCODING.json'))
        image_ref = build['native_artifact']
        image, metadata = capture_artifact(service, image_ref, 'native', captures)
        need(identity(image) == contract['kernel']['image'] == qualified['native_image']
             and build['core_sha256'] == contract['kernel']['core_sha256']
             and hashlib.sha256(canonical(metadata)).hexdigest() ==
             contract['kernel']['metadata_sha256'] and metadata.get('output_kind') == 'shared'
             and FUNCTION in metadata.get('signatures', {}) and
             evaluation['candidate_artifact'] == evaluation['baseline_artifact'] == image_ref
             and evaluation['outcome'] == 'unchanged', 'actual qualified image/metadata/evaluation')
        write('KERNEL_METADATA_BEFORE.json', metadata)
        with service.store.lock:
            need(service.store.db.execute('SELECT count(*) FROM slots').fetchone()[0] == 0,
                 'fresh qualified service copy must have no slot')
        need(all(not rows for rows in owned_rows(service, contract['owner']).values()),
             'fresh owner; no resumed or replayed task')
        journal = (output / 'HIA_TOOL_JOURNAL.jsonl').open('xb')
        def record(value):
            journal.write(canonical(value) + b'\n'); journal.flush(); os.fsync(journal.fileno())
        client = ToolClient(service.call, validate=True, journal=record)
        build, evaluation, core, encoding = fresh_context.refresh(
            contract, evidence, service, client, build, metadata, captures,
            capture_artifact, write, result)
        image_ref = build['native_artifact']
        recheck_artifacts(service, captures)
        need(result['fresh_admission_passed'] is True, 'fresh context gate before owned activity')
        plan = {'schema': 'hepta.bias3-owned-byte-roundtrip-plan.v1',
                'contract': identity(frozen_contract), 'operation_key': contract['operation_key'],
                'function': FUNCTION, 'packet': before_pins['PACKET.bin'],
                'parent': before_pins['PARENT4.bin'], 'candidate': before_pins['CANDIDATE4.bin'],
                'maximum_owned_invocations': 2, 'production_model_write': False,
                'fresh_context': build['context'], 'fresh_native_artifact': image_ref,
                'saved_refusal_admission_separate_from_candidate': True}
        write('PLAN.json', plan)
        result['phase'] = 'isolated_kernel_adoption'
        adoption = client.result('hia_adopt', {'catalog_sha256': service.catalog_sha256,
            'request_key': contract['operation_key'] + '/adopt', 'context': build['context'],
            'target_slot': contract['slot'], 'expected_current': {'generation': '0', 'epoch': '0'},
            'candidate_artifact': image_ref, 'evaluation_receipt': evaluation['evaluation_receipt'],
            'verification_receipts': [core['verification_receipt'], encoding['verification_receipt']]})
        write('KERNEL_ADOPTION.json', adoption)
        need(adoption['current'] == {'generation': '1', 'epoch': '1'} and
             adoption['active_artifact'] == image_ref, 'new isolated kernel generation')
        result['isolated_kernel_slot_adoptions'] = 1
        binding = {'schema': 'hepta.bias3-owned-byte-roundtrip-binding.v1',
                   'plan_sha256': hashlib.sha256(canonical(plan)).hexdigest(),
                   'contract': identity(frozen_contract), 'kernel': contract['kernel'],
                   'fresh_context': build['context'], 'actual_native_artifact': image_ref}
        write('OWNER_BINDING.json', binding)
        expected = {contract['acquire_request_id']: {'target_slot': contract['slot'],
                    'expected_generation': '1', 'expected_artifact': image_ref}}
        write('ACQUISITION_INTENT.json', expected)
        owner = service.owned_slot_leases(contract['owner'], binding)
        lease = owner.acquire(contract['acquire_request_id'], contract['slot'],
                              expected_generation='1', expected_artifact=image_ref)
        write('ACQUISITION_DONE.json', lease)
        need(generation(lease['generation']) == '1' and lease['artifact'] == image_ref
             and lease['slot'] == contract['slot'], 'genuine original string-generation lease')
        def invoke_once(label, request_id, inputs):
            need(len(inputs) == 5 and all(type(b) is bytes and len(b) == n
                 for b, n in zip(inputs, SIZES)), 'fixed full input buffers')
            arguments = [{'bytes_hex': raw.hex()} for raw in inputs]
            intent = {'request_id': request_id, 'session_id': contract['session_id'],
                      'plan_sha256': binding['plan_sha256'],
                      'params': {'role': 'research_bias3_byte_roundtrip',
                                 'function': FUNCTION, 'arguments': arguments}}
            write(label + '/CALL.intent.json', intent)
            result['phase'] = label
            result['owned_invoke_attempts'] += 1
            result['actual_native_entrypoint_count'] = None
            write(label + '/BEFORE_INVOKE.json', result)
            native_start = time.monotonic()
            response = owner.invoke(contract['acquire_request_id'], request_id, FUNCTION, arguments)
            elapsed = time.monotonic() - native_start
            write(label + '/CALL.done.json', {
                'request_sha256': hashlib.sha256(canonical(intent)).hexdigest(), 'result': response})
            result[label + '_native_wall_seconds'] = elapsed
            result['last_native_status'] = response.get('status')
            result['last_native_termination_confirmed'] = response.get('termination_confirmed')
            completed[request_id] = (arguments, copy_json(response))
            rows = owned_rows(service, contract['owner'])
            write(label + '/OWNED_ROWS.json', rows)
            check_complete_owned(rows, contract, lease, completed)
            result['complete_owned_records'] = len(completed)
            # Complete SQL can retain a confirmed fault. It is not by itself
            # evidence that the native function returned, or even was entered.
            if response.get('status') == 'returned' and response.get('termination_confirmed') is True:
                result['confirmed_native_returns'] += 1
                result['actual_native_entrypoint_count'] = result['confirmed_native_returns']
            status, buffers = capture_buffers(service, response, lease, inputs,
                                               captures, write, label)
            result[label + '_returned_status'] = status
            need(status == 0 and buffers[4] == (1).to_bytes(8, 'little'),
                 label + ' patch or exact-radius refusal')
            return buffers

        initial = (packet, parent, parent, bytes([0xa5]) * 3168, SENTINEL)
        forward = invoke_once('forward', contract['forward_request_id'], initial)
        need(forward[2] == candidate and forward[2][24:] == parent[24:],
             'forward complete32 candidate and original belief identity')
        result['forward_candidate_bytes'] = identity(forward[2])
        result['forward_byte_gate_passed'] = True
        recheck_artifacts(service, captures)
        need(canonical(contract) == frozen_contract and
             {name: identity(raw) for name, raw in evidence.items()} == before_pins and
             service.identities == contract['expected_installation'], 'before inverse source identities')
        # The inverse is a new genuine invocation with the ACTUAL forward
        # returned bytes, not a host replacement of the previous model buffer.
        inverse_packet = reverse_packet(forward[0])
        need(reverse_packet(inverse_packet) == packet, 'exact packet involution')
        write('INVERSE_PACKET.bin', inverse_packet)
        result['inverse_attempted'] = True
        inverse = invoke_once('inverse', contract['inverse_request_id'],
            (inverse_packet, forward[2], forward[2], bytes([0xa5]) * 3168, SENTINEL))
        need(inverse[2] == parent and inverse[2][24:] == parent[24:],
             'independently returned complete32 original bytes restored')
        result['restored_parent_bytes'] = identity(inverse[2])
        result['complete32_restore_passed'] = True
        recheck_artifacts(service, captures)
        need(canonical(contract) == frozen_contract and
             {name: identity(raw) for name, raw in evidence.items()} == before_pins and
             service.identities == contract['expected_installation'], 'all component after identities')
        write('INPUT_PINS_AFTER.json', before_pins)
        result['all_component_inputs_after_match'] = True
        result['phase'] = 'confirmed_roundtrip_cleanup'
        result['cleanup_attempted'] = True
        cleanup = owner.close(expected_acquisitions=expected)
        write('OWNER_CLOSE.json', cleanup)
        observed = OwnedSlotLeases.observe(service, contract['owner'], binding)
        write('OWNER_AFTER.json', observed)
        need(cleanup['closed'] is True and observed['closed'] is True and
             observed['pending_invocations'] == [] and observed['completed_invocations'] == 2,
             'confirmed final owned closure')
        result['cleanup_confirmed'] = True
        with service.store.lock:
            result['active_leases_after'] = service.store.db.execute(
                'SELECT count(*) FROM leases WHERE active=1').fetchone()[0]
        need(result['active_leases_after'] == 0, 'isolated service has no active lease')
        result['passed'] = True
        result['phase'] = 'complete_owned_bytes_only'
    except BaseException as error:
        result['passed'] = False
        result['failed_phase'] = result['phase']
        result['phase'] = 'failed_or_incomplete'
        result['error'] = {'type': type(error).__name__, 'message': str(error)}
        # No inverse, retry, owner.close or owner.release in this path.
        # The authoritative returned/faulted/termination fields remain intact.
    finally:
        if binding is not None:
            try:
                observed = OwnedSlotLeases.observe(service, contract['owner'], binding)
                write('FINAL_READONLY_OWNER.json', observed)
                write('FINAL_READONLY_OWNED_ROWS.json', owned_rows(service, contract['owner']))
                if not result['passed']:
                    result['lease_retained_after_failure'] = any(
                        x['state'] == 'active' for x in observed['leases'])
                result['pending_invocations_after'] = observed['pending_invocations']
            except BaseException as error:
                result['passed'] = False
                result['final_observation_error'] = {'type': type(error).__name__,
                                                     'message': str(error)}
        if journal is not None:
            try:
                journal.flush(); os.fsync(journal.fileno()); journal.close()
            except BaseException as error:
                result['passed'] = False
                result['journal_close_error'] = {'type': type(error).__name__, 'message': str(error)}
        result['wall_seconds'] = time.monotonic() - started
        result['coordinator_CPU_seconds'] = time.process_time() - cpu
        result['final_process_and_source_gate_pending'] = True
        result['scope'] = ('fresh official admission uses saved refusal; actual two owned calls remain '
                           'staged returned-byte lineage roundtrip only; no same live allocation, '
                           'checkpoint writer, quality or model-adoption authority')
        if not result['passed']:
            result['phase'] = 'failed_or_incomplete'
        write('COMPONENT_RESULT.json', result)
    return result
