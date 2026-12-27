from copy import deepcopy
from pathlib import Path
import os
import unittest
import evidence_followup as e


class JointEvidence(unittest.TestCase):
    def test_program(self):
        frozen = e.read("evidence_followup")
        self.assertEqual(e.verify(),frozen)
        self.assertEqual(frozen["commit_span_seconds"],76975)
        self.assertEqual(frozen["no_teacher_after_takeover"]["shared"],[23,16,8,0,4,21])
        self.assertEqual(frozen["no_teacher_after_takeover"]["past"],[21,14,8,1,0,0])
        self.assertFalse(frozen["release"])

    def test_continuity(self):
        a,b = e.read("commits_20h"),e.read("commits_after_20h")
        for field in ("repo","base"):
            wrong = deepcopy(b)
            wrong[0][field] = b[1][field]
            with self.assertRaises(ValueError):
                e.join(a,wrong)
        changed = deepcopy(b)
        changed[0]["commits"][0] = a[0]["commits"][0]
        with self.assertRaises(ValueError):
            e.history(e.join(a,changed))

    @unittest.skipUnless(os.getenv("CHAIN_TRANSFER"),"independent Chain receipts")
    def test_chain(self):
        self.assertEqual(e.verify(Path(os.environ["CHAIN_TRANSFER"])),e.read("evidence_followup"))


if __name__=="__main__":
    unittest.main()
