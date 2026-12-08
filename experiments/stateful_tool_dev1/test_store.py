"""Public engineering fixtures; preserve every attempted API call in the receipt."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

from . import store


CALLS, FIXTURES = [], []


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "public-fixture.sqlite"
        self.info = store.create_database(self.path, "public_fixture", "rev_a",
            dict(zip((f"k{i}" for i in range(8)), store.FUNCTIONS, strict=True)), bytes(32), {"a": 13, "b": 17})
        self.initial = store.owner_snapshot(self.path)
        FIXTURES.append(dict(test=self.id(), public_info=self.info, initial=self.initial))

    def tearDown(self):
        try:
            FIXTURES[-1]["final"] = store.owner_snapshot(self.path)
        except Exception as error:
            FIXTURES[-1]["final_read_error"] = dict(type=type(error).__name__, message=str(error))
        self.temp.cleanup()

    def raw(self, request_id, operation, **arguments):
        return store.canonical(dict(schema=store.SCHEMA, request_id=request_id,
            deployment_id=self.info["deployment_id"], revision=self.info["revision"],
            environment_commitment=self.info["environment_commitment"], operation=operation, arguments=arguments)).encode()

    def call(self, raw, path=None):
        record = dict(test=self.id(), raw_hex=raw.hex(), sha256=hashlib.sha256(raw).hexdigest())
        CALLS.append(record)
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            record["response"] = store.apply_request(path or self.path, raw)
            return record["response"]
        except Exception as error:
            record["error"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            record["wall_ns"] = time.perf_counter_ns()-wall
            record["cpu_ns"] = time.process_time_ns()-cpu

    def test_rejects_ambiguous_inputs_before_mutation(self):
        raw = self.raw("invalid", "stage", object_key="a", token="k2", expected_version=False)
        duplicate = self.raw("duplicate", "read", object_key="a").replace(b'{', b'{"schema":"duplicate",', 1)
        for payload in (raw, duplicate, b"\xff"):
            with self.assertRaises((ValueError, UnicodeError)):
                self.call(payload)
        self.assertEqual(store.owner_snapshot(self.path), self.initial)

    def test_staging_is_durable_and_separate_from_commit(self):
        self.call(self.raw("stage", "stage", object_key="a", token="k2", expected_version=0))
        read = self.call(self.raw("read_staged", "read", object_key="a"))["receipt"]["outcome"]
        self.assertEqual(read, dict(status="OBSERVED", value=13, version=0, staged_value=26, staged_base=0))
        self.call(self.raw("commit", "commit", object_key="a", expected_version=0))
        read = self.call(self.raw("read_durable", "read", object_key="a"))["receipt"]["outcome"]
        self.assertEqual(read, dict(status="OBSERVED", value=26, version=1, staged_value=None, staged_base=None))
        self.assertEqual(store.owner_snapshot(self.path)["world"][1], self.initial["world"][1])

    def test_stale_commit_and_replay_do_not_repeat_effects(self):
        self.call(self.raw("stage", "stage", object_key="a", token="k2", expected_version=0))
        stale = self.call(self.raw("stale", "commit", object_key="a", expected_version=1))
        self.assertEqual(stale["receipt"]["outcome"], dict(status="REJECTED", reason="stale_version"))
        commit = self.raw("commit", "commit", object_key="a", expected_version=0)
        first, repeated = self.call(commit), self.call(commit)
        self.assertEqual(first["receipt"], repeated["receipt"])
        self.assertEqual((first["resolution"], repeated["resolution"], repeated["task_world_changed_this_call"]), ("new", "replayed", False))
        snapshot = store.owner_snapshot(self.path)
        self.assertEqual((snapshot["world"][0]["value"], snapshot["world"][0]["version"], snapshot["requests"], snapshot["exposures"]), (26, 1, 3, 4))

    def test_conflicting_key_is_quarantined_without_erasing_history(self):
        self.call(self.raw("stage", "stage", object_key="a", token="k2", expected_version=0))
        original = self.raw("commit", "commit", object_key="a", expected_version=0)
        accepted = self.call(original)
        conflict = self.call(self.raw("commit", "commit", object_key="a", expected_version=1))
        replay = self.call(original)
        self.assertEqual((conflict["resolution"], replay["resolution"]), ("conflicted", "quarantined"))
        with store.connect(self.path, "ro") as db:
            stored = json.loads(db.execute("SELECT receipt FROM requests WHERE request_id='commit'").fetchone()[0])
        self.assertEqual(stored, accepted["receipt"])
        snapshot = store.owner_snapshot(self.path)
        self.assertEqual((snapshot["world"][0]["value"], snapshot["requests"], snapshot["exposures"], snapshot["quarantined"]), (26, 2, 4, 1))

    def test_probe_rolls_back_and_environment_identity_is_required(self):
        response = self.call(self.raw("probe", "probe", token="k2", input=11))
        self.assertEqual(response["receipt"]["outcome"], dict(status="OBSERVED", input=11, staged_value=22))
        self.call(self.raw("bad_token", "probe", token="missing", input=11))
        for field, value in (("revision", "rev_other"), ("environment_commitment", "0"*64)):
            request = json.loads(self.raw("wrong_" + field, "read", object_key="a"))
            request[field] = value
            response = self.call(store.canonical(request).encode())
            self.assertEqual(response["receipt"]["outcome"], dict(status="REJECTED", reason="environment_identity_mismatch"))
        self.assertEqual(store.owner_snapshot(self.path)["world"], self.initial["world"])

    def test_tampered_config_and_missing_database_fail_closed(self):
        missing = self.path.with_name("absent.sqlite")
        with self.assertRaises(Exception):
            self.call(self.raw("missing", "read", object_key="a"), missing)
        self.assertFalse(missing.exists())
        with store.connect(self.path) as db:
            hidden, _ = store.config(db)
            hidden["mapping"]["k0"], hidden["mapping"]["k1"] = hidden["mapping"]["k1"], hidden["mapping"]["k0"]
            db.execute("UPDATE metadata SET value=? WHERE key='config'", (store.canonical(hidden),))
        with self.assertRaisesRegex(ValueError, "commitment changed"):
            self.call(self.raw("tampered", "read", object_key="a"))

    def test_stage_ack_projection_excludes_private_state(self):
        response = self.call(self.raw("stage", "stage", object_key="a", token="k2", expected_version=0))
        self.assertNotEqual(response["receipt"]["before_world_sha256"], response["receipt"]["after_world_sha256"])
        self.assertEqual(store.policy_view(response), dict(schema="hepta.sqlite-tool-policy-observation.v1",
            request_id="stage", deployment_id="public_fixture", revision="rev_a",
            environment_commitment=self.info["environment_commitment"], resolution="new",
            outcome=dict(status="ACCEPTED", version=0), origin="content-bound-external-unanchored"))


if __name__ == "__main__":
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    loader = unittest.defaultTestLoader
    suite = loader.loadTestsFromNames(sys.argv[2:], StoreTests) if len(sys.argv) > 2 else loader.loadTestsFromTestCase(StoreTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    receipt = dict(schema="hepta.sqlite-tool-public-unit-fixture.v1", successful=result.wasSuccessful(),
        tests_run=result.testsRun, failures=[(str(test), text) for test, text in result.failures],
        errors=[(str(test), text) for test, text in result.errors], calls=CALLS, fixtures=FIXTURES,
        actual_api_attempts=len(CALLS), candidate_executions=0, model_forwards=0, independent_science_n=0,
        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob("*.py")},
        cpu_ns=time.process_time_ns()-cpu, wall_ns=time.perf_counter_ns()-wall)
    with Path(sys.argv[1]).open("x") as stream:
        stream.write(store.canonical(receipt) + "\n")
    sys.exit(0 if result.wasSuccessful() else 1)
