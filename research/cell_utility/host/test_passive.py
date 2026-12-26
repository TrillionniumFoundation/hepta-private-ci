"""Concurrent fixed observations, negative controls, and transactional recovery."""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from host import Controller, SHADOW
from host.benchmark_batch import HERE, PROTOCOL
from host.passive import Evidence, Passive, commitment, request
from host.test_controller import ACT, USER
from prefix import ACTIONS, Prefix, root
import stream_owner as stream


def register(registry, token, index, source, *, action=ACT, success=True):
    item = request("airline", source, root(["group", index]), 0, token)
    digest = commitment("airline", (USER, action), success=success)
    registry[item.source_id, item.unit] = Evidence(
        item.source_id, item.unit, digest, root("policy"), platform_suggested=False,
        model_selected=False, model_acted=False, model_stopped=False, model_scored=False,
        model_chose_to_keep=False)
    return item


class PassiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "private.db"
        self.now, self.registry = 10, {}
        self.host = Passive(self.path, "airline", self.proof, create=True, clock=lambda: self.now)
        self.addCleanup(self.host.close)
        self.store = self.host._local._store
        self.a, self.b = root("a"), root("b")
        self.ta = self.host.grant(self.a, until=40, approved=True)
        self.tb = self.host.grant(self.b, until=60, approved=True)
        self.items = (register(self.registry, self.ta, 0, self.a),
                      register(self.registry, self.tb, 1, self.b))
        self.key = self.items[0].source_id, self.items[0].unit

    def proof(self, source, unit):
        return self.registry.get((source, unit))

    def ready(self, items=None):
        batch = self.host.begin(items or self.items)
        for i in range(len(items or self.items)):
            batch.collect(i, [USER, ACT], success=True)
        return batch

    def inventory(self):
        return (self.store.db.execute("SELECT count(*) FROM seen").fetchone()[0],
                int(self.store._read()[2][:, 64, 64].sum()))

    def test_refuses_wrong_source_domain_use_and_prior_host(self):
        with closing(Controller(self.path, "airline", clock=lambda: self.now)) as legacy:
            with self.assertRaisesRegex(sqlite3.IntegrityError, "passive purpose"):
                legacy.grant(self.a, SHADOW, until=80, approved=True)
            other = legacy.start(self.a, root("bypass"), 0, learn=self.ta)
            other.push(USER)
            other.push(ACT)
            with self.assertRaisesRegex(sqlite3.OperationalError, "host_batch_connection"):
                other.finish(success=True)
            self.assertEqual(self.inventory(), (0, 0))
        for wrong in (replace(self.items[0], source_id=self.items[1].source_id),
                      replace(self.items[0], domain="retail"), replace(self.items[0], _token=self.tb)):
            with self.assertRaises((ValueError, PermissionError)):
                self.host.begin((wrong,))
        old_path = self.path.with_name("old")
        with closing(Controller(old_path, "airline", create=True, clock=lambda: 10)) as old:
            old.grant(self.a, SHADOW, until=80, approved=True)
        with self.assertRaisesRegex(ValueError, "passive database"):
            Passive(old_path, "airline", self.proof, clock=lambda: 10)

    def test_explicit_exclusions_and_withdrawn_policy(self):
        clean = self.registry[self.key]
        for field in ("platform_suggested", "model_selected", "model_acted", "model_stopped",
                      "model_scored", "model_chose_to_keep"):
            for value in (True, None, 0):
                self.registry[self.key] = replace(clean, **{field:value})
                with self.assertRaises(ValueError):
                    self.host.begin(self.items)
        self.registry[self.key] = clean
        batch = self.ready()
        self.registry.pop(self.key)
        with self.assertRaisesRegex(ValueError, "eligibility"):
            batch.commit()
        self.assertEqual(self.inventory(), (0, 0))

    def test_revoke_before_iterator_and_during_collection(self):
        batch = self.host.begin(self.items)
        class Sentinel:
            def __iter__(self):
                raise AssertionError("unauthorized read")
        self.host.withdraw(self.a)
        with self.assertRaises(PermissionError):
            batch.collect(0, Sentinel(), success=True)
        def stream_then_revoke():
            yield USER
            self.host.withdraw(self.b)
            yield ACT
        with self.assertRaisesRegex(ValueError, "stale"):
            batch.collect(1, stream_then_revoke(), success=True)
        another = self.host.begin((self.items[1],))
        with self.assertRaises(PermissionError):
            another.collect(0, stream_then_revoke(), success=True)
        self.assertEqual(self.inventory(), (0, 0))

    def test_expiry_and_clock_rollback_across_workers(self):
        batch = self.host.begin(self.items)
        self.now = 20
        for i in range(2):
            batch.collect(i, (USER, ACT), success=True)
        self.now = 15
        with self.assertRaisesRegex(ValueError, "backwards"):
            batch.commit()
        self.now = 40
        with self.assertRaises(PermissionError):
            batch.commit()
        self.assertEqual(self.inventory(), (0, 0))

    def test_post_write_expiry_or_policy_change_rolls_back_all(self):
        original = self.store._replace
        for change in ("policy", "expiry"):
            batch = self.ready()
            def expire(*args):
                original(*args)
                if change == "policy":
                    self.registry[self.key] = replace(self.registry[self.key], policy_root=root("new"))
                else:
                    self.now = 40
            with patch.object(self.store, "_replace", expire), self.assertRaises(
                    (ValueError, PermissionError)):
                batch.commit()
            self.assertEqual(self.inventory(), (0, 0))

    def test_incomplete_batch_and_changed_input(self):
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.host.begin((self.items[0], self.items[0]))
        batch = self.host.begin(self.items)
        batch.collect(0, (USER, ACT), success=True)
        with self.assertRaisesRegex(ValueError, "fixed episode"):
            batch.collect(1, (USER, ACT), success=False)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            batch.commit()
        self.assertEqual(self.inventory(), (0, 0))

    def test_stale_new_data_and_exact_replay_have_different_paths(self):
        first, concurrent = self.ready(), self.ready()
        third = register(self.registry, self.ta, 3, self.a)
        stale = self.ready((self.items[0], third))
        self.assertEqual(first.commit(), ("learned", "learned"))
        version = self.store._read()[-1]
        self.assertEqual(concurrent.commit(), ("duplicate", "duplicate"))
        self.assertEqual(first.commit(), ("duplicate", "duplicate"))
        with self.assertRaisesRegex(ValueError, "stale"):
            stale.commit()
        self.assertEqual(version, self.store._read()[-1])
        self.assertEqual(self.inventory(), (2, 2))
        late = self.ready((third,))
        self.host.withdraw(self.b)
        with self.assertRaisesRegex(ValueError, "stale"):
            late.commit()
        self.assertEqual(self.inventory(), (2, 1))

    def test_fresh_and_conflicting_prior_must_not_partially_apply(self):
        self.ready().commit()
        late = register(self.registry, self.ta, 3, self.a)
        changed = register(self.registry, self.ta, 0, self.a, success=False)
        batch = self.host.begin((late, changed))
        batch.collect(0, (USER, ACT), success=True)
        batch.collect(1, (USER, ACT), success=False)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            batch.commit()
        self.assertEqual(self.inventory(), (2, 2))

    def test_dishonest_independence_claim_changes_counterfactual_trajectory(self):
        # A policy changes its next action when a model already predicts this tool.
        # The same pre-update model produced both observations in the submitted batch.
        self.ready().commit()
        _, first = stream.accumulate("airline", (USER, ACT, dict(kind="end", seq=2, success=True)))
        prompt = Prefix()
        prompt.observe_user("flight status")
        x = np.array((*prompt.before("user"), 1))
        chosen = ACTIONS["airline"][np.argmax(np.asarray(stream.heads(first)["after_user"]) @ x)]
        self.assertEqual(chosen, ACT["action"])
        second_action = dict(ACT, action="reply" if chosen == ACT["action"] else ACT["action"])
        _, revised = stream.accumulate("airline",
                                      (USER, second_action, dict(kind="end", seq=2, success=True)))
        batched = self.store._read()[2]
        self.assertTrue(np.array_equal(batched, first + first))
        self.assertNotEqual(stream.heads(batched), stream.heads(first + revised))
        # A reward filter conditioned on that prediction could also drop the second item.
        self.assertNotEqual(stream.heads(batched), stream.heads(first))

    def test_process_crash_mid_batch_and_after_commit(self):
        program = """
import json, sys, os
from host.passive import Passive
from host.test_passive import register, USER, ACT
from prefix import root
path, ta, tb, phase = json.load(sys.stdin)
registry = {}
items = (register(registry, ta, 0, root("a")), register(registry, tb, 1, root("b")))
host = Passive(path, "airline", lambda s, u: registry[s,u], clock=lambda:10)
batch = host.begin(items)
for i in range(2):
    batch.collect(i, (USER, ACT), success=True)
if phase == 1:
    host._local._store._replace = lambda *args: os._exit(91)
batch.commit()
os._exit(92)
"""
        for phase in (1, 2):
            result = subprocess.run([sys.executable, "-B", "-c", program], cwd=HERE.parent,
                                    input=json.dumps([str(self.path), self.ta, self.tb, phase]),
                                    text=True, timeout=30)
            self.assertEqual(result.returncode, phase + 90)
            self.assertEqual(self.inventory(), (0, 0) if phase == 1 else (2, 2))
        self.assertEqual(self.ready().commit(), ("duplicate", "duplicate"))

    def test_recorded_four_producer_runs(self):
        report = json.loads((HERE / "batch_results.json").read_bytes())
        prior = json.loads((HERE / "inbox_results.json").read_bytes())
        self.assertEqual(report["protocol"], PROTOCOL)
        for name, expected in report["sources"].items():
            self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(), expected)
        for domain, data in report["domains"].items():
            self.assertEqual(len(data["runs"]), 6)
            self.assertEqual(len({r["after_withdrawal"] for r in data["runs"]}), 1)
            for run in data["runs"]:
                self.assertEqual(run["final_model"], prior["domains"][domain]["runs"][0]["model"])
                self.assertEqual(run["initial_processed"] + sum(run["retries"].values()), 64)
                if run["mode"] == "passive":
                    self.assertEqual(run["initial_processed"], 64)
                    self.assertEqual(run["replayed_bytes"], 0)
                    self.assertLessEqual(run["version_increments"], 16)
