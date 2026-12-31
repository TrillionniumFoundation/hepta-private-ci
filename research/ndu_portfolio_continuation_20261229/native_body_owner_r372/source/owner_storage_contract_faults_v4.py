"""SOURCE_ONLY / UNRUN. Six storage/acceptance methods, zero scientific children.

Load only a full-pin verified wrapper under a non-main module name. Artificial
JSON records check the completion predicate; they are not native evidence.
All I/O is confined to the caller's fresh output directory and retained.
"""
from pathlib import Path
from unittest import mock
import argparse
import copy
import hashlib
import io
import json
import os
import resource
import types
import unittest
import zipfile

WRAPPER_BYTES = 142024
WRAPPER_SHA = '624bb8705b2192ec8d40bd7878e59ab2786ae33749147cd4c921794aeae00ded'
OWNER = None
ROOT = None
OBSERVATIONS = []


def fresh(name):
    path = ROOT / name
    path.mkdir(mode=0o700)
    return path


def pins(names):
    return {name: OWNER.pin(b'') for name in names}


def artificial_complete():
    members = pins(OWNER.normal_output_names())
    source = {str(i): {'artificial': True} for i in range(OWNER.SOURCE_ADMISSION_COUNT)}
    inputs = {str(i): {'artificial': True} for i in range(4)}
    result = {'schema': 'hepta.native_body.endpoint_poll.v1', 'complete': True,
        'all_outputs_valid': True, 'menu_attempted_completely': True,
        'primary': None, 'cleanup': [],
        'counts': {'capture_spawn_attempts': 9, 'capture_handles_returned': 9,
          'capture_waits_returned': 9, 'complete_native_forward_calls': 54,
          'complete_native_ticks': 3168, 'failed_partial_native_work_unknown': False,
          'proposal_rounding_operations': 608, 'body_backward_calls': 0, 'body_steps_adopted': 0},
        'analytic_work': {'endpoint_case_attempts': 54, 'joint_law_evaluations': 54,
                         'integer_root_brackets': 54},
        'candidates': [{'index': i, 'status': 'EVALUATED',
                        'comparison_status': 'CERTIFIED_NEGATIVE_ENDPOINT'} for i in range(8)],
        'recommendation': {'candidate_index': None, 'adopted': False},
        'source_before': source, 'source_after': copy.deepcopy(source),
        'input_before': inputs, 'input_after': copy.deepcopy(inputs)}
    final = {'complete_before_final_writes': True, 'primary': None, 'cleanup': [],
        'final_errors': [], 'requires_complete_outer_stdout_and_exit_zero': True,
        'result': members['RESULT.json']}
    printed = {'complete': True, 'primary': None, 'cleanup': [], 'final_errors': [],
               'result': members['RESULT.json'], 'final': members['FINAL.json']}
    return result, final, printed, members


