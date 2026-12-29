"""SQLite boundary controls for the fresh shared-owner research namespace."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from fractions import Fraction as F
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import dev_clustered_usefulness as single
import dev_multicontrol_usefulness as multi
import dev_shared_risk_usefulness as shared
from test_dev_multicontrol_usefulness import digest, measurement, terms as multi_terms


def terms(**changes):
    values = asdict(multi_terms())
    values["risk_owner_sha256"] = digest("one-preserved-owner")
    values.update(changes)
    return shared.SharedRiskTerms(**values)


class SharedRiskTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / "owner.sqlite"
        self.owner = shared.SharedRiskOwner.create(self.path, digest("one-preserved-owner"))
        self.first = shared.WorkerRiskView.create(self.root / "first.sqlite", self.owner, digest("first"))
        self.second = shared.WorkerRiskView.create(self.root / "second.sqlite", self.owner, digest("second"))

    def tearDown(self):
        self.first.close()
        self.second.close()
        self.owner.close()
        self.temp.cleanup()

    def append(self, view, trial, index=0):
        cluster, member = digest("cluster" + str(index)), digest("member" + str(index))
        view.commit_cluster(trial, cluster, (member,))
        rows = (measurement(member),)
        return view.complete_cluster(trial, cluster, rows), cluster, rows

    def test_two_views_share_one_budget_and_exact_candidate_identity(self):
        first = self.first.reserve(terms())
        self.assertEqual(self.second.reserve(terms()), first)
        other = self.second.reserve(terms(candidate_system_sha256=digest("other-candidate")))
        self.assertEqual(single.unpair(self.owner.observation(first)["alpha"]), F(1, 40))
        self.assertEqual(single.unpair(self.owner.observation(other)["alpha"]), F(1, 120))
        budget = self.owner.budget_observation()
        self.assertEqual(budget["allocated_candidates"], 2)
        self.assertEqual(single.unpair(budget["allocated_alpha"]), F(1, 30))
        self.assertEqual(budget["bound_views"], 2)

    def test_exposure_is_global_across_views_and_candidates(self):
        first = self.first.reserve(terms())
        _, cluster, rows = self.append(self.first, first)
        second = self.second.reserve(terms(candidate_system_sha256=digest("other-candidate")))
        with self.assertRaisesRegex(ValueError, "CLUSTER_EXPOSED_MEMBER"):
            self.second.commit_cluster(second, digest("new-cluster"), (rows[0].member_sha256,))
        self.assertIsNone(self.second.pending_cluster(second))
        self.assertEqual(self.second.commit_cluster(first, cluster, (rows[0].member_sha256,)), 1)
        self.assertEqual(self.owner.observation(first)["closed_clusters"], 1)

    def test_copied_cache_is_historical_and_replay_reconciles_owner(self):
        trial = self.first.reserve(terms())
        self.first.close()
        shutil.copy2(self.root / "first.sqlite", self.root / "copy.sqlite")
        self.first = shared.WorkerRiskView(self.root / "first.sqlite", self.owner, digest("first"))
        copied = shared.WorkerRiskView(self.root / "copy.sqlite", self.owner, digest("first"))
        try:
            result, cluster, rows = self.append(self.second, trial)
            cached = copied.cached_observation(trial)
            self.assertIs(cached["authoritative"], False)
            self.assertIs(cached["currentness_verified"], False)
            self.assertEqual(cached["historical_observation"]["closed_clusters"], 0)
            self.assertEqual(copied.complete_cluster(trial, cluster, rows), result)
            with self.assertRaisesRegex(ValueError, "CLUSTER_COMPLETION_CONFLICT"):
                copied.complete_cluster(trial, cluster,
                    (measurement(rows[0].member_sha256, candidate=1),))
            self.assertEqual(self.owner.observation(trial), result)
            self.assertEqual(self.owner.budget_observation()["allocated_candidates"], 1)
        finally:
            copied.close()

    def test_real_process_exit_after_owner_commit_does_not_refund_alpha(self):
        code = """
