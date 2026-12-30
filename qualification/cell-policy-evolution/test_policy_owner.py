"""Exercise rule versions through real original-owner transactions and models."""

from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from policy_owner import PolicyCellOwner, migration_proposal
from study import (ENVELOPE, NO_AUX, contract_for, no_auxiliary_state, prepare,
                   qualify_model, qualify_policy, target_plan)
from fixture import GROUP
from hepta_cells import population_closure as original
from hepta_cells.component_types import CellError, PendingExecution, digest
from hepta_cells.population import PopulationPlan


EVIDENCE_ROOT = None


def tables(owner):
    return {row[0]: [tuple(item) for item in owner.db.execute('SELECT * FROM "' + row[0] + '" ORDER BY rowid')]
            for row in owner.db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")}


def migrate(owner, root, operation="policy:1", target=None, state=no_auxiliary_state, state_digest=NO_AUX):
    source = owner.policy_snapshot()
    candidate = original.load_model(Path(root), "mem", "policy-candidate")
    target = target or target_plan(owner, candidate)
    evaluation = qualify_policy(owner, root, source, target, state_digest=state_digest)
    receipt = owner.migrate_policy(operation, source, target, contract_for(target), digest(evaluation),
        transition_state=state, transition_state_digest=state_digest)
    return source, target, evaluation, receipt


def worker(root, mode):
    owner = PolicyCellOwner(root / "owner.sqlite")
    source = owner.policy_snapshot()
    target = target_plan(owner, original.load_model(root, "mem", "policy-candidate"))
    evaluation = qualify_policy(owner, root, source, target)

    def boundary(statement):
        if mode == "after_group" and statement.startswith("INSERT INTO policy_versions_v1"):
            os._exit(81)
        if mode == "before_commit" and statement == "COMMIT":
            os._exit(82)

    owner.db.set_trace_callback(boundary)
    owner.migrate_policy("policy:1", source, target, contract_for(target), digest(evaluation),
                         transition_state=no_auxiliary_state, transition_state_digest=NO_AUX)
    os._exit(83 if mode == "after_commit" else 84)


class PolicyOwnerTests(unittest.TestCase):
    def setUp(self):
        if EVIDENCE_ROOT is None:
            temporary = tempfile.TemporaryDirectory(prefix="hepta-policy-")
            self.addCleanup(temporary.cleanup)
            self.root = Path(temporary.name)
        else:
            self.root = Path(EVIDENCE_ROOT) / self._testMethodName
            self.root.mkdir()

    def fixture(self, name="case"):
        root = self.root / name
        comparison = prepare(root)
        self.assertTrue(comparison["passed"])
        owner = PolicyCellOwner(root / "owner.sqlite")
        self.addCleanup(owner.close)
        return root, owner

    def test_actual_rule_change_needs_separate_policy_and_model_decisions(self):
        root, owner = self.fixture()
        candidate = original.load_model(root, "mem", "policy-candidate")
        source, evaluation = qualify_model(owner, root, candidate)
        before = tables(owner)
        with self.assertRaisesRegex(CellError, "frozen update"):
            owner.adopt_joint(GROUP, "premature:model", source, {"mem": candidate}, digest(evaluation))
        self.assertEqual(tables(owner), before)
        source_policy, target, policy_evaluation, policy_receipt = migrate(owner, root)
        self.assertEqual(source_policy["current_models"], policy_receipt["accepted"]["current_models"])
        after_policy = tables(owner)
        for table in ("cells", "intents", "attempts", "history", "checkpoints", "population_current", "population_consumed"):
            self.assertEqual(before[table], after_policy[table])
        source, evaluation = qualify_model(owner, root, candidate)
        model_receipt = owner.adopt_joint(GROUP, "model:1", source, {"mem": candidate}, digest(evaluation))
        part = original.partition("mem", "serve:policy")
        owner.create(part, candidate, budget=original.BUDGET, total_work_units=original.TOTAL)
        used = owner.consume(GROUP, "consume:policy", model_receipt["accepted_snapshot"],
                             [(part, candidate, "predict", {"inputs": [[0.8, 0.0]]})])
        receipt = used["step_receipts"][0]
        self.assertEqual(receipt["identity_digest"], candidate.identity.digest)
        self.assertGreater(receipt["output"]["logits"][0][1], receipt["output"]["logits"][0][0])
        self.assertEqual(owner.db.execute("SELECT count(*) FROM population_consumed").fetchone()[0], 8)
        original.write_json(root / "ADMITTED.json", {"policy": policy_receipt, "policy_evaluation": policy_evaluation,
                                                    "model": model_receipt, "consumer": used})

    def test_denied_or_changed_policy_cannot_alter_frozen_controls(self):
        root, owner = self.fixture()
        source = owner.policy_snapshot()
        target = target_plan(owner, original.load_model(root, "mem", "policy-candidate"))
        evaluation = qualify_policy(owner, root, source, target)
        before = tables(owner)
        owner.policy_qualify = lambda request: False
        with self.assertRaisesRegex(CellError, "did not qualify"):
            owner.migrate_policy("denied", source, target, contract_for(target), digest(evaluation),
                                 transition_state=no_auxiliary_state, transition_state_digest=NO_AUX)
        member = next(cell for cell in target.cells if cell.cell_id == "mem")
        for changed in (replace(member, budget=replace(member.budget, max_work_units=member.budget.max_work_units + 1)),
                        replace(member, evaluation_profile=digest("other-evaluator")),
                        replace(member, min_observations=member.min_observations - 1),
                        replace(member, objective="other-objective")):
            altered = replace(target, cells=tuple(changed if c.cell_id == "mem" else c for c in target.cells))
            with self.assertRaisesRegex(CellError, "only one to three"):
                migration_proposal(source, altered, contract_for(altered), NO_AUX)
        with self.assertRaisesRegex(CellError, "envelope is immutable"):
            PolicyCellOwner(root / "owner.sqlite", envelope={**ENVELOPE, "evaluator_digest": digest("another-host")})
        self.assertEqual(tables(owner), before)

    def test_stale_writer_and_old_cohort_are_fenced_after_policy_cutover(self):
        root, owner = self.fixture()
        stale = PolicyCellOwner(root / "owner.sqlite")
        self.addCleanup(stale.close)
        source, target, evaluation, receipt = migrate(owner, root)
        before = tables(owner)
        parent = original.load_model(root, "mem", "parent")
        with self.assertRaisesRegex(CellError, "reopen"):
            stale.step(original.partition("mem"), parent, "stale:write", {"inputs": [[0.8, 0.0]]})
        with self.assertRaisesRegex(CellError, "snapshot"):
            owner.consume(GROUP, "stale:cohort", source["groups"][0],
                          [(original.partition("mem"), parent, "stale:read", {"inputs": [[0.8, 0.0]]})])
        self.assertEqual(tables(owner), before)
        reopened = PolicyCellOwner(root / "owner.sqlite")
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.policy_snapshot(), receipt["accepted"])

    def test_callback_failure_restores_plan_groups_history_and_auxiliary_state(self):
        root, owner = self.fixture()
        owner.db.execute("CREATE TABLE policy_aux(value INTEGER)")
        before = tables(owner)

        def failed(conn, source, accepted, operation):
            conn.execute("INSERT INTO policy_aux VALUES(1)")
            raise RuntimeError("declared auxiliary failure")

        with self.assertRaisesRegex(RuntimeError, "auxiliary failure"):
            migrate(owner, root, state=failed, state_digest=digest("declared failing hook"))
        self.assertEqual(tables(owner), before)
        self.assertEqual(owner.policy_snapshot()["policy_epoch"], 0)
        original.write_json(root / "ROLLBACK.json", {"all_owner_and_auxiliary_tables_equal": True})

    def test_pending_original_operation_blocks_migration(self):
        root, owner = self.fixture()
        run = "pending:policy"
        part = original.partition("pred", run)
        component = original.load_model(root, "pred", "parent", run)
        owner.create(part, component, budget=original.BUDGET, total_work_units=original.TOTAL)
        with self.assertRaises(PendingExecution):
            owner.step(part, component, "pending", {"operation": "observe", "cursor": 1, "observation": [0.2, 0.0]})
        before = tables(owner)
        with self.assertRaisesRegex(CellError, "unresolved original"):
            migrate(owner, root)
        self.assertEqual(tables(owner), before)

    def test_auxiliary_callback_cannot_change_original_resource_rows(self):
        root, owner = self.fixture()
        before = tables(owner)

        def wrong_table(conn, source, accepted, operation):
            conn.execute("UPDATE cells SET remaining=0")
            return {"operation": operation, "declared": "auxiliary update"}

        with self.assertRaisesRegex(CellError, "protected owner rows"):
            migrate(owner, root, state=wrong_table, state_digest=digest("wrong-table callback fault"))
        self.assertEqual(tables(owner), before)

    def test_known_pending_consumer_needs_explicit_abort_before_migration(self):
        root, owner = self.fixture()
        parent = original.load_model(root, "mem", "parent")
        snapshot = owner.snapshot(GROUP)

        def failed(*args):
            raise RuntimeError("finalizer remains pending")

        with self.assertRaisesRegex(RuntimeError, "remains pending"):
            owner.consume(GROUP, "pending:consumer", snapshot,
                [(original.partition("mem"), parent, "known:read", {"inputs": [[0.8, 0.0]]})],
                finalizer=failed, finalizer_digest=digest("declared finalizer failure"))
        with self.assertRaisesRegex(CellError, "consumer blocks"):
            migrate(owner, root)
        row = owner.db.execute("SELECT request_digest FROM joint_consumers WHERE consumer_id='pending:consumer'").fetchone()
        aborted = owner.abort_consumer("pending:consumer", row[0], "host cancels known auxiliary work")
        migrate(owner, root)
        self.assertEqual(aborted["status"], "aborted")
        self.assertEqual(owner.db.execute("SELECT status FROM intents WHERE request='known:read'").fetchone()[0], "committed")

    def test_historical_policy_rollback_has_new_epoch_and_cannot_expand_capacity(self):
        root, owner = self.fixture()
        source, _, _, first = migrate(owner, root)
        old = PopulationPlan.from_record(source["population_plan"])
        candidate = original.load_model(root, "mem", "policy-candidate")
        cohort, evaluation = qualify_model(owner, root, candidate)
        owner.adopt_joint(GROUP, "model:before-rollback", cohort, {"mem": candidate}, digest(evaluation))
        before_rollback, _, _, second = migrate(owner, root, "policy:2", target=old)
        versions = [(r["epoch"], r["plan_digest"], json.loads(r["plan"]))
                    for r in owner.db.execute("SELECT * FROM policy_versions_v1 ORDER BY epoch")]
        self.assertEqual(versions[0][1:], versions[2][1:])
        self.assertEqual([v[0] for v in versions], [0, 1, 2])
        self.assertEqual(second["accepted"]["groups"][0]["group_epoch"], 3)
        self.assertEqual(second["accepted"]["current_models"], before_rollback["current_models"])
        self.assertEqual(owner.db.execute("SELECT count(*) FROM population_consumed").fetchone()[0], 8)
        before = tables(owner)
        with self.assertRaisesRegex(CellError, "capacity exhausted"):
            migrate(owner, root, "policy:3")
        self.assertEqual(tables(owner), before)
        original.write_json(root / "HISTORY.json", {"versions": versions, "forward": first, "rollback": second})

    def test_real_hia_trace_reset_and_exact_policy_replay(self):
        root, owner = self.fixture()
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cell-hia-state-integration"))
        from hia_state import NativeKernel, Q, install_schema, create_state_in_transaction, advance_in_transaction, read_state, reset_in_transaction
        kernel = NativeKernel(Path(__file__).resolve().parents[2], root / "native-cache")
        source = owner.policy_snapshot()
        old_binding = {"cell_id": "mem", "snapshot_digest": digest(source["groups"][0]),
                       "owner_generation": 0, "width": 5, "kernel_digest": kernel.identity_digest}
        install_schema(owner.db)
        owner.db.execute("BEGIN IMMEDIATE")
        initial = create_state_in_transaction(owner.db, old_binding)
        advance_in_transaction(owner.db, old_binding, {"invocation_id": "parent:trace", "expected_cursor": 0,
            "expected_state_digest": initial["state_digest"], "decay": 0, "drive": [Q, 0, 0, 0, 0], "activation": [Q] * 5}, kernel)
        owner.db.commit()
        old_state = read_state(owner.db, old_binding)
        calls = []

        def reset(conn, previous, accepted, operation):
            calls.append(operation)
            new_binding = {**old_binding, "snapshot_digest": digest(accepted["groups"][0])}
            return reset_in_transaction(conn, old_binding, new_binding, operation,
                                        old_state["state_digest"], "explicit policy epoch cutover")

        state_digest = digest({"old_binding": old_binding, "old_state": old_state["state_digest"], "policy": "explicit zero reset"})
        source, target, evaluation, receipt = migrate(owner, root, state=reset, state_digest=state_digest)
        replay = owner.migrate_policy("policy:1", source, target, contract_for(target), digest(evaluation),
                                     transition_state=reset, transition_state_digest=state_digest)
        self.assertEqual(receipt, replay)
        self.assertEqual(calls, ["policy:1"])
        with self.assertRaisesRegex(CellError, "another request"):
            owner.migrate_policy("policy:1", source, target, contract_for(target), digest(evaluation),
                                 transition_state=reset, transition_state_digest=digest("different trace policy"))
        self.assertEqual(calls, ["policy:1"])
        new_binding = {**old_binding, "snapshot_digest": digest(receipt["accepted"]["groups"][0])}
        current = read_state(owner.db, new_binding)
        self.assertEqual(current["eligibility"], [0] * 5)
        self.assertEqual(current["cursor"], old_state["cursor"])
        original.write_json(root / "HIA.json", {"old_state": old_state, "new_state": current, "receipt": receipt,
                                               "hook_calls": calls, "native_calls": kernel.native_calls})

    def test_real_process_interruptions_preserve_or_replay_the_policy_transaction(self):
        for mode, code in (("after_group", 81), ("before_commit", 82), ("after_commit", 83)):
            with self.subTest(mode=mode):
                root, owner = self.fixture(mode)
                source = owner.policy_snapshot()
                before = tables(owner)
                result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(root), mode],
                                        capture_output=True, text=True, timeout=30)
                original.write_json(root / "PROCESS.json", {"mode": mode, "returncode": result.returncode,
                    "stdout": result.stdout, "stderr": result.stderr})
                self.assertEqual(result.returncode, code, result.stderr)
                reopened = PolicyCellOwner(root / "owner.sqlite")
                self.addCleanup(reopened.close)
                if mode != "after_commit":
                    self.assertEqual(tables(reopened), before)
                    self.assertEqual(reopened.policy_snapshot(), source)
                else:
                    target = target_plan(reopened, original.load_model(root, "mem", "policy-candidate"))
                    evaluation = qualify_policy(reopened, root, source, target)
                    receipt = reopened.policy_receipt("policy:1")
                    reopened.policy_qualify = lambda request: (_ for _ in ()).throw(AssertionError("replay called evaluator"))
                    replay = reopened.migrate_policy("policy:1", source, target, contract_for(target), digest(evaluation),
                        transition_state=no_auxiliary_state, transition_state_digest=NO_AUX)
                    self.assertEqual(receipt, replay)
                    self.assertEqual(reopened.policy_snapshot(), receipt["accepted"])


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
