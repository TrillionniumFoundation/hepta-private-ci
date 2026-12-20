"""Real owner rollback behavior; test approvals do not assert task efficacy."""

from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from .component_types import CellError, OwnerLimits, digest
from .group_rollback import rollback_group
from .lifecycle import CellOwner
from .population_closure import partition
from .test_group_adoption import fixture, request


def database_state(owner):
    tables = [
        row[0]
        for row in owner.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    return {
        name: [
            list(row)
            for row in owner.db.execute(f"SELECT * FROM {name} ORDER BY rowid")
        ]
        for name in tables
    }


def adopted_fixture(root, limits=None):
    owner, sources, candidates = fixture(root, limits=limits)
    members, qualified = request(owner, sources, candidates)
    owner.qualify_group = lambda value: value == qualified
    adoption = owner.adopt_group(members, qualified)
    targets = tuple((partition(name), sources[name]) for name in ("mem", "pred"))
    return owner, sources, candidates, targets, adoption


def crash_during_rollback(root):
    root = Path(root)
    owner, sources, _, targets, adoption = adopted_fixture(root)
    (root / "before-rollback.json").write_text(json.dumps(database_state(owner)))
    current = owner.population_snapshot()["digest"]
    sources["pred"].initial_state = lambda: os._exit(74)
    rollback_group(owner, targets, adoption["group_digest"], current)


class GroupRollbackTests(unittest.TestCase):
    def test_atomic_reset_preserves_spent_work_and_replays_original_after_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, sources, candidates, targets, adoption = adopted_fixture(root)
            owner.step(
                partition("mem"),
                candidates["mem"],
                "candidate-use",
                {"inputs": [[0.2, 0.0]]},
            )
            owner.step(
                partition("pred"),
                candidates["pred"],
                "candidate-use",
                {"operation": "observe", "observation": [0.2, 0.0], "cursor": 0},
            )
            spent = {
                name: owner.status(partition(name))["remaining_work_units"]
                for name in candidates
            }
            consumed = [
                list(row)
                for row in owner.db.execute(
                    "SELECT * FROM population_consumed ORDER BY rowid"
                )
            ]
            current = owner.population_snapshot()["digest"]
            receipt = rollback_group(owner, targets, adoption["group_digest"], current)
            for name in candidates:
                checkpoint = receipt["checkpoints"][partition(name).digest]
                self.assertEqual(checkpoint["identity"], asdict(sources[name].identity))
                self.assertEqual(checkpoint["state"], sources[name].initial_state())
                self.assertEqual(checkpoint["epoch"], 2)
                self.assertEqual(checkpoint["population"]["logical_epoch"], 2)
                self.assertEqual(
                    owner.status(partition(name))["remaining_work_units"], spent[name]
                )
            self.assertEqual(
                [
                    list(row)
                    for row in owner.db.execute(
                        "SELECT * FROM population_consumed ORDER BY rowid"
                    )
                ],
                consumed,
            )
            owner.close()
            owner = CellOwner(root / "owner.sqlite")
            try:
                owner.rollback(
                    partition("mem"), sources["mem"], sources["mem"].identity.digest
                )
                later = database_state(owner)
                self.assertEqual(
                    rollback_group(owner, targets, adoption["group_digest"], current),
                    receipt,
                )
                self.assertEqual(database_state(owner), later)
                json.dumps(receipt, allow_nan=False)
            finally:
                owner.close()

    def test_rejects_unrelated_target_stale_snapshot_and_unknown_adoption(self):
        with tempfile.TemporaryDirectory() as directory:
            owner, sources, candidates, targets, adoption = adopted_fixture(
                Path(directory)
            )
            try:
                current = owner.population_snapshot()["digest"]
                before = database_state(owner)
                cases = (
                    (
                        ((partition("mem"), candidates["mem"]), targets[1]),
                        adoption["group_digest"],
                        current,
                    ),
                    (targets, adoption["group_digest"], digest("stale population")),
                    (targets, digest("unknown adoption"), current),
                )
                for members, adoption_id, expected in cases:
                    with self.subTest(adoption=adoption_id, expected=expected):
                        with self.assertRaises(CellError):
                            rollback_group(owner, members, adoption_id, expected)
                        self.assertEqual(database_state(owner), before)
            finally:
                owner.close()

    def test_later_member_or_nonmember_epoch_blocks_unsafe_combination(self):
        for changed in ("mem", "ctrl"):
            with (
                self.subTest(changed=changed),
                tempfile.TemporaryDirectory() as directory,
            ):
                owner, sources, candidates, targets, adoption = adopted_fixture(
                    Path(directory)
                )
                try:
                    component = (
                        candidates[changed]
                        if changed in candidates
                        else sources[changed]
                    )
                    owner.rollback(
                        partition(changed), component, component.identity.digest
                    )
                    current = owner.population_snapshot()["digest"]
                    before = database_state(owner)
                    with self.assertRaisesRegex(CellError, "changed since"):
                        rollback_group(
                            owner, targets, adoption["group_digest"], current
                        )
                    self.assertEqual(database_state(owner), before)
                finally:
                    owner.close()

    def test_second_member_failure_rolls_back_all_retained_tables(self):
        for mode in ("capacity", "initial_state"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                limits = (
                    replace(OwnerLimits(), max_epochs=10)
                    if mode == "capacity"
                    else None
                )
                owner, sources, _, targets, adoption = adopted_fixture(
                    Path(directory), limits
                )
                try:
                    if mode == "initial_state":

                        def interrupted():
                            raise KeyboardInterrupt(
                                "interrupted second rollback initialization"
                            )

                        sources["pred"].initial_state = interrupted
                    current = owner.population_snapshot()["digest"]
                    before = database_state(owner)
                    with self.assertRaises(
                        CellError if mode == "capacity" else KeyboardInterrupt
                    ):
                        rollback_group(
                            owner, targets, adoption["group_digest"], current
                        )
                    self.assertFalse(owner.db.in_transaction)
                    self.assertEqual(database_state(owner), before)
                    owner.close()
                    owner = CellOwner(Path(directory) / "owner.sqlite")
                    self.assertEqual(database_state(owner), before)
                finally:
                    owner.close()

    def test_process_exit_after_first_reset_leaves_both_adopted_members(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    "import sys,numpy; assert numpy.__version__ == sys.argv[2]; "
                    "from hepta_cells.test_group_rollback import crash_during_rollback; "
                    "crash_during_rollback(sys.argv[1])",
                    directory,
                    np.__version__,
                ],
                env=dict(
                    os.environ,
                    PYTHONPATH=os.pathsep.join(
                        filter(
                            None,
                            (
                                str(Path(__file__).resolve().parents[1]),
                                os.environ.get("PYTHONPATH", ""),
                            ),
                        )
                    ),
                ),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 74, result.stderr)
            owner = CellOwner(Path(directory) / "owner.sqlite")
            try:
                self.assertEqual(
                    database_state(owner),
                    json.loads((Path(directory) / "before-rollback.json").read_text()),
                )
            finally:
                owner.close()


if __name__ == "__main__":
    unittest.main()
