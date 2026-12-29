"""Independent saved-only reconstruction of the complete page-backed return.

Each report is joined to the reader's independently validated earlier graph,
or to its exact prefix-reachable dense/stencil catalog. No model replay.
"""
from saved_graph import GraphView
from reader_io import require, same, pin
from tl_report_shape import REPORTS_PER_PAGE, MAX_REPORTS, validate, shape, page_shape
PAGE_SCHEMA = 'ndu.text-law.full-readback-page.v1'
ROOT_SCHEMA = 'ndu.text-law.complete-readback-pages.v1'
PAGE_FILE_BYTES = 65536


class PageAudit:
    def __init__(self, check, index, view, run_identity, stencil_reports):
        self.check, self.index, self.view = check, index, view
        self.run_identity = run_identity
        self.node_blobs = {}; self.graph_ids = set()
        self.stencil_reports = stencil_reports
        self.entry_shapes = {}; self.dense_keys = set(); self.stencil_keys = set()
        self.admitted = {}; self.files = set()

    def record(self, sequence, record, typed, expanded):
        value = {'entry':sequence,'typed':typed,
            'stencil_instances':len(record['stencil_instances']),'dense_tuple_expansion':expanded}
        self.entry_shapes[sequence] = shape(value)
        self.dense_keys.update(r['key'] for r in record['dense_instances'])
        self.stencil_keys.update(r['key'] for r in record['stencil_instances'])

    def _read(self, reference, expected_path):
        if type(reference) is not dict or set(reference) != {'path','bytes','sha256'}:
            raise ValueError('Complete original page file descriptor')
        if reference['path'] != expected_path or expected_path in self.files:
            raise ValueError('Every declared page original is used exactly once')
        self.files.add(expected_path)
        raw = self.view.a.raw('evidence/'+expected_path)
        require(len(raw) <= PAGE_FILE_BYTES and pin(raw) == {k:reference[k] for k in ('bytes','sha256')}, 'Full exact 64KiB metadata page')
        from inert_json import parse_json
        return parse_json(raw)

    def verify(self, entry, value):
        expected_keys = {'schema','endpoint','run_identity','phase_id','source_capture_cutoff',
            'original_field_order','original_header','original_complete_shape','report_counts',
            'reports_per_page','maximum_reports','pages','all_page_comparisons_durable','passed',
            'model_or_codec_replays','live_constructors','full_original_reassembled_type_order_and_alias_contract'}
        endpoint = value.get('endpoint'); cutoff = entry['sequence']-1
        if (type(value) is not dict or set(value) != expected_keys or value['schema'] != ROOT_SCHEMA
                or endpoint != 'before' or endpoint in self.admitted
                or value['run_identity'] != self.run_identity or value['phase_id'] != endpoint+'_closed'
                or entry['phase'] != endpoint+'_closed' or value['source_capture_cutoff'] != cutoff
                or set(self.entry_shapes) != set(range(1,cutoff+1))
                or value['reports_per_page'] != REPORTS_PER_PAGE or value['maximum_reports'] != MAX_REPORTS
                or value['all_page_comparisons_durable'] is not True
                or value['full_original_reassembled_type_order_and_alias_contract'] is not True):
            raise ValueError('Exact complete page summary and the earlier capture prefix')
        header = value['original_header']
        if header['logical_captures'] != cutoff or value['passed'] is not header['passed']:
            raise ValueError('Readback receipt cannot describe a future/partial capture set')
        dense_keys = sorted(self.dense_keys); stencil_keys = sorted(self.stencil_keys)
        if (header['complete_dense_tuple_contents'] != len(dense_keys)
                or header['complete_external_graphs'] != len(stencil_keys)):
            raise ValueError('Prefix-reachable original catalogs, not future INDEX extras')
        total = len(dense_keys)+len(stencil_keys)+cutoff
        pages = value['pages']
        if (type(pages) is not tuple or not 1 <= total <= MAX_REPORTS
                or len(pages) != (total+REPORTS_PER_PAGE-1)//REPORTS_PER_PAGE):
            raise ValueError('All and only fixed complete metadata pages')
        all_reports = []
        for i, reference in enumerate(pages):
            self.check()
            start, stop = i*REPORTS_PER_PAGE, min(total,(i+1)*REPORTS_PER_PAGE)
            if set(reference) != {'page','comparison','start','stop'} or (reference['start'],reference['stop']) != (start,stop):
                raise ValueError('No gaps, overlap, reordering or omitted page suffix')
            path = 'readback_pages/%s/%04d.json' % (endpoint,i)
            record = self._read(reference['page'],path)
            wanted = {'schema':PAGE_SCHEMA,'endpoint':endpoint,'run_identity':self.run_identity,
                'phase_id':endpoint+'_closed','page_index':i,'report_start':start,'report_stop':stop,
                'source_capture_cutoff':cutoff}
            if set(record) != set(wanted)|{'graph'} or any(record[k] != v for k,v in wanted.items()):
                raise ValueError('Complete original page identity and time/cutoff')
            graph = dict(record['graph']); graph['parts'] = tuple(graph['parts'])
            if (len(graph['parts']) > 8
                    or sum(p['node_bytes'] for p in graph['parts']) > 2*(1<<20)
                    or graph['stats']['independent_array_word_bytes'] != 0
                    or graph['stats']['independent_immutable_byte_bytes'] != 0):
                raise ValueError('Unchanged original per-graph envelope; metadata has no hidden pools')
            gv = GraphView(graph,self.view.part)
            try:
                typed = gv.validate(); part = gv.materialize()
                if type(part) is not tuple or len(part) != stop-start: raise ValueError('Original report tuple slice')
                exact = page_shape(part)
                if (exact['node_lines_sha256'] != graph['node_lines_sha256']
                        or exact['nodes'] != graph['node_count']
                        or exact['node_bytes'] != sum(p['node_bytes'] for p in graph['parts'])):
                    raise ValueError('Every metadata page node word reconstructed exactly')
                comparison = self._read(reference['comparison'],
                    'readback_pages/%s/%04d.comparison.json' % (endpoint,i))
                original = comparison['complete_original_comparison']
                if (comparison['page'] != reference['page'] or comparison['passed'] is not True
                        or comparison['original_report_objects_not_copied_or_rounded'] is not True
                        or not same(original['typed'],typed) or original['original']['passed'] is not True
                        or original['original']['full_original_words'] is not True
                        or original['original']['new_owner_seal_or_forward'] is not False):
                    raise ValueError('Actual original comparison preceded the final durable ACK')
                require(graph['logical_id'] not in self.graph_ids, 'Each metadata page has a fresh original graph identity')
                self.graph_ids.add(graph['logical_id'])
                for desc in graph['parts']: self.node_blobs[desc['node_sha256']] = desc['node_bytes']
                all_reports.extend(part)
            finally: gv.close()
        if set(value['original_field_order']) != set(header)|{'reports'} or len(value['original_field_order']) != len(header)+1:
            raise ValueError('Original root mapping order and all fields')
        restored = {k:tuple(all_reports) if k=='reports' else header[k] for k in value['original_field_order']}
        counts = validate(restored)
        if counts != value['report_counts'] or shape(restored) != value['original_complete_shape']:
            raise ValueError('Complete original type/order/alias/node-stream identity')
        for position, item in enumerate(restored['reports']):
            if position < len(dense_keys):
                key = dense_keys[position]; actual = self.index['dense_tuples'][key]
                expected = {'dense_tuple':key,'kind':actual['kind'],'count':actual['count'],
                    'raw_bytes':actual['raw']['bytes'],'complete_word_readback':True}
                expected_shape = shape(expected)
            elif position < len(dense_keys)+len(stencil_keys):
                key = stencil_keys[position-len(dense_keys)]
                expected_shape = shape({'stencil':key,'typed':self.stencil_reports[key]})
            else:
                sequence = position-len(dense_keys)-len(stencil_keys)+1
                expected_shape = self.entry_shapes[sequence]
            if shape(item) != expected_shape:
                raise ValueError('Saved report differs from independent complete prior-graph validation')
        self.admitted[endpoint] = {'sequence':entry['sequence'],'pages':len(pages),
            'reports':total,'source_capture_cutoff':cutoff,'original_complete_shape':value['original_complete_shape']}
        self.check()

    def finish(self, actual_archive_names, endpoint):
        if set(self.admitted) != ({'before'} if endpoint else set()):
            raise ValueError('One complete pre-target page return per actual endpoint, none in origin')
        observed = {n.removeprefix('evidence/') for n in actual_archive_names if n.startswith('evidence/readback_pages/')}
        if observed != self.files: raise ValueError('No unused or unbound external metadata file')
        return {'endpoints':self.admitted,'external_original_files':len(self.files),
                'original_report_graphs_reconstructed':len(self.admitted),'model_or_codec_replay':0}
