"""Whole recorder sidecars and 64-row typed pages for the 422-node graph."""
import gc_contract as G
import ds_contract as C

PAGE_ROWS = 64
# Original Recorder.call appends a rejected cap+1 request before failing.
# Keep that complete observed failure row in the sidecar and typed pages.
MAX_ROWS = 12289


def keep(retain, writer, label, record, name):
    C.need(type(record) is dict and type(record.get('rows')) is tuple
           and len(record['rows']) <= MAX_ROWS, 'Whole bounded original recorder, no dropped suffix')
    original = writer.json(name, record)
    pages = []
    for start in range(0, len(record['rows']), PAGE_ROWS):
        value = {'schema': 'ndu.dynamic-share.primitive-ledger.page.v1', 'label': label,
                 'start': start, 'rows': record['rows'][start:start + PAGE_ROWS]}
        receipt = G.keep(retain, label + '.page', value)
        pages.append({'start': start, 'count': len(value['rows']), 'receipt': receipt})
    value = {'schema': 'ndu.dynamic-share.primitive-ledger.v1', 'label': label,
             'header': {k: v for k, v in record.items() if k != 'rows'},
             'row_count': len(record['rows']), 'page_rows': PAGE_ROWS, 'pages': tuple(pages),
             'original': original, 'complete_original_sequence_type': 'tuple',
             'no_primitive_reexecution': True}
    return {'value': value, 'receipt': G.keep(retain, label, value)}
