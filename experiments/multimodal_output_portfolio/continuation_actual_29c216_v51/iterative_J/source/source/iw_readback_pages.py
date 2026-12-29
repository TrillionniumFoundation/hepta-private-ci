"""Complete readback metadata in fixed pages, using the ORIGINAL typed codec.

This does not increase any inherited graph/evidence/file/CPU limit. It emits
one final logical ACK under the original label, after every page's complete
typed word/alias comparison has become durable. Pages are not science calls.
"""
import gh_io as io
import gc_contract as C
from tl_report_shape import REPORTS_PER_PAGE, MAX_REPORTS, validate, shape, page_shape

PAGE_SCHEMA = 'ndu.text-law.full-readback-page.v1'
ROOT_SCHEMA = 'ndu.text-law.complete-readback-pages.v1'
PAGE_FILE_BYTES = 65536


def write_page_file(store, path, value):
    raw = io.json_bytes(value)
    if len(raw) > PAGE_FILE_BYTES: raise ValueError('Fixed 64KiB page descriptor/comparison bound')
    return store._write(path,raw)


def publish(value, *, endpoint, capture, store):
    if endpoint not in ('before','after') or capture.store is not store:
        raise ValueError('Same actual capture/store and fixed endpoint')
    counts = validate(value)
    cutoff = len(store.entries)
    if value['logical_captures'] != cutoff or store.phase != endpoint + '_closed':
        raise ValueError('Complete readback of the current exact pre-target prefix')
    original_shape = shape(value)
    # The complete original result remains in memory until all fixed pages
    # and their word/alias comparisons have been read back and retained.
    reports = value['reports']; pages = []
    io.directory(store.root / 'readback_pages')
    io.directory(store.root / 'readback_pages' / endpoint, exclusive=True)
    for number, start in enumerate(range(0, len(reports), REPORTS_PER_PAGE)):
        store.gate()
        part = reports[start:start+REPORTS_PER_PAGE]
        expected = page_shape(part)
        graph = store._encode(part)  # unchanged per-graph 2 MiB / 8 / pool bounds
        if (graph['node_count'] != expected['nodes']
                or graph['node_lines_sha256'] != expected['node_lines_sha256']
                or sum(p['node_bytes'] for p in graph['parts']) != expected['node_bytes']):
            raise ValueError('Metadata shape grammar must match the actual original Encoder')
        path = 'readback_pages/%s/%04d.json' % (endpoint, number)
        record = {'schema':PAGE_SCHEMA,'endpoint':endpoint,'run_identity':store.run_identity,
            'phase_id':store.phase,'page_index':number,'report_start':start,
            'report_stop':start+len(part),'source_capture_cutoff':cutoff,'graph':graph}
        pin = write_page_file(store,path,record)
        comparison_path = 'readback_pages/%s/%04d.comparison.json' % (endpoint, number)
        try:
            comparison = {'page':dict(path=path,**pin),'passed':True,
                'complete_original_comparison':store._compare(graph,part),
                'original_report_objects_not_copied_or_rounded':True}
        except BaseException as primary:
            store.failed = True
            try:
                write_page_file(store,comparison_path,{'page':dict(path=path,**pin),
                    'passed':False,'error':repr(primary)})
            except BaseException as secondary:
                primary.add_note('Readback page failure retention also failed: '+repr(secondary))
            raise
        cp = write_page_file(store,comparison_path,comparison)
        pages.append({'page':dict(path=path,**pin),'comparison':dict(path=comparison_path,**cp),
                      'start':start,'stop':start+len(part)})
    summary = {'schema':ROOT_SCHEMA,'endpoint':endpoint,'run_identity':store.run_identity,
        'phase_id':store.phase,'source_capture_cutoff':cutoff,
        'original_field_order':tuple(value),
        'original_header':{k:v for k,v in value.items() if k!='reports'},
        'original_complete_shape':original_shape,'report_counts':counts,
        'reports_per_page':REPORTS_PER_PAGE,'maximum_reports':MAX_REPORTS,
        'pages':tuple(pages),'all_page_comparisons_durable':True,
        'passed':value['passed'],'model_or_codec_replays':value['model_or_codec_replays'],
        'live_constructors':value['live_constructors'],
        'full_original_reassembled_type_order_and_alias_contract':True}
    page_shape(summary)
    # No page enters the ordinary entry list, so the prefix and final ACK
    # count are identical to the old one-return call site.
    if len(store.entries) != cutoff: raise ValueError('Metadata pages cannot create science captures')
    return C.keep(capture.snapshot,'iw.pre_target_full_readback',summary)
