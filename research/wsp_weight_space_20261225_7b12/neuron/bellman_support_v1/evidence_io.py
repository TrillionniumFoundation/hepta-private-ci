"""Fixed complete artifact inventory, exact encodings, atomic durable progress."""
from fractions import Fraction as F
from math import gcd, lcm
import hashlib
import json
import os
from pathlib import Path
import struct
from graph_core import checked, need
from risk_core import METRICS, quantized_interval

MAX_FILE = 4*1024**2
MAX_TOTAL = 64*1024**2
VALUE_PARTS, VALUE_ROWS = 2, 198
PMF_PARTS, PMF_ROWS = 4, 500
CDF_PARTS, CDF_ROWS = 4, 140
FILES = (['PROPOSAL.policy', 'PRICE.policy', 'INITIAL.policy', 'DECISIONS.private.bin']
         + ['VALUES_PART%d.private.bin' % i for i in range(VALUE_PARTS)]
         + ['INITIAL_VALUES_PART%d.private.bin' % i for i in range(VALUE_PARTS)]
         + ['PMF_L%d_PART%d.private.bin' % (law, i) for law in range(2) for i in range(PMF_PARTS)]
         + ['CDF_%s_PART%d.private.bin' % (kind, i) for kind in ('CONT', 'Q48') for i in range(CDF_PARTS)]
         + ['QUALIFICATION.json', 'INPUT_BINDING.json'])


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(document):
    return (json.dumps(document, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def fraction_bytes(value):
    checked(value)
    a, b = abs(value.numerator), value.denominator
    a = a.to_bytes(max(1, (a.bit_length()+7)//8), 'big')
    b = b.to_bytes((b.bit_length()+7)//8, 'big')
    return struct.pack('>BII', int(value < 0), len(a), len(b))+a+b


def read_fraction(raw, position):
    need(position+9 <= len(raw), 'FRACTION_HEADER')
    sign, n, d = struct.unpack_from('>BII', raw, position)
    position += 9
    need(sign in (0, 1) and 1 <= n <= 8192 and 1 <= d <= 8192 and position+n+d <= len(raw),
         'FRACTION_LENGTH')
    aa, bb = raw[position:position+n], raw[position+n:position+n+d]
    need((n == 1 or aa[0] != 0) and bb[0] != 0, 'FRACTION_MINIMAL')
    a, b = int.from_bytes(aa, 'big'), int.from_bytes(bb, 'big')
    need(gcd(a, b) == 1 and not(a == 0 and sign), 'FRACTION_CANONICAL')
    return checked(F(-a if sign else a, b)), position+n+d


def rational(value):
    checked(value)
    return {'numerator_hex': ('-' if value < 0 else '')+format(abs(value.numerator), 'x'),
            'denominator_hex': format(value.denominator, 'x')}


def parse_rational(value):
    need(type(value) is dict and set(value) == {'numerator_hex', 'denominator_hex'}, 'RATIONAL_RECORD')
    return checked(F(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16)))


def record(value):
    try:
        display = float(value)
        if not (-1e300 < display < 1e300):
            display = None
    except OverflowError:
        display = None
    interval = quantized_interval(value)
    if not all(-(1 << 63) <= x < (1 << 63) for x in interval):
        interval = None
    return {'fraction_sha256': hashlib.sha256(fraction_bytes(value)).hexdigest(),
            'numerator_bits': abs(value.numerator).bit_length(),
            'denominator_bits': value.denominator.bit_length(),
            'Q32_interval': interval, 'display_not_used_for_decisions': display}


def public_values(value):
    if type(value) is F:
        return record(value)
    if isinstance(value, dict):
        return {str(k): public_values(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [public_values(v) for v in value]
    return value


def old_pmf(raw):
    need(len(raw) >= 16, 'PMF_HEADER')
    magic, count, n = struct.unpack_from('<8sII', raw)
    need(magic in (b'HPTGPM1\0', b'HPTSPM1\0') and 1 <= count <= 1932 and 1 <= n <= 8192,
         'PMF_LAYOUT')
    need(16+n <= len(raw) and raw[16] != 0, 'PMF_DENOMINATOR')
    den = int.from_bytes(raw[16:16+n], 'big')
    position, out, previous, common_gcd = 16+n, {}, None, den
    for _ in range(count):
        reward, position = read_fraction(raw, position)
        need(max(abs(reward.numerator).bit_length(), reward.denominator.bit_length()) <= 128,
             'REWARD_BITS')
        need(position+5 <= len(raw), 'PMF_ATOM_HEADER')
        calls, size = struct.unpack_from('<BI', raw, position)
        position += 5
        need(1 <= calls <= 7 and 1 <= size <= 8192 and position+size <= len(raw)
             and raw[position] != 0, 'PMF_ATOM')
        numerator = int.from_bytes(raw[position:position+size], 'big')
        position += size
        key = (reward, calls)
        need(0 < numerator <= den and (previous is None or previous < key), 'PMF_ORDER_MASS')
        common_gcd = gcd(common_gcd, numerator)
        out[key] = checked(F(numerator, den))
        previous = key
    need(position == len(raw) and common_gcd == 1 and sum(out.values(), F()) == 1,
         'PMF_COMPLETE_CANONICAL')
    return out


class Evidence:
    def __init__(self, root, identity):
        self.root, self.identity = Path(root), identity
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest = {}
        self.decision_values = {}
        self.summary = {'schema': 'hepta-bellman-support-result-v1', 'identity': identity,
                        'completed': False, 'phase': 'START', 'active_work': None,
                        'new_Actor': 0, 'new_worlds': 0, 'new_neural_gradient_steps': 0,
                        'new_LP': 0, 'new_random_draws': 0,
                        'native_or_production_authority': False}
        for name in FILES:
            self.store(name, b'HPTEMPTY', raw=True, state='NOT_PRODUCED')
        self.store('RESULT.json', self.summary)
        self.flush()

    def sync_directory(self):
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def store(self, name, value, raw=False, state='COMPLETE'):
        need(name in FILES or name in ('RESULT.json', 'SUMMARY.json'), 'ARTIFACT_ALLOWLIST')
        body = value if raw else encoded(value)
        limit = MAX_FILE
        if name in ('RESULT.json', 'SUMMARY.json'):
            limit = 1024**2
        elif name == 'QUALIFICATION.json':
            limit = 65536
        elif name == 'INPUT_BINDING.json':
            limit = 131072
        need(len(body) <= limit, 'ARTIFACT_BYTES')
        used = sum(p.stat().st_size for p in self.root.iterdir() if p.is_file())
        need(used+len(body) <= MAX_TOTAL, 'ARTIFACT_TOTAL_WITH_PENDING')
        target, pending = self.root/name, self.root/(name+'.pending')
        with pending.open('xb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(pending, target)
        self.sync_directory()
        if name in FILES:
            self.manifest[name] = dict(pin(body), state=state)
        return pin(body)

    def flush(self):
        self.summary['artifact_manifest'] = dict(self.manifest)
        return self.store('SUMMARY.json', self.summary)

    def value_parts(self, values, prefix='VALUES'):
        need(len(values) == 396 and prefix in ('VALUES', 'INITIAL_VALUES'), 'VALUE_COUNT_PREFIX')
        for i in range(VALUE_PARTS):
            subset = values[i*VALUE_ROWS:(i+1)*VALUE_ROWS]
            body = struct.pack('<8sIII', b'HPTGEV1\0', i*VALUE_ROWS, len(subset), 1)
            body += b''.join(fraction_bytes(v) for v in subset)
            self.store('%s_PART%d.private.bin' % (prefix, i), body, raw=True)

    def decisions(self, **values):
        proposed = dict(self.decision_values)
        proposed.update(values)
        need(len(proposed) <= 64, 'DECISION_SCALAR_COUNT')
        body = bytearray(struct.pack('<8sI', b'HPTDEC1\0', len(proposed)))
        for name, value in sorted(proposed.items()):
            label = name.encode('ascii')
            need(1 <= len(label) <= 96, 'DECISION_LABEL')
            body.extend(struct.pack('<B', len(label)))
            body.extend(label)
            body.extend(fraction_bytes(value))
        need(len(body) <= 1060000, 'DECISION_FILE_BOUND')
        self.store('DECISIONS.private.bin', bytes(body), raw=True)
        self.decision_values = proposed
        self.summary['decision_scalar_names'] = sorted(proposed)

    def pmf_parts(self, law, values):
        need(law in (0, 1) and 1 <= len(values) <= 1932 and sum(values.values(), F()) == 1,
             'PMF_OUTPUT_DOMAIN')
        denominator = 1
        for p in values.values():
            need(0 < checked(p) <= 1, 'PMF_OUTPUT_PROBABILITY')
            denominator = lcm(denominator, p.denominator)
            need(denominator.bit_length() <= 65536, 'COMMON_DENOMINATOR_BITS')
        den = denominator.to_bytes((denominator.bit_length()+7)//8, 'big')
        rows = sorted(values.items())
        for i in range(PMF_PARTS):
            subset = rows[i*PMF_ROWS:(i+1)*PMF_ROWS]
            body = bytearray(struct.pack('<8sIIII', b'HPTPMF2\0', i*PMF_ROWS, len(subset), len(rows), len(den))+den)
            for (reward, calls), p in subset:
                need(max(abs(reward.numerator).bit_length(), reward.denominator.bit_length()) <= 128,
                     'REWARD_BITS')
                numerator = p.numerator*(denominator//p.denominator)
                raw = numerator.to_bytes((numerator.bit_length()+7)//8, 'big')
                body.extend(fraction_bytes(reward))
                body.extend(struct.pack('<BI', calls, len(raw)))
                body.extend(raw)
            self.store('PMF_L%d_PART%d.private.bin' % (law, i), bytes(body), raw=True)
        return {'atoms': len(rows), 'common_denominator_bits': denominator.bit_length(),
                'parts': PMF_PARTS, 'maximum_rows_per_part': PMF_ROWS}

    def finish(self):
        try:
            need(set(self.manifest) == set(FILES), 'COMPLETE_ARTIFACT_INVENTORY')
            for name, expected in self.manifest.items():
                need(pin((self.root/name).read_bytes()) == {k: expected[k] for k in ('bytes', 'sha256')},
                     'ARTIFACT_READBACK')
            self.summary['artifact_manifest'] = dict(self.manifest)
            self.store('RESULT.json', self.summary)
        except BaseException:
            self.summary['completed'] = False
            self.summary['result_or_artifact_save_failure'] = True
            raise
        finally:
            self.flush()


class CutWriter:
    def __init__(self, evidence, kind):
        need(kind in ('CONT', 'Q48'), 'CDF_KIND')
        self.evidence, self.kind, self.rows = evidence, kind, []

    def _part(self, part):
        subset = self.rows[part*CDF_ROWS:(part+1)*CDF_ROWS]
        body = struct.pack('<8sIII', b'HPTCDF1\0', part*CDF_ROWS, len(subset), 12)
        body += b''.join(subset)
        self.evidence.store('CDF_%s_PART%d.private.bin' % (self.kind, part), body, raw=True)

    def add(self, ordinal, theta, statistics, gates):
        need(ordinal == len(self.rows) and ordinal < 552 and len(statistics) == 3, 'CDF_ROW_ORDER')
        words = []
        for stats in statistics:
            for name in METRICS:
                words.extend(quantized_interval(stats[name]))
        need(len(words) == 24 and all(-(1 << 63) <= x < (1 << 63) for x in words), 'CDF_METRIC_WORDS')
        row = fraction_bytes(theta)+struct.pack('<24q4B', *words,
            *(int(gates[name]) for name in ('mean', 'risk', 'calls', 'strict_J')))
        self.rows.append(row)
        if len(self.rows) % CDF_ROWS == 0:
            self._part((len(self.rows)-1)//CDF_ROWS)

    def finish(self):
        need(2 <= len(self.rows) <= 552, 'CDF_TOTAL')
        for part in range(CDF_PARTS):
            if part*CDF_ROWS >= len(self.rows) or (part+1)*CDF_ROWS > len(self.rows):
                self._part(part)
        return {'rows': len(self.rows), 'parts': CDF_PARTS, 'rows_per_part': CDF_ROWS,
                'theta_exact': True, 'statistics': '12 outward Q32.32 intervals; exact values reconstruct from saved complete PMFs.'}
