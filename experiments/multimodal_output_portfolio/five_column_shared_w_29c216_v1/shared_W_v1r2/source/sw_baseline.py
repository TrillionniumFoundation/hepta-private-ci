"""Selected actual same-point joins; no prior graph is recomputed.

Complete archive/normal admission remains an independent root input. A
selected-graph pass is not a claim to have read every old typed graph.
"""
from pathlib import Path
import sw_contract as R
from sw_sources import canonical


def load(spec, *, retain, check):
    import gc_contract as C
    import eg_contract as old
    from eg_sources import descriptor, parse
    from hl_retention import RetainedView
    import gain_dense as dense
    if type(spec) is not dict or set(spec) != {'result', 'index', 'binding', 'evidence_root'}:
        raise ValueError('Original same-point RESULT and complete INDEX descriptors')
    raw = descriptor(spec['result'], R.META_CAP); point = parse(raw)
    C.keep(retain, 'sw.baseline.RESULT.original', {'source': spec['result'], 'raw': raw})
    raw = descriptor(spec['index'], R.META_CAP); index = parse(raw)
    C.keep(retain, 'sw.baseline.INDEX.original', {'source': spec['index'], 'raw': raw})
    binding_raw = descriptor(spec['binding'], R.META_CAP); binding = parse(binding_raw)
    C.keep(retain, 'sw.baseline.BINDING.original', {'source': spec['binding'], 'raw': binding_raw})
    from sw_sources import pin
    root = Path(spec['evidence_root'])
    if (not root.is_absolute() or root.resolve() != root
            or spec['index']['path'] != str(root / 'INDEX.json')
            or point.get('schema') != old.PROFILE or point.get('passed') is not True
            or point.get('source_manifest_sha256') != R.SAME_POINT_SOURCE
            or point.get('mathematical_scope') != old.SEMANTICS
            or point.get('native_terminal_complete') is not True
            or point.get('native_commands') != 18 or point.get('actual_native_VJP_calls') != 8
            or index.get('failed') is not False or index['complete_readback']['passed'] is not True
            or index['run_identity'] != point['run_identity']
            or pin(binding_raw)['sha256'] != point['run_identity']
            or binding.get('source_manifest_sha256') != R.SAME_POINT_SOURCE
            or binding.get('profile') != old.PROFILE):
        raise ValueError('Actual completed source-matched same-point execution')
    wanted = {'encoder_gc.fixed_profile': 1, 'encoder_gc.native_actual_binding': 1,
        'encoder_gc.actual_same_point_objective': 1,
        'encoder_gc.complete_same_point_return': 1, 'gc.J.row': 2}
    selected = {k: [] for k in wanted}; view = RetainedView(root, index['blobs'])
    for e in index['entries']:
        if e['label'] not in wanted: continue
        check(); record, graph = view.graph(e)
        try:
            graph.validate(); value = graph.materialize()
            value, expansion = dense.expand_inert(value, index['dense_tuples'], view.raw,
                                                   record['dense_instances'])
            if record['stencil_instances']:
                raise ValueError('Compact baseline entries cannot contain undeclared stencils')
            C.keep(retain, 'sw.baseline.original_selected_return', {
                'original_entry': e, 'original_record_identity': {
                    'run_identity': record['run_identity'], 'phase': record['phase']},
                'value': value, 'dense_expansion': expansion})
            selected[e['label']].append(value)
        finally: graph.close()
    if {k: len(v) for k, v in selected.items()} != wanted:
        raise ValueError('Exactly six source-defined baseline originals')
    saved = selected['encoder_gc.complete_same_point_return'][0]
    if any(k not in point or canonical(v) != canonical(point[k]) for k, v in saved.items()):
        raise ValueError('Actual public RESULT includes the complete original point return')
    objective = selected['encoder_gc.actual_same_point_objective'][0]
    if canonical(objective) != canonical(point['objective']):
        raise ValueError('Same full actual baseline objective, not a copied scalar')
    rows = selected['gc.J.row']
    if tuple(v['row_identity'] for v in rows) != tuple(objective['row_identities']):
        raise ValueError('Both original fee rows in actual N2 order')
    fixed = selected['encoder_gc.fixed_profile'][0]
    if (fixed['source_manifest_sha256'] != R.SAME_POINT_SOURCE
            or canonical(fixed['shared_weight']) != canonical(point['shared_projection'])
            or len(point['row_column_tickets']) != 10
            or {(v['column'], v['row']) for v in point['row_column_tickets']} !=
               {(c, i) for c in R.COLUMNS for i in range(2)}):
        raise ValueError('One actual full five-column N2 point and same shared W')
    result = {'point': point, 'fixed': fixed, 'fees': tuple(v['fees'] for v in rows),
        'native': selected['encoder_gc.native_actual_binding'][0],
        'origin': spec, 'binding': binding, 'selected_original_count': 6,
        'full_prior_archive_admission_performed_here': False}
    C.keep(retain, 'sw.baseline.joined', result)
    return result
