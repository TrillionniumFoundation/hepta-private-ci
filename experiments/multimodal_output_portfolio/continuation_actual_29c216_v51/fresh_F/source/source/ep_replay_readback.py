"""Complete saved-only replay journal and original-point causal joins."""
from ep_boundary import PARAMETER, canonical, decode_seed, identity, need, validate_ticket
from ep_bootstrap import parse
from ep_readback import same, tensor_domains, words
from erp_words import decode_capture
from n4_return_pack import RecordReader
from n4_return_reader import _index, _expand_capture


def readback_replay(root, result, *, check):
    check()
    index = _index(root)
    need(len(index['captures']) == index['frame_count'] == 29 and len(index['events']) == 0,
         'Complete fixed replay typed frontier')
    records, manifests, identities = {}, {}, []
    reader = RecordReader(index['path'])
    try:
        for name, target in index['captures'].items():
            check()
            expanded = _expand_capture(target, index, reader)
            records[name] = decode_capture(expanded)
            tensor_domains(records[name])
            manifests[name] = expanded['manifest']
            identities.append({'name': name, 'frame': target['frame'],
                               'expanded_manifest': identity(canonical(expanded['manifest']))})
    finally:
        reader.close()
    used = {'projection_replay_admission', 'projection_replay_actual_environment'}
    need(used <= records.keys(), 'Complete replay admission and actual environment originals')
    def named(suffix):
        found = [k for k in records if k.startswith('ep_') and k.endswith('_' + suffix)]
        need(len(found) == 1, 'One full original replay capture: ' + suffix)
        used.add(found[0])
        return found[0], records[found[0]]
    def ref(value):
        need(type(value) is dict and set(value) == {'capture', 'receipt'}
             and value['capture'] in records, 'Real full retained reference')
        name = value['capture']
        target = index['captures'][name]
        expected = {'name': name, 'frame_sequence': target['frame_sequence'],
                    'recorded': True, 'durable': True,
                    'receipt': dict(target['frame'], frame_sequence=target['frame_sequence'])}
        need(same(value['receipt'], expected), 'Actual reference exactly matches acknowledged frame')
        used.add(name)
        return name, records[name]
    _, finish = named('replay_complete_finish')
    ledger = finish['calls']
    need(ledger['requested'] == 9 and ledger['failed'] is False
         and type(ledger['calls']) is tuple and len(ledger['calls']) == 9,
         'All nine new replay calls returned completely')
    request, returned = {}, {}
    roles = ('projection_replay', 'pooling_replay') * 4 + ('projection_vjp',)
    for n, (row, role) in enumerate(zip(ledger['calls'], roles), 1):
        check()
        need(type(row['id']) is int and row['id'] == n and row['role'] == role
             and row['attempted'] is row['returned'] is row['durable'] is True,
             'Actual fixed replay order and full durable frontiers')
        a, req = ref(row['request'])
        b, ret = ref(row['return'])
        need(a.endswith('_request_' + role) and b.endswith('_return_' + role)
             and index['captures'][a]['frame_sequence'] < index['captures'][b]['frame_sequence']
             and manifests[a]['computation_returned'] is None
             and manifests[b]['computation_returned'] == {'id': n, 'role': role, 'returned': True}
             and set(ret) == {'id', 'role', 'value'} and type(ret['id']) is int
             and ret['id'] == n and ret['role'] == role, 'Full actual request/return relation')
        request[n], returned[n] = req, ret['value']
    tape_name, tape = named('replay_complete_original_tape')
    need(tape['schema'] == 'ndu.encoder-projection.saved-fixed-tower.v1'
         and len(tape['modes']) == 4, 'Whole original fixed-tower tape values')
    ticket = parse(canonical(tape['value_ticket']))
    validate_ticket(ticket)
    admission = records['projection_replay_admission']
    # This complete report is JSON metadata. The direct admission keeps its
    # lists; Calls.keep projects the same lists to tuples inside the tape.
    # Canonical JSON compares every original field/value under exactly that
    # documented projection. Tensor and other typed-word joins still use same.
    need(admission['source']['sha256'] == ticket['source_manifest_sha256']
         and admission['forward_journal'] == tape['origin_readback']['whole_journal']
         and canonical(admission['origin_readback']) == canonical(tape['origin_readback'])
         and admission['new_foundation_model_loads'] == admission['new_tower_forwards'] == 0
         and admission['autograd_graph_restored'] is False
         and admission['outer_normal_independently_admitted_here'] is False,
         'Full prior journal value evidence and explicit new execution scope')
    shape = tape['parameter']['shape']
    need(type(shape) is tuple and len(shape) == 2 and shape[0] == 768
         and type(shape[1]) is int and 1 <= shape[1] <= 2048, 'Existing parameter shape')
    weight = words(tape['parameter'], shape)
    need(identity(weight) == ticket['projection_words']
         and words(finish['parameter_after'], shape) == weight, 'Exact original weight unchanged')
    for mode, original in enumerate(tape['modes']):
        check()
        p, q = 2 * mode + 1, 2 * mode + 2
        need(original['mode'] == mode and request[p]['mode'] == mode
             and ref(request[p]['original_tape'])[0] == tape_name
             and request[p]['existing_parameter_name'] == PARAMETER
             and request[p]['parameter_words'] == identity(weight)
             and same(request[p]['preprojection'], original['preprojection']),
             'Replay consumes exactly the full real fixed-tower return and original W')
        tokens = original['preprojection']['shape'][1]
        words(original['preprojection'], (1, tokens, shape[1]))
        words(returned[p], (1, tokens, 768))
        need(same(returned[p], original['hidden'])
             and request[q] == {'mode': mode, 'projection_call_id': p}
             and same(returned[q], original['pool']),
             'Every projected hidden and all five pooling tensor words match the original fresh forward')
        pair = words(returned[q]['pooled'], (1, 768)) + words(returned[q]['unit'], (1, 768))
        need(pair == bytes.fromhex(ticket['raw_unit_pairs_f32le_hex'][mode]),
             'Replay point is identical to the complete original raw/unit ticket')
        _, match = named('replay_output_match_%d' % mode)
        need(match == {'mode': mode, 'all_five_pool_fields_exact': True,
                       'value_ticket_sha256': ticket['ticket_sha256']}, 'Actual retained exact-match return')
    n64, seed64 = named('replay_original_f64_seed')
    seed = parse(canonical(seed64['ticket']))
    raw64 = decode_seed(ticket, seed)
    need(seed64['words'] == raw64, 'Every original F64 cotangent word retained')
    n32, seed32 = named('replay_actual_f32_seed')
    need(ref(seed32['original_f64'])[0] == n64 and seed32['IEEE_cast_derivative_claimed'] is False,
         'Original F64 seed and explicit numerical cast source')
    raw32 = words(seed32['seed'], (4, 1, 768))
    need(ref(request[9]['seed64'])[0] == n64 and ref(request[9]['seed32'])[0] == n32
         and request[9]['value_ticket_sha256'] == ticket['ticket_sha256']
         and request[9]['cotangent_ticket_sha256'] == seed['cotangent_ticket_sha256']
         and request[9]['parameter_words'] == identity(weight)
         and request[9]['new_replayed_forward_graphs'] == 4,
         'Actual same-point shared VJP request includes both full seeds')
    need(type(returned[9]) is tuple and len(returned[9]) == 1, 'One complete real VJP tensor')
    gradient = words(returned[9][0], shape)
    _, final = named('replay_gradient_complete')
    expected_result = dict(result, shape=tuple(result['shape']))
    need(same(final, expected_result) and final['parameter'] == PARAMETER
         and final['gradient_f32le'] == gradient and final['gradient_words'] == identity(gradient)
         and final['value_ticket_sha256'] == ticket['ticket_sha256']
         and final['cotangent_ticket_sha256'] == seed['cotangent_ticket_sha256']
         and final['original_forward_journal'] == admission['forward_journal']
         and final['new_foundation_forwards'] == 0
         and final['new_projection_forwards'] == final['new_pooling_calls'] == 4
         and final['new_shared_vjps'] == 1 and final['optimizer_steps'] == 0
         and final['foundation_backbone_gradient'] is None and final['hard_codec_gradient'] is None
         and final['IEEE_whole_program_derivative_claimed'] is False,
         'Whole returned shared gradient and honest separate replay scope')
    need(same(finish['portable_preparation_after'],
              records['projection_replay_actual_environment']['portable_preparation']),
         'Full saved portable replay environment before/after relation')
    need(used == set(records), 'All replay captures assigned and completely decoded')
    return {'schema': 'ndu.encoder-projection-replay.complete-typed-readback.v1', 'passed': True,
        'captures': 29, 'frames': 29, 'events': 0, 'new_boundary_calls': 9,
        'whole_journal': {'bytes': index['bytes'], 'sha256': index['sha256']},
        'durability_checkpoint': index['durability_checkpoint'], 'captures_read': identities,
        'original_forward_journal': admission['forward_journal'], 'gradient_words': identity(gradient),
        'saved_f64_seed': identity(raw64), 'saved_f32_seed': identity(raw32),
        'new_forward_normalization_or_vjp_calls': 0,
        'outer_normal_and_archive_admission_included': False}
