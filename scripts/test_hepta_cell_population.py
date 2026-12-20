#!/usr/bin/env python3
"""Real subprocess behavior for the native Q24 reference CLI; no task-gain claim.

Usage: python3 scripts/test_hepta_cell_population.py /absolute/path/to/hepta-cell-population
"""

import concurrent.futures
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

Q24 = 1 << 24
BINARY = None
CONTEXT = {"principal_id": "reference:principal", "scope_id": "reference:scope"}


def population():
    return dict(
        context=CONTEXT,
        encoder_generation=1,
        input_width=1,
        heads=[
            dict(
                cell_id=name,
                action_width=1,
                weights_q24=[Q24, 0, 0],
                bias_q24=[0, 0, 0],
                abstain_threshold_q24=Q24,
            )
            for name in ("perc", "mem", "pred", "ctrl", "verify", "act", "learn")
        ],
    )


class NativePopulationTests(unittest.TestCase):
    def setUp(self):
        if BINARY is None:
            self.skipTest("run this test command with the compiled native binary path")
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.journal = Path(self.directory.name) / "population.journal"
        self.source = population()
        self.candidate = copy.deepcopy(self.source)
        for head in self.candidate["heads"]:
            if head["cell_id"] in ("mem", "pred"):
                head["bias_q24"][0] = Q24
        self.initial = self.call(
            "install",
            operation_id="install:source",
            expected_selection=None,
            population=self.source,
        )

    def call(self, operation, *, succeeds=True, **fields):
        request = dict(
            schema="hepta.native-population.command.v1",
            command=dict(operation=operation, **fields),
        )
        process = subprocess.run(
            [str(BINARY), "--journal", str(self.journal)],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=30,
        )
        reply = json.loads(process.stdout)
        self.assertEqual(
            (process.returncode, reply["ok"], reply["grants_authority"]),
            (0 if succeeds else 2, succeeds, False),
            process.stderr,
        )
        return reply["result"] if succeeds else reply

    def install_candidate(self, **changes):
        fields = dict(
            operation_id="install:candidate",
            population=self.candidate,
            expected_selection=self.initial["selection"]["selection_digest"],
        )
        fields.update(changes)
        return self.call("install", **fields)

    def open_request(self, name):
        return self.call("open", request_id=name, context=CONTEXT, input_q24=[Q24])

    def evaluate(self, name, cell):
        return self.call("evaluate", request_id=name, context=CONTEXT, cell_id=cell)

    def test_old_request_and_new_request_compute_their_complete_versions_across_processes(
        self,
    ):
        old = self.open_request("request:old")
        old_mem = self.evaluate("request:old", "mem")
        admitted = self.install_candidate()
        self.assertEqual(self.open_request("request:old"), old)
        self.assertEqual(
            self.call("session", request_id="request:old", context=CONTEXT), old
        )
        old_pred = self.evaluate("request:old", "pred")
        fresh = self.open_request("request:new")
        self.assertEqual(
            (old["versions"], fresh["versions"]),
            (self.initial["versions"], admitted["versions"]),
        )
        self.assertEqual(
            [
                old_mem["output"]["action_logits_q24"],
                old_pred["output"]["action_logits_q24"],
            ],
            [[Q24], [Q24]],
        )
        self.assertEqual(
            [
                self.evaluate("request:new", name)["output"]["action_logits_q24"]
                for name in ("mem", "pred")
            ],
            [[2 * Q24], [2 * Q24]],
        )
        before = self.journal.read_bytes()
        self.assertEqual(self.evaluate("request:old", "mem"), old_mem)
        self.assertEqual(self.journal.read_bytes(), before)

    def test_invalid_second_member_stale_cas_and_conflicting_request_leave_no_mutation(
        self,
    ):
        broken = copy.deepcopy(self.candidate)
        next(head for head in broken["heads"] if head["cell_id"] == "pred")[
            "weights_q24"
        ].pop()
        before = self.journal.read_bytes()
        self.install_candidate(population=broken, succeeds=False)
        self.assertEqual(self.journal.read_bytes(), before)
        self.install_candidate()
        self.open_request("request:bound")
        before = self.journal.read_bytes()
        self.install_candidate(operation_id="install:stale", succeeds=False)
        self.call(
            "open",
            request_id="request:bound",
            context=CONTEXT,
            input_q24=[0],
            succeeds=False,
        )
        self.call(
            "evaluate",
            request_id="request:bound",
            context=dict(CONTEXT, scope_id="other:scope"),
            cell_id="mem",
            succeeds=False,
        )
        self.assertEqual(self.journal.read_bytes(), before)
        self.assertEqual(
            self.call(
                "install",
                operation_id="install:source",
                expected_selection=None,
                population=self.source,
            ),
            self.initial,
        )
        self.assertEqual(self.journal.read_bytes(), before)

    def test_concurrent_open_install_and_reopen_never_mix_members(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            pending = [
                pool.submit(self.open_request, f"request:race:{index}")
                for index in range(8)
            ]
            mutation = pool.submit(self.install_candidate)
            sessions = [future.result() for future in pending]
            candidate = mutation.result()
        for session in sessions:
            self.assertIn(
                session["versions"], [self.initial["versions"], candidate["versions"]]
            )
            values = [
                self.evaluate(session["request_id"], cell)["output"][
                    "action_logits_q24"
                ]
                for cell in ("mem", "pred")
            ]
            self.assertIn(values, [[[Q24], [Q24]], [[2 * Q24], [2 * Q24]]])
            self.assertEqual(
                self.call("session", request_id=session["request_id"], context=CONTEXT),
                session,
            )
        self.assertEqual(
            self.open_request("request:after")["versions"], candidate["versions"]
        )

    def test_incomplete_tail_recovery_retains_complete_pins_and_rejects_invalid_complete_frame(
        self,
    ):
        pinned = self.open_request("request:recovery")
        original = self.journal.read_bytes()
        with self.journal.open("ab") as stream:
            stream.write(b'{"previous":')
        self.assertEqual(
            self.call("session", request_id="request:recovery", context=CONTEXT), pinned
        )
        self.assertEqual(self.journal.read_bytes(), original)
        with self.journal.open("ab") as stream:
            stream.write(b"{}\n")
        broken = self.journal.read_bytes()
        self.call("current", succeeds=False)
        self.assertEqual(self.journal.read_bytes(), broken)

    def test_relative_journal_name_uses_the_process_directory(self):
        request = dict(
            schema="hepta.native-population.command.v1",
            command=dict(
                operation="install",
                operation_id="install:source",
                expected_selection=None,
                population=self.source,
            ),
        )
        process = subprocess.run(
            [str(BINARY), "--journal", "relative.journal"],
            cwd=self.directory.name,
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=30,
        )
        reply = json.loads(process.stdout)
        self.assertEqual(
            (process.returncode, reply["ok"], reply["grants_authority"]),
            (0, True, False),
            process.stderr,
        )
        self.assertEqual(reply["result"], self.initial)
        self.journal = Path(self.directory.name) / "relative.journal"
        self.assertEqual(self.call("current"), self.initial)

    def test_file_symlink_follows_target_across_parent_directories(self):
        directory = Path(self.directory.name)
        links = directory / "links"
        targets = directory / "targets"
        links.mkdir()
        targets.mkdir()
        target = targets / "population.journal"
        alias = links / "population.journal"
        try:
            alias.symlink_to(target)
        except OSError as error:
            if sys.platform == "win32" and getattr(error, "winerror", None) == 1314:
                self.skipTest("Windows file-symlink privilege is unavailable")
            raise
        self.journal = alias
        installed = self.call(
            "install",
            operation_id="install:source",
            expected_selection=None,
            population=self.source,
        )
        self.assertEqual(installed, self.initial)
        self.assertTrue(alias.is_symlink())
        self.journal = target
        self.assertEqual(self.call("current"), self.initial)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    BINARY = Path(sys.argv.pop(1)).resolve()
    unittest.main()
