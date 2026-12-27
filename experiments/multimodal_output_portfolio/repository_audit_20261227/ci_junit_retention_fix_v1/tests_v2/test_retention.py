"""Hermetic artifact-tool regressions, retaining each synthetic case directory."""
import argparse
import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT/'fixed_v2/ci-control/.github/scripts/hepta_cell_invocation_222d.py'
BINDINGS = ROOT/'fixed_v2/objective-candidate-delivery'
OUT = Path(os.environ['JUNIT_REGRESSION_OUTPUT'])
spec = importlib.util.spec_from_file_location('fixed_artifact_gate', DRIVER)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
REQUIRED = json.loads((BINDINGS/'SOURCE_TEST_BINDING.json').read_bytes())['standard_gate']['required_test_names']
IGNORED = json.loads((BINDINGS/'THIRD_GATE_OBSERVATIONS.json').read_bytes())['original_ignored']


def valid_bytes(tag='same'):
    root = ET.Element('testsuites', fixture=tag)
    suite = ET.SubElement(root, 'testsuite')
    for name in REQUIRED + ['synthetic_' + str(i) for i in range(322)]:
        ET.SubElement(suite, 'testcase', classname='synthetic', name=name)
    return ET.tostring(root)


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


class RetentionChecks(unittest.TestCase):
    def setUp(self):
        self.root = OUT/self._testMethodName
        self.root.mkdir(parents=True, exist_ok=False)
        options = argparse.Namespace(**{n: self.root/n for n in ('control','subject','candidate','output','target')})
        options.subject.mkdir();options.output.mkdir()
        self.instance = gate.Gate(options)
        self.instance.required, self.instance.ignored = REQUIRED, IGNORED
        self.instance.may_write = True
        self.instance.report = {'status': 'running', 'stages': [], 'errors': ['prior diagnostic remains']}
        self.paths = self.instance.junit_paths()
        self.initial = {}
        self.parse_events = []

    def source(self, slot, raw):
        path = self.paths[slot]
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
        self.initial[str(path)] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

    def before_parse_observer(self, path, required, ignored):
        persisted = json.loads((self.instance.output/'RESULT.json').read_bytes())
        phase = persisted['junit_captures'][-1]
        self.assertTrue(phase['retention_phase_complete'])
        self.assertFalse(phase['semantic_phase_complete'])
        for row in phase['reports']:
            if row['retention_status'] == 'retained':
                raw = (self.instance.output/row['copy']).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), row['retained_identity']['sha256'])
                self.assertEqual(raw, Path(row['original_path']).read_bytes())
        self.parse_events.append({'copy': path.name,
                                  'all_retention_complete_before_parse': True,
                                  'persisted_status': persisted['status'],
                                  'persisted_capture': phase})
        return self.original_observer(path, required, ignored)

    def observed_capture(self):
        self.original_observer = gate.junit_observation
        with mock.patch.object(gate, 'junit_observation', side_effect=self.before_parse_observer):
            return self.instance.capture_junit()

    def finish_capture(self):
        self.instance.report['status'] = 'passed'
        self.instance.files = {}
        (self.instance.subject/'.git').mkdir()
        (self.instance.output/'PROTECTED_BEFORE.json').write_text('{}')
        with mock.patch.object(self.instance, 'load_inputs'), \
             mock.patch.object(gate, 'protected_inventory', return_value={}), \
             mock.patch.object(gate, 'git', return_value=b''), \
             mock.patch.object(self.instance, 'require_exact_source', return_value={}):
            self.instance.capture()

    def tearDown(self):
        files = []
        for path in sorted(self.root.rglob('*')):
            if path.is_symlink():
                files.append({'path': str(path.relative_to(self.root)), 'kind': 'symlink',
                              'target': os.readlink(path)})
            elif path.is_file():
                raw = path.read_bytes()
                files.append({'path': str(path.relative_to(self.root)), 'bytes': len(raw),
                              'sha256': hashlib.sha256(raw).hexdigest()})
        save(self.root/'CASE.original.json', {'test': self._testMethodName,
             'input_identities': self.initial, 'parse_events': self.parse_events,
             'final_report': self.instance.report, 'retained_case_files': files,
             'synthetic_only': True, 'Rust_science_H_network': 0})

    def test_first_malformed_later_valid_all_copied_before_parse(self):
        self.source(0, b'<testsuites><')
        self.source(1, valid_bytes())
        rows = self.observed_capture()
        self.assertEqual(len(rows), 2)
        self.assertIn('ParseError', rows[0]['semantic_error'])
        self.assertTrue(rows[1]['valid'])
        self.assertEqual(self.instance.report['status'], 'failed')
        self.assertEqual(len(self.parse_events), 2)
        for slot in [0, 1]:
            self.assertEqual((self.instance.output/f'test-{slot}.junit.xml').read_bytes(), self.paths[slot].read_bytes())

    def test_two_malformed_then_valid_all_originals_and_errors_survive(self):
        self.source(0, b'<first>')
        self.source(1, b'<second>\x00')
        self.source(2, valid_bytes())
        rows = self.observed_capture()
        self.assertEqual([r['slot'] for r in rows], [0,1,2])
        self.assertEqual(sum('semantic_error' in r for r in rows), 2)
        self.assertTrue(rows[2]['valid'])
        self.assertEqual(self.instance.report['status'], 'failed')
        self.assertEqual(self.instance.report['errors'][0], 'prior diagnostic remains')
        self.assertTrue(self.instance.report['junit_captures'][-1]['all_discovered_bytes_retained'])
        self.assertEqual(len(self.parse_events), 3)

    def test_same_bytes_recapture_reuses_original_and_retains_history(self):
        self.source(0, valid_bytes())
        first = self.instance.capture_junit()
        pin = gate.identity(self.instance.output/first[0]['copy'])
        inode = (self.instance.output/first[0]['copy']).stat().st_ino
        second = self.instance.capture_junit()
        self.assertEqual(gate.identity(self.instance.output/second[0]['copy']), pin)
        self.assertEqual((self.instance.output/second[0]['copy']).stat().st_ino, inode)
        self.assertEqual(len(self.instance.report['junit_captures']), 2)
        self.assertNotIn('collision', second[0])
        self.assertTrue(second[0]['valid'])
        self.assertEqual(list(self.instance.output.glob('*.partial')), [])

    def test_changed_recapture_preserves_both_versions_and_rejects(self):
        original = valid_bytes('old')
        replacement = valid_bytes('new')
        self.source(0, original)
        self.instance.capture_junit()
        self.paths[0].write_bytes(replacement)
        self.source(1, valid_bytes('later'))
        rows = self.instance.capture_junit()
        self.assertEqual((self.instance.output/'test-0.junit.xml').read_bytes(), original)
        self.assertNotEqual(rows[0]['copy'], 'test-0.junit.xml')
        self.assertEqual((self.instance.output/rows[0]['copy']).read_bytes(), replacement)
        self.assertIn('collision', rows[0])
        self.assertFalse(rows[0]['valid'])
        self.assertTrue(rows[1]['valid'])
        self.assertEqual(self.instance.report['status'], 'failed')

    def test_copy_fsync_failure_keeps_partial_and_still_retains_later(self):
        self.source(0, valid_bytes('first'))
        self.source(1, valid_bytes('later'))
        original = gate.os.fsync
        seen = []
        def fail_once(descriptor):
            current = os.fstat(descriptor)
            result_inode = (self.instance.output/'RESULT.json').stat().st_ino
            if not seen and stat.S_ISREG(current.st_mode) and current.st_ino != result_inode:
                seen.append(True)
                raise OSError(errno.EIO, 'synthetic file fsync failure')
            return original(descriptor)
        with mock.patch.object(gate.os, 'fsync', side_effect=fail_once):
            rows = self.instance.capture_junit()
        self.assertEqual(rows[0]['retention_status'], 'failed')
        self.assertEqual((self.instance.output/rows[0]['partial_copy']).read_bytes(), self.paths[0].read_bytes())
        self.assertTrue(rows[1]['valid'])
        self.assertEqual(self.instance.report['status'], 'failed')
        self.assertFalse(self.instance.report['junit_captures'][-1]['all_discovered_bytes_retained'])

    def test_directory_fsync_failure_never_acknowledges_published_copy(self):
        self.source(0, valid_bytes('first'))
        self.source(1, valid_bytes('later'))
        original = gate.os.fsync
        seen = []
        def fail_directory_once(descriptor):
            if (stat.S_ISDIR(os.fstat(descriptor).st_mode) and not seen
                    and (self.instance.output/'test-0.junit.xml').exists()):
                seen.append(True)
                raise OSError(errno.EIO, 'synthetic directory fsync failure')
            return original(descriptor)
        with mock.patch.object(gate.os, 'fsync', side_effect=fail_directory_once):
            rows = self.instance.capture_junit()
        self.assertEqual(rows[0]['retention_status'], 'failed')
        self.assertEqual((self.instance.output/rows[0]['copy']).read_bytes(), self.paths[0].read_bytes())
        self.assertNotIn('identity', rows[0])
        self.assertTrue(rows[1]['valid'])
        self.assertEqual(self.instance.report['status'], 'failed')

    def test_byte_cap_rejection_does_not_suppress_later_bounded_file(self):
        good = valid_bytes()
        self.source(0, b'x'*(len(good)+1))
        self.source(1, good)
        with mock.patch.object(gate, 'JUNIT_FILE_LIMIT', len(good)):
            rows = self.instance.capture_junit()
        self.assertIn('byte limit', rows[0]['retention_error'])
        self.assertIsNone(rows[0]['copy'])
        self.assertTrue(rows[1]['valid'])
        self.assertEqual(self.instance.report['status'], 'failed')

    def test_symlink_source_is_rejected_without_suppressing_regular_source(self):
        dummy = self.root/'synthetic_unfollowed.txt'
        dummy.write_bytes(b'owned synthetic marker, not a credential')
        self.paths[0].parent.mkdir(parents=True)
        self.paths[0].symlink_to(dummy)
        self.source(1, valid_bytes())
        rows = self.instance.capture_junit()
        self.assertIn('not a regular file', rows[0]['retention_error'])
        self.assertIsNone(rows[0]['copy'])
        self.assertTrue(rows[1]['valid'])
        self.assertEqual(self.instance.report['status'], 'failed')

    def test_final_capture_remains_failed_with_malformed_and_later_valid(self):
        self.source(0, b'<broken>')
        self.source(1, valid_bytes())
        self.finish_capture()
        self.assertEqual(self.instance.report['status'], 'failed')
        self.assertEqual((self.instance.output/'test-1.junit.xml').read_bytes(), self.paths[1].read_bytes())
        artifacts = json.loads((self.instance.output/'ARTIFACTS.json').read_bytes())
        self.assertIn('test-0.junit.xml', artifacts)
        self.assertIn('test-1.junit.xml', artifacts)
        self.assertIn('prior diagnostic remains', self.instance.report['errors'])

    def test_conflicting_valid_junit_reports_are_retained_but_not_passed(self):
        self.source(0, valid_bytes('one'))
        self.source(1, valid_bytes('two'))
        self.finish_capture()
        self.assertEqual(self.instance.report['status'], 'failed')
        self.assertTrue(all(r['valid'] for r in self.instance.report['junit_reports']))
        self.assertTrue(any('conflicting JUnit' in e for e in self.instance.report['errors']))
        self.assertEqual((self.instance.output/'test-0.junit.xml').read_bytes(), self.paths[0].read_bytes())
        self.assertEqual((self.instance.output/'test-1.junit.xml').read_bytes(), self.paths[1].read_bytes())

    def test_no_reports_cannot_pass_final_capture(self):
        self.finish_capture()
        self.assertEqual(self.instance.report['status'], 'failed')
        self.assertEqual(self.instance.report['junit_reports'], [])
        self.assertTrue(any('final JUnit evidence' in e for e in self.instance.report['errors']))

    def test_identical_valid_reports_keep_original_semantic_acceptance(self):
        self.source(0, valid_bytes())
        self.source(1, valid_bytes())
        self.finish_capture()
        self.assertEqual(self.instance.report['status'], 'passed')
        self.assertEqual(len(self.instance.report['junit_reports']), 2)
        self.assertTrue(all(r['valid'] for r in self.instance.report['junit_reports']))

    def test_passed_entry_is_persisted_pending_until_all_parsing_finishes(self):
        self.source(0, valid_bytes())
        self.source(1, valid_bytes())
        self.instance.report['status'] = 'passed'
        rows = self.observed_capture()
        self.assertEqual([e['persisted_status'] for e in self.parse_events],
                         ['junit_capture_pending', 'junit_capture_pending'])
        self.assertTrue(all(r['valid'] for r in rows))
        self.assertEqual(self.instance.report['status'], 'passed')
        self.assertTrue(self.instance.report['junit_captures'][-1]['semantic_phase_complete'])

    def test_interrupted_parse_keeps_all_bytes_and_nonpassing_durable_state(self):
        self.source(0, valid_bytes())
        self.source(1, valid_bytes())
        self.instance.report['status'] = 'passed'
        with mock.patch.object(gate, 'junit_observation', side_effect=SystemExit('synthetic parse interruption')):
            with self.assertRaisesRegex(SystemExit, 'synthetic parse interruption'):
                self.instance.capture_junit()
        persisted = json.loads((self.instance.output/'RESULT.json').read_bytes())
        self.assertEqual(persisted['status'], 'junit_capture_pending')
        phase = persisted['junit_captures'][-1]
        self.assertTrue(phase['retention_phase_complete'])
        self.assertTrue(phase['all_discovered_bytes_retained'])
        self.assertFalse(phase['semantic_phase_complete'])
        for i in [0, 1]:
            self.assertEqual((self.instance.output/f'test-{i}.junit.xml').read_bytes(), self.paths[i].read_bytes())


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=False)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RetentionChecks)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    save(OUT/'RESULT.json', {'schema':'repo-audit.junit-retention-regressions.v1',
         'tests_run':result.testsRun, 'failures':[(str(t),s) for t,s in result.failures],
         'errors':[(str(t),s) for t,s in result.errors], 'passed':result.wasSuccessful(),
         'meaning':'Synthetic artifact-tool tests only; no Rust/science/CI workflow.',
         'driver_sha256':hashlib.sha256(DRIVER.read_bytes()).hexdigest()})
    raise SystemExit(0 if result.wasSuccessful() else 1)
