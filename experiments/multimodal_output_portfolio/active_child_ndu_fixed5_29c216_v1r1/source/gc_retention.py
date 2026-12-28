"""Durable full returns with fixed stencils and exact scalar-tuple words.

Original MM4 typed graphs/arrays are unchanged. Complete visible stencils keep
the V1 references. Long homogeneous scalar tuples additionally use full raw
little-endian words. Every logical occurrence has its own instance ID; equal
content does not merge distinct tuple objects. No arithmetic return is omitted.
"""
from dataclasses import fields, is_dataclass
from fractions import Fraction
from pathlib import Path
import json, re, time, zlib
import numpy as np
from mm4_typed import Encoder, GraphView, admitted_classes
from hl_retention import RetainedView
import gc_io as io
import gc_runtime_contract as C
import gain_dense as dense

EXTERNAL = '__joint_gain_stencil_reference_v1__'
REPRESENTATION = 'ndu.active-mask.lossless-stencil-and-dense-tuple.v1'


def _children(value):
    if type(value) in (list, tuple): return tuple(value)
    if type(value) is dict: return tuple(x for pair in value.items() for x in pair)
    if not isinstance(value, type) and is_dataclass(value): return tuple(getattr(value, f.name) for f in fields(value))
    return ()


def _container(value):
    return type(value) in (list, tuple, dict, bytes, np.ndarray) or (not isinstance(value, type) and is_dataclass(value))


def _descendants(value):
    seen = set(); active = set()
    def visit(v, depth):
        if not _container(v): return
        if depth > 128 or len(seen) > 100000: raise ValueError('Bounded stencil identity closure')
        token = id(v)
        if token in active: raise ValueError('No cyclic stencil')
        if token in seen: return
        seen.add(token); active.add(token)
        for item in _children(v): visit(item, depth+1)
        active.remove(token)
    visit(value, 0)
    return seen


def _mapping_key_containers(value):
    """A global prepass prevents an alias from becoming an unhashable key.

    Stencils retain their old complete external representation and are not
    compacted. All other supported containers are visited without model calls.
    """
    seen = set(); active = set(); protected = set()
    def mark_key(v, depth):
        if not _container(v): return
        if depth > 128: raise ValueError('Bounded original mapping key')
        protected.add(id(v))
        for child in _children(v): mark_key(child, depth+1)
    def walk(v, depth):
        if not _container(v): return
        token = id(v)
        if token in active: raise ValueError('No cyclic original key graph')
        if token in seen: return
        if depth > 128 or len(seen) >= 32700: raise ValueError('Bounded original projected key graph')
        seen.add(token); active.add(token)
        if type(v) is dict and set(v) == {'hint','spread','anchors'}:
            pass
        else:
            if type(v) is dict:
                for key in v: mark_key(key, depth+1)
            for child in _children(v): walk(child, depth+1)
        active.remove(token)
    walk(value, 0)
    return protected


