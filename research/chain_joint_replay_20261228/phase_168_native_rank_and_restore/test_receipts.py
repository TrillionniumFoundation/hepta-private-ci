"""No execution of Rust, model, dispatch script or historical scoring."""
import base64
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify as audit


class Readback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts, cls.rows = audit.fixture.load()
        cls.src = audit.sources()
        cls.proof = json.loads(audit.read('proof.json'))

    def setUp(self):
        self.r = copy.deepcopy(self.proof['report'])
        self.files = dict(self.proof['records'])

    def verify(self):
        return audit.checked_report(self.r, self.parts, self.rows, self.src, self.files)

    def test_reference_and_transcript(self):
        result = self.verify()
        self.assertEqual(result['restored_raw_bytes'], 3 * 1542)
        self.assertEqual(result['program'], audit.CLI)
        self.assertEqual(audit.verify()['distinct_version_rows'], 813)

    def test_rank_does_not_claim_original(self):
        first = self.r['receipt']['calls'][0]
        first['stdout'] = first['stdout'].replace('original_verified=false', 'original_verified=true')
        with self.assertRaisesRegex(ValueError, 'six raw'):
            self.verify()

    def test_order_and_modes(self):
        results = self.r['receipt']['calls']
        results[0], results[3] = results[3], results[0]
        with self.assertRaisesRegex(ValueError, 'six raw'):
            self.verify()

    def test_inner_failure_preserved(self):
        self.r['executions'][0]['rc'] = 1
        with self.assertRaisesRegex(ValueError, 'compile, unpack'):
            self.verify()

    def test_missing_raw_record(self):
        self.files['attempts.jsonl'] = base64.b64encode(
            base64.b64decode(self.files['attempts.jsonl']).split(b'\n', 1)[1]).decode()
        with self.assertRaisesRegex(ValueError, 'attempts.jsonl'):
            self.verify()

    def test_exact_model_bytes(self):
        self.files['0.restored'] = self.files['1.restored']
        with self.assertRaisesRegex(ValueError, '0.restored'):
            self.verify()

    def test_frozen_source(self):
        self.r['source']['main.rs'] = audit.H(audit.read('main-before.txt'))
        with self.assertRaisesRegex(ValueError, 'compile, unpack'):
            self.verify()

    def test_colab_no_rust_cannot_be_a_pass(self):
        report = json.loads(audit.read('collected171.json'))
        report['status'] = 'PASS'
        with self.assertRaisesRegex(ValueError, 'environment only'):
            audit.checked_cloud(report, self.src)

    def test_no_double_count(self):
        self.r['receipt']['version_rows'] = 1626
        with self.assertRaisesRegex(ValueError, 'six raw'):
            self.verify()

    def test_no_translation_of_missing_bytes(self):
        result = audit.checked_report(self.r, self.parts, self.rows, self.src)
        self.assertFalse(result['transcript_file'])
        self.assertIsNone(result['restored_raw_bytes'])

    def test_receipt_substituting_boolean_for_number_fails(self):
        self.r['receipt']['calls'][0]['rc'] = False
        with self.assertRaisesRegex(ValueError, 'six raw'):
            self.verify()


if __name__ == '__main__':
    unittest.main()
