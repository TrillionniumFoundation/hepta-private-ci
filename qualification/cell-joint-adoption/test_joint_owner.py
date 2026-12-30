"""Actual model adoption, successor inference and bounded crash recovery."""

import json
import hashlib
import multiprocessing
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fixture import GROUP, GRAPH, create_inference_run, inference_steps, joint_evaluation, load_replacements, open_qualified, prepare
from fault_worker import write
from joint_owner import JointCellOwner
from hepta_cells.bundle import Bundle
from hepta_cells.component_types import CellError, PendingExecution, ReadbackResult, RequestConflict, StepResult, digest
from hepta_cells import population_closure as original
from hepta_cells.temporal_component import TemporalComponent
from hepta_cells.lifecycle import CellOwner

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cell-hia-state-integration"))
import hia_state


EVIDENCE_ROOT = None
TABLES = ("cells", "intents", "attempts", "history", "checkpoints", "population_current", "population_partitions", "population_consumed", "joint_groups", "joint_members", "joint_transitions", "joint_consumers")


def state(owner):
    return {name: [dict(row) for row in owner.db.execute(f"SELECT * FROM {name} ORDER BY rowid")] for name in TABLES}


def race(root, barrier, queue, name):
    owner, source, candidates, report = open_qualified(Path(root))
    barrier.wait(timeout=15)
    try:
        result = owner.adopt_joint(GROUP, name, source, candidates, digest(report))
        queue.put({"operation": name, "status": "committed", "snapshot": result["accepted_snapshot"], "pid": os.getpid()})
    except CellError as error:
        queue.put({"operation": name, "status": "rejected", "error": str(error), "pid": os.getpid()})
    finally:
        owner.close()


def abort_race(root, entered, proceed, queue):
    root = Path(root)
    owner = JointCellOwner(root / "owner.sqlite")
    accepted = owner.transition_receipt("joint:adopt")["accepted_snapshot"]
    original_step = CellOwner.step

    def paused(self, *args, **kwargs):
        entered.set()
        if not proceed.wait(timeout=15):
            raise RuntimeError("parent did not complete the controlled abort")
        return original_step(self, *args, **kwargs)

    CellOwner.step = paused
    try:
        owner.consume(GROUP, "joint:consumer", accepted, inference_steps(root))
        queue.put({"status": "unexpected success"})
    except CellError as error:
        queue.put({"status": "rejected", "error": str(error), "pid": os.getpid()})
    finally:
        owner.close()


class JointOwnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory() if EVIDENCE_ROOT is None else None
        self.root = Path(self.temp.name) if self.temp else Path(EVIDENCE_ROOT) / self._testMethodName
        if not self.temp:
            self.root.mkdir()
        self.owners = []

    def tearDown(self):
        for owner in self.owners:
            owner.close()
        if self.temp:
            self.temp.cleanup()

    def fixture(self, name="case"):
        root = self.root / name
        prepare(root)
        return root

    def open(self, root, *, qualified=True):
        if qualified:
            owner, source, candidates, report = open_qualified(root)
        else:
            owner = JointCellOwner(root / "owner.sqlite")
            source, candidates, report = None, None, None
        self.owners.append(owner)
        return owner, source, candidates, report

    def adopted(self, root):
        owner, source, candidates, report = self.open(root)
        receipt = owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report))
        return owner, receipt["accepted_snapshot"], receipt

    def native_state(self, owner, snapshot, root):
        native = hia_state.NativeKernel(Path(__file__).resolve().parents[2], root / "native-cache")
        binding = self.native_binding(snapshot, native)
        hia_state.install_schema(owner.db)
        owner._begin()
        initial = hia_state.create_state_in_transaction(owner.db, binding)
        hia_state.advance_in_transaction(owner.db, binding, {"invocation_id": "trace:initial", "expected_cursor": 0, "expected_state_digest": initial["state_digest"], "decay": hia_state.Q, "drive": [hia_state.Q, 0, 0, 0, 0], "activation": [hia_state.Q] * 5}, native)
        owner.db.commit()
        trace = hia_state.read_state(owner.db, binding)
        self.assertEqual(trace["eligibility"], [hia_state.Q, 0, 0, 0, 0])
        return native, binding, trace

    @staticmethod
    def native_binding(snapshot, native):
        member = next(item for item in snapshot["members"] if item["partition"]["cell_id"] == "pred")
        return {"cell_id": "pred", "snapshot_digest": digest(snapshot), "owner_generation": member["owner_generation"], "width": 5, "kernel_digest": native.identity_digest}

    @staticmethod
    def reset_contract(native, binding, trace):
        return digest({"implementation": hashlib.sha256(Path(hia_state.__file__).read_bytes()).hexdigest(), "operation": "explicit_zero_reset", "native": native.identity_digest, "old_binding": hia_state.binding_digest(binding), "expected_trace": trace["state_digest"]})

    def child(self, root, mode, expected):
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("fault_worker.py")), str(root), mode], capture_output=True, text=True, timeout=30)
        write(root / f"process-{mode}.json", {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
        self.assertEqual(result.returncode, expected, result.stderr)

    def test_atomic_adoption_replay_and_frozen_dependency_binding(self):
        root = self.fixture()
        owner, source, candidates, report = self.open(root)
        before = state(owner)
        with self.assertRaises(CellError):
            owner.adopt_joint(GROUP, "wrong:eval", source, candidates, digest("unrelated evaluation"))
        self.assertEqual(state(owner), before)
        receipt = owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report))
        after = state(owner)
        self.assertEqual(len(after["population_consumed"]), 24)
        self.assertEqual({m["partition"]["cell_id"]: m["logical_epoch"] for m in receipt["accepted_snapshot"]["members"]}, {"act": 0, "ctrl": 0, "learn": 0, "mem": 1, "perc": 0, "pred": 1, "verify": 0})
        reopened, _, _, _ = self.open(root, qualified=False)
        self.assertEqual(reopened.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report)), receipt)
        self.assertEqual(state(reopened), after)
        with self.assertRaises(RequestConflict):
            reopened.adopt_joint(GROUP, "joint:adopt", source, candidates, digest("changed arguments"))
        with self.assertRaises(CellError):
            owner.adopt_joint(GROUP, "stale:adopt", source, candidates, digest(report))
        with self.assertRaises(RequestConflict):
            owner.register_group(GROUP, [original.partition(m["partition"]["cell_id"]) for m in source["members"]], digest("changed graph"))
        write(root / "verified-adoption.json", receipt)

    def test_invalid_second_member_rolls_back_all_existing_owner_tables(self):
        root = self.fixture()
        owner, source, candidates, report = self.open(root)
        before = state(owner)
        bundle = candidates["pred"].bundle.record()
        bundle["training_lineage"]["update_rule"] = digest("wrong update contract")
        bad = {**candidates, "pred": TemporalComponent(candidates["pred"].kernel, Bundle(**bundle), "train:0")}
        owner.qualify = lambda request: True
        with self.assertRaisesRegex(CellError, "frozen update"):
            owner.adopt_joint(GROUP, "invalid:second", source, bad, digest(report))
        self.assertEqual(state(owner), before)
        write(root / "verified-rollback.json", {"snapshot": owner.snapshot(GROUP), "consumed": len(state(owner)["population_consumed"]), "all_owner_tables_equal": True})

    def test_same_logical_cell_cannot_transition_through_another_run(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        create_inference_run(owner, root, "another:run")
        component = original.load_model(root, "mem", "candidate", "another:run")
        before = state(owner)
        with self.assertRaisesRegex(CellError, "joint transition"):
            owner.reset(original.partition("mem", "another:run"), component, component.identity.digest)
        with self.assertRaisesRegex(CellError, "joint transition"):
            owner.rollback(original.partition("mem", "another:run"), component, component.identity.digest)
        with self.assertRaisesRegex(CellError, "logical cell already"):
            owner.register_group("overlapping:group", [original.partition("mem", "another:run"), original.partition("pred", "another:run")], GRAPH)
        self.assertEqual(state(owner), before)
        self.assertEqual(owner.snapshot(GROUP), accepted)

    def test_joint_rollback_has_new_epoch_and_does_not_resurrect_observations(self):
        root = self.fixture()
        owner, source, candidates, report = self.open(root)
        receipt = owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report))
        owner.qualify = lambda request: True
        rollback = owner.rollback_joint(GROUP, "joint:rollback", receipt["accepted_snapshot"], load_replacements(root, "parent"), digest("explicit rollback decision"))
        restored = rollback["accepted_snapshot"]
        self.assertEqual(restored["group_epoch"], 2)
        self.assertEqual([m["identity"] for m in restored["members"]], [m["identity"] for m in source["members"]])
        self.assertEqual(len(state(owner)["population_consumed"]), 24)
        with self.assertRaisesRegex(CellError, "stale"):
            owner.adopt_joint(GROUP, "stale:aba", source, candidates, digest(report))
        with self.assertRaisesRegex(CellError, "unused committed observations"):
            owner.adopt_joint(GROUP, "reused:observations", restored, candidates, digest(report))
        self.assertEqual(owner.snapshot(GROUP), restored)
        write(root / "verified-aba.json", rollback)

    def test_pending_operation_in_a_non_anchor_run_blocks_joint_cutover(self):
        root = self.fixture()
        owner, source, candidates, report = self.open(root)
        part = original.partition("mem", "busy:run")
        component = original.load_model(root, "mem", "parent", "busy:run")
        owner.create(part, component, budget=original.BUDGET, total_work_units=original.TOTAL)
        with patch.object(component, "step", side_effect=RuntimeError("simulated interrupted pure invocation")):
            with self.assertRaises(PendingExecution):
                owner.step(part, component, "busy:request", {"inputs": [[0.8, 0.0]]})
        before = state(owner)
        with self.assertRaisesRegex(PendingExecution, "dependency run"):
            owner.adopt_joint(GROUP, "blocked:pending", source, candidates, digest(report))
        self.assertEqual(state(owner), before)
        self.assertEqual(owner.snapshot(GROUP), source)

    def test_consumer_cannot_acquire_over_an_existing_dependency_operation(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        steps = create_inference_run(owner, root)
        part, component, _, payload = steps[0]
        with patch.object(component, "step", side_effect=RuntimeError("simulated existing invocation")):
            with self.assertRaises(PendingExecution):
                owner.step(part, component, "ordinary:pending", payload)
        before = state(owner)
        with self.assertRaisesRegex(PendingExecution, "settle before acquiring"):
            owner.consume(GROUP, "joint:consumer", accepted, steps)
        self.assertEqual(state(owner), before)
        self.assertIsNone(owner.consumer_receipt("joint:consumer"))

    def test_concurrent_adoptions_share_one_cas_predecessor(self):
        root = self.fixture()
        context = multiprocessing.get_context("spawn")
        barrier, queue = context.Barrier(2), context.Queue()
        workers = [context.Process(target=race, args=(str(root), barrier, queue, f"race:{i}")) for i in range(2)]
        for worker in workers:
            worker.start()
        results = [queue.get(timeout=30) for _ in workers]
        for worker in workers:
            worker.join(timeout=15)
            self.assertEqual(worker.exitcode, 0)
        self.assertEqual(sorted(row["status"] for row in results), ["committed", "rejected"])
        owner, _, _, _ = self.open(root, qualified=False)
        self.assertEqual(owner.snapshot(GROUP)["group_epoch"], 1)
        self.assertEqual(len(state(owner)["joint_transitions"]), 1)
        self.assertEqual(len(state(owner)["population_consumed"]), 24)
        write(root / "verified-race.json", results)

    def test_process_exit_before_commit_preserves_the_complete_predecessor(self):
        for mode, code in (("adopt_after_member", 71), ("adopt_before_commit", 72)):
            with self.subTest(mode=mode):
                root = self.fixture(mode)
                owner, _, _, _ = self.open(root, qualified=False)
                before = state(owner)
                self.child(root, mode, code)
                reopened, _, _, _ = self.open(root, qualified=False)
                self.assertEqual(state(reopened), before)
                self.assertIsNone(reopened.transition_receipt("joint:adopt"))
                write(root / "verified-recovery.json", {"snapshot": reopened.snapshot(GROUP), "all_owner_tables_equal": True})

    def test_process_exit_after_commit_replays_the_exact_acknowledgment(self):
        root = self.fixture()
        self.child(root, "adopt_after_commit", 73)
        owner, source, candidates, report = self.open(root)
        receipt = owner.transition_receipt("joint:adopt")
        before = state(owner)
        self.assertEqual(owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report)), receipt)
        self.assertEqual(state(owner), before)
        self.assertEqual(receipt["accepted_snapshot"], owner.snapshot(GROUP))
        write(root / "verified-ack-readback.json", receipt)

    def test_successor_models_are_loaded_and_used_in_a_new_process(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        create_inference_run(owner, root)
        self.child(root, "consume_complete", 0)
        record = json.loads((root / "consumer-process.json").read_text())
        self.assertNotEqual(record["pid"], os.getpid())
        receipt = record["receipt"]
        self.assertEqual(receipt["accepted_snapshot"], accepted)
        before = state(owner)
        self.assertEqual(owner.consume(GROUP, "joint:consumer", accepted, inference_steps(root)), receipt)
        self.assertEqual(state(owner), before)
        identities = {m["partition"]["cell_id"]: m["identity"]["bundle_digest"] for m in accepted["members"]}
        self.assertEqual([step["bundle_digest"] for step in receipt["step_receipts"]], [identities["mem"], identities["pred"], identities["pred"], identities["pred"]])
        mem = receipt["step_receipts"][0]["output"]["logits"][0]
        pred = receipt["step_receipts"][-1]["output"]["logits"]
        self.assertGreater(mem[1] - mem[0] + pred[1] - pred[0], 0)
        with self.assertRaises(RequestConflict):
            owner.consume(GROUP, "different:consumer", accepted, inference_steps(root))

    def test_partial_consumer_resumes_without_reinvoking_committed_steps(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        steps = create_inference_run(owner, root)
        self.child(root, "consume_after_first", 74)
        with self.assertRaises(PendingExecution):
            owner.consume(GROUP, "joint:consumer", accepted, steps)
        with self.assertRaises(PendingExecution):
            owner.step(steps[0][0], steps[0][1], "unleased:new", steps[0][3])
        owner.qualify = lambda request: True
        with self.assertRaises(PendingExecution):
            owner.rollback_joint(GROUP, "blocked:rollback", accepted, load_replacements(root, "parent"), digest("rollback decision"))
        receipt = owner.resume_consumer(GROUP, "joint:consumer", accepted, steps)
        part = original.partition("mem", "successor:one")
        self.assertEqual(len(owner.attempts(part, "mem:read")), 1)
        self.assertEqual(len(receipt["step_receipts"]), 4)
        self.assertEqual(owner.db.execute("SELECT count(*) FROM joint_consumers WHERE status='pending'").fetchone()[0], 0)
        write(root / "verified-consumer-resume.json", receipt)

    def test_unknown_step_stays_pending_until_exact_host_readback(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        steps = create_inference_run(owner, root)
        self.child(root, "consume_before_settle", 75)
        before = state(owner)
        with self.assertRaises(PendingExecution):
            owner.resume_consumer(GROUP, "joint:consumer", accepted, steps)
        request_digest = owner.db.execute("SELECT request_digest FROM joint_consumers WHERE consumer_id='joint:consumer'").fetchone()[0]
        with self.assertRaises(PendingExecution):
            owner.abort_consumer("joint:consumer", request_digest, "unknown must remain pending")
        self.assertEqual(state(owner), before)
        saved = json.loads((root / "host-readback.json").read_text())
        part, component, request_id, _ = steps[0]

        def readback(pending):
            self.assertEqual((pending.partition.digest, pending.request_id, pending.identity.digest, pending.request_digest), (saved["partition_digest"], saved["request_id"], saved["identity_digest"], saved["request_digest"]))
            return ReadbackResult(StepResult(**saved["result"]), saved["elapsed_ns"])

        owner.reconcile(part, component, request_id, readback)
        receipt = owner.resume_consumer(GROUP, "joint:consumer", accepted, steps)
        self.assertEqual(len(receipt["step_receipts"]), 4)
        write(root / "verified-host-readback-resume.json", receipt)

    def test_finalizer_state_and_consumer_ack_share_one_transaction(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        steps = create_inference_run(owner, root)
        owner.db.execute("CREATE TABLE fixture_finalizer(singleton INTEGER PRIMARY KEY, advances INTEGER)")
        owner.db.execute("INSERT INTO fixture_finalizer VALUES(1,0)")
        fail = True

        def finish(connection, snapshot, request_digest, receipts):
            self.assertTrue(connection.in_transaction)
            self.assertEqual(snapshot, accepted)
            connection.execute("UPDATE fixture_finalizer SET advances=advances+1")
            if fail:
                raise RuntimeError("injected finalizer interruption")
            return {"advances": connection.execute("SELECT advances FROM fixture_finalizer").fetchone()[0]}

        finalizer_digest = digest("fixture-finalizer-transaction-v1")
        with self.assertRaisesRegex(RuntimeError, "injected"):
            owner.consume(GROUP, "joint:consumer", accepted, steps, finalizer=finish, finalizer_digest=finalizer_digest)
        self.assertEqual(owner.db.execute("SELECT advances FROM fixture_finalizer").fetchone()[0], 0)
        self.assertIsNone(owner.consumer_receipt("joint:consumer"))
        fail = False
        receipt = owner.resume_consumer(GROUP, "joint:consumer", accepted, steps, finalizer=finish, finalizer_digest=finalizer_digest)
        self.assertEqual(receipt["state_receipt"], {"advances": 1})
        self.assertEqual(owner.consume(GROUP, "joint:consumer", accepted, steps, finalizer=finish, finalizer_digest=finalizer_digest), receipt)
        self.assertEqual(owner.db.execute("SELECT advances FROM fixture_finalizer").fetchone()[0], 1)
        write(root / "verified-finalizer-atomicity.json", receipt)

    def test_explicit_known_abort_fences_resumption_but_retains_completed_work(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        steps = create_inference_run(owner, root)
        self.child(root, "consume_after_first", 74)
        request_digest = owner.db.execute("SELECT request_digest FROM joint_consumers WHERE consumer_id='joint:consumer'").fetchone()[0]
        aborted = owner.abort_consumer("joint:consumer", request_digest, "host ends this interrupted pure inference request")
        self.assertEqual([value is not None for value in aborted["known_step_receipts"]], [True, False, False, False])
        before = state(owner)
        with self.assertRaisesRegex(CellError, "aborted"):
            owner.resume_consumer(GROUP, "joint:consumer", accepted, steps)
        self.assertEqual(state(owner), before)
        owner.qualify = lambda request: True
        rolled = owner.rollback_joint(GROUP, "after:abort", accepted, load_replacements(root, "parent"), digest("host rollback after known abort"))
        self.assertEqual(rolled["accepted_snapshot"]["group_epoch"], 2)
        write(root / "verified-abort.json", aborted)

    def test_abort_fences_a_live_consumer_before_its_next_step_reservation(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        create_inference_run(owner, root)
        context = multiprocessing.get_context("spawn")
        entered, proceed, queue = context.Event(), context.Event(), context.Queue()
        worker = context.Process(target=abort_race, args=(str(root), entered, proceed, queue))
        worker.start()
        try:
            self.assertTrue(entered.wait(timeout=20))
            row = owner.db.execute("SELECT request_digest FROM joint_consumers WHERE consumer_id='joint:consumer'").fetchone()
            aborted = owner.abort_consumer("joint:consumer", row[0], "host abort before any step reservation")
            self.assertEqual(aborted["known_step_receipts"], [None, None, None, None])
            before = state(owner)
        finally:
            proceed.set()
        result = queue.get(timeout=20)
        worker.join(timeout=15)
        self.assertEqual(worker.exitcode, 0)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(state(owner), before)
        self.assertEqual(owner.snapshot(GROUP), accepted)
        write(root / "verified-live-abort-fence.json", result)

    def test_real_hia_reset_is_bound_to_cutover_and_ack_replay(self):
        root = self.fixture()
        owner, source, candidates, _ = self.open(root)
        native, binding, trace = self.native_state(owner, source, root)
        contract = self.reset_contract(native, binding, trace)
        report, approved = joint_evaluation(root, source, candidates, transition_state_digest=contract)
        owner.qualify = lambda request: report["accepted"] and request == approved
        calls = []

        def reset(connection, predecessor, accepted, operation_id):
            self.assertTrue(connection.in_transaction)
            self.assertEqual(predecessor, source)
            calls.append(operation_id)
            return hia_state.reset_in_transaction(connection, binding, self.native_binding(accepted, native), operation_id + ":trace", trace["state_digest"], "model semantics changed; explicitly reset trace")

        before = state(owner)
        with self.assertRaisesRegex(CellError, "complete joint candidate"):
            owner.adopt_joint(GROUP, "wrong:hook", source, candidates, digest(report), transition_state=reset, transition_state_digest=digest("different reset contract"))
        self.assertEqual(state(owner), before)
        self.assertEqual(calls, [])
        receipt = owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report), transition_state=reset, transition_state_digest=contract)
        accepted = receipt["accepted_snapshot"]
        new_binding = self.native_binding(accepted, native)
        current = hia_state.read_state(owner.db, new_binding)
        self.assertEqual((current["cursor"], current["eligibility"]), (1, [0] * 5))
        with self.assertRaises(hia_state.StateError):
            hia_state.read_state(owner.db, binding)
        after = state(owner)
        self.assertEqual(owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report), transition_state=reset, transition_state_digest=contract), receipt)
        with self.assertRaises(RequestConflict):
            owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report), transition_state=reset, transition_state_digest=digest("changed reset contract"))
        self.assertEqual((calls, native.native_calls), (["joint:adopt"], 1))
        self.assertEqual(state(owner), after)
        self.assertEqual(owner.db.execute("SELECT count(*) FROM hia_cell_resets_v1").fetchone()[0], 1)
        write(root / "verified-hia-cutover.json", {"old_binding": binding, "old_trace": trace, "new_binding": new_binding, "new_trace": current, "receipt": receipt, "hook_calls": calls, "native_calls": native.native_calls})

    def test_real_hia_reset_failure_rolls_back_model_and_auxiliary_state(self):
        root = self.fixture()
        owner, source, candidates, _ = self.open(root)
        native, binding, trace = self.native_state(owner, source, root)
        contract = self.reset_contract(native, binding, trace)
        report, approved = joint_evaluation(root, source, candidates, transition_state_digest=contract)
        owner.qualify = lambda request: request == approved
        tables = ("hia_cell_states_v1", "hia_cell_receipts_v1", "hia_cell_resets_v1")
        before, old_hia = state(owner), {name: list(owner.db.execute(f"SELECT * FROM {name}")) for name in tables}

        def interrupted(connection, predecessor, accepted, operation_id):
            hia_state.reset_in_transaction(connection, binding, self.native_binding(accepted, native), operation_id + ":trace", trace["state_digest"], "model semantics changed; explicitly reset trace")
            raise RuntimeError("interruption after actual HIA reset before owner commit")

        with self.assertRaisesRegex(RuntimeError, "actual HIA reset"):
            owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report), transition_state=interrupted, transition_state_digest=contract)
        self.assertEqual(state(owner), before)
        self.assertEqual({name: list(owner.db.execute(f"SELECT * FROM {name}")) for name in tables}, old_hia)
        self.assertEqual(hia_state.read_state(owner.db, binding), trace)
        self.assertEqual(owner.snapshot(GROUP), source)
        write(root / "verified-hia-cutover-rollback.json", {"source": source, "trace": trace, "all_model_and_hia_tables_equal": True, "native_calls": native.native_calls})

    def test_stale_hia_reset_plan_refuses_the_whole_cutover(self):
        root = self.fixture()
        owner, source, candidates, _ = self.open(root)
        native, binding, trace = self.native_state(owner, source, root)
        contract = self.reset_contract(native, binding, trace)
        report, approved = joint_evaluation(root, source, candidates, transition_state_digest=contract)
        owner.qualify = lambda request: request == approved
        owner._begin()
        hia_state.advance_in_transaction(owner.db, binding, {"invocation_id": "trace:later", "expected_cursor": trace["cursor"], "expected_state_digest": trace["state_digest"], "decay": hia_state.Q, "drive": [0, hia_state.Q, 0, 0, 0], "activation": [hia_state.Q] * 5}, native)
        owner.db.commit()
        current, before = hia_state.read_state(owner.db, binding), state(owner)

        def stale(connection, predecessor, accepted, operation_id):
            return hia_state.reset_in_transaction(connection, binding, self.native_binding(accepted, native), operation_id + ":trace", trace["state_digest"], "model semantics changed; explicitly reset trace")

        with self.assertRaisesRegex(hia_state.StateError, "stale_state"):
            owner.adopt_joint(GROUP, "joint:adopt", source, candidates, digest(report), transition_state=stale, transition_state_digest=contract)
        self.assertEqual(state(owner), before)
        self.assertEqual(hia_state.read_state(owner.db, binding), current)
        self.assertEqual(owner.db.execute("SELECT count(*) FROM hia_cell_resets_v1").fetchone()[0], 0)
        write(root / "verified-hia-stale-plan.json", {"source": source, "stale_trace": trace, "current_trace": current, "models_unchanged": True, "native_calls": native.native_calls})

    def test_known_large_outputs_can_be_aborted_without_duplicating_payloads(self):
        root = self.fixture()
        owner, accepted, _ = self.adopted(root)
        part, component, _, _ = create_inference_run(owner, root)[0]
        steps = [(part, component, f"bulk:{index}", {"inputs": [[0.8, 0.0]] * 128}) for index in range(64)]
        with self.assertRaisesRegex(CellError, "JSON"):
            owner.consume(GROUP, "joint:large", accepted, steps)
        rows = owner.db.execute("SELECT request,receipt FROM intents WHERE partition=? ORDER BY request", (part.digest,)).fetchall()
        self.assertEqual(len(rows), 64)
        self.assertGreater(sum(len(row["receipt"].encode()) for row in rows), 262144)
        pending = owner.db.execute("SELECT request_digest,status FROM joint_consumers WHERE consumer_id='joint:large'").fetchone()
        self.assertEqual(pending["status"], "pending")
        aborted = owner.abort_consumer("joint:large", pending["request_digest"], "retain original outputs through bounded receipt references")
        expected = {row["request"]: digest(json.loads(row["receipt"])) for row in rows}
        self.assertEqual({entry["request_id"]: entry["receipt_digest"] for entry in aborted["known_step_receipts"]}, expected)
        self.assertLess(len(json.dumps(aborted).encode()), 262144)
        self.assertEqual(owner.db.execute("SELECT status FROM joint_consumers WHERE consumer_id='joint:large'").fetchone()[0], "aborted")
        write(root / "verified-bounded-abort.json", aborted)


if __name__ == "__main__":
    unittest.main()
