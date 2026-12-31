"""Real CI count projections and rejection controls; no native probes execute."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate


class GroupedNativeReportAdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).with_name('fixtures') / 'grouped_native_report_admission.json'
        fixture = json.loads(path.read_text())
        assert fixture['workflow_run'] == 52880296509
        assert fixture['artifact_id'] == 18307117429
        assert fixture['native_execution_claimed'] is False
        cls.samples = fixture['samples']
        assert len(cls.samples) == 7
        assert len({row['count_projection']['schema'] for row in cls.samples}) == 7

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='grouped-native-report-')
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'report.json'

    def admit(self, value, count='native_calls'):
        raw = json.dumps(value, sort_keys=True).encode()
        self.path.write_bytes(raw)
        try:
            return validate.positive_report(self.path, count)
        finally:
            self.assertEqual(self.path.read_bytes(), raw)

    def rejected(self, value):
        with self.assertRaises(ValueError):
            self.admit(value)

    def test_recorded_complete_group_counts_keep_their_verified_totals(self):
        for sample in self.samples:
            value = sample['count_projection']
            with self.subTest(module=sample['module']):
                result = self.admit(value)
                self.assertEqual(result, {'report': str(self.path),
                    'sha256': validate.sha(self.path), 'native_calls': value['native_call_total']})
                self.assertEqual(result['native_calls'], sum(value['native_calls'].values()))
                self.assertEqual(result['native_calls'], value['verified_native_calls'])

    def test_group_shapes_missing_groups_and_extra_groups_are_rejected(self):
        for sample in self.samples:
            original = sample['count_projection']
            for shape in (None, True, original['native_call_total'], [], ['case'], 'calls'):
                with self.subTest(module=sample['module'], shape=shape):
                    self.rejected({**original, 'native_calls': shape})
            for group in original['native_calls']:
                value = copy.deepcopy(original)
                number = value['native_calls'].pop(group)
                value['native_call_total'] -= number
                value['verified_native_calls'] -= number
                with self.subTest(module=sample['module'], missing=group):
                    self.rejected(value)
            value = copy.deepcopy(original)
            value['native_calls']['unreviewed-group'] = 1
            value['native_call_total'] += 1
            value['verified_native_calls'] += 1
            self.rejected(value)

    def test_group_values_cannot_use_booleans_or_nonpositive_or_noninteger_counts(self):
        for sample in self.samples:
            original = sample['count_projection']
            group = next(iter(original['native_calls']))
            for invalid in (None, True, False, -1, 0, 1.0, '1', [], {}):
                value = copy.deepcopy(original)
                previous = value['native_calls'][group]
                value['native_calls'][group] = invalid
                if isinstance(invalid, (int, float)):
                    value['native_call_total'] += invalid - previous
                    value['verified_native_calls'] = value['native_call_total']
                with self.subTest(module=sample['module'], invalid=invalid):
                    self.rejected(value)

    def test_total_and_verified_fields_are_both_required_exact_integers(self):
        for sample in self.samples:
            original = sample['count_projection']
            total = original['native_call_total']
            for field in ('native_calls', 'native_call_total', 'verified_native_calls'):
                value = copy.deepcopy(original)
                del value[field]
                self.rejected(value)
            for field in ('native_call_total', 'verified_native_calls'):
                for invalid in (None, True, False, 0, -1, float(total), str(total), total - 1, total + 1):
                    with self.subTest(module=sample['module'], field=field, invalid=invalid):
                        self.rejected({**original, field: invalid})

    def test_original_case_counts_and_corpus_must_cover_both_exports(self):
        for sample in self.samples:
            original = sample['count_projection']
            group = ('original-frame' if 'original-frame' in original['native_calls']
                     else 'original-whole-object')
            source = 'raw_frame_cases' if group == 'original-frame' else 'whole_object_cases'
            for field in (source, 'typed_cases'):
                for invalid in (None, True, False, 0, -1, float(original[field]), original[field] + 1):
                    with self.subTest(module=sample['module'], field=field, invalid=invalid):
                        self.rejected({**original, field: invalid})
            for corpus in (None, [], {}, {key: False for key in original['corpus']}):
                self.rejected({**original, 'corpus': corpus})
            value = copy.deepcopy(original)
            value['native_calls'][group] -= 2
            value['native_call_total'] -= 2
            value['verified_native_calls'] -= 2
            self.rejected(value)

    def test_execution_flags_skips_and_retries_cannot_be_ignored(self):
        for sample in self.samples:
            original = sample['count_projection']
            for flag in ('passed', 'raw_abi_passed', 'machine_code_execution', 'original_profiles_equal'):
                for invalid in (None, False, 1, 'true'):
                    with self.subTest(module=sample['module'], flag=flag, invalid=invalid):
                        self.rejected({**original, flag: invalid})
            for field in ('skipped', 'retries'):
                value = copy.deepcopy(original)
                del value[field]
                self.rejected(value)
                for invalid in (None, False, 1, -1, '0', 0.0):
                    self.rejected({**original, field: invalid})
            self.rejected({**original, 'status': 'failed'})

    def test_unreviewed_schemas_cannot_admit_a_mapping_as_native_execution(self):
        for sample in self.samples:
            original = sample['count_projection']
            for schema in (None, 'unreviewed-schema', original['schema'].replace('.v1', '.v2')):
                self.rejected({**original, 'schema': schema})
            self.assertEqual(self.admit(original, 'typed_cases')['typed_cases'], original['typed_cases'])


if __name__ == '__main__':
    unittest.main()
