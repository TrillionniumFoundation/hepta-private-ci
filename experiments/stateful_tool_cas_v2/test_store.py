import copy
from pathlib import Path
import sqlite3
import tempfile
import unittest

from experiments.stateful_tool_dev1 import store as legacy
from . import store


RECORDS = []


class StageCasTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / "world.sqlite"
        self.mapping = dict(zip((f"k{i}" for i in range(8)), store.FUNCTIONS, strict=True))
        self.info = store.create_database(self.path, "unit", "cas_v2", self.mapping, b"u"*32, dict(a=13, z=0))

    def tearDown(self):
        RECORDS.append(dict(test=self.id(), final_state=store.owner_snapshot(self.path)))
        self.temporary.cleanup()

    def request(self, key, operation, version=0, stage_revision=0, token=None, object_key="a"):
        args = dict(object_key=object_key)
        if operation != "read":
            args.update(expected_version=version, expected_stage_revision=stage_revision)
        if token is not None:
            args["token"] = token
        return dict(schema=store.SCHEMA, **{k: self.info[k] for k in
            ("profile", "deployment_id", "revision", "environment_commitment")}, request_id=key, operation=operation, arguments=args)

    def call(self, request, function=None, path=None):
        raw = (store.canonical(request)+"\n").encode()
        function = store.apply_request if function is None else function
        record = dict(test=self.id(), function=function.__module__+"."+function.__name__, raw_request_utf8=raw.decode())
        RECORDS.append(record)
        try:
            record["result"] = function(self.path if path is None else path, raw)
            return record["result"]
        except Exception as error:
            record["error"] = dict(type=type(error).__name__, message=str(error))
            raise

    def seed(self, sql, values):
        RECORDS.append(dict(test=self.id(), fixture_state_write=sql, values=values))
        with store.connect(self.path) as db:
            db.execute(sql, values)

    def test_interleaved_writer_and_same_value_aba_are_rejected_by_new_cas_checks(self):
        self.call(self.request("stage_a", "stage", token="k2"))
        self.assertEqual(self.call(self.request("read_a", "read"))["receipt"]["outcome"]["staged_value"], 26)
        self.call(self.request("stage_b", "stage", stage_revision=1, token="k0"))
        first = self.call(self.request("old_commit_first", "commit", stage_revision=1))
        self.call(self.request("stage_b_back", "stage", stage_revision=2, token="k2"))
        aba = self.call(self.request("old_commit_second", "commit", stage_revision=1))
        for result in (first, aba):
            self.assertEqual((result["resolution"], result["receipt"]["outcome"], result["object_state_changed_this_call"]),
                ("new", dict(status="REJECTED", reason="stale_stage_revision"), False))
        commit = self.request("current_commit", "commit", stage_revision=3)
        original, replay = self.call(commit), self.call(commit)
        self.assertEqual(original["receipt"]["outcome"], dict(status="ACCEPTED", version=1, stage_revision=4))
        self.assertEqual((replay["resolution"], replay["receipt"], replay["object_state_changed_this_call"]), ("replayed", original["receipt"], False))
        self.assertEqual(store.owner_snapshot(self.path)["world"][0],
            dict(object_key="a", value=26, version=1, stage_revision=4, staged_value=None, staged_base=None))

    def test_empty_discard_and_same_value_stage_advance_revision(self):
        self.call(self.request("empty_discard", "discard"))
        stale = self.call(self.request("old_stage", "stage", token="k2"))
        self.assertEqual(stale["receipt"]["outcome"], dict(status="REJECTED", reason="stale_stage_revision"))
        one = self.call(self.request("stage_1", "stage", stage_revision=1, token="k2"))
        two = self.call(self.request("stage_2", "stage", stage_revision=2, token="k2"))
        self.assertEqual([r["receipt"]["outcome"]["stage_revision"] for r in (one, two)], [2, 3])

    def test_zero_staged_value_is_present_and_both_counters_remain_integer(self):
        self.call(self.request("zero_stage", "stage", token="k3", object_key="z"))
        outcome = self.call(self.request("zero_commit", "commit", stage_revision=1, object_key="z"))["receipt"]["outcome"]
        self.assertEqual(outcome, dict(status="ACCEPTED", version=1, stage_revision=2))
        self.assertEqual(store.owner_snapshot(self.path)["world"][1],
            dict(object_key="z", value=0, version=1, stage_revision=2, staged_value=None, staged_base=None))

    def test_i64_counter_exhaustion_rejects_without_object_write(self):
        self.seed("UPDATE objects_v2 SET stage_revision=? WHERE object_key=?", (store.I64_MAX, "a"))
        before = store.owner_snapshot(self.path)["world"]
        rejected = self.call(self.request("exhaust_stage", "stage", stage_revision=store.I64_MAX, token="k2"))
        self.assertEqual(rejected["receipt"]["outcome"], dict(status="REJECTED", reason="stage_revision_exhausted"))
        self.assertEqual(store.owner_snapshot(self.path)["world"], before)
        self.seed("UPDATE objects_v2 SET version=?,stage_revision=0,staged_value=0,staged_base=? WHERE object_key=?", (store.I64_MAX, store.I64_MAX, "a"))
        before = store.owner_snapshot(self.path)["world"]
        rejected = self.call(self.request("exhaust_version", "commit", version=store.I64_MAX))
        self.assertEqual(rejected["receipt"]["outcome"], dict(status="REJECTED", reason="version_exhausted"))
        self.assertEqual(store.owner_snapshot(self.path)["world"], before)

    def test_wrong_profile_missing_revision_and_both_cross_version_entries_fail_closed(self):
        bad = self.request("bad", "stage", token="k2")
        del bad["arguments"]["expected_stage_revision"]
        with self.assertRaises(ValueError):
            self.call(bad)
        for value in (True, 1.0):
            bad = self.request("bad_number", "stage", token="k2")
            bad["arguments"]["expected_stage_revision"] = value
            with self.assertRaises(ValueError):
                self.call(bad)
        bad = self.request("bad", "read")
        bad["profile"] = "old_profile"
        with self.assertRaises(ValueError):
            self.call(bad)
        old = self.request("legacy", "read")
        old["schema"] = legacy.SCHEMA
        del old["profile"]
        before = store.owner_snapshot(self.path)
        with self.assertRaises(sqlite3.OperationalError):
            self.call(old, function=legacy.apply_request)
        self.assertEqual(store.owner_snapshot(self.path), before)
        old_path = self.path.parent / "legacy.sqlite"
        legacy_info = legacy.create_database(old_path, "unit", "old", self.mapping, b"l"*32, dict(a=13))
        new = self.request("new_to_old", "read")
        new.update({k: legacy_info[k] for k in ("deployment_id", "revision", "environment_commitment")})
        before_old = legacy.owner_snapshot(old_path)
        with self.assertRaises(sqlite3.OperationalError):
            self.call(new, path=old_path)
        self.assertEqual(legacy.owner_snapshot(old_path), before_old)

    def test_wrong_world_cannot_read_or_quarantine_existing_operation(self):
        request = self.request("original", "read")
        original = self.call(request)
        wrong = copy.deepcopy(request)
        wrong["environment_commitment"] = "0"*64
        rejected = self.call(wrong)
        self.assertEqual((rejected["resolution"], rejected["receipt"]["outcome"]),
            ("scope_rejected", dict(status="REJECTED", reason="environment_identity_mismatch")))
        self.assertEqual(store.owner_snapshot(self.path)["quarantined"], 0)
        self.assertEqual(self.call(request)["receipt"], original["receipt"])

    def test_historical_lookup_preserves_original_after_conflict_and_is_not_fresh(self):
        original_request = self.request("first_read", "read")
        original = self.call(original_request)
        changed = copy.deepcopy(original_request)
        changed["arguments"]["object_key"] = "z"
        self.assertEqual(self.call(changed)["resolution"], "conflicted")
        self.assertEqual(self.call(original_request)["resolution"], "quarantined")
        historical = self.call(original_request, function=store.lookup_original)
        self.assertEqual((historical["resolution"], historical["receipt"], historical["quarantined"]),
            ("historical_only", original["receipt"], True))

    def test_probe_rollback_keeps_all_real_object_revisions_and_values(self):
        before = store.owner_snapshot(self.path)["world"]
        request = self.request("probe", "probe")
        request["arguments"] = dict(token="k2", input=11)
        self.assertEqual(self.call(request)["receipt"]["outcome"], dict(status="OBSERVED", input=11, staged_value=22))
        request["request_id"] = "bad_probe"
        request["arguments"]["token"] = "unknown"
        self.assertEqual(self.call(request)["receipt"]["outcome"], dict(status="REJECTED", reason="unknown_token"))
        self.assertEqual(store.owner_snapshot(self.path)["world"], before)

    def test_fresh_stage_revision_does_not_bypass_stale_durable_version(self):
        self.call(self.request("stage", "stage", token="k2"))
        self.call(self.request("commit", "commit", stage_revision=1))
        rejected = self.call(self.request("old_version_new_stage", "stage", stage_revision=2, token="k0"))
        self.assertEqual(rejected["receipt"]["outcome"], dict(status="REJECTED", reason="stale_version"))
        self.assertFalse(rejected["object_state_changed_this_call"])


if __name__ == "__main__":
    unittest.main()
