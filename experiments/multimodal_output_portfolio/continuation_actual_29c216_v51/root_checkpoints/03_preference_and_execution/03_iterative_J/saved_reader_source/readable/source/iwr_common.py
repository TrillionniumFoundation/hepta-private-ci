"""Saved PROJECT causal joins only. No sum/proposal/gradient/QP reevaluation."""
from collections import Counter
from inert_json import parse_json
from reader_io import require, pin, same, canonical
from saved_words import WordArray

COLUMNS = ('J', 'H_T', 'H_I', 'H_A', 'H_V')
PARAMETER = 'language_model.embedding_projection.weight'
FORWARD = '08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a'
REPLAY = '3e7cd4b459033deaa4e36bbb0fe4515db5c2812b175ae1559b289a74458a0553'
POINT = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
PACKETS = ('d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
           '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406')


def descriptor(raw, source):
    require(pin(raw) == {k: source[k] for k in ('bytes', 'sha256')}, 'Full saved source descriptor')


def baseline(ret, binding):
    values = {}
    for name in ('RESULT', 'INDEX', 'BINDING'):
        v = ret.one('sw.baseline.' + name + '.original')
        require(v['source'] == binding['baseline'][name.lower()], 'Frozen old baseline descriptor')
        descriptor(v['raw'], v['source']); values[name] = parse_json(v['raw'])
    point, old_index, old_binding = (values[k] for k in ('RESULT', 'INDEX', 'BINDING'))
    require(point['passed'] is True and point['source_manifest_sha256'] == POINT
            and old_binding['source_manifest_sha256'] == POINT
            and point['run_identity'] == binding['baseline']['binding']['sha256'] == old_index['run_identity']
            and point['native_terminal_complete'] is True and point['native_commands'] == 18
            and point['actual_native_VJP_calls'] == 8 and old_index['failed'] is False
            and old_index['complete_readback']['passed'] is True, 'Actual saved completed point source')
    wanted = {'encoder_gc.fixed_profile': 1, 'encoder_gc.native_actual_binding': 1,
              'encoder_gc.actual_same_point_objective': 1,
              'encoder_gc.complete_same_point_return': 1, 'gc.J.row': 2}
    selected = {k: [] for k in wanted}; by_seq = {e['sequence']: e for e in old_index['entries']}
    for seq in ret.series('sw.baseline.original_selected_return', 6):
        v = ret.value(seq); e = v['original_entry']; identity = v['original_record_identity']
        require(e == by_seq[e['sequence']] and e['label'] in wanted
                and identity == {'run_identity': point['run_identity'], 'phase': e['phase']},
                'Selected original point entry/INDEX identity')
        selected[e['label']].append(v['value'])
    require({k: len(v) for k, v in selected.items()} == wanted, 'All six source-selected originals')
    complete = selected['encoder_gc.complete_same_point_return'][0]
    require(all(k in point and same(v, point[k]) for k, v in complete.items()), 'Full old point return/public join')
    require(same(selected['encoder_gc.actual_same_point_objective'][0], point['objective']), 'Same old whole objective')
    fixed = selected['encoder_gc.fixed_profile'][0]; rows = selected['gc.J.row']
    require(fixed['source_manifest_sha256'] == POINT and same(fixed['shared_weight'], point['shared_projection'])
            and same([r['row_identity'] for r in rows], point['objective']['row_identities']), 'Same fixed W/fee-row order')
    joined = ret.one('sw.baseline.joined')
    require(same(joined, {'point': point, 'fixed': fixed, 'fees': [r['fees'] for r in rows],
        'native': selected['encoder_gc.native_actual_binding'][0], 'origin': binding['baseline'],
        'binding': old_binding, 'selected_original_count': 6, 'full_prior_archive_admission_performed_here': False}),
        'Complete saved baseline join')
    tickets = point['row_column_tickets']
    require(len(tickets) == 10 and {(x['column'], x['row']) for x in tickets} ==
            {(c, i) for c in COLUMNS for i in range(2)}, 'One ten-ticket same point')
    require(tuple(point['shared_projection']['shape']) == (768, 512), 'Fixed actual PROJECT shape; no expanded workload')
    return point

