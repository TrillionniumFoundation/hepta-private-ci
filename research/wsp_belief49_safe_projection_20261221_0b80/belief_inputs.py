"""Pinned own177 export, completed original baseline, and old Belief49 reference."""
from pathlib import Path
from fractions import Fraction
import struct
import numpy as np
from export_inputs import ExportInputs, decode, expand, need, pin
from interval_math import interval
from interval_oracle import IntervalOracle


class SavedBaseline:
    def __init__(self, root, expected):
        self.root = Path(root).resolve()
        self.reads, self.bytes = 0, 0
        records = decode(self.raw('OUTPUT_MANIFEST.json', expected['manifest']))
        need(type(records) is list and len(records) <= 4000, 'bounded completed baseline event manifest')
        self.manifest = {}
        for row in records:
            name = row['name']
            need(name not in self.manifest, 'unique completed output names')
            self.manifest[name] = {k: row[k] for k in ('bytes', 'sha256')}
        for name, identity in expected['required_files'].items():
            need(self.manifest.get(name) == identity, 'baseline required identity '+name)
        check = self.json('BASELINE_ACTUAL_CHECK.json')
        need(check['complete'] and check['baseline'] and check['passed'] and
             check['counts']['states'] == check['counts']['head_calls_started'] ==
             check['counts']['head_calls_completed'] == 76984, 'completed original baseline full axis')
        need(all(check['counts'][k] == 0 for k in ('parent_Q_word_mismatches',
             'protected_Q_word_mismatches', 'parent_action_mismatches',
             'negative_advantage_actions', 'changed_actions')), 'exact original baseline Q/actions')
        result = self.json('RESULT.json')
        need(result['complete'] and result['baseline_passed'], 'qualified completed original event')
        self.program_identity = self.json('ACTUAL_PROGRAM_IDENTITY.json')
        self.profile = self.json('NUMERIC_PROFILE.json')

    def raw(self, name, expected):
        need(type(name) is str and not name.startswith('/') and '..' not in Path(name).parts,
             'relative baseline path')
        path = self.root/name
        need(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(self.root),
             'regular baseline file under pinned root')
        need(type(expected['bytes']) is int and 0 <= expected['bytes'] <= 4*1024**2 and
             path.stat().st_size == expected['bytes'], 'baseline stored size cap')
        raw = path.read_bytes()
        need(pin(raw) == expected, 'whole baseline output identity '+name)
        self.reads += 1
        self.bytes += len(raw)
        return raw

    def read(self, name):
        need(name in self.manifest, 'declared completed baseline asset')
        return self.raw(name, self.manifest[name])

    def json(self, name):
        return decode(self.read(name))

    def out4(self, ordinal, states):
        raw = expand(self.read(f'baseline/development_{ordinal:03d}/OUT4.f64le.gz'))
        need(len(raw) == states*32, 'whole saved baseline output4 axis')
        need(np.isfinite(np.frombuffer(raw, dtype='<f8')).all(), 'finite saved baseline output4')
        return raw


