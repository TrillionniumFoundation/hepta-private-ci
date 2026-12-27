"""Archive-backed CAS reads and inert logical navigation. No scientific imports."""
from collections import OrderedDict
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import struct
import zlib
import numpy as np
from audit_io import pin, parse
from inert_graph import GraphView, CLASS_FIELDS

MAX_BLOB = 16 << 20
CACHE_CAP = 64 << 20


def public_value(value):
    """Only small selected public values. Never silently serializes an array."""
    if isinstance(value, Fraction):
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if value is None or type(value) in (bool, int, str, float):
        return value
    if type(value) in (tuple, list):
        return [public_value(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: public_value(v) for k, v in value.items()}
    raise TypeError('explicit small public projection required')


def array_pin(value):
    if type(value) is not np.ndarray or value.dtype.hasobject:
        raise TypeError('plain saved array')
    return {'dtype': value.dtype.str, 'shape': list(value.shape), **pin(value.tobytes(order='C'))}


def word(value):
    return struct.pack('<d', float(value)).hex()


class Nav:
    """Navigate retained fields without reconstructing an endpoint or live class."""
    def __init__(self, view):
        self.view = view

    def cell(self, *path):
        cell = self.view.manifest['root']
        for key in path:
            if type(cell) is not dict or set(cell) != {'ref'}:
                raise ValueError('saved navigation reached scalar')
            row = self.view.node(cell['ref'])
            self.view._members(row)
            if row['kind'] == 'class':
                found = [v for k, v in row['fields'] if k == key]
                if len(found) != 1:
                    raise KeyError('saved exact class field')
                cell = found[0]
            elif row['kind'] == 'dict':
                found = [v for k, v in row['items']
                         if self.view.materialize(k, max_nodes=4096) == key]
                if len(found) != 1:
                    raise KeyError('saved exact mapping field')
                cell = found[0]
            elif row['kind'] in ('tuple', 'list'):
                if type(key) is not int or not 0 <= key < len(row['items']):
                    raise IndexError('saved sequence index')
                cell = row['items'][key]
            else:
                raise ValueError('saved navigation cannot enter a payload/array')
        return cell

    def get(self, *path):
        return self.view.materialize(self.cell(*path))

    def node(self, *path):
        cell = self.cell(*path)
        if type(cell) is not dict or set(cell) != {'ref'}:
            raise ValueError('saved structured node expected')
        return self.view.node(cell['ref'])

    def same_reference(self, a, b):
        return self.cell(*a) == self.cell(*b)


class Retained:
    def __init__(self, science, audit):
        self.science, self.audit = science, audit
        self.index = science.json('evidence/INDEX.json')
        self.closed = science.json('evidence/CLOSE.json')
        self.saved_readback = science.json('evidence/FULL_TYPED_READBACK.json')
        self.entries = self.index['entries']
        self.blobs = self.index['blobs']
        self.cache = OrderedDict()
        self.cache_bytes = 0
        self.used = set()
        self.labels = {}
        self.entry_values = {}
        self.reports = []
        audit.check('CAS.index_schema', self.index['schema'] == 'ndu.fixed-static15.exact-word-retention.v1')
        audit.check('CAS.success_flags', self.index['all_entries_and_blobs_full_readback'] is True
                    and self.index['native_calls'] == 0
                    and self.index['cross_capture_object_id_cache'] is False
                    and self.index['pending_unacknowledged'] is None)
        audit.check('CAS.actual_counts', len(self.entries) == 458 and len(self.blobs) == 1230)
        audit.check('CAS.close', self.closed == {
            'schema': 'ndu.fixed-static15.close.v1', 'passed': True,
            'index': science.members['evidence/INDEX.json'],
            'readback': science.members['evidence/FULL_TYPED_READBACK.json'],
            'durable_frontier': 458, 'file_and_directory_sync_before_ACK': True,
            'consumer_requires_actual_successful_PROCESS_and_normal': True})
        audit.check('CAS.readback_pin', self.index['full_typed_readback'] == self.closed['readback'])
        audit.check('CAS.original_readback', self.saved_readback['schema'] == 'ndu.fixed-static15.full-typed-readback.v1'
                    and self.saved_readback['passed'] is True and self.saved_readback['graphs'] == 458
                    and self.saved_readback['new_scientific_calls'] == 0
                    and len(self.saved_readback['reports']) == 458)
        raw_total, disk_total = 0, 0
        for key, descriptor in self.blobs.items():
            audit.check('CAS.blob_pin:' + key, descriptor['sha256'] == key
                        and science.members['evidence/blobs/' + key + '.zlib'] == descriptor['compressed'])
            self.raw(descriptor, cache=False, used=False)
            raw_total += descriptor['bytes']
            disk_total += descriptor['compressed']['bytes']
        audit.check('CAS.unique_raw_bytes', raw_total == self.index['raw_unique_bytes'] <= 1 << 30)
        for seq, descriptor in enumerate(self.entries, 1):
            name = 'evidence/entries/%06d.json' % seq
            audit.check('CAS.entry_pin:%d' % seq, descriptor['name'] == '%06d.json' % seq
                        and {k: descriptor[k] for k in ('bytes', 'sha256')} == science.members[name])
            value = science.json(name, 8 << 20)
            audit.check('CAS.entry_fields:%d' % seq, set(value) <= {'sequence','label','graph','typed_readback','compare_original'}
                        and {'sequence','label','graph'} <= set(value)
                        and value['sequence'] == seq and value['label'] == descriptor['label']
                        and type(value['graph'].get('parts')) is list)
            value['graph']['parts'] = tuple(value['graph']['parts'])
            self.entry_values[seq] = value
            self.labels.setdefault(value['label'], []).append(seq)
            disk_total += descriptor['bytes']
        self.compressed_before_metadata = disk_total
        audit.check('CAS.disk_before_index', self.index['disk_bytes_before_index'] ==
                    disk_total + science.members['evidence/FULL_TYPED_READBACK.json']['bytes'])
        self.total_recorded = self.index['disk_bytes_before_index'] + sum(science.members[n]['bytes'] for n in
                    ('evidence/INDEX.json', 'evidence/CLOSE.json'))
        audit.check('CAS.disk_bound', self.total_recorded <= 512 << 20)

    def raw(self, descriptor, *, cache=True, used=True):
        if (type(descriptor) is not dict or set(descriptor) != {'bytes','sha256','compressed'}
                or type(descriptor['bytes']) is not int or not 0 <= descriptor['bytes'] <= MAX_BLOB):
            raise ValueError('exact bounded CAS descriptor')
        key = descriptor['sha256']
        if key not in self.blobs or descriptor != self.blobs[key]:
            raise ValueError('CAS descriptor not in exact original index')
        if used:
            self.used.add(key)
        if cache and key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        data = self.science.read('evidence/blobs/' + key + '.zlib', MAX_BLOB + (1 << 20))
        if pin(data) != descriptor['compressed']:
            raise ValueError('compressed whole CAS identity')
        decoder = zlib.decompressobj()
        raw = decoder.decompress(data, descriptor['bytes'] + 1)
        if (len(raw) != descriptor['bytes'] or not decoder.eof or decoder.unused_data
                or decoder.unconsumed_tail or pin(raw) != {k:descriptor[k] for k in ('bytes','sha256')}):
            raise ValueError('complete bounded raw CAS SHA/EOF')
        if cache:
            while self.cache and self.cache_bytes + len(raw) > CACHE_CAP:
                _, old = self.cache.popitem(last=False)
                self.cache_bytes -= len(old)
            self.cache[key] = raw
            self.cache_bytes += len(raw)
        return raw

    def load_part(self, descriptor):
        saved = parse(self.raw(descriptor))
        if type(saved) is not dict or set(saved) != {'schema','logical_id','part','nodes_jsonl','arrays','byte_values'}:
            raise ValueError('complete fragment transport')
        arrays = []
        for item in saved['arrays']:
            if set(item) != {'dtype','shape','raw'} or type(item['shape']) is not list or len(item['shape']) > 64:
                raise ValueError('original array descriptor')
            dtype = np.dtype(item['dtype'])
            if dtype.hasobject or dtype.fields is not None or dtype.metadata is not None or dtype.itemsize <= 0:
                raise ValueError('plain raw array dtype')
            count = 1
            for n in item['shape']:
                if type(n) is not int or n < 0:
                    raise ValueError('nonnegative exact shape')
                count *= n
                if count * dtype.itemsize > MAX_BLOB:
                    raise ValueError('array byte bound')
            raw = self.raw(item['raw'])
            if len(raw) != count * dtype.itemsize:
                raise ValueError('complete raw shape/dtype equality')
            value = np.frombuffer(raw, dtype=dtype).reshape(item['shape'])
            value.flags.writeable = False
            arrays.append(value)
        return {'schema':saved['schema'], 'logical_id':saved['logical_id'], 'part':saved['part'],
                'nodes_jsonl':self.raw(saved['nodes_jsonl']), 'arrays':tuple(arrays),
                'byte_values':tuple(self.raw(x) for x in saved['byte_values'])}

    def sequence(self, label, ordinal=0):
        if label not in self.labels or not 0 <= ordinal < len(self.labels[label]):
            raise ValueError('required original capture label: ' + label)
        return self.labels[label][ordinal]

    @contextmanager
    def open(self, label_or_seq, ordinal=0):
        seq = self.sequence(label_or_seq, ordinal) if type(label_or_seq) is str else label_or_seq
        view = GraphView(self.entry_values[seq]['graph'], self.load_part)
        try:
            yield Nav(view)
        finally:
            view.close()

    def get(self, label_or_seq, *path, ordinal=0):
        with self.open(label_or_seq, ordinal) as n:
            return n.get(*path)

    def ack(self, receipt, label=None):
        seq = receipt['sequence']
        self.audit.check('ACK:%d' % seq, type(seq) is int and 1 <= seq <= 458
            and set(receipt) == {'durable','sequence','sha256'} and receipt['durable'] is True
            and receipt['sha256'] == self.entries[seq-1]['sha256']
            and (label is None or self.entries[seq-1]['label'] == label))
        return seq

    def full_validate(self):
        for seq in range(1, 459):
            entry = self.entry_values[seq]
            with self.open(seq) as nav:
                report = nav.view.validate()
            complete = {'sequence':seq,'label':entry['label'],'entry':self.entries[seq-1],'typed':report}
            self.audit.event('TYPED_GRAPH_RETURNS.jsonl', complete)
            self.audit.check('typed.full_original:%d' % seq, complete == self.saved_readback['reports'][seq-1])
            if 'typed_readback' in entry:
                self.audit.check('typed.original_inline:%d' % seq, report == entry['typed_readback'])
            if 'compare_original' in entry:
                v = entry['compare_original']
                self.audit.check('typed.original_compare_claim:%d' % seq, v['passed'] is True
                    and v['full_original_words'] is True and v['new_owner_seal_or_forward'] is False
                    and all(v[k] == report[k] for k in ('visits','nodes','arrays','array_bytes','alias_refs')))
            self.reports.append(complete)
        self.audit.check('CAS.every_blob_reached', self.used == set(self.blobs))
        self.audit.save('INDEPENDENT_FULL_TYPED_READBACK.json', {
            'graphs':len(self.reports),'reports':self.reports,
            'allowed_registry_types':len(CLASS_FIELDS),
            'observed_registry_types':sorted({k for r in self.reports for k in r['typed']['class_counts']}),
            'total_visits':sum(r['typed']['visits'] for r in self.reports),
            'live_classes_restored':0,'candidate_calls':0,
            'same_original_validator_function_bodies':True})
        self.audit.save('CAPTURE_INDEX.json', {'entries':self.entries,'by_label':self.labels,
            'CAS_blobs':self.blobs,'unique_raw_bytes':self.index['raw_unique_bytes']})

    def release(self):
        self.cache.clear()
        self.cache_bytes = 0
