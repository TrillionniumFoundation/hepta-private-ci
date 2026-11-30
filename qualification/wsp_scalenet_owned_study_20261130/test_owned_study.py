"""Control protocol/retention failures, not the private model's scientific quality."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import numpy as np
import entry
import owned_io as IO
import panels
import selection as S


def complete_parent(arm):
    records = {}
    for key in S.expected():
        records[key] = dict(id=key, panel='DEV', status='COMPLETED',
            candidate_sha256='a' * 64, metric_sha256='b' * 64,
            mean_r10=.125, all_state_restored=True)
    bindings = dict(arm=arm, protocol_sha256='0' * 64, source_closure_sha256='1' * 64,
        science_profile_sha256='2' * 64, checkpoint_sha256=('3' if arm == 'full' else '4') * 64,
        panels_sha256='5' * 64)
    return S.seal(arm, records, bindings, dict(all_trials_completed=True, whole_model_restored=True))


class Controls(unittest.TestCase):
    def test_original_numpy_panels_and_image_group_separation(self):
        p, receipt = panels.make()
        self.assertEqual([[len(x) for x in p[k]] for k in ('TRAIN', 'DEV', 'HELD')],
                         [[2048] * 3, [1000] * 3, [1000, 5000, 5000]])
        self.assertEqual(receipt['panels']['TRAIN'][0]['sha256'],
                         '47f809966db2f91912285b976b56dd46f43af27cbc8b5901e8f854479e8b0256')
        for key in ('TRAIN', 'DEV'):
            np.testing.assert_array_equal(p[key][1] // 5, p[key][0])
            np.testing.assert_array_equal(p[key][2], p[key][1])
        self.assertFalse(set(p['TRAIN'][0]) & set(p['DEV'][0]))
        self.assertFalse(set(p['DEV'][0]) & set(p['HELD'][0]))
        self.assertTrue(all(not x.flags.writeable for v in p.values() for x in v))

    def test_both_parent_barrier_rejects_missing_unknown_mutated_and_ties(self):
        parents = {arm: complete_parent(arm) for arm in S.ARMS}
        barrier = S.global_seal(parents)
        self.assertEqual(barrier['complete_records_per_parent'], 56)
        self.assertEqual(len(parents['full']['selected']), 23)
        self.assertEqual(parents['full']['selected']['HEAD/centers_and_heads/1'],
                         'HEAD/centers_and_heads/1/0')
        self.assertEqual(parents['full']['selected']['FULL/2'], 'FULL/2/0')
        with self.assertRaises(ValueError):
            S.global_seal({'full': parents['full']})
        for change in ('missing', 'unknown', 'selection', 'profile'):
            bad = copy.deepcopy(parents)
            if change == 'missing': bad['noprice']['records'].pop('FULL/2/128')
            elif change == 'unknown': bad['noprice']['records']['FULL/2/128']['status'] = 'UNKNOWN'
            elif change == 'selection': bad['full']['selected']['FULL/2'] = 'FULL/2/128'
            else: bad['noprice']['bindings']['science_profile_sha256'] = '6' * 64
            with self.assertRaises(ValueError, msg=change): S.global_seal(bad)

    def test_failed_sink_prefix_retains_raw_including_nonfinite_and_complete_pack(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = IO.Store(Path(temporary) / 'out')
            prefix = store.prefix('RETURN')
            x = np.array([[1., np.nan, np.inf, -0.]], dtype='<f8')
            prefix.append(dict(values=x))
            # The synchronous downstream callback fails after the exact bytes
            # have already been fsynced in the prefix.
            with self.assertRaises(RuntimeError):
                raise RuntimeError('manufactured missing sink acknowledgment')
            packed = store.pack('observations')
            reader = IO.Pack(store.root / packed['path'],
                             {k: packed[k] for k in ('bytes', 'sha256')}, 'observations')
            row = json.loads(reader.read('EVENTS.jsonl'))
            desc = row['value']['values']
            self.assertFalse(desc['finite'])
            self.assertEqual(reader.read(desc['path']), x.tobytes())
            with self.assertRaises(ValueError): reader.array(desc)
            reader.close()
            original = (store.root / packed['path']).read_bytes()
            changed = bytearray(original); changed[len(changed) // 2] ^= 1
            bad = Path(temporary) / 'corrupt.zip'; bad.write_bytes(changed)
            with self.assertRaises(ValueError):
                IO.Pack(bad, {k: packed[k] for k in ('bytes', 'sha256')}, 'observations')

    def test_complete_array_shape_and_candidate_readback_fence(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = IO.Store(Path(temporary) / 'out')
            value = np.arange(30, dtype='<f4').reshape(5, 6)
            desc = store.array(value, 'weights')
            self.assertEqual(store.array(value.copy(), 'weights'), desc)
            self.assertEqual(store.array_bytes['weights'], value.nbytes)
            packed = store.pack('weights')
            reader = IO.Pack(store.root / packed['path'], {k: packed[k] for k in ('bytes', 'sha256')}, 'weights')
            self.assertEqual(reader.array(desc).tobytes(), value.tobytes())
            bad = dict(desc, shape=[5, 7])
            with self.assertRaises(ValueError): reader.array(bad)
            (store.root / desc['path']).write_bytes(b'X' * value.nbytes)
            with self.assertRaises(ValueError): store.read(desc['path'])
            reader.close()

    def test_nested_directory_links_are_synced_before_artifact_ack(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = IO.Store(Path(temporary) / 'out')
            observed = []
            actual = IO.fsync_dir
            def traced(path):
                observed.append(Path(path))
                return actual(path)
            with patch.object(IO, 'fsync_dir', traced):
                store.write('metrics/DEV/FULL/0/32.json', b'{}\n')
            for directory in ('', 'metrics', 'metrics/DEV', 'metrics/DEV/FULL', 'metrics/DEV/FULL/0'):
                self.assertIn(store.root / directory, observed)

    def test_selection_seal_does_not_alias_live_cost_or_candidate_objects(self):
        old = complete_parent('full')
        records = copy.deepcopy(old['records'])
        work = dict(all_trials_completed=True, whole_model_restored=True, writes=7)
        frozen = S.seal('full', records, old['bindings'], work)
        before = S.digest(frozen)
        work['writes'] += 1
        records['DIRECT/KEEP']['mean_r10'] = .75
        self.assertEqual(S.digest(frozen), before)

    def test_nested_phase_costs_and_partial_progress_are_separate(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = IO.Store(Path(temporary) / 'out')
            budget = IO.Budget(store, 10, 10)
            with self.assertRaisesRegex(RuntimeError, 'partial original forward'):
                with budget.phase('TRAIN') as training:
                    training['steps_started'] = 1
                    with budget.phase('DEV') as evaluation:
                        evaluation['head_calls_attempted'] = 1
                        raise RuntimeError('partial original forward')
            self.assertIsNone(budget.work)
            self.assertEqual(budget.all_work['DEV']['parent_phase'], 'TRAIN')
            self.assertGreaterEqual(training['nested_phase_cpu_seconds'], 0)
            current = json.loads((store.root / 'CURRENT.json').read_bytes())
            self.assertEqual(current['scope'], 'TRAIN')
            self.assertTrue(current['incomplete_phase'])
            events = [json.loads(x) for x in (store.root / 'EVENTS.jsonl').read_bytes().splitlines()]
            self.assertEqual(sum(x['kind'] == 'PHASE_FAILED' for x in events), 2)

    def test_draft_or_incomplete_runtime_never_reaches_torch_or_model_import(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'protocol.json'
            p = dict(schema='hepta-current-scalenet-owned-study-v1', status='DRAFT',
                science_profile=None, external_runtime_qualification=None,
                all_source_and_control_readback_complete=False)
            config = dict(schema='hepta-scalenet-owned-execution-v1', phase='A', arm='full', protocol_path=str(path))
            for frozen in (False, True):
                if frozen:
                    p.update(status='FROZEN', science_profile={}, external_runtime_qualification={},
                             all_source_and_control_readback_complete=True)
                raw = IO.canonical(p); path.write_bytes(raw)
                config['protocol_sha256'] = hashlib.sha256(raw).hexdigest()
                with self.assertRaises(ValueError): entry.admit(config)
            self.assertNotIn('torch', __import__('sys').modules)

    def test_pre_store_setup_time_counts_against_the_same_entry_budget(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = IO.Store(Path(temporary) / 'out')
            budget = IO.Budget(store, 10, 10, origins=(time.process_time(), time.monotonic() - 11))
            with self.assertRaises(TimeoutError): budget()


if __name__ == '__main__':
    unittest.main()