class StorageAndAcceptance(unittest.TestCase):
    def test_slot_boundary_and_one_byte_over_total(self):
        for length in (OWNER.PART - 1, OWNER.PART, OWNER.PART + 1):
            out = fresh('slots_' + str(length))
            slots = [out / ('BODY_PART_%03d.bin' % i) for i in range(7)]
            raw = b'x' * length
            receipt = OWNER.write_slots(raw, slots)
            self.assertEqual(b''.join(p.read_bytes() for p in slots), raw)
            self.assertTrue(all(row['bytes'] <= 4 << 20 for row in receipt))
            self.assertEqual([r['bytes'] for r in receipt],
                [len(raw[i * OWNER.PART:(i + 1) * OWNER.PART]) for i in range(7)])
        out = fresh('slots_total_over')
        slots = [out / ('BODY_PART_%03d.bin' % i) for i in range(7)]
        with self.assertRaises(ValueError):
            OWNER.write_slots(b'x' * (OWNER.SLOTS * OWNER.PART + 1), slots)
        self.assertEqual(list(out.iterdir()), [])
        OBSERVATIONS.append({'method': self._testMethodName, 'ordinary_part_boundary_cases': 3,
            'over_total_rejected_before_write': True})

    def test_total_data_cap_before_zip(self):
        out = fresh('data_total_over')
        names = sorted(OWNER.normal_output_names())[:7]
        left = OWNER.MAX_DATA + 1
        for name in names:
            size = min(left, OWNER.FILE_LIMIT)
            (out / name).write_bytes(b'd' * size)
            left -= size
        self.assertEqual(left, 0)
        with self.assertRaisesRegex(ValueError, 'total artifact cap'):
            OWNER.archive_bytes(out)
        self.assertEqual(sum(p.stat().st_size for p in out.iterdir()), OWNER.MAX_DATA + 1)
        OBSERVATIONS.append({'method': self._testMethodName, 'retained_artificial_bytes': OWNER.MAX_DATA + 1,
                             'single_files_within_normal_limit': True})

    def test_missing_final_keeps_original_prefix_archive(self):
        out = fresh('prefix_output')
        (out / 'C0.stdout').write_bytes(b'prefix7')
        work = fresh('prefix_transport')
        stdout = work / 'BODY_CHILD.stdout'; stdout.write_bytes(b'')
        slots = [work / ('BODY_PART_%03d.bin' % i) for i in range(7)]
        record = {}
        with self.assertRaises(FileNotFoundError):
            OWNER.pack_outputs(out, work, slots, record, stdout)
        raw = b''.join(p.read_bytes() for p in slots)
        self.assertEqual(OWNER.pin(raw), record['artifact_archive_pin'])
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertEqual(z.namelist(), ['C0.stdout'])
            self.assertEqual(z.read('C0.stdout'), b'prefix7')
        OBSERVATIONS.append({'method': self._testMethodName, 'retained_original_prefix_bytes': 7,
                             'missing_result_does_not_suppress_archive': True})

    def test_completion_accepts_all_negative_and_rejects_incomplete(self):
        result, final, printed, members = artificial_complete()
        self.assertTrue(OWNER.accepted(result, final, printed, members))
        broken = copy.deepcopy(result); broken['candidates'][0]['status'] = 'NATIVE_REJECTED'
        self.assertFalse(OWNER.accepted(broken, final, printed, members))
        broken = copy.deepcopy(result); broken['candidates'][1]['index'] = 0
        self.assertFalse(OWNER.accepted(broken, final, printed, members))
        broken = copy.deepcopy(result); broken['counts']['body_backward_calls'] = 1
        self.assertFalse(OWNER.accepted(broken, final, printed, members))
        broken = copy.deepcopy(result); broken['primary'] = {'type': 'OSError'}
        self.assertFalse(OWNER.accepted(broken, final, printed, members))
        missing = dict(members); del missing['FINAL.json']
        self.assertFalse(OWNER.accepted(result, final, printed, missing))
        mismatched = copy.deepcopy(printed); mismatched['final']['sha256'] = '0' * 64
        self.assertFalse(OWNER.accepted(result, final, mismatched, members))
        OBSERVATIONS.append({'method': self._testMethodName, 'artificial_completion_records_only': True,
                             'native_calls': 0, 'positive_gain_not_required': True})

    def test_write_primary_and_close_are_separate(self):
        out = fresh('write_failures')
        primary = OSError('injected write primary')
        secondary = RuntimeError('injected close after real close')
        real = (out / 'paired.bin').open('xb')
        class Paired:
            def write(self, data):
                real.write(b'p'); real.flush()
                raise primary
            def close(self):
                real.close()
                raise secondary
        OWNER.WRITE_CLEANUP.clear()
        with mock.patch.object(Path, 'open', return_value=Paired()):
            with self.assertRaises(OSError) as caught:
                OWNER.write(out / 'paired.bin', b'payload')
        self.assertIs(caught.exception, primary)
        self.assertEqual((out / 'paired.bin').read_bytes(), b'p')
        self.assertTrue(real.closed)
        self.assertIs(OWNER.WRITE_CLEANUP[-1][1], secondary)
        only = (out / 'close_only.bin').open('xb')
        cleanup = OSError('injected close-only failure')
        class CloseOnly:
            def write(self, data): return only.write(data)
            def flush(self): return only.flush()
            def fileno(self): return only.fileno()
            def close(self):
                only.close()
                raise cleanup
        with mock.patch.object(Path, 'open', return_value=CloseOnly()):
            with self.assertRaises(OSError) as caught:
                OWNER.write(out / 'close_only.bin', b'complete')
        self.assertIs(caught.exception, cleanup)
        self.assertTrue(only.closed)
        self.assertEqual((out / 'close_only.bin').read_bytes(), b'complete')
        OBSERVATIONS.append({'method': self._testMethodName, 'actual_files_closed': 2,
                             'original_primary_object_preserved': True})

    def test_limit_helper_never_raises_inherited_limits(self):
        examples = [((resource.RLIM_INFINITY, resource.RLIM_INFINITY), (500, 505)),
                    ((100, 200), (100, 200)), ((550, 560), (500, 505)),
                    ((0, 0), (0, 0))]
        for original, expected in examples:
            with mock.patch.object(OWNER.resource, 'getrlimit', return_value=original), \
                 mock.patch.object(OWNER.resource, 'setrlimit') as setter:
                OWNER.lower(resource.RLIMIT_CPU, 500, 505)
                setter.assert_called_once_with(resource.RLIMIT_CPU, expected)
        OBSERVATIONS.append({'method': self._testMethodName,
                             'resource_backend_mocked_only_for_pure_limit_rule': True,
                             'actual_process_resource_changes': 0})


def main():
    global OWNER, ROOT
    p = argparse.ArgumentParser()
    p.add_argument('--wrapper', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    path = Path(args.wrapper)
    raw = path.read_bytes()
    if len(raw) != WRAPPER_BYTES or hashlib.sha256(raw).hexdigest() != WRAPPER_SHA:
        raise ValueError('whole exact wrapper before importing test subject')
    ROOT = Path(args.output)
    ROOT.mkdir(mode=0o700)
    module = types.ModuleType('qualified_body_owner_v4')
    module.__file__ = str(path)
    old_umask = os.umask(0o077)
    try:
        exec(compile(raw, str(path), 'exec'), module.__dict__)
    finally:
        os.umask(old_umask)
    OWNER = module
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(StorageAndAcceptance)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    unchanged = path.read_bytes() == raw
    record = {'schema': 'hepta.native-body.owner-storage-contract.faults.v4',
        'methods': result.testsRun, 'failures': result.failures, 'errors': result.errors,
        'source_unchanged': unchanged, 'observations': OBSERVATIONS,
        'native_or_model_calls': 0, 'provider_operations': 0,
        'wrapper_main_calls': 0, 'resource_environment_qualification': False,
        'complete': result.wasSuccessful() and result.testsRun == 6 and unchanged}
    # unittest test objects are represented only in the public diagnostic strings.
    record['failures'] = [{'method': str(t), 'traceback': s} for t, s in result.failures]
    record['errors'] = [{'method': str(t), 'traceback': s} for t, s in result.errors]
    with (ROOT / 'RESULT.json').open('xb') as handle:
        handle.write(json.dumps(record, sort_keys=True, indent=2).encode() + b'\n')
    return 0 if record['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