class BeliefInputs:
    def __init__(self, own_root, own_manifest, own_result, baseline_root,
                 baseline_expected, reference_path, reference_pin, writer):
        self.own = ExportInputs(own_root, own_manifest, own_result)
        self.baseline = SavedBaseline(baseline_root, baseline_expected)
        self.parent, self.parameters = self.own.parent, self.own.parameters
        reference_path = Path(reference_path)
        need(reference_path.is_file() and not reference_path.is_symlink() and
             reference_path.stat().st_size == 1568, 'regular complete Belief49 reference body')
        self.reference = reference_path.read_bytes()
        need(pin(self.reference) == reference_pin, 'old sealed actual Belief49 reference identity')
        self.writer, self.geometry_pins, self.slices = writer, {}, []
        self.derivation_counts = dict(worlds=0, states=0, rows=0, parent_center_adjusted_states=0,
            locked_parent_terminal_branch_states=0, no_constraint_states=0,
            fixed_score_at_least_one_states=0, zero_bound_rows=0)

    def case(self, ordinal):
        return self.own.case(ordinal)

    def build_oracle(self, budget):
        features = np.empty((76984, 49), dtype=np.float64)
        states, signs, bounds = [], [], []
        offset = 0
        for ordinal in range(177):
            case, hidden, qraw, actions = self.case(ordinal)
            n, row_start = case['states'], len(bounds)
            out4 = self.baseline.out4(ordinal, n)
            h = np.frombuffer(hidden, dtype='<f8').reshape(n, 48)
            need(np.isfinite(h).all() and np.all(np.abs(h) <= 1), 'finite original tanh48')
            features[offset:offset+n, :48] = h
            features[offset:offset+n, 48] = 1.
            records = []
            for state in range(n):
                if state % 128 == 0:
                    budget()
                q = struct.unpack('<6d', qraw[48*state:48*(state+1)])
                original = out4[32*state:32*(state+1)]
                need(all(original[8*j:8*(j+1)] == qraw[48*state+8*(j+1):48*state+8*(j+2)]
                         for j in range(3)), 'saved original fixed three heads equal own Q scores')
                z0 = struct.unpack('<d', original[24:32])[0]
                record = interval(q, z0, case['masks'][state],
                                  case['canonical_advantage'][state], int(actions[state]))
                record['state'] = state
                records.append(record)
                self.derivation_counts['parent_center_adjusted_states'] += record['parent_center_adjusted']
                self.derivation_counts['locked_parent_terminal_branch_states'] += record['locked_parent_terminal_branch']
                self.derivation_counts['no_constraint_states'] += not record['rows']
                self.derivation_counts['fixed_score_at_least_one_states'] += record['kind'] == 'FIXED_SCORE_AT_LEAST_ONE'
                for row in record['rows']:
                    states.append(offset+state)
                    signs.append(row['sign'])
                    bounds.append(float(Fraction(row['bound'])))
                    self.derivation_counts['zero_bound_rows'] += row['bound'] == '0'
            name = f'intervals/development_{ordinal:03d}.json.gz'
            self.geometry_pins[name] = self.writer.json(name,
                dict(case_id=case['case_id'], ordinal=ordinal, states=n, records=records))
            self.slices.append(dict(ordinal=ordinal, case_id=case['case_id'], state_start=offset,
                                    states=n, row_start=row_start, rows=len(bounds)-row_start))
            offset += n
            self.derivation_counts['worlds'] += 1
            self.derivation_counts['states'] += n
        self.derivation_counts['rows'] = len(bounds)
        need(offset == 76984 and len(bounds) <= 153968, 'full original177 interval axis')
        return IntervalOracle(features, states, signs, bounds)

    def geometry(self, ordinal):
        name = f'intervals/development_{ordinal:03d}.json.gz'
        expected = self.geometry_pins[name]
        path = self.writer.root/name
        need(path.is_file() and not path.is_symlink() and expected['bytes'] <= 4*1024**2 and
             path.stat().st_size == expected['bytes'], 'bounded regular generated interval asset')
        raw = path.read_bytes()
        need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'own generated frozen interval identity')
        result = decode(expand(raw))
        span = self.slices[ordinal]
        need(result['ordinal'] == ordinal and result['case_id'] == span['case_id'] and
             len(result['records']) == result['states'] == span['states'], 'ordered interval case binding')
        need([x['state'] for x in result['records']] == list(range(span['states'])), 'full ordered interval state axis')
        return result

    def selected_rows(self, indices):
        need(len(indices) <= 49 and len(set(indices)) == len(indices), 'bounded unique dual row axis')
        selected = {}
        for span in self.slices:
            targets = {i-span['row_start']: i for i in indices
                       if span['row_start'] <= i < span['row_start']+span['rows']}
            if not targets:
                continue
            case, hidden, _, _ = self.case(span['ordinal'])
            geometry, cursor = self.geometry(span['ordinal']), 0
            for record in geometry['records']:
                for row in record['rows']:
                    if cursor in targets:
                        i, state = targets[cursor], record['state']
                        selected[i] = dict(row=row, state=state, case_id=case['case_id'],
                            ordinal=span['ordinal'], hidden48=hidden[state*384:(state+1)*384])
                    cursor += 1
            need(cursor == span['rows'], 'complete generated interval row count')
        need(set(selected) == set(indices), 'all active dual rows mapped')
        return selected
