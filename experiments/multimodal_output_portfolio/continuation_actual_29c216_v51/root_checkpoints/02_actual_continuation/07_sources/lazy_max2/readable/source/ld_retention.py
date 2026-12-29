"""Reuse complete original typed Store; add tighter finite outer caps only."""
from gh_retention import Store
from sampler.contract import encoded
import gh_io as io
import ld_contract as C
from ld_io import need


class BoundedStore(Store):
    def _write(self, name, raw, *, final=False):
        reserve = 0 if final else 64 << 20
        need(self.disk_bytes + len(raw) <= C.EVIDENCE_CAP - reserve and self.files < C.MAX_FILES - 1,
             'One-path evidence envelope, including failure/index reserve')
        return super()._write(name, raw, final=final)

    def blob(self, raw):
        need(self.raw_bytes + (0 if io.sha(raw) in self.blobs else len(raw)) <= C.RAW_CAP,
             'One-path unique uncompressed byte envelope')
        return super().blob(raw)

    def snapshot(self, label, value):
        need(len(self.entries) < C.MAX_CAPTURES, 'Finite complete one-path capture bound')
        return super().snapshot(label, value)


class SamplerJournal:
    def __init__(self, writer, guard):
        self.writer, self.guard = writer, guard
        self.rows = []; self.bytes = 0

    def retain(self, label, value):
        self.guard(); raw = encoded(value)
        need(type(label) is str and len(label) <= 160 and len(self.rows) < C.SAMPLER_RECORDS
             and len(raw) <= 512 << 10 and self.bytes + len(raw) <= C.SAMPLER_CAP,
             'Complete bounded sampler records, not a value-only summary')
        name = 'sampler/%04d.json' % (len(self.rows) + 1)
        record = self.writer.raw(name, raw)
        expected = {k: record[k] for k in ('bytes', 'sha256')}
        observed = io.read_file(self.writer.root / name, 512 << 10, expected)
        need(observed == raw, 'Entire sampler original bytes before ACK')
        ack = {'durable': True, 'sequence': len(self.rows) + 1, 'sha256': record['sha256'],
               'value_sha256': record['sha256'], 'value_bytes': len(raw)}
        self.rows.append({'label': label, 'name': name, 'pin': expected, 'ack': ack})
        self.bytes += len(raw)
        return ack

    def close(self):
        for row in self.rows:
            self.guard(); io.read_file(self.writer.root / row['name'], 512 << 10, row['pin'])
        return self.writer.json('SAMPLER_INDEX.json', {'records': self.rows, 'bytes': self.bytes,
             'all_original_record_bytes_revisited': True,
             'word_source_is_not_a_physical_uniformity_proof': True})
