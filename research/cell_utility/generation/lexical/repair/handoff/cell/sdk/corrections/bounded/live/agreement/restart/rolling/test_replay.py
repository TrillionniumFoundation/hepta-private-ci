import unittest

from .replay import run_stream, synthetic


class Recovery(unittest.TestCase):
    def test_checkpoints(self):
        validation = synthetic()
        stages = validation["cuts"]
        self.assertEqual(stages["before_commit"]["base_trial"], 4)
        self.assertEqual(stages["after_commit"]["base_trial"], 8)
        self.assertEqual(stages["after_commit"]["redispatched"], 0)
        self.assertEqual(stages["sender_ack"]["redispatched"], 0)
        self.assertEqual(stages["reader_ack"]["duplicate"], 1)
        self.assertEqual(stages["end_receipt"]["duplicate"], 1)

    def test_boundaries(self):
        data = (((), (), (), ()),)*37
        result, signature = run_stream(data, 16)
        self.assertEqual(result["peak"]["reader_bytes"], result["final"]["reader_bytes"])
        self.assertEqual(result["suffix"]["maximum"], 15)
        self.assertEqual(result["work"]["sender"]["snapshots"], 9)
        self.assertEqual(result["events"], 0)
        self.assertEqual(len(signature[0]), 297)
