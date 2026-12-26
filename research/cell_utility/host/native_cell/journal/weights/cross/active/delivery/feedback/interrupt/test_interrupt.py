import asyncio
import os
from pathlib import Path
import unittest

ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "two local programs")
class Interruptions(unittest.TestCase):
    def trial(self, exercise):
        from host.native_cell.exercise import offline
        binaries = tuple(Path(os.environ[k]) for k in ENV)
        with offline():
            return asyncio.run(exercise(binaries))

    def test_consumer(self):
        from .run import native
        stats = self.trial(lambda paths: native(paths, "D"))
        self.assertEqual(stats["native"]["interruptions"], 3)
        self.assertEqual(stats["native"]["checked"], 3)
        self.assertEqual(stats["agent"]["learned"], 2)
        self.assertEqual(stats["checks"]["withdrawals"], 2)

    def test_rejection_outputs(self):
        from .run import control
        stats = self.trial(lambda paths: control(paths, "repeat_proposal"))
        self.assertEqual(stats["native"]["synthetic_outputs"], 2)
        self.assertEqual(stats["agent"]["actual"], 0)
        self.assertEqual(stats["agent"]["callbacks"], 0)

    def test_expired_before_resume(self):
        from .run import control
        stats = self.trial(lambda paths: control(paths, "withdraw_after_second"))
        self.assertEqual(stats["native"]["approvals"], 2)
        self.assertEqual(stats["native"]["resumes"], 1)
        self.assertEqual(stats["native"]["dropped"], 1)
        self.assertEqual(stats["agent"]["actual"], 1)
        self.assertEqual(stats["agent"]["learned"], 0)

    def test_receipt_required(self):
        from .run import control
        stats = self.trial(lambda paths: control(paths, "missing_receipt"))
        self.assertEqual(stats["agent"]["served"], 1)
        self.assertEqual(stats["agent"]["learned"], 0)
        self.assertEqual(stats["native"]["incomplete"], 1)


if __name__ == "__main__":
    unittest.main()