import os,sys
from pathlib import Path
import dev_shared_risk_usefulness as shared
from test_dev_shared_risk_usefulness import digest,terms
root=Path(sys.argv[1])
owner=shared.SharedRiskOwner(root/'owner.sqlite',digest('one-preserved-owner'))
view=shared.WorkerRiskView(root/'first.sqlite',owner,digest('first'))
view._refresh=lambda observation: os._exit(73)
view.reserve(terms())
"""
        result = subprocess.run([sys.executable, "-c", code, str(self.root)],
            env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parent)},
            capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 73, result.stderr)
        self.assertEqual(self.owner.budget_observation()["allocated_candidates"], 1)
        with self.assertRaisesRegex(ValueError, "SHARED_RISK_CACHE_MISS"):
            self.first.cached_observation(self.owner.reserve(terms()))
        trial = self.first.reserve(terms())
        self.assertEqual(self.owner.budget_observation()["allocated_candidates"], 1)
        self.assertEqual(self.first.observation(trial)["closed_clusters"], 0)

    def test_cache_failure_after_evidence_commit_is_explicit_and_recoverable(self):
        trial = self.first.reserve(terms())
        cluster, member = digest("failure-cluster"), digest("failure-member")
        self.first.commit_cluster(trial, cluster, (member,))
        self.first.db.execute("CREATE TRIGGER fail_cache BEFORE UPDATE ON observations "
                              "BEGIN SELECT RAISE(ABORT, 'injected cache failure'); END")
        with self.assertRaises(shared.CacheRefreshError) as caught:
            self.first.complete_cluster(trial, cluster, (measurement(member),))
        self.assertIs(caught.exception.owner_committed, True)
        self.assertEqual(caught.exception.trial_sha256, trial)
        retained = self.owner.observation(trial)
        self.assertEqual(retained["closed_clusters"], 1)
        self.first.db.execute("DROP TRIGGER fail_cache")
        self.assertEqual(self.first.complete_cluster(trial, cluster, (measurement(member),)), retained)
        self.assertEqual(self.owner.budget_observation()["allocated_candidates"], 1)

    def test_failed_owner_transaction_keeps_all_controls_and_pending_intent(self):
        trial = self.first.reserve(terms())
        cluster, member = digest("atomic-cluster"), digest("atomic-member")
        self.first.commit_cluster(trial, cluster, (member,))
        before = self.owner.observation(trial)
        db = self.owner.ledger.db
        db.execute("CREATE TRIGGER fail_owner BEFORE UPDATE OF wealth ON trials "
                   "BEGIN SELECT RAISE(ABORT, 'injected owner failure'); END")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "injected owner failure"):
            self.second.complete_cluster(trial, cluster, (measurement(member),))
        self.assertEqual(self.owner.observation(trial), before)
        self.assertEqual(self.second.pending_cluster(trial),
                         {"cluster_sha256": cluster, "ordinal": 1, "members": [member]})
        db.execute("DROP TRIGGER fail_owner")
        self.assertEqual(self.second.complete_cluster(trial, cluster, (measurement(member),))["closed_clusters"], 1)

    def test_eighteen_reservations_on_six_threads_share_the_global_sequence(self):
        def reserve(index):
            owner = shared.SharedRiskOwner(self.path, digest("one-preserved-owner"))
            view = shared.WorkerRiskView.create(self.root / f"thread-{index}.sqlite", owner,
                                               digest(f"thread-{index}"))
            try:
                trial = view.reserve(terms(candidate_system_sha256=digest(f"candidate-{index}")))
                return owner.observation(trial)
            finally:
                view.close()
                owner.close()
        with ThreadPoolExecutor(max_workers=6) as pool:
            observations = list(pool.map(reserve, range(18)))
        self.assertEqual(sorted(row["ordinal"] for row in observations), list(range(1, 19)))
        self.assertEqual(len({row["trial_sha256"] for row in observations}), 18)
        self.assertEqual(sum((single.unpair(row["alpha"]) for row in observations), F(0)),
                         F(1, 20) * F(18, 19))
        self.assertEqual(self.owner.budget_observation()["allocated_candidates"], 18)

    def test_cold_reopen_missing_files_and_new_cache_do_not_create_new_pool(self):
        trial = self.first.reserve(terms())
        result, _, _ = self.append(self.first, trial)
        self.first.close()
        self.second.close()
        self.owner.close()
        self.owner = shared.SharedRiskOwner(self.path, digest("one-preserved-owner"))
        self.first = shared.WorkerRiskView(self.root / "first.sqlite", self.owner, digest("first"))
        self.second = shared.WorkerRiskView(self.root / "second.sqlite", self.owner, digest("second"))
        self.assertEqual(self.first.observation(trial), result)
        with self.assertRaises(FileNotFoundError):
            shared.SharedRiskOwner(self.root / "missing-owner.sqlite", digest("one-preserved-owner"))
        with self.assertRaises(FileNotFoundError):
            shared.WorkerRiskView(self.root / "missing-cache.sqlite", self.owner, digest("first"))
        replacement = shared.WorkerRiskView.create(self.root / "replacement.sqlite",
                                                  self.owner, digest("replacement"))
        try:
            self.assertEqual(replacement.reserve(terms()), trial)
            self.assertEqual(replacement.observation(trial), result)
            self.assertEqual(self.owner.budget_observation()["allocated_candidates"], 1)
        finally:
            replacement.close()

    def test_wrong_owner_namespace_and_terms_refuse_before_allocation(self):
        with self.assertRaisesRegex(ValueError, "SHARED_RISK_OWNER_MISMATCH"):
            shared.SharedRiskOwner(self.path, digest("different-owner"))
        with self.assertRaisesRegex(ValueError, "SHARED_RISK_OWNER_MISMATCH"):
            self.first.reserve(replace(terms(), risk_owner_sha256=digest("different-owner")))
        with self.assertRaisesRegex(ValueError, "SHARED_RISK_TERMS_REQUIRED"):
            self.first.reserve(multi_terms())
        with self.assertRaisesRegex(ValueError, "SHARED_RISK_CACHE_BINDING"):
            shared.WorkerRiskView(self.root / "first.sqlite", self.owner, digest("wrong-view"))
        old = multi.MultiControlEvidenceLedger.create(self.root / "old.sqlite")
        old.close()
        with self.assertRaisesRegex(ValueError, "CLUSTER_LEDGER_SCHEMA"):
            shared.SharedRiskOwner(self.root / "old.sqlite", digest("one-preserved-owner"))
        with patch.object(shared, "MAX_VIEWS", 2):
            self.owner.bind_view(digest("first"))
            with self.assertRaisesRegex(ValueError, "SHARED_RISK_VIEW_CAP"):
                self.owner.bind_view(digest("too-many"))
        self.assertEqual(self.owner.budget_observation()["allocated_candidates"], 0)

    def test_cache_eviction_never_erases_authoritative_trial_history(self):
        with patch.object(shared, "MAX_CACHED_TRIALS", 2):
            trials = [self.first.reserve(terms(candidate_system_sha256=digest(f"evict-{i}")))
                      for i in range(3)]
            self.assertEqual(self.first.db.execute("SELECT count(*) FROM observations").fetchone()[0], 2)
            with self.assertRaisesRegex(ValueError, "SHARED_RISK_CACHE_MISS"):
                self.first.cached_observation(trials[0])
            self.assertEqual(self.first.reserve(terms(candidate_system_sha256=digest("evict-0"))), trials[0])
            self.assertEqual(self.first.observation(trials[0])["ordinal"], 1)
            self.assertEqual(self.owner.budget_observation()["allocated_candidates"], 3)

    def test_crossing_retains_all_external_authority_refusals(self):
        trial = self.first.reserve(terms())
        for index in range(80):
            result, _, _ = self.append(self.first if index % 2 else self.second, trial, index)
            if result["conditional_status"] != "open":
                break
        self.assertEqual(result["conditional_status"], "crossed")
        for key in ("sampling_authenticity_verified", "complete_cost_authenticity_verified",
                    "control_authenticity_verified", "remote_rollback_resistance",
                    "sybil_independence_verified", "independent_risk_owner_authenticated",
                    "evaluation_permission_issued", "useful_work_authorized",
                    "adoption_authorized", "settlement_authorized"):
            self.assertIs(result[key], False)


if __name__ == "__main__":
    unittest.main()
