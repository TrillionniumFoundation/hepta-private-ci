"""Check procfs observation races without weakening the real child-process test."""

import errno
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_hepta_ci_exec_deadline as deadline


@unittest.skipUnless(sys.platform == "linux", "Linux process-state observation")
class ProcfsObservationTests(unittest.TestCase):
    def setUp(self):
        self.case = deadline.CommandDeadlineTests(
            "test_exited_parent_cannot_leave_a_running_pipe_holder"
        )
        self.child_pid = 42424242
        self.starttime = "123456"

    def observation(self, state, starttime=None):
        # Fields 3 and 22 identify state and the start time of this process.
        fields = [state, *(["1"] * 18), starttime or self.starttime]
        return f"{self.child_pid} (name with ) in it) " + " ".join(fields)

    def test_reaped_or_zombie_descendant_finishes_observation(self):
        cases = (
            [FileNotFoundError(errno.ENOENT, "gone")],
            [ProcessLookupError(errno.ESRCH, "reaped during read")],
            [self.observation("Z")],
            [self.observation("R", "123457")],
            [self.observation("S"), ProcessLookupError(errno.ESRCH, "reaped")],
        )
        for observations in cases:
            with (
                self.subTest(observations=observations),
                patch.object(Path, "read_text", side_effect=observations),
                patch.object(deadline.time, "sleep"),
                patch.object(deadline.os, "kill") as kill,
            ):
                self.case.assert_descendant_stopped(self.child_pid, self.starttime)
                kill.assert_not_called()

    def test_live_descendant_fails_without_signalling_an_unverified_pid(self):
        with (
            patch.object(Path, "read_text", return_value=self.observation("S")),
            patch.object(deadline.time, "sleep"),
            patch.object(deadline.os, "kill") as kill,
        ):
            with self.assertRaisesRegex(
                AssertionError, "descendant survived process-group cancellation"
            ):
                self.case.assert_descendant_stopped(self.child_pid, self.starttime)
            kill.assert_not_called()

    def test_other_read_failures_are_not_treated_as_process_exit(self):
        for error in (
            PermissionError(errno.EACCES, "denied"),
            OSError(errno.EIO, "read failed"),
        ):
            with (
                self.subTest(error=error),
                patch.object(Path, "read_text", side_effect=error),
                patch.object(deadline.os, "kill") as kill,
            ):
                with self.assertRaises(type(error)):
                    self.case.assert_descendant_stopped(self.child_pid, self.starttime)
                kill.assert_not_called()


if __name__ == "__main__":
    unittest.main()
