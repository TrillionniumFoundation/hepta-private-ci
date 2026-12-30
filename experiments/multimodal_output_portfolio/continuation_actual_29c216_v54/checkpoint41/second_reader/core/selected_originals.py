"""Independent inert decoder for saved scalar/index/fee/quality metadata.

No producer decoder, array, live class or executable payload is restored.
Complete physical-array validation remains the separate parent reader's task.
"""
from collections import OrderedDict
from fractions import Fraction as F
import hashlib
import math
import struct
import zlib
from exact_relations import Rejected, canonical_json, decimal

REP = 'ndu.active-mask.lossless-stencil-and-dense-tuple.v1'
LABELS = {'jw.complete_generation_row_index', 'jw.original_and_new_fee_contract',
          'jw.bound_hard_return', 'jw.complete_node_value', 'jw.complete_row_value',
          'jw.actual_initial_law', 'jw.complete_initial_value'}
ACK = {'durable', 'sequence', 'sha256', 'run_identity', 'representation', 'phase_id'}
MARKER = '__joint_gain_dense_scalar_tuple_v1r1__'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def plain(value):
    if type(value) is F:
        return {'n': str(value.numerator), 'd': str(value.denominator)}
    if type(value) is float:
        if not math.isfinite(value):
            raise Rejected('Selected finite float word required')
        return {'saved_f64le': struct.pack('<d', value).hex()}
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) in (tuple, list):
        return [plain(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: plain(v) for k, v in value.items()}
    raise Rejected('Unsupported selected scalar metadata')


class OriginalGraphs:
    def __init__(self, archive, run_identity, audit):
        self.archive, self.identity, self.audit = archive, run_identity, audit
        index_raw = archive.read('parent_selected/INDEX.original.json')
        self.index_pin = pin(index_raw)
        self.index = canonical_json(index_raw)
        x = self.index
        audit.require(x['schema'] == REP and x['run_identity'] == run_identity and x['failed'] is False, 'Complete successful original index owner')
        audit.require(type(x['entries']) is list and 1 <= len(x['entries']) <= 262144 and type(x['blobs']) is dict and len(x['blobs']) <= 900256, 'Bounded original index')
        self.entries = {}
        for i, entry in enumerate(x['entries'], 1):
            audit.require(set(entry) == {'name', 'sequence', 'label', 'phase', 'bytes', 'sha256'} and type(entry['sequence']) is int and entry['sequence'] == i and entry['name'] == '%06d.json' % i and type(entry['label']) is str and type(entry['phase']) is str, 'Contiguous retained entry ABI')
            self.entries[i] = entry
        self.raw_cache, self.cache_bytes = OrderedDict(), 0
        self.graph_cache = OrderedDict()
        self.selected, self.blobs = set(), set()

    def cas(self, desc):
        a = self.audit; sha = desc['sha256']
        a.require(self.index['blobs'].get(sha) == desc and type(desc['bytes']) is int and 0 <= desc['bytes'] <= 16 << 20, 'Original bounded CAS descriptor')
        if sha in self.raw_cache:
            self.raw_cache.move_to_end(sha)
            return self.raw_cache[sha]
        name = 'parent_selected/evidence/blobs/' + sha + '.zlib'
        compressed = self.archive.read(name)
        a.require(pin(compressed) == desc['compressed'], 'Compressed CAS identity')
        stream = zlib.decompressobj()
        raw = stream.decompress(compressed, desc['bytes']+1)
        a.require(stream.eof and not stream.unused_data and not stream.unconsumed_tail and pin(raw) == {'bytes': desc['bytes'], 'sha256': sha}, 'CAS complete decompression and EOF')
        self.blobs.add(name)
        self.raw_cache[sha] = raw; self.cache_bytes += len(raw)
        while self.cache_bytes > 32 << 20:
            _, old = self.raw_cache.popitem(last=False)
            self.cache_bytes -= len(old)
        return raw

    def acknowledgement(self, value, label=None, before=None):
        a = self.audit
        a.require(type(value) is dict and set(value) == ACK and value['durable'] is True and value['run_identity'] == self.identity and value['representation'] == REP and type(value['sequence']) is int and value['sequence'] in self.entries, 'Exact ACK owner and fields')
        seq = value['sequence']; entry = self.entries[seq]
        a.require(value['sha256'] == entry['sha256'] and value['phase_id'] == entry['phase'] and (label is None or label == entry['label']) and (before is None or seq < before), 'ACK hash/phase/label/strict order')
        return seq

    def series(self, label, endpoint):
        self.audit.require(label in LABELS, 'Declared selected scalar label')
        return [seq for seq, e in self.entries.items() if e['label'] == label and e['phase'].startswith('jw_' + endpoint + '_')]

    def one(self, label, endpoint):
        seqs = self.series(label, endpoint)
        self.audit.require(len(seqs) == 1, 'One selected ' + label)
        return seqs[0], self.get(seqs[0])

    def get(self, seq):
        a = self.audit
        a.require(type(seq) is int and seq in self.entries, 'Existing exact selected sequence')
        if seq in self.graph_cache:
            self.graph_cache.move_to_end(seq)
            return self.graph_cache[seq]
        e = self.entries[seq]
        a.require(e['label'] in LABELS and (seq in self.selected or len(self.selected) < 1040), 'Selected label and graph cap')
        raw = self.archive.read('parent_selected/evidence/entries/' + e['name'])
        a.require(pin(raw) == {'bytes': e['bytes'], 'sha256': e['sha256']}, 'Complete original entry identity')
        record = canonical_json(raw)
        a.require(set(record) == {'schema', 'sequence', 'phase', 'label', 'run_identity', 'graph', 'stencil_instances', 'dense_instances', 'cross_boundary_aliases_rejected', 'reused_candidate_entry'} and record['schema'] == REP and record['run_identity'] == self.identity and all(record[k] == e[k] for k in ('sequence', 'phase', 'label')) and record['cross_boundary_aliases_rejected'] is True and record['reused_candidate_entry'] is None and record['stencil_instances'] == [], 'Complete unreused original scalar graph ABI')
        value = self.decode(record)
        pending, seen = [value], set()
        while pending:
            item = pending.pop()
            if type(item) not in (dict, list, tuple) or id(item) in seen:
                continue
            seen.add(id(item))
            if type(item) is dict:
                if set(item) == ACK:
                    self.acknowledgement(item, before=seq)
                else:
                    pending.extend(item.values())
            else:
                pending.extend(item)
        self.selected.add(seq); self.graph_cache[seq] = value
        while len(self.graph_cache) > 8:
            self.graph_cache.popitem(last=False)
        return value

    def decode(self, record):
        a = self.audit; graph = record['graph']
        a.require(set(graph) == {'schema', 'logical_id', 'root', 'node_count', 'parts', 'node_lines_sha256', 'stats', 'limits'} and graph['schema'] == 'ndu.modal4.lossless-logical-graph.v1' and type(graph['logical_id']) is int and graph['logical_id'] > 0 and type(graph['node_count']) is int and 0 <= graph['node_count'] <= 262144 and len(graph['parts']) <= 8 and sum(p['node_bytes'] for p in graph['parts']) <= 2 << 20, 'Bounded selected logical graph')
        a.require(graph['limits'] == {'nodes': 1000000, 'visits': 16000000, 'depth': 128, 'parts': 512, 'node_fragment_bytes': 4194304, 'pool_bytes': 16777216}, 'Frozen graph limits')
        nodes, byte_pools = {}, {}
        digest = hashlib.sha256()
        for part_id, desc in enumerate(graph['parts']):
            a.require(set(desc) == {'part', 'capture', 'node_bytes', 'node_sha256', 'array_count', 'byte_value_count'} and desc['part'] == part_id, 'Original part descriptor')
            part = canonical_json(self.cas(desc['capture']))
            a.require(set(part) == {'schema', 'logical_id', 'part', 'nodes_jsonl', 'arrays', 'byte_values'} and part['schema'] == 'ndu.modal4.lossless-graph-part.v1' and part['logical_id'] == graph['logical_id'] and part['part'] == part_id and part['arrays'] == [] and desc['array_count'] == 0, 'Selected metadata does not reconstruct model arrays')
            body = self.cas(part['nodes_jsonl'])
            a.require(pin(body) == {'bytes': desc['node_bytes'], 'sha256': desc['node_sha256']} and (not body or body.endswith(b'\n')) and len(part['byte_values']) == desc['byte_value_count'], 'Complete part lines and byte pool count')
            for line in body.splitlines(keepends=True):
                a.require(line.endswith(b'\n') and len(line) <= 2 << 20, 'Complete bounded node line')
                digest.update(line); row = canonical_json(line)
                a.require(type(row) is dict and type(row.get('id')) is int and 0 <= row['id'] < graph['node_count'] and row['id'] not in nodes, 'Unique declared graph node')
                nodes[row['id']] = row
            for i, value in enumerate(part['byte_values']):
                byte_pools[(part_id, i)] = self.cas(value)
        a.require(set(nodes) == set(range(graph['node_count'])) and digest.hexdigest() == graph['node_lines_sha256'], 'Complete ordered node stream identity')
        dense = record['dense_instances']
        a.require(len(dense) <= 128 and all(set(x) == {'instance', 'key'} and type(x['instance']) is int and x['instance'] == i for i, x in enumerate(dense)), 'Contiguous dense-instance identities')
        expected_dense = {x['instance']: x['key'] for x in dense}
        a.require(sum(self.index['dense_tuples'][x['key']]['count'] for x in dense) <= 1 << 20, 'Selected expanded word cap')
        memo, active, seen_pools, seen_dense = {}, set(), set(), {}
        visits = 0

        def scalar(cell):
            if cell is None or type(cell) in (bool, int, str):
                a.require((type(cell) is not int or cell.bit_length() <= 4096) and (type(cell) is not str or len(cell.encode()) <= 1 << 20), 'Original scalar bound')
                return cell
            a.require(type(cell) is dict, 'Typed scalar cell')
            if set(cell) == {'fraction'}:
                pair = cell['fraction']
                a.require(type(pair) is list and len(pair) == 2, 'Original fraction pair')
                n, d = decimal(pair[0]), decimal(pair[1])
                a.require(d > 0 and math.gcd(n, d) == 1 and max(abs(n).bit_length(), d.bit_length()) <= 4096, 'Reduced original rational')
                return F(n, d)
            a.require(set(cell) == {'f64', 'display'}, 'Only selected builtin scalar words')
            raw = bytes.fromhex(cell['f64'])
            a.require(len(raw) == 8, 'F64 word length')
            value = struct.unpack('<d', raw)[0]
            a.require(math.isfinite(value) and value.hex() == cell['display'], 'Finite F64 word and display')
            return value

        def walk(cell, depth=0):
            nonlocal visits
            visits += 1
            a.require(visits <= 16000000 and depth <= 128, 'Graph traversal cap')
            if type(cell) is not dict or set(cell) != {'ref'}:
                return scalar(cell)
            token = cell['ref']
            a.require(type(token) is int and token in nodes and token not in active, 'Acyclic exact reference')
            if token in memo:
                return memo[token]
            active.add(token); row = nodes[token]; kind = row['kind']
            if kind in ('tuple', 'list', 'dict'):
                a.require(set(row) == {'id', 'kind', 'items'} and type(row['items']) is list, 'Selected container fields')
                if kind == 'dict':
                    value = {}
                    for pair in row['items']:
                        a.require(type(pair) is list and len(pair) == 2, 'Ordered dictionary pair')
                        key = walk(pair[0], depth+1)
                        a.require(type(key) in (str, int) and key not in value, 'Unique primitive selected mapping key')
                        value[key] = walk(pair[1], depth+1)
                    if MARKER in value:
                        a.require(set(value) == {MARKER, 'instance'} and type(value['instance']) is int and expected_dense.get(value['instance']) == value[MARKER] and value['instance'] not in seen_dense, 'Exact unique dense marker')
                        instance, key = value['instance'], value[MARKER]
                        catalog = self.index['dense_tuples'][key]
                        a.require(set(catalog) == {'kind', 'count', 'raw'} and catalog['kind'] in ('i64-le', 'f64-le') and type(catalog['count']) is int and 64 <= catalog['count'] <= 65536, 'Original dense encoding/extent')
                        raw = self.cas(catalog['raw'])
                        a.require(len(raw) == 8*catalog['count'] and key == '%s:%d:%s' % (catalog['kind'], catalog['count'], hashlib.sha256(raw).hexdigest()), 'Complete dense words and key')
                        fmt = '<%d%s' % (catalog['count'], 'q' if catalog['kind'] == 'i64-le' else 'd')
                        value = struct.unpack(fmt, raw)
                        a.require(struct.pack(fmt, *value) == raw and all(type(x) is int or math.isfinite(x) for x in value), 'Dense words preserved without numerical replay')
                        seen_dense[instance] = key
                else:
                    members = [walk(v, depth+1) for v in row['items']]
                    value = tuple(members) if kind == 'tuple' else members
            else:
                a.require(kind == 'bytes' and set(row) == {'id', 'kind', 'slot', 'bytes', 'sha256'}, 'Inert immutable bytes only beyond scalar containers')
                slot = tuple(row['slot'])
                a.require(len(slot) == 2 and all(type(x) is int for x in slot) and slot in byte_pools and slot not in seen_pools, 'Distinct declared immutable byte pool')
                value = byte_pools[slot]; seen_pools.add(slot)
                a.require(pin(value) == {'bytes': row['bytes'], 'sha256': row['sha256']}, 'Opaque byte identity')
            active.remove(token); memo[token] = value
            return value

        value = walk(graph['root'])
        a.require(set(memo) == set(nodes) and seen_pools == set(byte_pools) and seen_dense == expected_dense, 'No unreachable nodes, unused pool or missing dense instance')
        return value
