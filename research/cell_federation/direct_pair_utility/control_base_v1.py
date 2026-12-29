"""Shared assertions for the sixteen preregistered direct-pair controls."""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import unittest

from control_support_v1 import (
    Context, b64, host, old, raw_json, wire,
)


class ControlBase(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["HEPTA_DIRECT_PAIR_CONTROL_OUTPUT"]) / self._testMethodName
        self.root.mkdir(mode=0o700)
        self.notes = 0
        self.addCleanup(Context.cleanup_children)
        self.note("case-start", {"case": self.id(), "pid": os.getpid()})

    def note(self, name, value):
        self.notes += 1
        return raw_json(self.root / f"{self.notes:03d}-{name}.json", value)

    def context(self, name="case", **kwargs):
        return Context.create(self.root / name, **kwargs)

    def ready(self, name="case", **kwargs):
        context = self.context(name, **kwargs)
        context.register()
        context.prepare()
        return context

    def deny(self, name, action, exceptions=(wire.Refusal, host.HostFailure)):
        self.note(name + "-request", {"expect": [kind.__name__ for kind in exceptions]})
        try:
            action()
        except exceptions as error:
            self.note(name + "-refusal", {"type": type(error).__name__, "message": str(error)})
            return error
        self.fail(name + ": action unexpectedly accepted")

    def counts(self, context):
        kinds = [kind for _, kind in context.commands()]
        return {"Parent": kinds.count("arm-Parent"), "Candidate": kinds.count("arm-Candidate"),
                "Observer": kinds.count("bridge-observe"), "total": len(kinds)}

    def no_execution(self, context):
        self.assertEqual({key: value for key, value in self.counts(context).items() if key != "total"},
                         {"Parent": 0, "Candidate": 0, "Observer": 0})

    def original(self, context, attempt="attempt-one"):
        saved = context.state()[1][attempt]
        self.assertIsNotNone(saved["original"])
        return saved, wire.decoded(saved["original"], wire.MAX_ORIGINAL)

    def successful(self, context, trial="trial-one", attempt="attempt-one"):
        result = context.owner.execute_once(trial, attempt)
        self.assertTrue(result.current_complete)
        self.assertFalse(result.production_reward_authorized)
        self.assertFalse(result.full_lifecycle_net_utility_established)
        self.assertFalse(result.source_independence_established)
        saved = context.state()[1][attempt]
        self.assertIsNotNone(saved["receipt"])
        report = wire.decoded(saved["report"], wire.MAX_REPORT)
        self.assertTrue(all(report[field] is False for field in wire.FALSE_FLAGS))
        return result, saved, report

    def failed_original(self, context, name="actual-original-failure", trial="trial-one", attempt="attempt-one"):
        self.deny(name, lambda: context.owner.execute_once(trial, attempt))
        saved, envelope = self.original(context, attempt)
        self.assertIsNone(saved["sealed"])
        self.assertIsNone(saved["receipt"])
        self.assertIsNotNone(saved["failure"])
        self.assertEqual(context.owner.readback(trial).committed_units, 0)
        self.assertFalse(context.owner.readback(trial).current_complete)
        postlude = wire.decoded(saved["postlude"], wire.MAX_POSTLUDE)
        self.assertFalse(postlude["phase_complete"])
        return saved, envelope

    def claims(self, context):
        with closing(sqlite3.connect((context.root / "prefix.sqlite").as_uri() + "?mode=ro", uri=True)) as connection:
            return connection.execute("SELECT token,attempt_id FROM prefix_claims_v1 ORDER BY token").fetchall()

    def snapshot(self, context, name):
        tables = {}
        with closing(sqlite3.connect((context.root / "prefix.sqlite").as_uri() + "?mode=ro", uri=True)) as connection:
            for table in ("prefix_trials_v1", "prefix_attempts_v1", "prefix_claims_v1", "direct_execution_v1"):
                tables[table] = [[{"bytes_b64": b64(value)} if type(value) is bytes else value for value in row]
                                 for row in connection.execute("SELECT * FROM " + table + " ORDER BY 1").fetchall()]
        allocation = context.risk.snapshot()
        self.note(name, {"database": tables, "commands": context.commands(),
                         "actual_risk_allocations": [
                             {"trial_id": row.trial_id, "ordinal": row.ordinal, "alpha": old.fraction_wire(row.alpha)}
                             for row in allocation.allocations],
                         "production_reward_authorized": False})

    def altered_native_request(self, context, name, intent, request, change):
        row = wire.decoded(request, wire.MAX_REQUEST)
        change(row)
        modified = wire.canonical(row, wire.MAX_REQUEST)
        raw_json(self.root / (name + "-request.json"), row)
        changed = replace(intent, request_sha256=sha256(modified).hexdigest())
        self.deny(name, lambda: context.owner.prepare_next("trial-one", changed, modified))
        self.assertEqual(context.sql_counts()["prefix_attempts_v1"], 0)
        self.no_execution(context)
