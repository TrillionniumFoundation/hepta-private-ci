"""Join two complete actual R returns, then add shared-W partials per column.

This is new saved-value numerical work, not a Torch rerun or one cross-process
IEEE derivative. All contextual posterior factors are already in the seeds.
"""
from pathlib import Path
import eg_contract as R
from eg_sources import descriptor, parse, pin


def read_original_R(spec, *, expected, shared_weight, retain, check):
    import gc_contract as C
    from ep_boundary import canonical, decode_seed
    from ep_replay_readback import readback_replay
    from n4_return_reader import _index, _expand_capture
    from n4_return_pack import RecordReader
    from erp_words import decode_capture
    if type(spec) is not dict or set(spec) != {'store', 'journal', 'gradient_reference'}:
        raise ValueError('Complete actual R store, journal pin and gradient reference')
    check(); path = Path(spec['store'])
    if not path.is_absolute() or path.resolve() != path: raise ValueError('Canonical actual R store')
    ref_raw = descriptor(spec['gradient_reference'], 1 << 20); reference = parse(ref_raw)
    C.keep(retain, 'encoder_gc.R.original_reference', {'input': spec, 'raw': ref_raw, 'value': reference})
    index = _index(path)
    if {'bytes': index['bytes'], 'sha256': index['sha256']} != spec['journal']:
        raise ValueError('Exact complete R journal, never an inferred successful job')
    names = [n for n in index['captures'] if n.startswith('ep_') and n.endswith('_replay_gradient_complete')]
    if len(names) != 1: raise ValueError('Exactly one full actual replay gradient return')
    reader = RecordReader(index['path'])
    try:
        expanded = _expand_capture(index['captures'][names[0]], index, reader)
        value = decode_capture(expanded)
    finally:
        reader.close()
    C.keep(retain, 'encoder_gc.R.complete_gradient_before_checks', value)
    complete = readback_replay(path, value, check=check)
    C.keep(retain, 'encoder_gc.R.complete_typed_join', complete)
    bare = {k: v for k, v in value.items() if k != 'gradient_f32le'}
    bare['full_gradient_location'] = 'returns journal: replay_gradient_complete'
    if canonical(bare) != canonical(reference): raise ValueError('Whole external reference equals actual return')
    seed = expected['cotangent_ticket']; ticket = expected['forward_value_ticket']
    seed_words = decode_seed(ticket, seed)
    if (value['value_ticket_sha256'] != ticket['ticket_sha256']
            or value['cotangent_ticket_sha256'] != seed['cotangent_ticket_sha256']
            or value['original_forward_journal'] != expected['forward_journal']
            or complete['saved_f64_seed'] != pin(seed_words)
            or tuple(value['shape']) != tuple(shared_weight['shape'])
            or ticket['projection_words'] != {k: shared_weight[k] for k in ('bytes', 'sha256')}):
        raise ValueError('This row/column seed and the unchanged common W')
    return value, complete


def aggregate_column(point, column, two_replays, *, retain, check):
    import numpy as np
    import gc_contract as C
    if (point.get('schema') != R.PROFILE or point.get('passed') is not True
            or point.get('mathematical_scope') != R.SEMANTICS or column not in R.COLUMNS
            or type(two_replays) not in (list, tuple) or len(two_replays) != 2):
        raise ValueError('Original point and exactly two R partials for one declared column')
    all_tickets = point['row_column_tickets']
    if (len(all_tickets) != 10 or {(x['column'], x['row']) for x in all_tickets} !=
            {(c, i) for c in R.COLUMNS for i in range(2)}):
        raise ValueError('Ten original row/column tickets from the same N2 reverse')
    expected = sorted((x for x in all_tickets if x['column'] == column), key=lambda x: x['row'])
    if tuple(x['forward_value_ticket']['packet_identity'] for x in expected) != R.PACKETS:
        raise ValueError('Both actual rows are necessary for global N2')
    shape = tuple(point['shared_projection']['shape']); values = []; readbacks = []
    for spec, item in zip(two_replays, expected):
        check()
        v, rb = read_original_R(spec, expected=item, shared_weight=point['shared_projection'],
                                retain=retain, check=check)
        values.append(v); readbacks.append(rb)
    if readbacks[0]['whole_journal']['sha256'] == readbacks[1]['whole_journal']['sha256']:
        raise ValueError('Two distinct actual replay journals')
    request = {'column': column, 'operation': 'F32 exact-to-F64 promotion then row0+row1 in F64',
        'source_partial_words': tuple(v['gradient_words'] for v in values),
        'projection_parameter': values[0]['parameter'], 'shape': shape,
        'context_posterior_already_in_seed': True, 'additional_context_average': False,
        'numeric_shared_sum_is_not_one_cross_process_autograd_graph': True}
    C.keep(retain, 'encoder_gc.shared_W_sum.request', request)
    parts = [np.frombuffer(v['gradient_f32le'], dtype='<f4').reshape(shape).astype('<f8') for v in values]
    if any(not np.isfinite(x).all() for x in parts): raise ValueError('Finite complete original partials')
    summed = np.asarray(parts[0] + parts[1], dtype='<f8', order='C')
    rr = C.keep(retain, 'encoder_gc.shared_W_sum.complete_return', {'request': request, 'sum': summed})
    if not np.isfinite(summed).all(): raise ValueError('Sum retained; nonfinite result rejected')
    value = {'schema': 'ndu.encoder-GC.shared-W-column.v1', 'column': column,
        'parameter': values[0]['parameter'], 'shape': shape,
        'gradient_f64le': summed.tobytes(order='C'), 'gradient_words': pin(summed.tobytes(order='C')),
        'sum_receipt': rr, 'row_partial_words': request['source_partial_words'],
        'R_journals': tuple(x['whole_journal'] for x in readbacks),
        'point_source_manifest_sha256': point['source_manifest_sha256'],
        'point_run_identity': point['run_identity'], 'terminal_semantics': R.SEMANTICS,
        'new_forward_or_autograd_calls': 0, 'model_parameter_updates': 0,
        'F64_seed_to_F32_and_Torch_roundoff_bounds': None,
        'hard_codec_or_foundation_backbone_gradient_claim': False}
    ack = C.keep(retain, 'encoder_gc.shared_W_column', value)
    return {'value': value, 'receipt': ack, 'readbacks': tuple(readbacks)}
