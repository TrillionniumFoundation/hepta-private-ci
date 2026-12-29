"""Offline checks of existing local development outputs. No builds or signed operations."""
from pathlib import Path
import hashlib
import json
import runpy
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "runs/cli_only_97"
VERIFY = runpy.run_path(str(ROOT / 'verify97.py'))


class DevelopmentReceiver(unittest.TestCase):
    def test_calibration_replays(self):
        result = subprocess.check_output([sys.executable, '-IBO', 'verify97.py', str(RUN)], cwd=ROOT)
        self.assertEqual(result, (ROOT / 'calibrated97.json').read_bytes())
        self.assertFalse(json.loads(result)['hepta_exit_verified'])

    def test_frozen_build(self):
        result = subprocess.check_output([sys.executable, '-IBO', 'check_build97.py'], cwd=ROOT)
        self.assertEqual(result, (ROOT / 'build-verified97.json').read_bytes())
        self.assertEqual(json.loads(result)['cargo_json_rows'], [150, 153])

    def test_distinct_sources(self):
        p = json.loads((RUN / 'prime/bootstrap.json').read_bytes())
        self.assertEqual(p['fixture_source'], VERIFY['FIXTURE_SOURCE'])
        self.assertEqual(p['source'], VERIFY['SOURCE'])
        self.assertNotEqual(p['source'], p['fixture_source'])

    def test_declared_inventory(self):
        receipts = [json.loads(p.read_bytes()) for p in (RUN/'process').glob('*.json')]
        self.assertEqual((len(receipts),sum(v['development'] for v in receipts)),(14,13))
        self.assertEqual(sorted(v['input_bytes'] for v in receipts if v['command']=='submit'),[53571,57412])
        self.assertTrue(all(v['exit'] == 0 and v['production'] is False for v in receipts))
        VERIFY['direct_invocations'](RUN)

    def test_no_test_session(self):
        self.assertFalse((RUN/'normal/report.json').exists())
        self.assertEqual(json.loads((RUN/'normal/calibration.json').read_bytes())['deliveries'],0)
        with self.assertRaises(FileNotFoundError):
            VERIFY['read'](RUN/'normal/report.json')

    def test_source_delta(self):
        patch = (ROOT/'adapter97.patch').read_bytes()
        self.assertEqual(hashlib.sha256(patch).hexdigest(),
                         'f3395a4d65c1e98448df7ed2ed9d9fc6eac9bda81dc754a6963ebe0c686e15dd')
        for name in ('open', 'exchange', 'relay', 'verify'):
            self.assertIn(('rename from '+name+'83.').encode(), patch)
        self.assertNotIn(b'rename from prime14',patch)


if __name__ == '__main__':
    unittest.main()