class Store(RetainedView):
    def __init__(self, root, *, run_identity, absolute_math_deadline):
        self.root = io.directory(root, exclusive=True)
        for name in ('blobs', 'entries', 'comparisons'): io.directory(self.root/name)
        self.run_identity = io.digest(run_identity); self.deadline = absolute_math_deadline
        self.phase = 'admission'; self.packet_identity = None
        self.blobs = {}; self.entries = []; self.stencils = {}; self.comparisons = []
        self.dense_tuples = {}
        self.raw_bytes = self.disk_bytes = self.files = self.graph_id = 0
        self.classes = admitted_classes(); self.closed = False; self.candidate_cache = {}
        self.return_counts = {}; self.failed = False
        self.encoding_role='skeleton';self.node_blobs={'stencil':set(),'skeleton':set()}
        self.node_bytes={'stencil':0,'skeleton':0}; self.graph_node_bytes = 0

    def gate(self):
        if self.closed: raise RuntimeError('No work after one retention close')
        if time.monotonic() >= self.deadline: raise TimeoutError('Absolute raw-gain retention deadline')

    def set_phase(self, phase, packet_identity=None):
        self.gate()
        if type(phase) is not str or re.fullmatch(r'[a-z0-9_]{1,64}', phase) is None:
            raise ValueError('Finite named phase')
        if packet_identity is not None: io.digest(packet_identity)
        self.phase, self.packet_identity = phase, packet_identity

    def _write(self, name, raw, *, final=False):
        if not final: self.gate()
        reserve = 0 if final else 64 << 20
        if self.disk_bytes+len(raw) > C.EVIDENCE_CAP-reserve or self.files >= C.MAX_FILES-(0 if final else 1):
            raise ValueError('Pre-write complete evidence bound, with final index reserve')
        pin = io.write_file(self.root/name, raw, C.FILE_CAP)
        self.disk_bytes += len(raw); self.files += 1
        return pin

    def blob(self, raw):
        self.gate()
        if type(raw) is not bytes or len(raw) > 16 << 20: raise ValueError('Whole bounded typed blob')
        digest = io.sha(raw)
        if digest in self.blobs:
            if self.blobs[digest]['bytes'] != len(raw): raise ValueError('Content identity collision')
            return dict(self.blobs[digest])
        if self.raw_bytes+len(raw) > C.RAW_CAP: raise ValueError('Uncompressed unique evidence bound')
        pin = {**io.pin(raw), 'compressed': self._write('blobs/'+digest+'.zlib', zlib.compress(raw, 3))}
        self.blobs[digest] = pin
        if self.raw(pin) != raw: raise ValueError('Full blob EOF/word readback')
        self.raw_bytes += len(raw)
        return dict(pin)

    def emit_part(self, part):
        role=self.encoding_role;node_hash=io.sha(part['nodes_jsonl'])
        self.graph_node_bytes += len(part['nodes_jsonl'])
        if node_hash not in self.node_blobs[role]:
            cap=C.STENCIL_NODE_CAP if role=='stencil' else C.SKELETON_NODE_CAP
            if self.node_bytes[role]+len(part['nodes_jsonl'])>cap: raise ValueError('Predeclared complete typed-node byte budget')
            self.node_blobs[role].add(node_hash);self.node_bytes[role]+=len(part['nodes_jsonl'])
        arrays = [{'dtype': a.dtype.str, 'shape': list(a.shape), 'raw': self.blob(a.tobytes(order='C'))} for a in part['arrays']]
        return self.blob(io.json_bytes({'schema':part['schema'], 'logical_id':part['logical_id'], 'part':part['part'],
            'nodes_jsonl':self.blob(part['nodes_jsonl']), 'arrays':arrays,
            'byte_values':[self.blob(v) for v in part['byte_values']]}))

    def _encode(self, value, *, role='skeleton'):
        self.graph_id += 1
        before=self.encoding_role;self.encoding_role=role;self.graph_node_bytes=0
        try:
            result=Encoder(self.graph_id, self.emit_part, self.classes).encode(value)
            if role=='skeleton' and (self.graph_node_bytes>C.GRAPH_NODE_CAP or len(result['parts'])>C.GRAPH_PART_CAP
                or result['stats']['independent_array_word_bytes']+result['stats']['independent_immutable_byte_bytes']>C.GRAPH_POOL_WORD_CAP):
                self.failed=True
                self._write('entries/oversized_graph_%06d.json'%self.graph_id,
                    io.json_bytes({'complete_graph':result,'node_bytes':self.graph_node_bytes,
                                   'cap':C.GRAPH_NODE_CAP,'passed':False}))
                raise ValueError('Complete retained graph exceeds declared shape envelope')
            return result
        finally: self.encoding_role=before

    def _compare(self, graph, value):
        view = GraphView(graph, self.load_part)
        try:
            return {'typed':view.validate(), 'original':view.compare_original(value, self.classes)}
        finally: view.close()

    def _stencil(self, value):
        n = len(value['anchors'])
        mode = {768:1, 8000:2, 6144:3}.get(n)
        if self.packet_identity is None or mode is None:
            raise ValueError('Stencil outside an explicit original row/mode')
        key = self.packet_identity+':'+str(mode)
        if key not in self.stencils:
            # Full original fields/words precede all source-specific validation.
            graph = self._encode(value,role='stencil')
            record = {'key':key, 'packet_identity':self.packet_identity, 'mode':mode, 'graph':graph}
            p = self._write('entries/stencil_%d.json' % len(self.stencils), io.json_bytes(record))
            report = self._compare(graph, value)
            self.stencils[key] = dict(record, pin=p, readback=report)
        else:
            graph = self.stencils[key]['graph']
            try: self._compare(graph, value)
            except BaseException as exc:
                self.failed = True
                try:
                    failed = self._encode(value,role='stencil')
                    self._write('entries/stencil_mismatch_%06d.json' % self.graph_id,
                        io.json_bytes({'key':key, 'complete_actual_failed_graph':failed, 'error':repr(exc)}))
                except BaseException as secondary:
                    exc.add_note('Complete mismatching stencil retention also failed: '+repr(secondary))
                raise
        return key

    def _dense_tuple(self, value, encoding):
        raw = dense.pack(value, encoding)
        key = dense.key_of(encoding, len(value), raw)
        if key not in self.dense_tuples:
            self.dense_tuples[key] = {'kind':encoding, 'count':len(value), 'raw':self.blob(raw)}
        item = self.dense_tuples[key]
        saved = self.raw(item['raw'])
        if saved != raw or dense.key_of(item['kind'],item['count'],saved) != key:
            raise ValueError('Complete original scalar tuple CAS identity')
        dense.compare_original(value, encoding, saved)
        return key

    def _project(self, value):
        memo = {}; active = set(); external_members = set(); instances = []; external_roots = set()
        protected_keys = _mapping_key_containers(value); dense_instances = []; dense_words = 0
        def walk(v, depth):
            nonlocal dense_words
            if depth > 128 or len(memo) >= 32700: raise ValueError('Bounded complete projected skeleton')
            if not _container(v): return v
            token = id(v)
            if token in active: raise ValueError('Cyclic original graph')
            if token in memo: return memo[token]
            if token in external_members and token not in external_roots:
                raise ValueError('Cross-stencil descendant alias is not admissible')
            active.add(token)
            encoding = None if token in protected_keys else dense.kind(v)
            if type(v) is dict and set(v) == {'hint','spread','anchors'}:
                members = _descendants(v)
                if (members-{token}) & (set(memo) | external_members):
                    raise ValueError('Cross-boundary alias would be lost; complete source must be separated')
                key = self._stencil(v); instance = len(instances)
                result = {EXTERNAL:key, 'instance':instance}
                instances.append({'instance':instance, 'key':key})
                external_members.update(members); external_roots.add(token)
            elif encoding is not None:
                if len(dense_instances) >= dense.MAX_INSTANCES or dense_words+len(v) > dense.MAX_VISITS:
                    raise ValueError('Complete per-graph dense scalar word bound')
                key = self._dense_tuple(v, encoding); instance = len(dense_instances)
                result = {dense.MARKER:key, 'instance':instance}
                dense_instances.append({'instance':instance,'key':key}); dense_words += len(v)
            elif type(v) is dict:
                if EXTERNAL in v or dense.MARKER in v: raise ValueError('Reserved representation marker in original object')
                result = {walk(k,depth+1):walk(x,depth+1) for k,x in v.items()}
            elif type(v) is tuple: result = tuple(walk(x,depth+1) for x in v)
            elif type(v) is list: result = [walk(x,depth+1) for x in v]
            elif type(v) in (bytes,np.ndarray): result = v
            else:
                name = type(v).__module__+'.'+type(v).__qualname__
                if self.classes.get(name) is not type(v): raise TypeError('Unregistered exact source type')
                result = object.__new__(type(v))
                for f in fields(v): object.__setattr__(result, f.name, walk(getattr(v,f.name),depth+1))
            memo[token] = result; active.remove(token)
            return result
        projected = walk(value,0)
        if (len(instances)>C.GRAPH_STENCIL_INSTANCE_CAP or len(dense_instances)>C.GRAPH_DENSE_INSTANCE_CAP
            or dense_words>C.GRAPH_DENSE_WORD_CAP):
            raise ValueError('Declared complete fixed-shape reference envelope')
        return projected, tuple(instances), tuple(dense_instances)

    def snapshot(self, label, value):
        self.gate()
        if type(label) is not str or len(label)>256 or len(self.entries)>=C.MAX_ENTRIES:
            raise ValueError('Bounded complete named capture')
        sequence = len(self.entries)+1
        try: projected, references, dense_references = self._project(value)
        except BaseException as primary:
            self.failed = True
            try:
                original = self._encode(value)
                self._write('entries/unprojectable_original_%06d.json'%sequence,
                    io.json_bytes({'complete_original_graph':original,'error':repr(primary)}))
            except BaseException as secondary:
                primary.add_note('Original unprojectable return retention also failed: '+repr(secondary))
            raise
        candidate = type(value) is dict and {'owner','previous','modality','identity','source_composed_identity','output'} <= set(value)
        cache_key = value['identity'] if candidate else None
        reused = None
        if cache_key is not None and cache_key in self.candidate_cache:
            reused = self.candidate_cache[cache_key]
            graph = reused['graph']
            try: comparison = self._compare(graph, projected)
            except BaseException as exc:
                self.failed = True
                try:
                    graph = self._encode(projected)
                    self._write('entries/failed_candidate_%06d.json'%sequence,
                        io.json_bytes({'graph':graph,'references':references,'dense_instances':dense_references,'error':repr(exc)}))
                except BaseException as secondary:
                    exc.add_note('Complete mismatching candidate retention also failed: '+repr(secondary))
                exc.add_note('Repeated actual candidate differs from its complete retained source-key return')
                raise
        else:
            graph = self._encode(projected); comparison = None
        dense_words = sum(self.dense_tuples[r['key']]['count'] for r in dense_references)
        if graph['stats']['visits'] + dense_words > dense.MAX_VISITS:
            raise ValueError('Original complete per-graph visit bound includes packed scalar words')
        record = {'schema':REPRESENTATION, 'sequence':sequence, 'phase':self.phase, 'label':label,
            'run_identity':self.run_identity, 'graph':graph, 'stencil_instances':references,
            'dense_instances':dense_references,
            'cross_boundary_aliases_rejected':True,
            'reused_candidate_entry':None if reused is None else reused['sequence']}
        name = '%06d.json'%sequence; p = self._write('entries/'+name, io.json_bytes(record))
        entry = {'name':name,'sequence':sequence,'label':label,'phase':self.phase,**p}
        self.entries.append(entry)
        # The entire original representation is durable before readback or semantic checking.
        comparison_error = None
        try:
            if comparison is None: comparison = self._compare(graph,projected)
            comparison_record = {'entry':entry,'passed':True,'complete_original_comparison':comparison,
                'dense_tuple_original_words_compared_before_ACK':True,
                'dense_tuple_instances':len(dense_references)}
        except BaseException as exc:
            self.failed = True;comparison_error = exc
            comparison_record = {'entry':entry,'passed':False,'error':repr(exc)}
        try:
            cp = self._write('comparisons/%06d.json'%sequence,io.json_bytes(comparison_record))
            self.comparisons.append({'sequence':sequence,'pin':cp})
        except BaseException as secondary:
            if comparison_error is None: raise
            comparison_error.add_note('Comparison report retention also failed: '+repr(secondary))
        if comparison_error is not None: raise comparison_error
        if candidate and reused is None:
            self.candidate_cache[cache_key] = {'sequence':sequence,'graph':graph}
        if label.endswith('.return') or label.endswith(':return'):
            self.return_counts[label] = self.return_counts.get(label,0)+1
        return {'durable':True,'sequence':sequence,'sha256':p['sha256'],'run_identity':self.run_identity,
                'representation':REPRESENTATION,'phase_id':self.phase}

    def retain(self, envelope): return self.snapshot(envelope['label'],envelope['value'])

    def readback_all(self):
        """Full typed/byte closure; no numerical or constructor replay."""
        reports = []
        for key, item in sorted(self.dense_tuples.items()):
            value = dense.load_item(key,item,self.raw)
            reports.append({'dense_tuple':key,'kind':item['kind'],'count':len(value),
                'raw_bytes':item['raw']['bytes'],'complete_word_readback':True})
            del value
        for key, s in sorted(self.stencils.items()):
            view = GraphView(s['graph'],self.load_part)
            try: reports.append({'stencil':key,'typed':view.validate()})
            finally: view.close()
        for e in self.entries:
            raw = io.read_file(self.root/'entries'/e['name'],C.FILE_CAP,e); record = json.loads(raw)
            graph = dict(record['graph']); graph['parts'] = tuple(graph['parts'])
            view = GraphView(graph,self.load_part)
            try:
                report = view.validate(); value = view.materialize()
                value, dense_report = dense.expand_inert(value,self.dense_tuples,self.raw,record['dense_instances'])
                seen = set(); found = {}; stack = [value]
                while stack:
                    x = stack.pop()
                    if not _container(x) or id(x) in seen: continue
                    seen.add(id(x))
                    if type(x) is dict and EXTERNAL in x:
                        if set(x)!={EXTERNAL,'instance'} or x[EXTERNAL] not in self.stencils or type(x['instance']) is not int:
                            raise ValueError('Exact common-stencil reference closure')
                        if x['instance'] in found and found[x['instance']] != x[EXTERNAL]:
                            raise ValueError('One logical instance has two sources')
                        found[x['instance']] = x[EXTERNAL]
                    else: stack.extend(_children(x))
                expected = {r['instance']:r['key'] for r in record['stencil_instances']}
                if found != expected or set(found) != set(range(len(found))): raise ValueError('Every original reference accounted once')
                reports.append({'entry':e['sequence'],'typed':report,'stencil_instances':len(found),
                    'dense_tuple_expansion':dense_report})
            finally: view.close()
        return {'passed':True,'reports':tuple(reports),'complete_external_graphs':len(self.stencils),
                'complete_dense_tuple_contents':len(self.dense_tuples),
                'logical_captures':len(self.entries),'model_or_codec_replays':0,'live_constructors':0}

    def close(self):
        self.gate(); report = self.readback_all()
        result = {'schema':REPRESENTATION,'run_identity':self.run_identity,'entries':self.entries,
            'blobs':self.blobs,'stencils':self.stencils,'dense_tuples':self.dense_tuples,
            'comparisons':self.comparisons,'return_counts':self.return_counts,
            'complete_readback':report,'raw_unique_bytes':self.raw_bytes,'disk_bytes_before_index':self.disk_bytes,
            'unique_node_blob_bytes':self.node_bytes,
            'files_before_index':self.files,'candidate_unique_returns':len(self.candidate_cache),'failed':self.failed}
        pin = self._write('INDEX.json',io.json_bytes(result),final=True); self.closed = True
        return {'index':{'name':'INDEX.json',**pin},'full_readback':report,'raw_unique_bytes':self.raw_bytes,
                'disk_bytes':self.disk_bytes,'files':self.files,'candidate_unique_returns':len(self.candidate_cache)}

    def preserve_incomplete_index(self, error):
        """Failure bookkeeping only; never manufactures a successful ACK."""
        self.failed=True
        value={'schema':REPRESENTATION,'run_identity':self.run_identity,
            'failed':True,'complete_readback':None,'error':repr(error),
            'entries':self.entries,'blobs':self.blobs,'stencils':self.stencils,
            'dense_tuples':self.dense_tuples,'comparisons':self.comparisons,
            'raw_unique_bytes':self.raw_bytes,'disk_bytes_before_index':self.disk_bytes,
            'files_before_index':self.files,'return_counts':self.return_counts}
        return self._write('INCOMPLETE_INDEX.json',io.json_bytes(value),final=True)
