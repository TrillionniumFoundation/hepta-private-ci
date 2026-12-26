from dataclasses import asdict
import os
from pathlib import Path
import shutil
import unittest

from withdrawal.authority import View

from ..blocks import digest, pack, stats
from .dispatch import execute, project
from .exposure import measure
from .owner import validate


def sample(key, action=0):
    return (key, 0, (1, 0, 1) + (0,) * 61, action)


class InputTests(unittest.TestCase):
    def test_exact_payload_excludes_key_and_temporal_order(self):
        x, y = sample("first"), sample("second", 1)
        self.assertEqual(project([x]), bytes([5]) + bytes(8))
        self.assertEqual(project([x]), project([sample("unrelated")]))
        self.assertEqual(project([x, y]), project([y, x]))
        self.assertEqual(len(project([x, y, x])), 27)

    def test_reject_invalid_stage_target_or_feature_value(self):
        for rows in ([], [sample("k", 2)], [("k", 4, (0,) * 64, 5)], [("k", 0, (2,) * 64, 1)]):
            with self.assertRaises(ValueError):
                project(rows)

    def test_source_and_task_ambiguity_counts(self):
        items = [("gpt", sample("one")), ("claude", sample("one")),
                 ("gpt", sample("two", 1))]
        self.assertEqual(measure(items, 8), dict(distinct=1, singleton_rows=0, one_source_rows=0,
                                                one_task_rows=0))
        self.assertEqual(measure(items, 9), dict(distinct=2, singleton_rows=1, one_source_rows=1,
                                                one_task_rows=3))

    def test_old_owner_cannot_request_retired_input(self):
        view = View("issuer", "plan", 1, 0, 2, "approved")
        meta = dict(session="new", view=asdict(view), sources=["gpt"], serial=1)
        self.assertEqual(validate(meta, b"pilot", "new", view, digest(b"pilot")), ("gpt",))
        for patch in (dict(session="old"), dict(sources=["gpt", "claude"]),
                      dict(view=dict(meta["view"], removed=0)), dict(serial=True)):
            with self.assertRaises(ValueError):
                validate(dict(meta, **patch), b"pilot", "new", view, digest(b"pilot"))


BINARY = Path(os.getenv("CELL_BIN", ".")) / "federation-worker"


@unittest.skipUnless(BINARY.is_file() and shutil.which("bwrap"), "requires static worker and bwrap")
class RustTests(unittest.TestCase):
    def test_original_blocks(self):
        rows = [sample("z", 1), sample("a"), ("b", 1, (0,) * 3 + (1,) + (0,) * 60, 2),
                ("c", 2, (0,) * 4 + (1,) + (0,) * 59, 5)]
        self.assertEqual(execute(BINARY, project(rows)), pack(stats(rows)))

    def test_schema_mismatch_refused(self):
        x, y = project([sample("a")]), project([sample("b", 1)])
        for frame in (x[:-1], x[:-1] + b"\x07", x[:-1] + b"\x0a", y + x,
                      x[:7] + b"\x80\x00"):
            with self.assertRaisesRegex(ValueError, "worker refusal"):
                execute(BINARY, frame)
