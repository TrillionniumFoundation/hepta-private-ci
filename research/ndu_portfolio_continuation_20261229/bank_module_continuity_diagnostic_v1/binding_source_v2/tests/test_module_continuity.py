"""Real module-name guard and original Meter/Work failures; no model or owner call."""
import base64
from contextlib import contextmanager
import json
from pathlib import Path
import sys
from time import monotonic_ns
import types
import unittest

from real_is_output_bank_optimized_v2.common import Meter
from real_is_output_bank_optimized_v2.continuity import (
    NEW_MODULES, assert_continuity, loaded_names)
from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop

DEADLINE_NS = monotonic_ns() + 15000000000
ENTRY = 98304
INSPECT = 65536
ENCODE = 4 << 20
RECORD_PREFIX = ENTRY + INSPECT + ENCODE


class ModuleContinuityTests(unittest.TestCase):
    def meter(self, limit=100000000):
        trace = {}
        work = Work(limit, DEADLINE_NS)
        meter = Meter(work, trace, ("ordinary-module-difference-only",))
        self.assertEqual(work.units, ENTRY)
        return meter

    @contextmanager
    def installed(self, suffix, count=1, file_field=False):
        names = tuple("_hepta_module_guard_unit_" + suffix + "_" + str(i)
                      for i in range(count))
        self.assertLessEqual(count, 65)
        self.assertTrue(all(name not in sys.modules for name in names))
        try:
            for name in names:
                module = types.ModuleType(name)
                if file_field:
                    module.__file__ = str(Path(__file__).resolve(strict=True))
                sys.modules[name] = module
            yield names
        finally:
            for name in names:
                sys.modules.pop(name, None)

    def rejected(self, snapshot, meter):
        try:
            assert_continuity(snapshot, allow_new=True, meter=meter)
        except ValueError as error:
            self.assertEqual(error.args, ("UNDECLARED_NEW_OR_REMOVED_MODULE",))
            self.assertIs(meter.trace["primary"], error)
            self.assertIsNotNone(meter.trace["primary_traceback"])
            return error
        self.fail("original closed guard unexpectedly admitted the changed names")

    def emit(self, name, meter):
        t = meter.trace
        event = t.get("module_continuity_diagnostic")
        original = t["originals"][0]["raw"] if t["originals"] else None
        encoded = original if original is not None else t.get("pending_encoded")
        self.assertTrue(encoded is None or type(encoded) is bytes and len(encoded) <= 65536)
        meta = dict(case=name, work=meter.work.snapshot(),
            primary=(None if t["primary"] is None else
                     dict(type=type(t["primary"]).__name__, message=str(t["primary"]))),
            operations=[{k: row[k] for k in ("kind", "reserved_units", "returned")}
                        for row in t["operations"]],
            event=(None if event is None else
                   dict(retention_attempted=event["retention_attempted"],
                        retention_returned=event["retention_returned"],
                        failure_type=(None if event["failure"] is None else
                                      type(event["failure"]).__name__))),
            raw_state=("retained_original" if original is not None else
                       "encoded_pending" if encoded is not None else "none"),
            secondary_types=[type(row[0]).__name__ for row in t["secondary"]],
            library_unchanged=meter.work._before() == t["library_before"])
        self.assertTrue(meta["library_unchanged"])
        self.assertLessEqual(len(json.dumps(meta, sort_keys=True)), 8192)
        meta["diagnostic_raw_base64"] = (None if encoded is None else
                                        base64.b64encode(encoded).decode("ascii"))
        text = json.dumps(meta, sort_keys=True)
        self.assertLessEqual(len(text.encode("ascii")), 98304)
        print("MODULE_GUARD_UNIT " + text, flush=True)

    def complete(self, meter):
        event = meter.trace["module_continuity_diagnostic"]
        self.assertTrue(event["retention_returned"])
        self.assertEqual(len(meter.trace["originals"]), 1)
        raw = meter.trace["originals"][0]["raw"]
        self.assertEqual(json.loads(raw), event["document"])
        self.assertEqual(meter.work.units, RECORD_PREFIX + len(raw))
        self.assertEqual(meter.work.calls, 4)
        self.assertEqual(meter.work.attempted_units, meter.work.units)
        return event["document"]

    def test_01_unchanged_name_set_keeps_guard_and_work(self):
        meter = self.meter()
        snapshot = dict(loaded_names=loaded_names(), files={})
        self.assertEqual(assert_continuity(snapshot, meter=meter),
                         snapshot["loaded_names"])
        self.assertEqual(NEW_MODULES, frozenset(("natural_text_frozen_hcsn",
            "natural_text_frozen_hcsn.config", "natural_text_frozen_hcsn.model")))
        self.assertNotIn("module_continuity_diagnostic", meter.trace)
        self.assertEqual((meter.work.units, meter.work.calls), (ENTRY, 1))
        self.emit("unchanged", meter)

    def test_02_added_real_module_retains_name_path_and_first_error(self):
        meter = self.meter()
        snapshot = dict(loaded_names=loaded_names(), files={})
        with self.installed("added", file_field=True) as names:
            self.rejected(snapshot, meter)
            doc = self.complete(meter)
            self.assertEqual((doc["added_count"], doc["removed_count"]), (1, 0))
            self.assertTrue(doc["names_complete"])
            self.assertEqual(doc["name_rows"][0]["name"], names[0])
            file = doc["name_rows"][0]["file"]
            self.assertEqual(file["status"], "observed")
            self.assertTrue(file["regular"])
            self.assertFalse(file["symlink"])
            self.assertEqual(file["path"], str(Path(__file__).resolve(strict=True)))
        self.emit("added", meter)

    def test_03_removed_name_preserves_unknown_old_metadata(self):
        meter = self.meter()
        with self.installed("removed") as names:
            snapshot = dict(loaded_names=loaded_names(), files={})
            del sys.modules[names[0]]
            self.rejected(snapshot, meter)
            doc = self.complete(meter)
            self.assertEqual((doc["added_count"], doc["removed_count"]), (0, 1))
            self.assertTrue(doc["names_complete"])
            self.assertEqual(doc["name_rows"][0]["name"], names[0])
            file = doc["name_rows"][0]["file"]
            self.assertEqual(file["status"], "prior_path_and_version_not_recorded")
            self.assertIsNone(file["path"])
            self.assertIsNone(file["version"])
        self.emit("removed", meter)

    def test_04_sixty_five_differences_keep_counts_not_truncated_success(self):
        meter = self.meter()
        snapshot = dict(loaded_names=loaded_names(), files={})
        with self.installed("cap", 65):
            self.rejected(snapshot, meter)
            doc = self.complete(meter)
            self.assertEqual((doc["added_count"], doc["removed_count"]), (65, 0))
            self.assertEqual(doc["status"], "difference_row_cap_exceeded")
            self.assertFalse(doc["names_complete"])
            self.assertEqual(doc["name_rows"], [])
        self.emit("row_cap", meter)

    def test_05_inspection_exhaustion_keeps_original_guard_error(self):
        meter = self.meter(ENTRY)
        snapshot = dict(loaded_names=loaded_names(), files={})
        with self.installed("inspection"):
            primary = self.rejected(snapshot, meter)
        event = meter.trace["module_continuity_diagnostic"]
        self.assertIsInstance(event["failure"], BudgetStop)
        self.assertFalse(event["retention_attempted"])
        self.assertFalse(event["retention_returned"])
        self.assertIs(meter.trace["primary"], primary)
        self.assertIs(meter.trace["secondary"][0][0], event["failure"])
        self.assertEqual((meter.work.units, meter.work.attempted_units, meter.work.calls),
                         (ENTRY, ENTRY + INSPECT, 2))
        self.assertEqual(meter.trace["originals"], [])
        self.emit("inspection_budget", meter)

    def test_06_record_exhaustion_retains_real_encoded_pending_prefix(self):
        meter = self.meter(RECORD_PREFIX)
        snapshot = dict(loaded_names=loaded_names(), files={})
        with self.installed("record"):
            primary = self.rejected(snapshot, meter)
        trace, event = meter.trace, meter.trace["module_continuity_diagnostic"]
        self.assertIsInstance(event["failure"], BudgetStop)
        self.assertTrue(event["retention_attempted"])
        self.assertFalse(event["retention_returned"])
        self.assertIs(trace["primary"], primary)
        self.assertIs(trace["secondary"][0][0], event["failure"])
        raw = trace["pending_encoded"]
        self.assertIs(trace["pending_original"]["raw"], raw)
        self.assertEqual(json.loads(raw), event["document"])
        self.assertTrue(event["document"]["names_complete"])
        self.assertEqual(trace["originals"], [])
        self.assertEqual((meter.work.units, meter.work.attempted_units, meter.work.calls),
                         (RECORD_PREFIX, RECORD_PREFIX + len(raw), 4))
        self.assertEqual(meter.work.deadline_ns, DEADLINE_NS)
        self.emit("record_budget", meter)
