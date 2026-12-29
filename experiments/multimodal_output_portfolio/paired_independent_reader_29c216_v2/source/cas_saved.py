"""Read original paired CAS graphs from an admitted immutable ZIP.

Only inert GraphView is imported. This module cannot construct model owners,
restore live classes, open original target paths, or call a numerical kernel.
"""
from collections import OrderedDict
import re
import zlib
import numpy as np
from reader_io import require, pin, decode, exact
from inert_graph import GraphView

FILE_CAP = 32 << 20
RAW_CAP = 8 << 30
CACHE_CAP = 64 << 20

class Evidence:
    def __init__(self, archive, arm, run_identity):
        self.archive = archive; self.arm = arm; self.run_identity = run_identity
        raw = archive.member('evidence/INDEX.json', FILE_CAP)
        self.index_pin = pin(raw); self.index = decode(raw, FILE_CAP)
        require(self.index.get('schema') == 'ndu.mm4.hard-lower.complete-retention.v1', 'retention schema')
        require(self.index.get('arm') == arm and self.index.get('run_identity') == run_identity,
                'retention same arm and actual run')
        self.blobs = self.index.get('blobs'); self.entries = self.index.get('entries')
        require(type(self.blobs) is dict and len(self.blobs) <= 100000, 'bounded complete CAS index')
        require(type(self.entries) is list and len(self.entries) <= 24000, 'bounded complete logical index')
        self.cache = OrderedDict(); self.cache_bytes = 0; self.closed = False
        for sequence, item in enumerate(self.entries, 1):
            require(type(item) is dict and set(item) == {'name','label','phase','sequence','bytes','sha256'},
                    'complete logical entry descriptor')
            require(type(item['sequence']) is int and item['sequence'] == sequence
                    and item['name'] == '%06d.json' % sequence, 'all original logical entries ordered')
            require(type(item['label']) is str and len(item['label']) <= 256
                    and type(item['phase']) is str and re.fullmatch(r'[a-z0-9_]{1,64}',item['phase']) is not None,
                    'bounded labels and phases')

    def raw(self, descriptor):
        require(not self.closed, 'open saved evidence')
        require(type(descriptor) is dict and set(descriptor) == {'bytes','sha256','compressed'},
                'complete original CAS descriptor')
        require(type(descriptor['bytes']) is int and 0 <= descriptor['bytes'] <= FILE_CAP,
                'original CAS size bound')
        digest = descriptor['sha256']
        require(type(digest) is str and re.fullmatch(r'[0-9a-f]{64}',digest) is not None
                and self.blobs.get(digest) == descriptor, 'registered immutable content')
        if digest in self.cache:
            self.cache.move_to_end(digest); return self.cache[digest]
        compressed = self.archive.member('evidence/blobs/'+digest+'.zlib', FILE_CAP)
        require(exact(pin(compressed),descriptor['compressed']), 'complete compressed CAS identity')
        decoder = zlib.decompressobj(); raw = decoder.decompress(compressed, descriptor['bytes']+1)
        require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
                'single complete bounded zlib stream')
        require(pin(raw) == {k:descriptor[k] for k in ('bytes','sha256')}, 'complete raw CAS identity')
        while self.cache and self.cache_bytes + len(raw) > CACHE_CAP:
            _, old = self.cache.popitem(last=False); self.cache_bytes -= len(old)
        require(len(raw) <= CACHE_CAP, 'one immutable raw cache object cap')
        self.cache[digest] = raw; self.cache_bytes += len(raw)
        return raw

    def load_part(self, descriptor):
        saved = decode(self.raw(descriptor), FILE_CAP)
        require(type(saved) is dict and set(saved) == {'schema','logical_id','part','nodes_jsonl','arrays','byte_values'},
                'complete original part fields')
        require(type(saved['arrays']) is list and type(saved['byte_values']) is list
                and len(saved['arrays'])+len(saved['byte_values']) <= 4096, 'bounded full original pool')
        arrays = []; total = 0
        for item in saved['arrays']:
            require(type(item) is dict and set(item) == {'dtype','shape','raw'}, 'original array descriptor')
            require(type(item['dtype']) is str and type(item['shape']) is list and len(item['shape']) <= 64,
                    'original array type/shape')
            dtype = np.dtype(item['dtype'])
            require(dtype.str == item['dtype'] and not dtype.hasobject and dtype.fields is None
                    and dtype.metadata is None and dtype.itemsize > 0, 'plain original NumPy words')
            size = dtype.itemsize
            for dimension in item['shape']:
                require(type(dimension) is int and 0 <= dimension <= 1 << 31, 'array dimension bound')
                size *= dimension
                require(size <= FILE_CAP, 'array byte bound')
            raw = self.raw(item['raw']); require(len(raw) == size, 'all exact array words')
            value = np.frombuffer(raw,dtype=dtype).reshape(item['shape'])
            require(not value.flags.writeable, 'immutable shared array backing')
            arrays.append(value); total += len(raw)
        byte_values = tuple(self.raw(item) for item in saved['byte_values'])
        total += sum(len(value) for value in byte_values)
        require(total <= 16 << 20, 'original bounded fragment pool')
        return {'schema':saved['schema'],'logical_id':saved['logical_id'],'part':saved['part'],
                'nodes_jsonl':self.raw(saved['nodes_jsonl']),'arrays':tuple(arrays),'byte_values':byte_values}

    def graph(self, entry):
        raw = self.archive.member('evidence/entries/'+entry['name'],FILE_CAP)
        require(pin(raw) == {k:entry[k] for k in ('bytes','sha256')}, 'entry whole original identity')
        saved = decode(raw,FILE_CAP)
        require(set(saved) == {'sequence','phase','label','run_identity','graph'}, 'complete logical entry')
        require(exact({k:saved[k] for k in ('sequence','phase','label')},
                      {k:entry[k] for k in ('sequence','phase','label')})
                and saved['run_identity'] == self.run_identity, 'entry identity and current run')
        require(type(saved['graph']) is dict, 'original graph manifest object')
        graph = dict(saved['graph'])
        require(type(graph.get('parts')) is list and graph.get('logical_id') == entry['sequence'],
                'documented parts tuple projection and logical identity')
        graph['parts'] = tuple(graph['parts'])
        return saved, GraphView(graph,self.load_part)

    def verify_all_blobs(self, observe):
        total = 0
        for digest, descriptor in sorted(self.blobs.items()):
            require(digest == descriptor.get('sha256'), 'CAS index key identity')
            raw = self.raw(descriptor); total += len(raw)
            observe({'kind':'complete_raw_CAS','sha256':digest,'bytes':len(raw),'compressed':descriptor['compressed']})
            require(total <= RAW_CAP, 'whole unique raw byte bound')
        require(total == self.index['counts']['raw_unique_bytes'], 'whole original raw count')
        return total

    def close(self):
        self.cache.clear(); self.cache_bytes = 0; self.closed = True
