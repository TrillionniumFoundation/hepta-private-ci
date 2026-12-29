"""New durable namespace adapter over the unchanged qualified MM4 typed graph.

All raw words are read on every independent snapshot. CAS never reuses Python
object ids across calls. The original graph/27-class algorithms are unchanged.
"""
from collections import OrderedDict
from pathlib import Path
import hashlib
import json
import time
import zlib
import numpy as np
from mm4_typed import Encoder, GraphView, admitted_classes
from fixed_io import compact, identity, mkdir_new, read_exact, write_new, write_json

RAW_CAP = 1 << 30
DISK_CAP = 512 << 20
MAX_ENTRIES = 4096
MAX_BLOBS = 7000
MAX_BLOB = 16 << 20
READ_CACHE_CAP = 64 << 20


class Retention:
    def __init__(self, root, *, started, seconds=240):
        self.root = mkdir_new(root)
        mkdir_new(self.root / 'blobs')
        mkdir_new(self.root / 'entries')
        self.started, self.seconds = started, seconds
        self.classes = admitted_classes()
        self.blobs, self.entries = {}, []
        self.raw_bytes = self.disk_bytes = 0
        self.failed = False
        self.closing = False
        self.closed = False
        self.pending = None
        self.readback_reports = []
        self.readback_frontier = 0
        self.cache = OrderedDict()
        self.cache_bytes = 0

    def gate(self):
        if self.failed or self.closing or self.closed:
            raise RuntimeError('No new captures after failure or close begins')
        if time.monotonic() - self.started > self.seconds:
            raise TimeoutError('Fixed whole scientific-work budget')
        if self.raw_bytes > RAW_CAP or self.disk_bytes > DISK_CAP:
            raise ValueError('Fixed evidence bounds')

    def _write(self, path, raw, cap):
        if self.disk_bytes + len(raw) > DISK_CAP - (16 << 20):
            raise ValueError('Fixed evidence ceiling with finalization reserve')
        pin = write_new(path, raw, cap)
        self.disk_bytes += len(raw)
        return pin

    def blob(self, raw):
        self.gate()
        if type(raw) is not bytes or len(raw) > MAX_BLOB:
            raise ValueError('Original bounded immutable blob')
        key = hashlib.sha256(raw).hexdigest()
        if key in self.blobs:
            if self.blobs[key]['bytes'] != len(raw):
                raise ValueError('CAS size identity differs')
            return dict(self.blobs[key])
        if self.raw_bytes + len(raw) > RAW_CAP:
            raise ValueError('Full raw evidence ceiling before write')
        if len(self.blobs) >= MAX_BLOBS:
            raise ValueError('Bounded CAS inventory inside the complete archive limit')
        compressed = zlib.compress(raw, 3)
        pin = {'bytes': len(raw), 'sha256': key,
               'compressed': self._write(self.root / 'blobs' / (key + '.zlib'),
                                         compressed, MAX_BLOB + (1 << 20))}
        if self.raw(pin, cache=False) != raw:
            raise ValueError('Original whole bytes readback differs')
        # Only publish content after file+directory fsync and full readback.
        self.blobs[key] = pin
        self.raw_bytes += len(raw)
        return dict(pin)

    def raw(self, pin, *, cache=True):
        if (type(pin) is not dict or set(pin) != {'bytes', 'sha256', 'compressed'}
                or type(pin['bytes']) is not int or not 0 <= pin['bytes'] <= MAX_BLOB
                or type(pin['sha256']) is not str or len(pin['sha256']) != 64
                or any(c not in '0123456789abcdef' for c in pin['sha256'])):
            raise ValueError('Exact bounded CAS descriptor')
        key = pin['sha256']
        if cache and key in self.cache:
            saved_pin, raw = self.cache[key]
            if pin != saved_pin:
                raise ValueError('Cache identity differs')
            self.cache.move_to_end(key)
            return raw
        data = read_exact(self.root / 'blobs' / (key + '.zlib'),
                          MAX_BLOB + (1 << 20), pin['compressed'])
        decoder = zlib.decompressobj()
        raw = decoder.decompress(data, pin['bytes'] + 1)
        if (len(raw) != pin['bytes'] or not decoder.eof or decoder.unused_data
                or decoder.unconsumed_tail or identity(raw) != {'bytes': pin['bytes'], 'sha256': key}):
            raise ValueError('Exact decompressed SHA/length/EOF')
        if cache:
            while self.cache and self.cache_bytes + len(raw) > READ_CACHE_CAP:
                _, (_, old) = self.cache.popitem(last=False)
                self.cache_bytes -= len(old)
            self.cache[key] = (dict(pin), raw)
            self.cache_bytes += len(raw)
        return raw

    def emit_part(self, part):
        arrays = []
        for value in part['arrays']:
            arrays.append({'dtype': value.dtype.str, 'shape': list(value.shape),
                           'raw': self.blob(value.tobytes(order='C'))})
        saved = {'schema': part['schema'], 'logical_id': part['logical_id'],
                 'part': part['part'], 'nodes_jsonl': self.blob(part['nodes_jsonl']),
                 'arrays': arrays, 'byte_values': [self.blob(x) for x in part['byte_values']]}
        return self.blob(compact(saved))

    def load_part(self, pin):
        saved = json.loads(self.raw(pin))
        if type(saved) is not dict or set(saved) != {'schema', 'logical_id', 'part', 'nodes_jsonl', 'arrays', 'byte_values'}:
            raise ValueError('Original complete typed fragment fields')
        arrays = []
        for item in saved['arrays']:
            if set(item) != {'dtype', 'shape', 'raw'} or type(item['shape']) is not list or len(item['shape']) > 64:
                raise ValueError('Original plain array descriptor')
            dtype = np.dtype(item['dtype'])
            if dtype.hasobject or dtype.fields is not None or dtype.metadata is not None or dtype.itemsize <= 0:
                raise ValueError('No object/structured array')
            count = 1
            for n in item['shape']:
                if type(n) is not int or n < 0:
                    raise ValueError('Exact nonnegative array shape')
                count *= n
                if count * dtype.itemsize > MAX_BLOB:
                    raise ValueError('Array byte bound')
            raw = self.raw(item['raw'])
            if len(raw) != count * dtype.itemsize:
                raise ValueError('Complete array bytes versus dtype/shape')
            value = np.frombuffer(raw, dtype=dtype).reshape(item['shape'])
            value.flags.writeable = False
            arrays.append(value)
        return {'schema': saved['schema'], 'logical_id': saved['logical_id'], 'part': saved['part'],
                'nodes_jsonl': self.raw(saved['nodes_jsonl']), 'arrays': tuple(arrays),
                'byte_values': tuple(self.raw(x) for x in saved['byte_values'])}

    def snapshot(self, label, value, *, compare=False):
        self.gate()
        if type(label) is not str or len(label) > 256 or len(self.entries) >= MAX_ENTRIES:
            raise ValueError('Fixed named capture domain')
        seq = len(self.entries) + 1
        self.pending = {'sequence': seq, 'label': label, 'ACK': False,
                        'complete_entry_name': '%06d.json' % seq}
        try:
            graph = Encoder(seq, self.emit_part, self.classes).encode(value)
            record = {'sequence': seq, 'label': label, 'graph': graph}
            if compare:
                view = GraphView(graph, self.load_part)
                try:
                    record['typed_readback'] = view.validate()
                    record['compare_original'] = view.compare_original(value, self.classes)
                finally:
                    view.close()
            name = '%06d.json' % seq
            pin = self._write(self.root / 'entries' / name, compact(record), 8 << 20)
            self.entries.append({'name': name, 'label': label, **pin})
            self.pending = None
            return {'durable': True, 'sequence': seq, 'sha256': pin['sha256']}
        except BaseException:
            self.failed = True
            raise

    def retain(self, envelope):
        if type(envelope) is not dict or set(envelope) != {'label', 'value'}:
            raise ValueError('Original Recorder envelope')
        return self.snapshot(envelope['label'], envelope['value'])

    def entry(self, sequence):
        if type(sequence) is not int or not 1 <= sequence <= len(self.entries):
            raise ValueError('Actual retained entry sequence')
        pin = self.entries[sequence - 1]
        raw = read_exact(self.root / 'entries' / pin['name'], 8 << 20,
                         {k: pin[k] for k in ('bytes', 'sha256')})
        value = json.loads(raw)
        if value['sequence'] != sequence or value['label'] != pin['label']:
            raise ValueError('Exact logical entry binding')
        # This is transport metadata, not a new interpretation of the typed
        # value. The unchanged GraphView ABI requires its part inventory tuple.
        if type(value['graph']) is not dict or type(value['graph'].get('parts')) is not list:
            raise ValueError('Exact JSON transport of the original graph inventory')
        value['graph']['parts'] = tuple(value['graph']['parts'])
        return value

    def _final_json(self, name, value):
        raw = compact(value)
        if len(raw) > 16 << 20 or self.disk_bytes + len(raw) > DISK_CAP:
            raise ValueError('Final metadata counts inside the fixed disk cap')
        pin = write_new(self.root / name, raw, 16 << 20)
        self.disk_bytes += len(raw)
        return pin

    def readback_prefix(self, until):
        if self.failed or type(until) is not int or not self.readback_frontier <= until <= len(self.entries):
            raise ValueError('Original complete durable prefix only')
        for seq in range(self.readback_frontier + 1, until + 1):
            entry = self.entry(seq)
            view = GraphView(entry['graph'], self.load_part)
            try:
                report = view.validate()
            finally:
                view.close()
            self.readback_reports.append({'sequence': seq, 'label': entry['label'],
                                          'entry': self.entries[seq - 1], 'typed': report})
            self.readback_frontier = seq
        return {'through_sequence': until, 'all_prior_graphs_fully_validated': True,
                'graphs': len(self.readback_reports), 'new_scientific_calls': 0}

    def compare_entry(self, receipt, value):
        entry = self.entry(receipt['sequence'])
        if receipt.get('durable') is not True or receipt['sha256'] != self.entries[receipt['sequence'] - 1]['sha256']:
            raise ValueError('Actual ACK identity')
        view = GraphView(entry['graph'], self.load_part)
        try:
            result = {'typed': view.validate(), 'original': view.compare_original(value, self.classes)}
        finally:
            view.close()
        return result

    def close(self):
        if self.failed or self.closing or self.closed:
            raise RuntimeError('One successful close attempt only')
        self.closing = True
        try:
            self.readback_prefix(len(self.entries))
            # Cached earlier checks do not substitute a final actual file read.
            for pin in self.blobs.values():
                self.raw(pin, cache=False)
            for seq in range(1, len(self.entries) + 1):
                self.entry(seq)
            before_metadata = self.disk_bytes
            readback_pin = self._final_json('FULL_TYPED_READBACK.json', {
                'schema': 'ndu.fixed-static15.full-typed-readback.v1',
                'passed': True, 'reports': self.readback_reports,
                'graphs': len(self.entries), 'new_scientific_calls': 0})
            index = {'schema': 'ndu.fixed-static15.exact-word-retention.v1',
                'entries': self.entries, 'blobs': self.blobs, 'raw_unique_bytes': self.raw_bytes,
                'disk_bytes_before_index': self.disk_bytes, 'full_typed_readback': readback_pin,
                'all_entries_and_blobs_full_readback': True, 'native_calls': 0,
                'cross_capture_object_id_cache': False, 'pending_unacknowledged': self.pending}
            index_pin = self._final_json('INDEX.json', index)
            marker = {'schema': 'ndu.fixed-static15.close.v1', 'passed': True,
                'index': index_pin, 'readback': readback_pin, 'durable_frontier': len(self.entries),
                'file_and_directory_sync_before_ACK': True,
                'consumer_requires_actual_successful_PROCESS_and_normal': True}
            close_pin = self._final_json('CLOSE.json', marker)
            self.closed = True
            return dict(marker, close_pin=close_pin, raw_unique_bytes=self.raw_bytes,
                        compressed_bytes_before_close_metadata=before_metadata,
                        total_recorded_disk_bytes=self.disk_bytes)
        except BaseException:
            self.failed = True
            raise
        finally:
            self.cache.clear()
            self.cache_bytes = 0

    def abort(self, error):
        self.failed = True
        self.cache.clear()
        self.cache_bytes = 0
        return write_json(self.root / 'ABORT.json', {
            'schema': 'ndu.fixed-static15.retention-abort.v1', 'passed': False,
            'error': error, 'entries_ACKed': self.entries, 'blobs_ACKed': self.blobs,
            'raw_unique_bytes': self.raw_bytes, 'compressed_bytes': self.disk_bytes,
            'pending_unacknowledged': self.pending, 'typed_frontier': self.readback_frontier,
            'completed_typed_reports': self.readback_reports,
            'partial_files_preserved_by_outer_archive': True,
            'marker_presence_alone_not_success': True})
