"""Synthetic preparation/failure contracts. No real checkpoint or design array."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import numpy as np
import run_local_stage as L

ORIGINAL_HERE = L.HERE


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def array_sha(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


class Fixture:
    def __enter__(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pft-floor-prepare-synthetic-')
        self.base = Path(self.temp.name)
        self.here, self.fresh, self.model = self.base/'source', self.base/'fresh', self.base/'model'
        self.here.mkdir(); self.fresh.mkdir(); self.model.mkdir()
        for name in ('PROTOCOL.json', 'owner_worker.py'):
            (self.here/name).write_bytes((ORIGINAL_HERE/name).read_bytes())
        self.protocol = json.loads((self.here/'PROTOCOL.json').read_text())
        self.h = np.zeros((33, 128), dtype=np.float64)
        self.p = np.zeros((16, 128), dtype=np.float32)
        self.y = np.array(self.protocol['target_tokens'], dtype=np.int64)
        self.s = np.array(self.protocol['writable_tokens'], dtype=np.int64)
        np.savez(self.fresh/'FRESH_DESIGN_FEATURES.npz', hidden=self.h, protection_hidden=self.p,
                 targets=self.y, writable=self.s)
        # Deliberately not an NPZ: preparation must raw-copy, never open U.
        self.reference_raw = b'opaque synthetic reference bytes; not a readable NPZ'
        (self.fresh/'NUMERICAL_REFERENCES.npz').write_bytes(self.reference_raw)
        self.head = np.zeros((50304, 128), dtype=np.float32)
        self.design = {'hidden_sha256': array_sha(self.h),
                       'protection_sha256': array_sha(self.p.astype(np.float64)),
                       'logits_sha256': array_sha(np.zeros((33, 50304), dtype=np.float64))}
        self.binding = {'case_id': 'case_03', 'source_commit': 'b'*40,
                        'source_freeze_sha256': 'c'*64, 'files': {},
                        'expected_design': self.design.copy(),
                        'parent_full_head_sha256': array_sha(self.head),
                        'parent_state_sha256': 'd'*64}
        self.result = {'complete': True, 'scientific_success': True, 'final_parent_restored': True,
                       'integrity_errors': [], 'case_id': 'case_03', 'source_commit': 'b'*40,
                       'source_freeze_sha256': 'c'*64, 'design': self.design.copy(),
                       'parent_full_head_sha256': array_sha(self.head), 'parent_state_sha256': 'd'*64}
        put(self.fresh/'RESULTS.json', self.result)
        self.receipt = {'complete': True, 'scientific_success': True, 'errors': [], 'returncode': 0,
                        'timed_out': False, 'automatic_retries': 0,
                        'source_commit': 'b'*40, 'source_freeze_sha256': 'c'*64}
        put(self.fresh/'EXECUTION_RECEIPT.json', self.receipt)
        put(self.fresh/'FLOOR_SOLVER.json', {'accepted': True})
        self.patch = patch.multiple(L, HERE=self.here, FRESH=self.fresh, FRESH_BINDING=self.binding)
        self.patch.start()
        self.head_patch = patch.object(L, 'read_head', return_value=self.head)
        self.head_mock = self.head_patch.start()
        self.args = SimpleNamespace(output=self.base/'output', model=self.model, source_commit='a'*40)
        self.freeze, self.freeze_sha = {'synthetic_test_only': True}, 'f'*64
        return self

    def __exit__(self, *unused):
        self.head_patch.stop(); self.patch.stop(); self.temp.cleanup()


class PreparationContracts(unittest.TestCase):
    def test_fresh_design_only_and_reference_member_unopened(self):
        with Fixture() as f:
            report = L.prepare(f.args, f.freeze, f.freeze_sha)
            self.assertTrue(report['prepared'])
            self.assertEqual(f.head_mock.call_count, 1)
            manifest = L.validate_run(f.args.output, f.model, f.freeze_sha, f.freeze, require_dispatch=False)
            self.assertEqual(manifest['preparation_counts']['fresh_design_members_read'], 4)
            self.assertEqual(manifest['preparation_counts']['reference_update_members_read'], 0)
            self.assertEqual(manifest['preparation_counts']['old_candidate_or_cached_Z_members_read'], 0)
            self.assertEqual((f.args.output/'REFERENCE_INPUTS.npz').read_bytes(), f.reference_raw)
            with np.load(f.args.output/'COORDINATOR_INPUTS.npz', allow_pickle=False) as archive:
                self.assertEqual(set(archive.files), {'hidden', 'protection', 'logits', 'targets',
                                                      'writable', 'parent_rows'})
                self.assertEqual(array_sha(archive['logits']), f.design['logits_sha256'])
            identity = json.loads((f.args.output/'PROBLEM_IDENTITY.json').read_text())
            self.assertFalse(identity['old_cached_features_or_Z_used'])
            self.assertEqual(identity['registered_fresh_identity'], f.binding)
            for owner in L.OWNERS:
                packet = json.loads((f.args.output/owner/'INPUT.json').read_text())
                self.assertEqual(packet['problem_identity_sha256'], manifest['problem_identity_sha256'])

    def test_wrong_fresh_Z_or_head_or_tokens_rejected_before_packets(self):
        for mode in ('logits_hash', 'head_hash', 'tokens'):
            with self.subTest(mode=mode), Fixture() as f:
                if mode == 'logits_hash':
                    f.result['design']['logits_sha256'] = '0'*64
                    put(f.fresh/'RESULTS.json', f.result)
                elif mode == 'head_hash':
                    f.binding['parent_full_head_sha256'] = '0'*64
                else:
                    bad = f.y.copy(); bad[-1] = 1
                    np.savez(f.fresh/'FRESH_DESIGN_FEATURES.npz', hidden=f.h, protection_hidden=f.p,
                             targets=bad, writable=f.s)
                with self.assertRaises(ValueError):
                    L.prepare(f.args, f.freeze, f.freeze_sha)
                self.assertFalse(f.args.output.exists())

    def test_failed_V3_receipt_rejected_before_design_or_head_read(self):
        with Fixture() as f:
            f.receipt['scientific_success'] = False
            put(f.fresh/'EXECUTION_RECEIPT.json', f.receipt)
            with patch.object(L.np, 'load', side_effect=AssertionError('must not open a design array')):
                with self.assertRaisesRegex(ValueError, 'not accepted and restored'):
                    L.prepare(f.args, f.freeze, f.freeze_sha)
            self.assertEqual(f.head_mock.call_count, 0)
            self.assertFalse(f.args.output.exists())

    def test_rejected_floor_trace_retained_no_pullback_or_next_requests(self):
        with tempfile.TemporaryDirectory(prefix='pft-floor-reject-synthetic-') as name:
            directory = Path(name)
            put(directory/'PROJECTION.json', {'synthetic': True})
            expected = {'accepted': False, 'solver': {'accepted': False, 'status': 'synthetic bounded rejection',
                                                    'inner_trace': [{'evidence': 'retained'}]}}
            def arrays(path):
                if path.name == 'COORDINATOR_INPUTS.npz':
                    return {'logits': np.zeros((1, 2)), 'targets': np.array([0]), 'writable': np.array([0])}
                return {}
            with patch.object(L, 'transported_results', return_value=([], [])), \
                 patch.object(L, 'npz', side_effect=arrays), \
                 patch.object(L, 'pullback_from_phase2', return_value=(None, copy.deepcopy(expected))):
                with self.assertRaisesRegex(RuntimeError, 'full solver report retained'):
                    L.process_phase(SimpleNamespace(output=directory), 2)
            self.assertEqual(json.loads((directory/'PULLBACK.json').read_text()), expected)
            self.assertFalse((directory/'PULLBACK.npz').exists())
            self.assertFalse(any(directory.glob('owner_*/phase_3_request.json')))


if __name__ == '__main__':
    unittest.main()
