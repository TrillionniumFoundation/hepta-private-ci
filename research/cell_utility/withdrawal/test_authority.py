from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, replace
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier
import unittest

from prefix import root

from .authority import Answer, Host, MAX_NS, Plan, Refused, Service


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "service"
        self.node = Path(temp.name) / "node"
        row = (Answer("joint", 2, 3), Answer("claude", 1, 4), Answer("gpt", 1, 5), None)
        self.plan = Plan("toy", "probe", ("e0", "e1"), (row, row))
        self.now = 100
        self.service = Service(self.db, self.plan, initialize=True, clock=lambda: self.now)
        self.addCleanup(self.service.close)
        self.view = self.service.view()
        self.host = self.open_host(True)
        self.addCleanup(self.host.close)

    def open_host(self, create=False):
        return Host(self.node, 3, self.view.issuer, self.view.plan,
                    initialize=create, clock=lambda: self.now)

    def reopen(self):
        return Service(self.db, self.plan, expected=self.view.issuer, clock=lambda: self.now)

    def test_current_commit_replay_staleness_and_inheritance(self):
        self.assertEqual(self.service.commit(3, 1, self.view), self.plan.table[0][0])
        withdrawn = self.service.update(self.view, "claude")
        with self.assertRaises(Refused):
            self.service.update(self.view, "advance")
        current = self.service.update(withdrawn, "advance")
        expected = self.plan.table[1][2]
        self.assertEqual((current.generation, current.commitment), (1, root(asdict(expected))))
        with closing(self.reopen()) as svc:
            self.assertEqual(svc.view(), current)
            for nonce, stale in ((1, current), (2, self.view), (2, withdrawn),
                                 (2, replace(current, commitment=self.view.commitment))):
                with self.assertRaises(Refused):
                    svc.commit(3, nonce, stale)
            empty = svc.update(current, "gpt")
            with self.assertRaises(Refused):
                svc.commit(3, 2, empty)
            with self.assertRaises(Refused):
                svc.issue(3, 5, empty, self.host.session)

    def test_no_answer_in_view_and_lease_output_checked(self):
        self.assertFalse(hasattr(self.view, "answer"))
        lease = self.service.issue(3, 10, self.view, self.host.session)
        with self.assertRaisesRegex(Refused, "invalid lease"):
            self.host.install(replace(lease, answer=self.plan.table[1][2]))
        with self.assertRaisesRegex(Refused, "no lease"):
            self.host.use(1)

    def test_competing_connections_commit_once(self):
        gate = Barrier(4)

        def contender(_):
            with closing(self.reopen()) as svc:
                gate.wait(timeout=5)
                try:
                    svc.commit(3, 14, self.view)
                except Refused:
                    return False
                return True

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(contender, range(4))), 1)

    def test_write_failure_has_no_admission(self):
        self.service.db.execute("""CREATE TEMP TRIGGER interrupt BEFORE INSERT ON admissions
                                BEGIN SELECT RAISE(ABORT,'injected'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.commit(3, 1, self.view)
        with closing(self.reopen()) as other:
            self.assertEqual(other.commit(3, 1, self.view), self.plan.table[0][0])

    def test_authority_loss_never_creates_fresh_state(self):
        with self.assertRaises(sqlite3.OperationalError):
            Service(self.db.with_suffix(".missing"), self.plan, expected=self.view.issuer)
        with self.assertRaises(Refused):
            Service(self.db, self.plan, expected="other")
        with self.assertRaises(FileExistsError):
            Service(self.db, self.plan, initialize=True)
        with self.assertRaises(Refused):
            Service(self.db, replace(self.plan, probe="other"), expected=self.view.issuer)

    def test_lease_boundary_and_wrong_node(self):
        lease = self.service.issue(3, 10, self.view, self.host.session)
        for invalid in (0, -1, True, MAX_NS + 1):
            with self.assertRaises(Refused):
                self.service.issue(3, invalid, self.view, self.host.session)
        with self.assertRaises(Refused):
            self.host.install(replace(lease, node=4))
        self.host.install(lease)
        self.now = 109
        self.assertEqual(self.host.use(1), (self.plan.table[0][0], self.now))
        with self.assertRaisesRegex(Refused, "replay"):
            self.host.use(1)
        self.now = 110
        with self.assertRaisesRegex(Refused, "expired"):
            self.host.use(2)

    def test_late_expiry_burns_nonce(self):
        lease = self.service.issue(3, 10, self.view, self.host.session)
        self.host.install(lease)
        self.host.clock = iter((109, 110)).__next__
        with self.assertRaisesRegex(Refused, "expired after reservation"):
            self.host.use(1)
        self.now = 120
        self.host.clock = lambda: self.now
        self.host.install(self.service.issue(3, 10, self.view, self.host.session))
        with self.assertRaisesRegex(Refused, "replay"):
            self.host.use(1)

    def test_known_withdrawal_stale_grants_and_clock_regression(self):
        self.host.install(self.service.issue(3, 10, self.view, self.host.session))
        delayed = self.service.issue(3, 10, self.view, self.host.session)
        current = self.service.update(self.view, "claude")
        self.host.observe(current)
        with self.assertRaises(Refused):
            self.host.observe(self.view)
        with self.assertRaises(Refused):
            self.host.install(delayed)
        with self.assertRaises(Refused):
            self.host.use(1)
        self.host.install(self.service.issue(3, 10, current, self.host.session))
        self.now -= 1
        with self.assertRaisesRegex(Refused, "clock"):
            self.host.use(1)
        self.now += 2
        with self.assertRaisesRegex(Refused, "no lease"):
            self.host.use(1)

    def test_delayed_pre_restart_lease_cannot_be_installed(self):
        delayed = self.service.issue(3, 10, self.view, self.host.session)
        self.host.close()
        with closing(self.open_host()) as fresh:
            with self.assertRaisesRegex(Refused, "wrong lease"):
                fresh.install(delayed)

    def test_replacement_fences_old_process_without_waiting_for_shutdown(self):
        first = self.service.issue(3, 10, self.view, self.host.session)
        self.host.install(first)
        with self.assertRaisesRegex(Refused, "host identity"):
            Host(self.node, 4, self.view.issuer, self.view.plan)
        self.assertEqual(self.host.use(1)[0], first.answer)
        with closing(self.open_host()) as other:
            with self.assertRaisesRegex(Refused, "retired host"):
                self.host.use(2)
            with self.assertRaisesRegex(Refused, "retired host"):
                self.host.install(self.service.issue(3, 10, self.view, self.host.session))
            with self.assertRaisesRegex(Refused, "no lease"):
                other.use(2)

    def test_no_retroactive_grant_or_epoch_rollback(self):
        first = self.service.update(self.view, "advance")
        current = self.service.update(first, "gpt")
        with self.assertRaisesRegex(Refused, "unregistered epoch"):
            self.service.update(current, "advance")
        with self.assertRaisesRegex(Refused, "already withdrawn"):
            self.service.update(current, "gpt")
        for view in (self.view, first):
            with self.assertRaisesRegex(Refused, "stale or empty"):
                self.service.issue(3, 10, view, self.host.session)
        self.assertEqual(self.service.commit(3, 1, current), self.plan.table[1][1])

    def test_process_reopen_requires_new_lease_and_retains_spent_ids(self):
        lease = self.service.issue(3, 10, self.view, self.host.session)
        self.host.install(lease)
        self.host.use(1)
        self.host.close()
        with closing(self.open_host()) as other:
            with self.assertRaises(Refused):
                other.use(2)
            with self.assertRaises(Refused):
                other.install(lease)
            other.install(self.service.issue(3, 10, self.view, other.session))
            with self.assertRaisesRegex(Refused, "replay"):
                other.use(1)
            self.assertEqual(other.use(2)[0], self.plan.table[0][0])
