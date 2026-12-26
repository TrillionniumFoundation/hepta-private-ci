"""Synthetic totals and opt-in offline SDK fixtures. No public tasks."""
import asyncio
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import ledger as book
from .check import costs


def sample(status, issue, flags=0):
    checked = int(status == book.COMPLETE)
    denied = int(status in (book.END, book.MISSING))
    entered = 1+issue+checked
    return book.encode(status=status, flags=flags, questions=6, issued=issue,
                       confirmed=issue-int(status == book.MISSING), checks=checked,
                       entered=entered, approved=entered, denied=denied, outer=0,
                       interruptions=entered+denied, model_calls=entered+denied+1)


def example():
    rows = []
    for name in book.NAMES:
        if name in book.RESTART:
            rows.append(sample(book.END, 1))
        if name == "P3_local":
            rows.append(sample(book.ABSTAIN, 0))
        elif name == "P3_withdraw":
            rows.append(sample(book.CONFLICT, 0))
        elif name == "unknown":
            rows.append(sample(book.MISSING, 1))
        else:
            rows.append(sample(book.COMPLETE, 2-int(name in book.RESTART), 7))
    return b"".join(rows)


class Totals(unittest.TestCase):
    def test_partial(self):
        raw = example()
        totals = book.fold(book.empty(), raw, 1)
        x = totals["lanes"]
        self.assertEqual(x["P3_local"]["requests"], 6)
        self.assertEqual(x["P3_withdraw"]["partial"], 1)
        self.assertEqual(x["P3_withdraw"]["incomplete_requests"], 13)
        self.assertEqual(x["unknown"]["confirmed"], 0)
        self.assertEqual(x["unknown"]["requests"], 7)
        self.assertEqual(x["R9_withdraw"]["passed"], 1)
        self.assertEqual(x["R9_withdraw"]["attempts"], 2)
        self.assertEqual(totals["pairs"]["R9_withdraw-P3_withdraw"]["candidate_only"], 1)
        self.assertEqual(costs(x["R9_withdraw"], x["P3_withdraw"])["bound"], "2")
        self.assertEqual(costs(x["P3_withdraw"], x["R9_withdraw"])["positive"], "v < bound")
        self.assertEqual(costs(x["R9_withdraw"], x["rule"])["positive"], "never")
        self.assertEqual(costs(x["R9_withdraw"], x["rule_restart"])["positive"], "tie")

    def test_must_complete(self):
        for flags in range(8):
            row = book.stage(sample(book.COMPLETE, 1, flags), "rule", True)
            self.assertEqual(row["passed"], int(flags == 7))
            self.assertEqual(row["failed_audit"], int(flags != 7))
        with self.assertRaises(ValueError):
            book.stage(sample(book.MISSING, 1), "rule", True)
        with self.assertRaises(ValueError):
            book.fold(book.empty(), example()[:-1], 1)
        raw = bytearray(example())
        raw[2] = 0
        with self.assertRaises(ValueError):
            book.fold(book.empty(), raw, 1)

    def test_sql(self):
        with sqlite3.connect(":memory:") as conn:
            self.assertEqual(book.execute(conn, b"IL\0"), b"I")
            with self.assertRaises(ValueError):
                book.execute(conn, b"EL\x0a")
            conn.rollback()
            self.assertEqual(book.execute(conn, b"RL\1"), b"F")
            conn.rollback()
            with self.assertRaises(ValueError):
                book.execute(conn, b"CL\0"+example()*16)
            conn.rollback()
            self.assertEqual(book.execute(conn, b"RL\0"), b"R")
            self.assertEqual(book.execute(conn, b"CL\0"+example()*16), b"C")
            self.assertEqual(book.execute(conn, b"RL\0"), b"D")

    def test_cold(self):
        from .supervisor import Supervisor
        with TemporaryDirectory() as tmp:
            x = Supervisor(Path(tmp)/"p.sqlite", "small")
            x.command(b"I", 0, b"I")
            for i in range(2):
                x.start(i)
                x.finish(i, example()*41)
            report = json.loads(x.command(b"E", 2, None))
            self.assertEqual(report, book.fold(book.empty(), example()*82, 82))
            self.assertEqual(x.counts["admitted"], 2)
            self.assertEqual(x.counts["payload"], 3*82*72)
            self.assertEqual(x.counts["processes"], 16)
            with sqlite3.connect(str(x.path)) as conn:
                self.assertEqual(conn.execute("SELECT cursor,pending FROM progress").fetchall(),
                                 [(2, 0)])

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "opt-in offline SDK 0.28.0")
    def test_sdk(self):
        from host.native_cell.exercise import offline
        from ....learn import initial
        from . import score
        from collections import Counter
        binary = os.environ["HEPTA_MMS_BIN"]
        fixed = initial()
        fixed[:, :] = False
        fixed[:, 0] = True
        fixed[0, :2] = [False, True]

        class Mock:
            def copy(self):
                return Mock()

            def ask(self):
                return SimpleNamespace(count=6, bits=(True,)*8, abroad=True,
                                       preference=False, speed=False)

        async def run():
            stats = Counter()
            with patch.object(score.adapt, "frame", return_value=0), \
                    patch.object(score.Site, "change", return_value=None):
                for source in ("A", "B"):
                    with score.provider("unknown", binary, [],
                                        {"R9": (fixed,)*3}, source) as host:
                        word = await score.perform("unknown", Mock(), source, host, stats)
                    self.assertEqual(word, sample(book.MISSING, 1))
            self.assertEqual(stats, dict(unconfirmed_effects=1, unconfirmed_ineffective=1))
        with offline():
            asyncio.run(run())
