"""Fixed five-message conversion and twelve immutable ledger transitions."""
import os
from pathlib import Path
import resource
import time
from wire_bindings import BindingError, FILE_CAP, require, digest
from compact_cli import parse_context
from compact_codec import encode_message, decode_message
from ledger_codec import restore_message, restore_state
from ledger_model import canonical_json, message_wire, state_wire, state_digest
from envelope_ledger import apply


def measure(result, section, label, function):
    row = {'label': label, 'attempted': True, 'completed': False}
    result.setdefault(section, []).append(row)
    started, cpu = time.perf_counter(), time.process_time()
    try:
        answer = function()
        row['completed'] = True
        return answer
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_seconds=time.perf_counter() - started,
                   self_cpu_seconds=time.process_time() - cpu)


def call_api(result, family, label, function):
    counts = result['api_counts'].setdefault(family, {'attempted': 0, 'completed': 0})
    counts['attempted'] += 1
    trace = {}
    row = {'family': family, 'label': label, 'attempted': True,
           'completed': False, 'trace': trace}
    result['api_calls'].append(row)
    started, cpu = time.perf_counter(), time.process_time()
    try:
        answer = function(trace)
        counts['completed'] += 1
        row['completed'] = True
        return answer
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_seconds=time.perf_counter() - started,
                   self_cpu_seconds=time.process_time() - cpu)


def compare(result, label, function):
    row = {'label': label, 'attempted': True, 'completed': False, 'equal': False}
    result['comparisons'].append(row)
    started, cpu = time.perf_counter(), time.process_time()
    try:
        row['equal'] = bool(function())
        row['completed'] = True
        require(row['equal'], 'exact comparison failed: ' + label)
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_seconds=time.perf_counter() - started,
                   self_cpu_seconds=time.process_time() - cpu)


def write_private(directory, name, data, result):
    require(type(data) is bytes and len(data) <= FILE_CAP, 'output file-byte cap')
    require(Path(name).name == name, 'output basename required')
    row = {'name': name, 'attempted': True, 'completed': False}
    result['artifacts'].append(row)
    path = directory / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    row.update(completed=True, bytes=len(data), sha256=digest(data), mode='0o600')
    return row


def convert_and_apply(context_data, wires, initial_wire, expected, profile, directory, result):
    require(len(wires) == 5, 'exactly five distinct messages required')
    context_bytes = canonical_json(context_data)
    context = call_api(result, 'context_parse', 'shared_context',
                       lambda trace: parse_context(context_bytes, trace))
    context_file = write_private(directory, 'CONTEXT_BOOTSTRAP.private.json', context_bytes, result)
    messages, decoded, packets = [], [], []
    for index, wire in enumerate(wires):
        message = call_api(result, 'legacy_message_restore', str(index),
                           lambda trace: restore_message(wire, context, trace=trace))
        messages.append(message)
    for index, message in enumerate(messages):
        packet = call_api(result, 'binary_encode', str(index),
                          lambda trace: encode_message(context, message, trace=trace))
        packets.append(packet)
        write_private(directory, 'MESSAGE_' + str(index) + '.private.hac', packet, result)
    for index, packet in enumerate(packets):
        message = call_api(result, 'binary_decode_rebuild', str(index),
                          lambda trace: decode_message(context, packet, trace=trace))
        decoded.append(message)
        compare(result, 'message_' + str(index) + '_exact_wire_and_object',
                lambda: message == messages[index] and
                canonical_json(message_wire(message)) == canonical_json(wires[index]))
    initial = call_api(result, 'initial_state_restore', 'empty',
                       lambda trace: restore_state(initial_wire, expected_context=context, trace=trace))
    before_initial = measure(result, 'serialization_cost', 'initial_state_hash',
                             lambda: state_digest(initial))
    states, timelines = {}, {}
    for plan, indices in (('forward', (0, 1, 2, 3, 2)),
                          ('reverse', (3, 2, 1, 0)),
                          ('withdrawal', (4, 1, 4))):
        state = states['forward'] if plan == 'withdrawal' else initial
        events = []
        timelines[plan] = events
        result['transition_events'] = timelines
        for offset, index in enumerate(indices):
            event = {'offset': offset, 'message_index': index, 'attempted': True,
                     'completed': False}
            events.append(event)
            new_state = call_api(result, 'ledger_apply', plan + ':' + str(offset),
                                lambda trace: apply(state, decoded[index], trace=trace))
            state = new_state
            event.update(completed=True)
            target = ('full' if (plan == 'forward' and offset >= 3) or
                      (plan == 'reverse' and offset == 3) else
                      'withdrawn' if plan == 'withdrawal' else None)
            if target is not None:
                value = measure(result, 'serialization_cost', plan + ':' + str(offset),
                                lambda: state_digest(state))
                event['after_state_sha256'] = value
                compare(result, plan + ':' + str(offset) + '_old_sealed_state',
                        lambda: value == expected[target])
        states[plan] = state
    compare(result, 'forward_reverse_immutable_state', lambda: states['forward'] == states['reverse'])
    compare(result, 'immutable_initial_state_preserved',
            lambda: state_digest(initial) == before_initial)
    final = {}
    for label in ('forward', 'withdrawal'):
        data = measure(result, 'serialization_cost', label + '_final_wire',
                       lambda: canonical_json(state_wire(states[label])))
        artifact = write_private(directory, label.upper() + '_STATE.private.json', data, result)
        final[label] = {'bytes': len(data), 'sha256': artifact['sha256']}
    result['final_states'] = final
    add_bytes = sum(len(x) for x in packets[:4])
    total_bytes = sum(len(x) for x in packets)
    context_size = len(context_bytes)
    result['wire_sizes'] = {
        'four_add_packet_bytes': add_bytes,
        'removal_packet_bytes': len(packets[4]),
        'five_packet_bytes': total_bytes,
        'shared_context_bootstrap_bytes': context_size,
        'four_add_plus_one_context_bytes': add_bytes + context_size,
        'five_packets_plus_one_context_bytes': total_bytes + context_size,
        'original_four_canonical_JSON_message_bytes': profile['original_four_message_bytes'],
        'original_two_C_D_array_storage_bytes': profile['original_C_D_array_bytes'],
        'packet_bytes_by_index': [len(x) for x in packets],
        'context_bootstrap_sha256': context_file['sha256'],
        'comparison_scope': 'logical payloads only; no transport framing, no physical network'}
    result['fixed_plan'] = {
        'unique_additions': 4, 'unique_removals': 1, 'binary_encodes': 5,
        'binary_decodes_with_rebuild': 5, 'immutable_ledger_transitions': 12,
        'forward_indices': [0, 1, 2, 3, 2], 'reverse_indices': [3, 2, 1, 0],
        'withdrawal_indices': [4, 1, 4]}
    require(result['api_counts']['binary_encode']['completed'] == 5 and
            result['api_counts']['binary_decode_rebuild']['completed'] == 5 and
            result['api_counts']['ledger_apply']['completed'] == 12, 'fixed execution count')
    result['all_exact_comparisons_passed'] = all(
        x['completed'] and x['equal'] for x in result['comparisons'])
    return final
