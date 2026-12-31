"""Mechanical journal checks with explicitly labeled byte-kernel doubles; zero HIA calls."""
import json
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest
from unittest.mock import patch
from tools.hcsn.clock_memory_20261231.model import Gene
from tools.hcsn.lattice_stopping_20261231.weights import authored_head
from .calls import KERNELS
from .common import canonical, decode, identity, sha
from .contract import Catalog
from .owner import CellOwner


RUNTIME = "1"*64


class ByteKernelDouble:
    """Deterministic test double, never an execution attestation or task sample."""
    def __init__(self):
        self.calls = []
        self.fail_role = None
        self.bad_role = None

    def invoke(self, role, arguments, key):
        self.calls.append((role, key))
        if role == self.fail_role:
            raise OSError("injected second-kernel failure")
        returned = list(arguments)
        if role == "memory":
            config, query, before = arguments
            count = struct.unpack_from("<I", before, 16)[0]
            after = bytearray(before)
            struct.pack_into("<I", after, 16, min(count+1, 2))
            struct.pack_into("<Q", after, 24, struct.unpack_from("<Q", query, 16)[0])
            after[132:168] = before[96:132] if count else bytes(36)
            after[96:132] = query[128:164]
            returned[-1] = bytes(after)
        else:
            query, blank = arguments
            old, operation = struct.unpack_from("<2I", query, 20)
            new = old+(1 if operation == 2 else -1 if operation == 1 else 0)
            fields = struct.unpack_from("<10IQ4I", query, 48+64*new)
            denominator = struct.unpack_from("<Q", query, 32)[0]
            returned[-1] = struct.pack("<4s5IQQ14I", b"LSR1", 1, old, new, operation, fields[2],
                fields[10], denominator, fields[5], 35, fields[8], 28,
                fields[6], fields[7], fields[3], fields[4], 1, 0, 0, 0, 0, 0)
        if role == self.bad_role:
            returned[-1] = bytes(len(returned[-1]))
        artifact = dict(id="explicit-test-double-image", sha256=KERNELS[role]["image"], uri="test-double:image")
        lease = dict(id="explicit-test-double-lease", slot=KERNELS[role]["slot"], generation="1", artifact=artifact)
        buffers = []
        for i, (raw, kind) in enumerate(zip(returned, KERNELS[role]["kinds"])):
            info = identity(raw)
            buffers.append(dict(argument=i, kind=kind, byte_length=len(raw), sha256=info["sha256"],
                artifact=dict(id="explicit-test-double-"+str(i), sha256=info["sha256"], uri="test-double:buffer")))
        return dict(schema="hepta.dual-cell-owned-call.v1", role=role, runtime=RUNTIME, key=key,
            lease=lease, receipt=dict(status="returned", termination_confirmed=True, generation="1",
                artifact=artifact, values=[0], buffers=buffers),
            inputs_hex=[x.hex() for x in arguments], returned_hex=[x.hex() for x in returned])


class OwnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.catalog = Catalog(Gene(2, 1, "declared-event-grid-v1", 1, 64, "signed-i32-observation").dumps(),
            (authored_head(1, 64).dumps(), authored_head(1, 37).dumps()))
        self.kernels = ByteKernelDouble()
        self.path = self.directory/"cells.sqlite3"
        self.owner = CellOwner(self.path, self.catalog, RUNTIME, self.kernels)
        self.addCleanup(lambda: self.owner.close() if self.owner is not None else None)
        self.initial = self.owner.create("P")

    def event(self, tick, sign, source="mechanical-fixture"):
        return dict(source=source, clock=self.catalog.gene.clock, tick=tick, value=sign)

    def step(self, cell, key, tick, sign):
        return self.owner.execute(self.owner.checkpoint(cell), key, "observe", self.event(tick, sign))

    def test_complete_genesis_and_cold_anchor(self):
        self.assertEqual(self.owner.restore(self.initial)["state"], self.catalog.initial())
        self.owner.close()
        self.owner = CellOwner(self.path, self.catalog, RUNTIME, self.kernels)
        self.assertEqual(self.owner.checkpoint("P"), self.initial)

    def test_fork_copies_exact_frontier_then_independent_children(self):
        self.step("P", "first", 0, 1)
        at = self.owner.view("P")["state"]
        self.owner.divide(self.owner.checkpoint("P"), "fork", ["A", "B"])
        self.assertEqual([self.owner.view(c)["state"] for c in ("P", "A", "B")], [at]*3)
        self.step("P", "parent_next", 1, -1)
        self.step("A", "child_a_next", 1, 1)
        self.assertEqual(self.owner.view("B")["state"], at)
        self.assertEqual([self.catalog.state(self.owner.view(c)["state"])[0]["stopping_state"]
                          for c in ("P", "A", "B")], [3, 5, 4])
        self.assertEqual(len({self.owner.view(c)["root"] for c in ("P", "A", "B")}), 3)

    def test_differentiation_separate_identity_no_state_relabel(self):
        self.step("P", "first", 0, 1)
        old = self.owner.view("P")
        before = old["state"]
        self.owner.execute(self.owner.checkpoint("P"), "express", "differentiate", dict(
            to_expression=self.catalog.differentiated_expression,
            objective_parent=self.catalog.expression(old["expression"])[1]["objective"]))
        self.assertEqual(self.owner.view("P")["state"], before)
        self.assertNotEqual(self.owner.view("P")["expression"], old["expression"])
        self.step("P", "second", 1, -1)
        fees = self.owner.view("P")["own_model_fees"]
        self.assertEqual(sorted(fees.values()), [[[1, 37]], [[1, 64]]])

    def test_wrong_clock_tick_and_bool_are_preinvoke(self):
        for event in (self.event(1, 1), self.event(0, True),
                      dict(source="x", clock="wrong", tick=0, value=1)):
            with self.assertRaises(ValueError):
                self.owner.execute(self.initial, "invalid", "observe", event)
        self.assertEqual(self.kernels.calls, [])
        self.assertEqual(self.owner.db.execute("SELECT count(*) FROM attempts").fetchone()[0], 0)

    def test_terminal_state_rejects_before_native(self):
        for n in range(3):
            self.step("P", "step"+str(n), n, 1)
        count = len(self.kernels.calls)
        with self.assertRaises(ValueError):
            self.step("P", "too_late", 3, -1)
        self.assertEqual(len(self.kernels.calls), count)

    def test_replay_and_conflicting_reuse_rejected(self):
        self.step("P", "same", 0, 1)
        for sign in (-1, 1):
            with self.assertRaises(ValueError):
                self.step("P", "same", 1, sign)
        self.assertEqual(len(self.kernels.calls), 2)

    def test_stale_external_anchor_rejected(self):
        self.step("P", "first", 0, 1)
        with self.assertRaises(ValueError):
            self.owner.restore(self.initial)
        with self.assertRaises(ValueError):
            self.owner.execute(self.initial, "stale", "observe", self.event(1, -1))
        self.assertEqual(len(self.kernels.calls), 2)

    def test_complete_old_database_rejected_by_external_latest_anchor(self):
        backup = self.directory/"before.sqlite3"
        out = sqlite3.connect(backup)
        self.owner.db.backup(out); out.close()
        self.step("P", "first", 0, 1)
        latest = self.owner.checkpoint("P")
        other = CellOwner(backup, self.catalog, RUNTIME)
        try:
            self.assertEqual(other.checkpoint("P"), self.initial)
            with self.assertRaises(ValueError):
                other.restore(latest)
        finally:
            other.close()

    def test_two_kernel_failure_keeps_original_committed_state_and_fences(self):
        self.kernels.fail_role = "stopping"
        with self.assertRaises(OSError):
            self.step("P", "incomplete", 0, 1)
        self.assertEqual(len(self.kernels.calls), 2)
        self.assertEqual(self.owner.checkpoint("P"), self.initial)
        self.owner.close()
        self.owner = CellOwner(self.path, self.catalog, RUNTIME, self.kernels)
        with self.assertRaises(RuntimeError):
            self.step("P", "no_retry", 0, 1)
        self.assertEqual(len(self.kernels.calls), 2)
        self.assertEqual(self.owner.db.execute("SELECT status FROM attempts").fetchone()[0], "pending")

    def test_sql_abort_after_pure_calls_keeps_pending_and_single_original_state(self):
        def inject(stage):
            if stage == "before_commit":
                raise OSError("injected SQL publication failure")
        self.owner._fault = inject
        with self.assertRaises(OSError):
            self.step("P", "sql_failed", 0, 1)
        self.assertEqual(len(self.kernels.calls), 2)
        self.assertEqual(self.owner.checkpoint("P"), self.initial)
        self.assertEqual(self.owner.db.execute("SELECT count(*) FROM events").fetchone()[0], 0)
        self.assertEqual(self.owner.db.execute("SELECT status FROM attempts").fetchone()[0], "pending")

    def test_division_is_atomic_across_parent_and_two_children(self):
        def inject(stage):
            if stage == "child_1":
                raise OSError("injected second child publication failure")
        self.owner._fault = inject
        with self.assertRaises(OSError):
            self.owner.divide(self.initial, "fork_failed", ["A", "B"])
        self.assertEqual(self.owner.checkpoint("P"), self.initial)
        self.assertEqual(self.owner.db.execute("SELECT count(*) FROM cells").fetchone()[0], 1)
        self.assertEqual(self.kernels.calls, [])

    def test_returned_state_mismatch_fences_before_publication(self):
        self.kernels.bad_role = "memory"
        with self.assertRaises(ValueError):
            self.step("P", "wrong_bytes", 0, 1)
        self.assertEqual(self.owner.checkpoint("P"), self.initial)
        self.assertEqual(self.owner.db.execute("SELECT status FROM attempts").fetchone()[0], "pending")

    def test_runtime_mismatch_rejected_on_existing_database(self):
        with self.assertRaises(ValueError):
            CellOwner(self.path, self.catalog, "2"*64)

    def test_noncanonical_duplicate_anchor_fields_rejected(self):
        text = self.initial.decode()
        raw = ('{"cell":"P",'+text[1:]).encode()
        with self.assertRaises(ValueError):
            self.owner.restore(raw)

    def test_state_genesis_and_extent_checks(self):
        state = decode(self.catalog.initial())
        for field, value in (("stopping_state", 4), ("cursor", True), ("memory_hex", "00")):
            changed = dict(state); changed[field] = value
            with self.assertRaises(ValueError):
                self.catalog.state(canonical(changed))

    def test_fee_is_model_objective_not_shared_ancestry_recharge(self):
        self.step("P", "first", 0, 1)
        self.owner.divide(self.owner.checkpoint("P"), "fork", ["A", "B"])
        self.assertEqual(self.owner.view("A")["own_model_fees"], {})
        self.step("A", "second", 1, -1)
        self.assertEqual(list(self.owner.view("A")["own_model_fees"].values()), [[[1, 64]]])

    def test_committed_but_unreturned_sql_failure_is_not_reexecuted(self):
        original=self.owner.db
        class CommitUnknown:
            fail=False
            def __getattr__(self,name):
                return getattr(original,name)
            def execute(self,sql,*args):
                result=original.execute(sql,*args)
                if sql=="COMMIT" and self.fail:
                    self.fail=False
                    raise OSError("injected unreturned successful commit")
                return result
        proxy=CommitUnknown()
        self.owner.db=proxy
        self.owner._fault=lambda stage:setattr(proxy,"fail",stage=="before_commit")
        with self.assertRaisesRegex(OSError,"unreturned successful commit"):
            self.step("P","unknown",0,1)
        self.assertEqual(len(self.kernels.calls),2)
        self.assertEqual(self.owner.view("P")["sequence"],1)
        self.assertEqual(original.execute("SELECT status FROM attempts").fetchone()[0],"committed")
        self.owner.close()
        self.owner=CellOwner(self.path,self.catalog,RUNTIME,self.kernels)
        with self.assertRaises(ValueError):
            self.step("P","unknown",1,-1)
        self.assertEqual(len(self.kernels.calls),2)

    def test_closed_native_adapter_rejects_before_intent(self):
        from .native import NativePair
        pair=NativePair.__new__(NativePair)
        pair.directory=self.directory/"native-double";pair.directory.mkdir()
        pair.services={};pair.owners={};pair.leases={}
        pair.runtime=RUNTIME;pair.fenced=False;pair.sequence=0
        pair.schedule=[dict(role="memory",key="never")]
        pair.close()
        with self.assertRaises(RuntimeError):
            pair.invoke("memory",(b"x",b"y",b"z"),"never")
        self.assertEqual(list(pair.directory.iterdir()),[])
        self.assertEqual(pair.sequence,0)

    def test_call_receipt_rejects_boolean_status(self):
        from .calls import validate_call
        args=self.catalog.memory_request(self.catalog.initial(),self.event(0,1),"3"*64)
        record=self.kernels.invoke("memory",args,"strict")
        record["receipt"]["values"]=[False]
        with self.assertRaises(ValueError):
            validate_call(record,role="memory",runtime=RUNTIME,key="strict",arguments=args)


    def test_complete_reference_fields_and_fixed_slot_required(self):
        from copy import deepcopy
        from .calls import validate_call
        args=self.catalog.memory_request(self.catalog.initial(),self.event(0,1),"3"*64)
        valid=self.kernels.invoke("memory",args,"strict-reference")
        edits=[("lease","id",None),("lease","slot",None),("lease","slot","different-slot"),
               ("image","id",None),("image","uri",None),("image","uri",""),
               ("buffer","id",True),("buffer","uri","")]
        for target,field,value in edits:
            record=deepcopy(valid)
            container=(record["lease"] if target=="lease" else record["lease"]["artifact"]
                       if target=="image" else record["receipt"]["buffers"][0]["artifact"])
            container[field]=value
            with self.assertRaises(ValueError):
                validate_call(record,role="memory",runtime=RUNTIME,key="strict-reference",arguments=args)
        record=deepcopy(valid)
        record["lease"]["id"]="different-valid-lease"
        with self.assertRaises(ValueError):
            validate_call(record,role="memory",runtime=RUNTIME,key="strict-reference",arguments=args,
                          expected_lease=valid["lease"])


if __name__ == "__main__":
    unittest.main()
