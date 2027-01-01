"""Read only the pinned completed own-development export, in bounded cases."""
from fractions import Fraction
from pathlib import Path
import gzip
import hashlib
import json
import math
import struct
import zlib
import numpy as np
from sparse_oracle import SparseOracle


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def expand(raw):
    decoder = zlib.decompressobj(16+zlib.MAX_WBITS)
    result = decoder.decompress(raw, 16*1024**2+1)
    need(len(result) <= 16*1024**2 and decoder.eof and not decoder.unused_data
         and not decoder.unconsumed_tail, 'single bounded gzip member')
    return result


def canonical(text):
    need(type(text) is str and len(text) <= 20000, 'bounded rational text')
    value = Fraction(text)
    need(str(value) == text, 'canonical rational text')
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 32768,
         'rational bit cap')
    return value


class ExportInputs:
    def __init__(self, root, manifest_pin, result_pin):
        self.root = Path(root).resolve()
        self.reads, self.bytes = 0, 0
        raw = self._read('OUTPUT_MANIFEST.json', manifest_pin)
        records = decode(raw)
        need(type(records) is list and len(records) < 1000, 'bounded export manifest')
        self.manifest = {}
        for record in records:
            name = record['name']
            need(name not in self.manifest, 'unique export filename')
            self.manifest[name] = {k: record[k] for k in ('bytes', 'sha256')}
        need(self.manifest.get('RESULT.json') == result_pin, 'completed export result pin')
        self.result = self.json('RESULT.json')
        need(self.result['complete'] and self.result['counts']['worlds'] == 177 and
             self.result['counts']['states'] == 76984, 'completed development177 export')
        need(self.result['Actor'] == self.result['hidden_reconstruction'] == self.result['head_forward'] ==
             self.result['DP'] == self.result['LP'] == self.result['independent_payload_reads'] == 0,
             'saved own-only source event')
        self.index = self.json('CASE_INDEX.json')
        need(len(self.index) == 177, 'full world axis')
        self.parameters = self.json('PARAMETER_BINDING.json')
        self.parent = self.read('PARENT_BODY196.f64le')
        self.reference = self.read('REFERENCE_BODY196.f64le')
        need(pin(self.parent) == self.parameters['parent_body'] and
             pin(self.reference) == self.parameters['reference_body'], 'physical parameter body identity')
        self.slices = []

    def _read(self, name, expected):
        need(type(name) is str and not name.startswith('/') and '..' not in Path(name).parts,
             'relative declared filename')
        path = self.root/name
        need(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(self.root),
             'regular input under export root')
        need(type(expected['bytes']) is int and 0 <= expected['bytes'] <= 4*1024**2,
             'single stored input cap')
        need(path.stat().st_size == expected['bytes'], 'input length before read')
        raw = path.read_bytes()
        need(pin(raw) == expected, 'input exact SHA/length: '+name)
        self.reads += 1
        self.bytes += len(raw)
        return raw

    def read(self, name):
        need(name in self.manifest, 'declared output asset')
        return self._read(name, self.manifest[name])

    def json(self, name):
        raw = self.read(name)
        return decode(expand(raw) if name.endswith('.gz') else raw)

    def case(self, ordinal):
        need(type(ordinal) is int and 0 <= ordinal < 177, 'world ordinal')
        prefix = f'development_{ordinal:03d}'
        item = self.index[ordinal]
        need(item['name'] == prefix+'/OWN_SAFE_INPUTS.json.gz' and
             {k: item[k] for k in ('bytes', 'sha256')} == self.manifest[item['name']],
             'ordered case-index identity')
        case = self.json(item['name'])
        need(case['schema'] == 'hepta.reward147.own-parent-sparse-export.v1' and
             case['ordinal'] == ordinal and case['output_name'] == prefix and
             case['group'] == 'development177' and case['root'] == 0,
             'own development axis')
        n = case['states']
        need(type(n) is int and 1 <= n <= 1035 and case['all_parent_anchors_exact'] and
             case['all_zero_deltas_feasible'], 'completed case checks')
        need(case['feature_ref'] == prefix+'/H48.f64le.gz' and
             case['parent_score_ref'] == prefix+'/PARENT_Q6.f64le.gz', 'feature/score paths')
        hidden = expand(self.read(case['feature_ref']))
        q6 = expand(self.read(case['parent_score_ref']))
        actions = self.read(prefix+'/PARENT_ACTIONS.u8')
        need(len(hidden) == n*48*8 and len(q6) == n*6*8 and len(actions) == n,
             'whole stored numeric axes')
        need(all(len(case[k]) == n for k in ('masks', 'canonical_parent_values',
             'normalized_own_edges', 'canonical_parent_Q', 'canonical_advantage')), 'own state axes')
        need(len(case['safe_halfspaces']) <= n*5, 'bounded all-unsafe rows')
        return case, hidden, q6, actions

    def build_oracle(self):
        features = np.empty((76984, 49), dtype=np.float64)
        states, positive, negative, bounds = [], [], [], []
        offset = 0
        self.slices = []
        case_ids = set()
        for ordinal in range(177):
            case, hidden, _, actions = self.case(ordinal)
            need(case['case_id'] not in case_ids, 'unique case identity')
            case_ids.add(case['case_id'])
            n, start = case['states'], len(bounds)
            h = np.frombuffer(hidden, dtype='<f8').reshape(n, 48)
            need(np.isfinite(h).all() and np.all(np.abs(h) <= 1), 'finite tanh hidden')
            features[offset:offset+n, :48] = h
            features[offset:offset+n, 48] = 1.
            expected_order, actual_order = [], []
            for i, (mask, advantages) in enumerate(zip(case['masks'], case['canonical_advantage'])):
                need(len(mask) == len(advantages) == 6 and all(type(x) is bool for x in mask),
                     'six legal actions')
                need(any(mask) and actions[i] < 6 and mask[actions[i]], 'legal parent action')
                for a, (legal, value) in enumerate(zip(mask, advantages)):
                    need((value is not None) == legal, 'advantage mask')
                    if legal and canonical(value) < 0:
                        expected_order.append((i, a))
            for row in case['safe_halfspaces']:
                i, a, anchor = row['state'], row['unsafe_action'], row['anchor']
                need(type(i) is int and 0 <= i < n and anchor == actions[i] and
                     type(a) is int and 0 <= a < 6 and case['masks'][i][a], 'row state/action')
                need(row['unsafe_advantage'] == case['canonical_advantage'][i][a] and
                     canonical(row['unsafe_advantage']) < 0, 'unsafe advantage identity')
                p, m = anchor-1 if 1 <= anchor <= 3 else 3, a-1 if 1 <= a <= 3 else 3
                expected_blocks = ([[p, 1]] if p < 3 else [])+([[m, -1]] if m < 3 else [])
                need(row['blocks'] == expected_blocks, 'exact block/sign decoder')
                b = canonical(row['bound'])
                need(b <= 0 and b.denominator & (b.denominator-1) == 0, 'parent-feasible dyadic bound')
                bound = float(b)
                need(math.isfinite(bound), 'finite proposal bound')
                states.append(offset+i); positive.append(p); negative.append(m); bounds.append(bound)
                actual_order.append((i, a))
            need(actual_order == expected_order, 'complete ordered negative-advantage row axis')
            self.slices.append(dict(ordinal=ordinal, case_id=case['case_id'],
                                   state_start=offset, states=n, row_start=start, rows=len(bounds)-start))
            offset += n
        need(offset == 76984 and len(bounds) == self.result['counts']['constraint_rows'],
             'full-state full-row oracle')
        return SparseOracle(features, states, positive, negative, bounds)

    def selected_rows(self, indices):
        need(len(indices) <= 147 and len(set(indices)) == len(indices), 'bounded unique active rows')
        selected = {}
        for span in self.slices:
            local = [(i, i-span['row_start']) for i in indices
                     if span['row_start'] <= i < span['row_start']+span['rows']]
            if not local:
                continue
            case, hidden, _, _ = self.case(span['ordinal'])
            for index, position in local:
                row = case['safe_halfspaces'][position]
                state = row['state']
                selected[index] = dict(row=row, hidden48=hidden[state*384:(state+1)*384],
                                       case_id=case['case_id'], ordinal=span['ordinal'])
        need(set(selected) == set(indices), 'all active rows mapped to original state features')
        return selected
