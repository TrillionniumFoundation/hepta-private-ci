import json
import unittest
import replay
from combine import combine

class Tests(unittest.TestCase):
    def test_members(self):
        replay.verify_files()
    def test_prior(self):
        self.assertEqual(replay.prior()['candidate_tree'],replay.BASE)
    def test_summary(self):
        result,events,logs=combine()
        self.assertEqual(result,json.loads(replay.read('result.json')))
        self.assertEqual(events,[json.loads(r)for r in replay.read('events.jsonl').splitlines()])
    def test_initialization_failed(self):
        original=replay.verify_positive()
        self.assertGreater(original['startup_elapsed_ns'],10**10)
        self.assertEqual(original['exit'],101)
    def test_original_root(self):
        self.assertEqual(replay.resulting_tree({}),replay.BASE)
    def test_patched_tree(self):
        patch=replay.read('query.patch')
        self.assertEqual(replay.resulting_tree(replay.apply(patch)),'ffe95bf4e508198cd291f5899e2253c095aed3b2')
    def test_source_drift(self):
        patch=replay.read('query.patch')
        changes=replay.apply(patch)
        changes[replay.PREFIX+'tests.rs']+=b'\n'
        self.assertNotEqual(replay.resulting_tree(changes),'ffe95bf4e508198cd291f5899e2253c095aed3b2')
    def test_line_drift(self):
        patch=replay.read('query.patch').replace(b'released retry lookup',b'new stage')
        with self.assertRaises(ValueError):replay.apply(patch)
    def test_path_drift(self):
        patch=replay.read('query.patch').replace(b'directory_deadline_tests.rs',b'lib.rs')
        with self.assertRaises(ValueError):replay.apply(patch)
    def test_truncation(self):
        patch=replay.read('query.patch')
        with self.assertRaises(ValueError):replay.apply(patch[:-6])
    def test_timing_denominators(self):
        result,events,raw=combine()
        self.assertEqual((result['first_overrun_ns'],result['second_overrun_ns']),(278404583,1266460219))
        self.assertEqual(len(events),32)
        self.assertFalse(any(e['stage']=='request_deadline'for e in events))
        self.assertEqual(sum(e['stage']=='directory_write_commit'and e['outcome']=='ok'for e in events),3)
    def test_orders_separated(self):
        result,events,raw=combine()
        self.assertEqual([x['rc']for x in result['supplement_attempts']],[101,101])
        self.assertEqual([x['exit']for x in result['reverse']['attempts']],[0,101])
        self.assertEqual([x['argv']for x in result['reverse']['attempts']],[x['argv']for x in reversed(result['supplement_attempts'])])
    def test_probe_order(self):
        _,events,logs=replay.inspect()
        self.assertTrue(events)
        bad=logs[0].replace(' sequence=0 ',' sequence=2 ',1)
        with self.assertRaises(ValueError):replay.derive(bad)
if __name__=='__main__':unittest.main()
