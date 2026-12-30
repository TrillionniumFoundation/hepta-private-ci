"""Independent DS whole typed/CAS/alias/ACK and three exact sidecar-prefix reads.

The original graph decoder is unchanged. DS capacity and the actual dynamic,
ordinary and fixed_w_dynamic prefix names are explicit; no old trial is admitted.
No producer, live constructor, model, codec or native helper is imported.
"""
from collections import Counter, OrderedDict
import zlib
import gain_dense
from inert_json import parse_json
from saved_graph import GraphView
from saved_words import WordArray
from reader_io import MiB, require, pin, same
import dsr_limits as R

REP = 'ndu.active-mask.lossless-stencil-and-dense-tuple.v1'
EXTERNAL = '__joint_gain_stencil_reference_v1__'


class Retained:
    def __init__(self, archive, run_identity, check, *, endpoint):
        require(endpoint == 'current', 'One declared fixed-W endpoint, not a trial family')
        self.a, self.check, self.endpoint = archive, check, endpoint
        self.index = archive.json('evidence/INDEX.json')
        self.index_pin = archive.hashes['evidence/INDEX.json']
        self.identity = run_identity; self.cache = OrderedDict(); self.cache_bytes = 0
        self.used_blobs = set(); self.values = OrderedDict(); self.checked_graphs = 0
        self.own_ack_occurrences = 0
        x = self.index
        require(x['schema'] == REP and x['run_identity'] == run_identity and x['failed'] is False,
                'Complete successful own retention index')
        require(type(x['entries']) is list and 1 <= len(x['entries']) <= R.MAX_CAPTURES
                and type(x['blobs']) is dict and len(x['blobs']) <= R.MAX_INPUT_FILES
                and type(x['stencils']) is dict and len(x['stencils']) <= 6,
                'Bounded new iterative scope logical/byte envelope')
        require(type(x['candidate_unique_returns']) is int and 0 <= x['candidate_unique_returns'] <= R.MAX_UNIQUE_CANDIDATES,
                'At most1664 dynamic +16 ordinary active +16 common-prefix candidate returns')
        require(sum(v['bytes'] for v in x['blobs'].values()) <= R.RAW_CAP,
                'Full unique uncompressed saved-byte bound')
        self.entries = {e['sequence']: e for e in x['entries']}
        require(len(self.entries) == len(x['entries']) and list(self.entries) == list(range(1, len(self.entries)+1)),
                'Ordered complete entry sequence')
        self.labels = {}
        for e in x['entries']: self.labels.setdefault(e['label'], []).append(e['sequence'])

    def raw(self, desc):
        self.check(); sha = desc['sha256']
        require(sha in self.index['blobs'] and desc == self.index['blobs'][sha], 'Exact registered CAS descriptor')
        require(type(desc['bytes']) is int and 0 <= desc['bytes'] <= 16 * MiB, 'Original complete raw CAS bound')
        self.used_blobs.add(sha)
        if sha in self.cache:
            self.cache.move_to_end(sha); return self.cache[sha]
        name = 'evidence/blobs/' + sha + '.zlib'
        data = self.a.raw(name); require(pin(data) == desc['compressed'], 'Compressed CAS exact pin')
        d = zlib.decompressobj(); raw = d.decompress(data, desc['bytes']+1)
        require(d.eof and not d.unused_data and not d.unconsumed_tail
                and pin(raw) == {'bytes': desc['bytes'], 'sha256': sha}, 'Raw CAS full SHA/EOF')
        self.cache[sha] = raw; self.cache_bytes += len(raw)
        while self.cache_bytes > 96 * MiB:
            _, prior = self.cache.popitem(last=False); self.cache_bytes -= len(prior)
        return raw

    def part(self, desc):
        value = parse_json(self.raw(desc))
        require(set(value) == {'schema', 'logical_id', 'part', 'nodes_jsonl', 'arrays', 'byte_values'},
                'Full fragment source fields')
        arrays = []
        for a in value['arrays']:
            require(set(a) == {'dtype', 'shape', 'raw'}, 'Full original array descriptor')
            arrays.append(WordArray(a['dtype'], a['shape'], self.raw(a['raw'])))
        return dict(value, nodes_jsonl=self.raw(value['nodes_jsonl']), arrays=tuple(arrays),
                    byte_values=tuple(self.raw(p) for p in value['byte_values']))

    def record(self, seq):
        e = self.entries[seq]
        require(e['name'] == '%06d.json' % seq and set(e) == {'name', 'sequence', 'label', 'phase', 'bytes', 'sha256'},
                'Full ordered entry descriptor')
        raw = self.a.raw('evidence/entries/' + e['name'])
        require(pin(raw) == {k: e[k] for k in ('bytes', 'sha256')}, 'Entry full SHA')
        r = parse_json(raw)
        require(set(r) == {'schema', 'sequence', 'phase', 'label', 'run_identity', 'graph',
                          'stencil_instances', 'dense_instances', 'cross_boundary_aliases_rejected',
                          'reused_candidate_entry'}, 'Complete original entry fields')
        require(r['schema'] == REP and r['sequence'] == seq and r['phase'] == e['phase']
                and r['label'] == e['label'] and r['run_identity'] == self.identity
                and r['cross_boundary_aliases_rejected'] is True
                and type(r['stencil_instances']) is list and len(r['stencil_instances']) <= 16,
                'Exact own iterative graph identity')
        reused = r['reused_candidate_entry']
        if reused is not None:
            require(type(reused) is int and 1 <= reused < seq, 'Only an earlier complete actual candidate')
            prior = parse_json(self.a.raw('evidence/entries/' + self.entries[reused]['name']))
            require(prior['reused_candidate_entry'] is None and prior['graph'] == r['graph'],
                    'Reused candidate names its full first original graph, without chaining')
        return r

    def decode(self, r, validate=False):
        graph = dict(r['graph']); graph['parts'] = tuple(graph['parts'])
        require(len(graph['parts']) <= 8 and sum(p['node_bytes'] for p in graph['parts']) <= 2 * MiB
                and graph['stats']['independent_array_word_bytes'] +
                    graph['stats']['independent_immutable_byte_bytes'] <= 32 * MiB
                and len(r['dense_instances']) <= 128
                and sum(self.index['dense_tuples'][x['key']]['count'] for x in r['dense_instances']) <= MiB,
                'Original producer per-graph resource bounds retained')
        view = GraphView(graph, self.part)
        try:
            report = view.validate() if validate else None
            value = view.materialize()
            value, expansion = gain_dense.expand_inert(value, self.index['dense_tuples'],
                                                       self.raw, r['dense_instances'])
            self.stencil_instances(value, r['stencil_instances'])
            return value, report, expansion
        finally: view.close()

    def value(self, seq):
        self.check()
        if seq not in self.values:
            self.values[seq] = self.decode(self.record(seq))[0]
            while len(self.values) > 6: self.values.popitem(last=False)
        self.values.move_to_end(seq); return self.values[seq]

    def one(self, label):
        rows = self.labels.get(label, [])
        require(len(rows) == 1, 'Exactly one saved ' + label)
        return self.value(rows[0])

    def series(self, label, count=None):
        seqs = self.labels.get(label, [])
        if count is not None: require(len(seqs) == count, 'Exact capture count: ' + label)
        return seqs

    def stencil_instances(self, value, instances):
        expected = {}; nodes = {}; found = {}; seen = set(); stack = [value]
        for pos, item in enumerate(instances):
            require(set(item) == {'instance','key'} and type(item['instance']) is int
                    and item['instance'] == pos and item['key'] in self.index['stencils'],
                    'Contiguous original stencil instance table')
            expected[pos] = item['key']
        while stack:
            x = stack.pop()
            if type(x) not in (dict,list,tuple) or id(x) in seen: continue
            seen.add(id(x))
            if type(x) is dict and EXTERNAL in x:
                require(set(x) == {EXTERNAL,'instance'} and type(x['instance']) is int
                        and expected.get(x['instance']) == x[EXTERNAL], 'Every original stencil edge')
                instance = x['instance']
                require(instance not in nodes or nodes[instance] == id(x),
                        'Distinct marker nodes retain distinct logical stencil instances')
                nodes[instance] = id(x); found[instance] = x[EXTERNAL]
            elif type(x) is dict: stack.extend(x.keys()); stack.extend(x.values())
            else: stack.extend(x)
        require(found == expected, 'All saved stencil references consumed without alias merging')

    def ack(self, value, label=None, phase=None):
        seq = self.check_ack(value, label, phase)
        return self.value(seq)

    def check_ack(self, value, label=None, phase=None):
        require(type(value) is dict and set(value) == {'durable', 'sequence', 'sha256', 'run_identity',
                                                      'representation', 'phase_id'}, 'Complete original ACK')
        require(value['durable'] is True and value['run_identity'] == self.identity
                and value['representation'] == REP and type(value['sequence']) is int
                and value['sequence'] in self.entries, 'ACK own exact sequence')
        e = self.entries[value['sequence']]
        require(value['sha256'] == e['sha256'] and value['phase_id'] == e['phase']
                and (label is None or label == e['label']) and (phase is None or phase == e['phase']),
                'ACK exact entry bytes/phase/label')
        return value['sequence']

    def embedded_acks(self, value, before):
        seen = set(); stack = [value]
        fields = {'durable','sequence','sha256','run_identity','representation','phase_id'}
        while stack:
            x = stack.pop()
            if type(x) not in (dict,list,tuple) or id(x) in seen: continue
            seen.add(id(x))
            if type(x) is dict:
                if set(x) == fields and x['run_identity'] == self.identity:
                    require(self.check_ack(x) < before, 'Every own ACK precedes its saved consumer')
                    self.own_ack_occurrences += 1
                else: stack.extend(x.values()); stack.extend(x.keys())
            else: stack.extend(x)

    def verify_all(self, close, progress):
        x = self.index; expected = {'evidence/INDEX.json'}
        for sha, desc in x['blobs'].items():
            self.check(); require(sha == desc['sha256'], 'CAS namespace digest')
            self.raw(desc); expected.add('evidence/blobs/' + sha + '.zlib')
        reports = []
        for key, item in sorted(x['dense_tuples'].items()):
            self.check(); v = gain_dense.load_item(key, item, self.raw)
            reports.append({'dense_tuple': key, 'kind': item['kind'], 'count': len(v),
                            'raw_bytes': item['raw']['bytes'], 'complete_word_readback': True})
            del v
        require(len(x['comparisons']) == len(x['entries']), 'One complete original comparison per capture')
        node_blobs = {'stencil':{}, 'skeleton':{}}; graph_ids = {}; candidates = set()
        stencil_reports = {}
        stencils = x['stencils']; stencil_names = [n for n in self.a.infos if n.startswith('evidence/entries/stencil_')]
        require(len(stencil_names) == len(stencils), 'All original external stencil files')
        seen_stencils = set()
        for name in stencil_names:
            self.check(); original = self.a.json(name); key = original['key']; s = stencils[key]
            require(key not in seen_stencils and s['pin'] == self.a.hashes[name]
                    and same(original,{k:v for k,v in s.items() if k not in ('pin','readback')}),
                    'Complete stencil record and catalog pin')
            require(set(original) == {'key','packet_identity','mode','graph'}
                    and s['mode'] in (1,2,3) and key == s['packet_identity']+':'+str(s['mode']),
                    'Original packet and modality stencil ownership')
            expected.add(name); seen_stencils.add(key)
        for key,s in sorted(stencils.items()):
            self.check(); graph = dict(s['graph']); graph['parts'] = tuple(graph['parts'])
            require(sum(p['node_bytes'] for p in graph['parts']) <= 128*MiB,
                    'Finite original stencil node envelope')
            view = GraphView(graph,self.part)
            try: typed = view.validate()
            finally: view.close()
            require(same(s['readback']['typed'],typed) and s['readback']['original']['passed'] is True,
                    'Full external stencil typed validation against saved pre-ACK original comparison')
            for part in graph['parts']: node_blobs['stencil'][part['node_sha256']] = part['node_bytes']
            stencil_reports[key] = typed
            reports.append({'stencil':key,'typed':typed})
            progress('stencil_checks/'+key.replace(':','_')+'.json',{'key':key,'typed':typed})
        dense_summaries = {r['dense_tuple']:r for r in reports if 'dense_tuple' in r}
        stencil_summaries = {r['stencil']:r for r in reports if 'stencil' in r}
        used_prefix_dense = set(); used_prefix_stencils = set(); entry_reports = []
        self.prefix_report = {}
        for e, cp in zip(x['entries'], x['comparisons']):
            self.check(); seq = e['sequence']; r = self.record(seq)
            expected.add('evidence/entries/' + e['name'])
            name = 'evidence/comparisons/%06d.json' % seq; expected.add(name)
            require(cp['sequence'] == seq and self.a.hashes[name] == cp['pin'], 'Ordered comparison original pin')
            comp = self.a.json(name)
            require(comp['entry'] == e and comp['passed'] is True
                    and comp['dense_tuple_original_words_compared_before_ACK'] is True
                    and comp['dense_tuple_instances'] == len(r['dense_instances']), 'Original comparison ACK gate')
            value, typed, dense = self.decode(r, validate=True)
            self.embedded_acks(value, seq)
            if e['label'] in R.PREFIXES:
                spec=R.PREFIXES[e['label']];tag=spec['tag'];kind=spec['kind']
                require(e['phase']==spec['phase'] and tag not in self.prefix_report,
                        'One exact DS/ordinary/final phase; no inferred or extra endpoint')
                prefix_reports = [dense_summaries[k] for k in sorted(used_prefix_dense)]
                prefix_reports += [stencil_summaries[k] for k in sorted(used_prefix_stencils)]
                prefix_reports += entry_reports
                prefix = {'passed':True,'reports':prefix_reports,
                    'complete_external_graphs':len(used_prefix_stencils),
                    'complete_dense_tuple_contents':len(used_prefix_dense),
                    'logical_captures':seq-1,'model_or_codec_replays':0,'live_constructors':0}
                name=spec['name']
                require(name in self.a.infos and self.a.hashes[name]['bytes']<=R.FILE_CAP,
                        'Complete original prefix sidecar within the fixed DS member cap')
                original=dict(path=R.OUTPUT_ROOT+'/run/'+name,**self.a.hashes[name])
                if kind=='final':
                    witness={'schema':R.ORDINARY_PROFILE+'.complete-prefix','name':'fixed_w_dynamic',
                        'original':original,'cutoff':seq-1,'report_count':len(prefix_reports),
                        'full_readback_passed':True,'original_report_sequence_type':'tuple',
                        'whole_store_is_closed':False,'final_complete_store_close_still_required':True,
                        'retained_before_validation':True,'scientific_reexecution':0}
                elif kind=='ordinary':
                    witness={'schema':R.READBACK_RETENTION_SCHEMA,'endpoint':'current','original':original,
                        'cutoff':seq-1,'passed':True,'retained_return_before_validation':True,
                        'report_count':len(prefix_reports),'original_report_sequence_type':'tuple',
                        'no_model_or_codec_replay':True}
                else:
                    witness={'original':original,'cutoff':seq-1,'passed':True,
                        'report_count':len(prefix_reports),'retained_return_before_validation':True,
                        'original_report_sequence_type':'tuple'}
                require(same(value,witness),'Complete original sidecar descriptor and exact causal cutoff ACK')
                require(same(self.a.json(name),prefix),
                        'Every saved JSON report equals independent complete typed-prefix validation')
                self.prefix_report[tag]={'sequence':seq,'source_capture_cutoff':seq-1,
                    'full_typed_prefix_passed':True,'original':original,
                    'complete_side_file_report_count':len(prefix_reports)}
            used_prefix_dense.update(v['key'] for v in r['dense_instances'])
            used_prefix_stencils.update(v['key'] for v in r['stencil_instances'])
            candidate = type(value) is dict and {'owner','previous','modality','identity','source_composed_identity','output'} <= set(value)
            if candidate and r['reused_candidate_entry'] is None: candidates.add(value['identity'])
            require(r['reused_candidate_entry'] is None or candidate,
                    'Only complete actual candidate values use candidate memo references')
            del value
            require(same(comp['complete_original_comparison']['typed'], typed)
                    and comp['complete_original_comparison']['original']['passed'] is True,
                    'Rechecked full typed graph vs saved original comparison')
            gid = r['graph']['logical_id']
            if r['reused_candidate_entry'] is None:
                require(gid not in graph_ids, 'New capture has a fresh logical graph identity')
                graph_ids[gid] = seq
            else:
                require(graph_ids.get(gid) == r['reused_candidate_entry'], 'Original logical reuse points to first capture')
            for part in r['graph']['parts']:
                node_blobs['skeleton'][part['node_sha256']] = part['node_bytes']
            item = {'entry':seq,'typed':typed,'stencil_instances':len(r['stencil_instances']),
                    'dense_tuple_expansion':dense}
            reports.append(item); entry_reports.append(item)
            self.checked_graphs += 1
            progress('graph_checks/%06d.json' % seq, {'entry':e, 'typed':typed,
                'dense_tuple_expansion':dense, 'own_ACK_occurrences_so_far':self.own_ack_occurrences})
        require(set(self.prefix_report)=={v['tag'] for v in R.PREFIXES.values()}
                and used_prefix_dense==set(x['dense_tuples'])
                and used_prefix_stencils==set(stencils),
                'Exactly all three DS prefixes and every registered dense/stencil source')
        full = {'passed': True, 'reports': reports, 'complete_external_graphs': len(stencils),
                'complete_dense_tuple_contents': len(x['dense_tuples']), 'logical_captures': len(x['entries']),
                'model_or_codec_replays': 0, 'live_constructors': 0}
        require(same(full, x['complete_readback']) and same(full, close['full_readback']),
                'Independent complete graph readback equals saved producer reports')
        names = {n for n in self.a.infos if n.startswith('evidence/')}
        require(names == expected, 'No unindexed evidence member or missing original')
        original_bytes = sum(self.a.hashes[n]['bytes'] for n in names - {'evidence/INDEX.json'})
        raw_bytes = sum(p['bytes'] for p in x['blobs'].values())
        require(x['disk_bytes_before_index'] == original_bytes and x['files_before_index'] == len(names)-1
                and x['raw_unique_bytes'] == raw_bytes
                and close['files'] == len(names) and close['disk_bytes'] == original_bytes+self.index_pin['bytes']
                and close['raw_unique_bytes'] == raw_bytes
                and close['candidate_unique_returns'] == x['candidate_unique_returns'] == len(candidates)
                and close['index'] == dict(name='INDEX.json', **self.index_pin), 'Exact retention sizes/close/index')
        require(close['disk_bytes'] <= R.EVIDENCE_CAP and close['files'] <= R.MAX_INPUT_FILES
                and sum(node_blobs['stencil'].values()) <= R.STENCIL_NODE_CAP
                and sum(node_blobs['skeleton'].values()) <= R.SKELETON_NODE_CAP,
                'Full DS evidence and nonrefundable unique-node upper bounds')
        counts = Counter(e['label'] for e in x['entries'] if e['label'].endswith(('.return', ':return')))
        require(dict(counts) == x['return_counts'] and x['unique_node_blob_bytes'] ==
                {k:sum(v.values()) for k,v in node_blobs.items()}, 'All stored returns and node-byte accounting')
        return {'logical_captures': len(x['entries']), 'CAS_blobs': len(x['blobs']),
                'raw_unique_bytes': raw_bytes, 'evidence_files': len(names),
                'dense_tuple_contents': len(x['dense_tuples']), 'stencils': len(stencils),
                'unique_candidate_returns':len(candidates),
                'full_typed_graphs_checked': self.checked_graphs,
                'own_ACK_occurrences_bound_to_prior_entries':self.own_ack_occurrences,
                'direct_prefix_readback':self.prefix_report,'saved_arithmetic_recomputed':False}
