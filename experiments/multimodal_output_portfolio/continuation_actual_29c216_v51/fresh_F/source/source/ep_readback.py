"""Whole saved typed-value readback for the new one-packet projection port.

The original n4 reader checks every frame, content hash, typed reference and
ACKed group. This consumer then joins the retained requests and full returns.
It neither imports Torch nor performs a forward, normalization or VJP.
"""
from hashlib import sha256
import math
import struct

from ep_boundary import (PARAMETER, PROFILE, REVISION, canonical, identity,
                         need, validate_ticket, decode_seed)
from ep_bootstrap import parse
from erp_words import decode_capture, TENSOR_FIELDS
from n4_return_pack import RecordReader, parse_json
from n4_return_reader import _index, _expand_capture


def same(a, b):
    """Exact saved types/words; bool and int, and signed zeros, stay distinct."""
    if type(a) is not type(b):
        return False
    if type(a) is float:
        return struct.pack('<d', a) == struct.pack('<d', b)
    if type(a) in (tuple, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    return a == b


def tensor_domains(value):
    if type(value) in (tuple, list):
        for item in value:
            tensor_domains(item)
    elif type(value) is dict:
        if value.get('kind') == 'torch-tensor-values-v1':
            widths = {'torch.float32': 4, 'torch.float64': 8,
                'torch.float16': 2, 'torch.bfloat16': 2, 'torch.int64': 8,
                'torch.int32': 4, 'torch.int16': 2, 'torch.int8': 1,
                'torch.uint8': 1, 'torch.bool': 1}
            raw, shape, stride = value['contiguous_value_bytes'], value['shape'], value['stride']
            need(set(value) == TENSOR_FIELDS and type(raw) is bytes
                 and type(shape) is tuple and type(stride) is tuple
                 and len(shape) == len(stride) and len(shape) <= 8
                 and all(type(n) is int and n >= 0 for n in shape + stride)
                 and value['dtype'] in widths and value['device'] == 'cpu'
                 and value['layout'] == 'torch.strided' and value['byteorder'] == 'little'
                 and math.prod(shape) * widths[value['dtype']] == len(raw) == value['nbytes']
                 and identity(raw)['sha256'] == value['sha256'],
                 'Complete actual CPU tensor words and descriptor')
        elif value.get('kind') == 'numpy-values-v1':
            import numpy as np
            dtype = np.dtype(value['dtype'])
            shape, raw = value['shape'], value['value_bytes']
            need(set(value) == {'kind', 'dtype', 'shape', 'value_bytes'}
                 and not dtype.hasobject and dtype.fields is None
                 and type(shape) is tuple and len(shape) <= 8
                 and all(type(n) is int and n >= 0 for n in shape)
                 and type(raw) is bytes and math.prod(shape) * dtype.itemsize == len(raw),
                 'Complete numeric NumPy saved words')
        for item in value.values():
            tensor_domains(item)


def words(value, shape, dtype='torch.float32'):
    tensor_domains(value)
    need(type(value) is dict and set(value) == TENSOR_FIELDS
         and value['dtype'] == dtype and value['shape'] == tuple(shape),
         'Exact saved tensor domain')
    raw = value['contiguous_value_bytes']
    if dtype in ('torch.float32', 'torch.float64'):
        code = 'f' if dtype == 'torch.float32' else 'd'
        need(all(math.isfinite(x[0]) for x in struct.iter_unpack('<' + code, raw)),
             'All complete saved floating words finite')
    return raw


def complete_readback(root, report, *, check, stage='live', export_tape=False):
    """Read a completed unique store once; successful outer normal is separate."""
    check()
    index = _index(root)
    need(stage in ('live', 'forward') and type(export_tape) is bool
         and (not export_tape or stage == 'forward'), 'Explicit saved-only readback mode')
    expected_count = 47 if stage == 'live' else 42
    need(len(index['captures']) == expected_count and len(index['events']) == 2
         and index['frame_count'] == expected_count + 2, 'Exact complete one-packet typed frontier')
    reader = RecordReader(index['path'])
    retained, manifests, originals = {}, {}, []
    try:
        for name, target in index['captures'].items():
            check()
            expanded = _expand_capture(target, index, reader)
            value = decode_capture(expanded)
            tensor_domains(value)
            retained[name], manifests[name] = value, expanded['manifest']
            originals.append({'name': name, 'frame_sequence': target['frame_sequence'],
                'frame': target['frame'], 'expanded_manifest': identity(canonical(expanded['manifest']))})
        events = []
        for locator in index['events']:
            check()
            events.append(parse_json(reader.raw(locator, locator['sha256'])))
    finally:
        reader.close()

    used = set()
    def named(suffix):
        names = [n for n in retained if n.startswith('ep_') and n.endswith('_' + suffix)]
        need(len(names) == 1, 'One complete named retained value: ' + suffix)
        used.add(names[0])
        return names[0], retained[names[0]]

    def ref(reference):
        need(type(reference) is dict and set(reference) == {'capture', 'receipt'},
             'Complete actual capture reference')
        name = reference['capture']
        need(name in retained, 'Referenced saved capture exists')
        target, receipt = index['captures'][name], reference['receipt']
        expected = {'name': name, 'frame_sequence': target['frame_sequence'],
            'recorded': True, 'durable': True,
            'receipt': dict(target['frame'], frame_sequence=target['frame_sequence'])}
        need(same(receipt, expected), 'Actual immediate fsync/readback ACK equals full original frame')
        used.add(name)
        return name, retained[name]

    expected_fixed = {'projection_new_profile_admission', 'projection_actual_python_binary',
        'projection_actual_eleven_transformer_sources', 'encoder_admitted_original_assets',
        'encoder_actual_transformer_sources', 'encoder_processor_loaded', 'encoder_model_loading_return'}
    need(expected_fixed <= retained.keys(), 'Original environment/loading returns all preserved')
    used.update(expected_fixed)
    admission = retained['projection_new_profile_admission']
    need(admission['profile'] == PROFILE and admission['selected_existing_parameter'] == PARAMETER
         and admission['target_accesses'] == admission['optimizer_steps'] == 0
         and admission['foundation_backbone_trainable'] is False
         and admission['outer_normal_independently_admitted_here'] is False,
         'Explicit numerical profile and retained admission scope')
    need([x['tag'] for x in events] == ['encoder_processor_load_intent', 'encoder_model_load_intent'],
         'Exactly the original two actual load intents')
    _, finish = named('projection_complete_finish' if stage == 'live' else 'projection_forward_finish')
    need(same(finish['portable_preparation_after'], retained['projection_actual_python_binary']),
         'Full saved before/after actual portable preparation and interpreter relation')
    ledger = finish['calls']
    need(ledger['schema'] == 'ndu.encoder-projection-port.actual-calls.v1'
         and ledger['requested'] == (13 if stage == 'live' else 12) and ledger['failed'] is False
         and type(ledger['calls']) is tuple and len(ledger['calls']) == (13 if stage == 'live' else 12),
         'Every new boundary call completed, no inferred calls')
    need(parse(canonical(ledger)) == parse(canonical(report['calls'])),
         'External session report equals saved complete call ledger')
    requests, returns = {}, {}
    roles = ('processor', 'model_forward', 'pooling') * 4 + (('projection_vjp',) if stage == 'live' else ())
    for number, (row, role) in enumerate(zip(ledger['calls'], roles), 1):
        check()
        need(row['id'] == number and type(row['id']) is int and row['role'] == role
             and row['attempted'] is row['returned'] is row['durable'] is True,
             'Actual complete ordered call frontier')
        request_name, request = ref(row['request'])
        return_name, returned = ref(row['return'])
        need(request_name.endswith('_request_' + role) and return_name.endswith('_return_' + role)
             and manifests[request_name]['computation_returned'] is None
             and manifests[return_name]['computation_returned'] == {'id': number, 'role': role, 'returned': True}
             and index['captures'][request_name]['frame_sequence'] < index['captures'][return_name]['frame_sequence'],
             'Original request precedes original full computation return')
        need(type(returned) is dict and set(returned) == {'id', 'role', 'value'}
             and type(returned['id']) is int and returned['id'] == number and returned['role'] == role,
             'Saved return wrapper equals actual call')
        requests[number], returns[number] = request, returned['value']

    _, before = named('projection_parameter_before')
    shape = before['shape']
    need(type(shape) is tuple and len(shape) == 2 and shape[0] == 768
         and type(shape[1]) is int and 1 <= shape[1] <= 2048
         and before['name'] == PARAMETER and before['all_other_parameters_frozen'] is True,
         'Actual existing shared final linear parameter')
    weight = words(before['weight'], shape)
    need(identity(weight) == before['words'] and words(finish['parameter_after'], shape) == weight,
         'Original complete weight bytes unchanged')
    _, live = named('four_mode_live_value_ticket')
    ticket = parse(canonical(live['ticket']))
    validate_ticket(ticket)
    need(ticket['projection_words'] == identity(weight)
         and ticket['source_manifest_sha256'] == admission['source_manifest']['sha256']
         and len(live['modes']) == 4, 'Fresh value ticket is bound to actual source and parameter')
    towers = {'vision': 0, 'audio': 0, 'language': 0}
    tape_rows, tape_refs = [], []
    for mode in range(4):
        check()
        p, m, q = 3 * mode + 1, 3 * mode + 2, 3 * mode + 3
        original = requests[p]['observed']
        need(type(original) is bytes and requests[p]['mode'] == mode
             and sha256(original).hexdigest() == ticket['input_sha256'][mode],
             'Original observed input words equal fresh ticket')
        model_inputs = {k: v for k, v in returns[p].items() if k != 'video_metadata'}
        need(requests[m]['mode'] == mode and requests[m]['input_sha256'] == ticket['input_sha256'][mode]
             and requests[m]['model_revision'] == REVISION and requests[m]['trainable_parameter'] == PARAMETER
             and same(requests[m]['inputs'], model_inputs), 'Actual processor return is complete model input')
        ids = model_inputs['input_ids']
        need(ids['shape'][0] == 1 and len(ids['shape']) == 2 and 1 <= ids['shape'][1] <= 1024,
             'Actual bounded token shape')
        tokens = ids['shape'][1]
        model_return = returns[m]
        fields = model_return['fields'] if 'fields' in model_return else model_return
        words(fields['last_hidden_state'], (1, tokens, 768))
        need(requests[q] == {'mode': mode, 'model_call_id': m, 'input_sha256': ticket['input_sha256'][mode]},
             'Pooling belongs to exact preceding foundation return')
        pooled = returns[q]
        need(set(pooled) == {'mask', 'count', 'pooled', 'norm', 'unit'}, 'Full pooling return preserved')
        words(pooled['mask'], (1, tokens, 1))
        count = struct.unpack('<f', words(pooled['count'], (1, 1)))[0]
        norm = struct.unpack('<f', words(pooled['norm'], (1, 1)))[0]
        need(count > 0 and norm > 1e-12, 'Saved normalization is in the declared non-clamped domain')
        pair = words(pooled['pooled'], (1, 768)) + words(pooled['unit'], (1, 768))
        mode_row = live['modes'][mode]
        _, raw_return = ref(mode_row['return'])
        need(mode_row['mode'] == raw_return['mode'] == mode and mode_row['pair'] == identity(pair)
             and raw_return['raw_and_unit_f32le'] == pair == bytes.fromhex(ticket['raw_unit_pairs_f32le_hex'][mode])
             and raw_return['input_sha256'] == ticket['input_sha256'][mode],
             'Actual full pool tensors equal exported raw/unit words and ticket')
        hook_name, hook = ref(raw_return['projection_inputs'])
        need(type(hook) is tuple and len(hook) == 1 and type(hook[0]) is tuple and len(hook[0]) == 1,
             'One actual preprojection hook return')
        words(hook[0][0], (1, tokens, shape[1]))
        tape_refs.append({'mode': mode, 'preprojection_capture': hook_name,
            'pool_return_capture': ledger['calls'][q-1]['return']['capture'],
            'preprojection_words': identity(hook[0][0]['contiguous_value_bytes'])})
        if export_tape:
            tape_rows.append({'mode': mode, 'preprojection': hook[0][0],
                              'hidden': fields['last_hidden_state'], 'pool': pooled})
        need(raw_return['towers_before'] == towers, 'Exact original tower prefix')
        delta = {'vision': int(mode in (1, 3)), 'audio': int(mode == 2), 'language': 1}
        towers = {key: towers[key] + delta[key] for key in towers}
        need(raw_return['towers_after'] == towers, 'Actual mode tower return counts')

    need(finish['towers'] == report['towers'] == towers == {'vision': 2, 'audio': 1, 'language': 4}
         and finish['optimizer_steps'] == report['optimizer_steps'] == 0
         and finish['assets_after'] == retained['encoder_admitted_original_assets']['assets']
         and finish['sources_after'] == report['transformer_sources_after']
         and finish['package_after'] == report['package_after'], 'Full final source, asset and work closure')
    base_report = {'schema': 'ndu.encoder-projection.complete-typed-readback.v1', 'passed': True,
        'stage': stage, 'captures': len(retained), 'events': len(events), 'frames': index['frame_count'],
        'actual_boundary_calls': len(roles), 'all_tensor_and_byte_records_read': True,
        'whole_journal': {'bytes': index['bytes'], 'sha256': index['sha256']},
        'durability_checkpoint': index['durability_checkpoint'], 'capture_identities': originals,
        'value_ticket_sha256': ticket['ticket_sha256'], 'projection_tape_references': tape_refs,
        'new_model_pool_normalization_or_vjp_calls': 0,
        'outer_normal_and_archive_admission_included': False, 'autograd_graph_restored_from_files': False}
    if stage == 'forward':
        need(used == set(retained), 'Every forward capture is typed-read and assigned to the chain')
        tape = {'schema': 'ndu.encoder-projection.saved-fixed-tower.v1', 'value_ticket': ticket,
                'parameter': before['weight'], 'modes': tuple(tape_rows),
                'origin_readback': base_report} if export_tape else None
        return base_report, tape

    n64, seed64 = named('actual_ndu_f64_seed')
    seed = parse(canonical(seed64['cotangent_ticket']))
    raw64 = decode_seed(ticket, seed)
    need(seed64['all_f64_words'] == raw64, 'Complete original NDU F64 cotangent words')
    n32, seed32 = named('actual_cast_f32_seed')
    need(ref(seed32['seed64_reference'])[0] == n64
         and seed32['cast'] == 'torch CPU float64 to float32'
         and seed32['exact_real_or_IEEE_cast_derivative_claimed'] is False,
         'Explicit F64-to-F32 numerical adapter, not a cast derivative')
    raw32 = words(seed32['seed32'], (4, 1, 768))
    need(ref(requests[13]['seed64'])[0] == n64 and ref(requests[13]['seed32'])[0] == n32
         and requests[13]['value_ticket_sha256'] == ticket['ticket_sha256']
         and requests[13]['cotangent_ticket_sha256'] == seed['cotangent_ticket_sha256']
         and requests[13]['parameter_before'] == identity(weight)
         and requests[13]['four_forward_tapes_consumed_once'] is True,
         'Full real shared VJP request joins the fresh point and actual numerical seeds')
    need(type(returns[13]) is tuple and len(returns[13]) == 1, 'One shared original parameter VJP tensor')
    gradient = words(returns[13][0], shape)
    _, completed = named('projection_pullback_complete')
    need(completed['schema'] == 'ndu.encoder-projection-vjp-return.v1' and completed['profile'] == PROFILE
         and completed['parameter'] == PARAMETER and completed['shape'] == shape
         and completed['gradient_f32le'] == gradient and completed['gradient_words'] == identity(gradient)
         and completed['parameter_words'] == identity(weight)
         and completed['value_ticket_sha256'] == ticket['ticket_sha256']
         and completed['cotangent_ticket_sha256'] == seed['cotangent_ticket_sha256']
         and completed['foundation_backbone_parameter_gradients'] is None
         and completed['hard_codec_or_raw_media_gradient'] is None
         and completed['optimizer_step_performed'] is False
         and completed['IEEE_whole_program_derivative_claimed'] is False,
         'Exported gradient is the complete actual returned tensor, with explicit limits')
    need(used == set(retained), 'Every retained capture is typed-read and assigned to the declared chain')
    return {**base_report, 'cotangent_ticket_sha256': seed['cotangent_ticket_sha256'],
        'gradient_words': identity(gradient), 'saved_f64_seed': identity(raw64), 'saved_f32_seed': identity(raw32),
        'new_model_pool_normalization_or_vjp_calls': 0,
        'outer_normal_and_archive_admission_included': False,
        'autograd_graph_restored_from_files': False}, None
