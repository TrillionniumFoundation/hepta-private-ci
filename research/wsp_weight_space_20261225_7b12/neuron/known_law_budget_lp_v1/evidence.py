"""Fixed bounded artifacts with durable partial tables and raw dual words."""
import hashlib
import json
import os
from pathlib import Path
import struct

PARTS, ROWS_PER_PART, PART_LIMIT = 16, 18, 13 * 1024**2 // 4
ROW_LIMIT, META_LIMIT = 180000, 256 * 1024


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(document):
    return (json.dumps(document, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def rational(value):
    assert max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 65536
    return {'numerator_hex': ('-' if value < 0 else '') + format(abs(value.numerator), 'x'),
            'denominator_hex': format(value.denominator, 'x')}


class Evidence:
    def __init__(self, directory, identity):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=True)
        self.identity = identity
        self.rows = []
        self.summary = {'schema': 'hepta-known-law-budget-bound-result-v1',
                        'completed': False, 'phase': 'START', 'identity': identity,
                        'new_Actor': 0, 'new_Hepta_worlds': 0, 'new_neural_weight_gradients': 0,
                        'new_value_DP': 0, 'new_policy_probability_replays': 0,
                        'new_controller_candidates_constructed': 0}
        self.dual_path = self.root / 'DUALS.private.bin'
        with self.dual_path.open('xb') as stream:
            stream.write(b'HPTKDU1\0');stream.flush();os.fsync(stream.fileno())
        self._directory_sync()
        self.store('QUALIFICATION.json', {'completed': False}, 65536)
        for part in range(PARTS):
            self._part(part)
        self.store('RESULT.json', self.summary)
        self.flush()

    def _directory_sync(self):
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def store(self, name, document, maximum=META_LIMIT):
        raw = encoded(document)
        if len(raw) > maximum:
            raise ValueError('ARTIFACT_SIZE_LIMIT')
        path = self.root / name
        pending = path.with_name(path.name + '.pending')
        with pending.open('wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(pending, path);self._directory_sync()
        return pin(raw)

    def _part(self, part, rows=None):
        values = self.rows if rows is None else rows
        first = part * ROWS_PER_PART
        selected = values[first:first + ROWS_PER_PART]
        if any(len(encoded(row)) > ROW_LIMIT for row in selected):
            raise ValueError('ROW_SIZE_LIMIT')
        return self.store('ETA_PART%02d.json' % part,
                          {'schema': 'hepta-known-law-budget-eta-rows-v1',
                           'identity': self.identity, 'first_ordinal': first, 'rows': selected}, PART_LIMIT)

    def initialize_rows(self, rows):
        assert len(rows) == 276 and not self.rows
        for part in range(PARTS):
            self._part(part, rows)
        self.rows = list(rows)
        self.flush()

    def commit_row(self, index, row):
        proposed = list(self.rows);proposed[index] = row
        self._part(index // ROWS_PER_PART, proposed)
        self.rows = proposed

    def append_dual(self, ordinal, equality_marginals, inequality_marginals):
        values = list(equality_marginals) + list(inequality_marginals)
        assert len(equality_marginals) == 396 and len(inequality_marginals) == 3
        raw = struct.pack('<II399d', ordinal, 399, *values)
        offset = self.dual_path.stat().st_size
        if offset + len(raw) > 1024**2:
            raise ValueError('DUAL_ARTIFACT_SIZE_LIMIT')
        with self.dual_path.open('ab') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        return {'offset': offset, **pin(raw), 'equality_count': 396, 'inequality_count': 3}

    def flush(self):
        return self.store('SUMMARY.json', self.summary)

    def finish(self):
        try:
            self.summary['artifacts'] = {
                name: pin((self.root / name).read_bytes())
                for name in ['DUALS.private.bin', 'QUALIFICATION.json']
                + ['ETA_PART%02d.json' % i for i in range(PARTS)]}
            self.store('RESULT.json', self.summary)
        except BaseException:
            self.summary['completed'] = False
            self.summary['result_save_failure'] = True
            raise
        finally:
            self.flush()
