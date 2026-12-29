"""Unexecuted finite contract faults. These ports never load or call an ELF."""
from contextlib import contextmanager
from dataclasses import replace
import copy

from .identity import (NodeInputs, PublicContext, digest, terminal_id, word)
from .native import NativeLeaves
from .node import NodeOwner, _ForwardTape, _SavedNode


class Fault(Exception):
    pass


class MemoryJournal:
    def __init__(self, fail_kind=None):
        self.fail_kind, self.rows, self.errors = fail_kind, [], []

    def event(self, kind, body):
        self.rows.append((kind, body))
        if kind == self.fail_kind:
            raise Fault("journal:"+kind)

    def fail(self, where, error):
        self.errors.append((where, error))


class MemoryMeter:
    def __init__(self, fail_charge=False, fail_checkpoint=0):
        self.charges, self.checkpoints = [], 0
        self.fail_charge, self.fail_checkpoint = fail_charge, fail_checkpoint
        self.rejected = None

    def charge(self, amount):
        if self.rejected is not None:
            raise Fault("shared account already rejected")
        if self.fail_charge:
            raise Fault("charge refused")
        self.charges.append(amount)

    def checkpoint(self):
        if self.rejected is not None:
            raise Fault("shared account already rejected")
        self.checkpoints += 1
        if self.checkpoints == self.fail_checkpoint:
            raise Fault("checkpoint refused")

    def reject(self, error):
        if self.rejected is None:
            self.rejected = error


class NoNative:
    binding = "mock-only-image-binding"

    def __init__(self, return_receipt=False):
        self.calls, self.return_receipt = [], return_receipt

    @contextmanager
    def reference_environment(self):
        yield

    def call(self, kind, values, origin):
        self.calls.append((kind, values, origin))
        if not self.return_receipt:
            raise AssertionError("unexpected mock leaf entry")
        return {"return_u64": "0", "output_words": ["0000000000000000"],
                "scope": "CONTRACT_ONLY_LITERAL_RETURN_NOT_NATIVE", "origin": origin}


def make_owner(meter=None, journal=None, native=None):
    native = NoNative() if native is None else native
    return NodeOwner(native, MemoryMeter() if meter is None else meter,
                     MemoryJournal() if journal is None else journal,
                     {"retained_image_binding": native.binding, "scope": "CONTRACT_ONLY"},
                     "a"*64)


def fixture():
    inputs = NodeInputs((1.0,), (-1.0,), 0.0, 0.5, 0.4, 0.15, 0.2, 4.0)
    receipt = b"explicit contract-only terminal bytes"
    context = PublicContext(b"public", b"action", b"clock", b"parameters", b"law",
        (terminal_id(receipt, -1.0),), "known_conditional_law",
        ("external_terminal",), (receipt,))
    return inputs, context


def synthetic_tape(owner):
    """A private synthetic fixture, never an accepted actual forward result."""
    inputs, context = fixture()
    saved = _SavedNode(-1.0, 1.2, 0.075, 0.0, 1.0, -1.0, 0.0,
                       1.0, 0.0, 0.0, -1.0, 0.0)
    record = {"inputs": inputs.wire(), "context": context.wire(1),
              "saved": saved.wire(), "source_id": owner.source_id,
              "session_id": owner.session_id, "scope": "CONTRACT_ONLY_NOT_ACTUAL_FORWARD"}
    tape = _ForwardTape(owner._token, 0, inputs, context, record, saved,
                         digest("ndu.node.actual-forward.v1", record))
    owner._tapes.append(tape)
    return tape


def rejected(operation, kind, text):
    try:
        operation()
    except kind as error:
        if text not in str(error):
            raise AssertionError("unexpected refusal: "+str(error)) from error
        return error
    raise AssertionError("required refusal did not occur")


def valid_inputs():
    inputs, context = fixture()
    assert inputs.validate() == 1.0
    assert context.wire(1)["child_forward_ids"] == list(context.child_forward_ids)
    assert word(-0.0) == 1 << 63


def bad_mass():
    inputs, _ = fixture()
    rejected(lambda: replace(inputs, probabilities=(0.5,)).validate(), ValueError, "mass")


def nonfinite():
    inputs, _ = fixture()
    rejected(lambda: replace(inputs, delta=float("nan")).validate(), ValueError, "finite")


def driver_domain():
    inputs, _ = fixture()
    rejected(lambda: replace(inputs, lam=inputs.rho).validate(), ValueError, "domain")


def json_tape():
    owner = make_owner()
    tape = synthetic_tape(owner)
    rejected(lambda: owner._locate_tape(tape._record, tape.forward_id), ValueError, "tape")


def foreign_owner():
    owner = make_owner()
    tape = synthetic_tape(make_owner())
    rejected(lambda: owner._locate_tape(tape, tape.forward_id), ValueError, "same-owner")


def cloned_tape():
    owner = make_owner()
    tape = synthetic_tape(owner)
    rejected(lambda: owner._locate_tape(copy.copy(tape), tape.forward_id), ValueError, "same-owner")


def wrong_identity():
    owner = make_owner()
    tape = synthetic_tape(owner)
    rejected(lambda: owner._locate_tape(tape, "b"*64), ValueError, "identity mismatch")


def already_consumed():
    owner = make_owner()
    tape = synthetic_tape(owner)
    tape._consumed = True
    rejected(lambda: owner._locate_tape(tape, tape.forward_id), ValueError, "unconsumed")


def changed_source():
    owner = make_owner()
    tape = synthetic_tape(owner)
    tape._record["source_id"] = "b"*64
    rejected(lambda: owner._check_content(tape), ValueError, "source/session")


def changed_saved():
    owner = make_owner()
    tape = synthetic_tape(owner)
    tape._saved = replace(tape._saved, value=-2.0)
    rejected(lambda: owner._check_content(tape), ValueError, "saved root")


def terminal_mismatch():
    owner = make_owner()
    inputs, context = fixture()
    rejected(lambda: owner._admit_children(inputs,
        replace(context, child_receipts=(b"changed",))), ValueError, "content join")


def missing_owned_child():
    owner = make_owner()
    inputs, context = fixture()
    context = replace(context, child_kinds=("owned_node",), child_receipts=(b"",))
    rejected(lambda: owner._admit_children(inputs, context), ValueError, "actual published")


def changed_child_value():
    owner = make_owner()
    child = synthetic_tape(owner)
    inputs, context = fixture()
    context = replace(context, child_forward_ids=(child.forward_id,),
                      child_kinds=("owned_node",), child_receipts=(b"",))
    rejected(lambda: owner._admit_children(replace(inputs, continuations=(-2.0,)), context),
             ValueError, "actual published")


def changed_child_parameters():
    owner = make_owner()
    child = synthetic_tape(owner)
    inputs, context = fixture()
    context = replace(context, child_forward_ids=(child.forward_id,),
                      child_kinds=("owned_node",), child_receipts=(b"",),
                      parameter_snapshot=b"different parameters")
    rejected(lambda: owner._admit_children(inputs, context), ValueError, "parameter snapshot")


def run_stage(owner, amount=7):
    with owner._stage("ingress", amount) as row:
        row["fixture"] = "contract-only"


def charge_failure():
    meter = MemoryMeter(fail_charge=True)
    owner = make_owner(meter=meter)
    rejected(lambda: run_stage(owner), Fault, "charge")
    assert owner.counts["structural_units_charged"] == 0 and not meter.charges
    assert owner.first_error and len(owner.attempts) == 1 and not owner.in_flight
    rejected(lambda: run_stage(owner), RuntimeError, "no retry")
    assert len(owner.attempts) == 1


def checkpoint_after_charge():
    meter = MemoryMeter(fail_checkpoint=1)
    owner = make_owner(meter=meter)
    rejected(lambda: run_stage(owner), Fault, "checkpoint")
    assert meter.charges == [7] and owner.counts["structural_units_charged"] == 7
    assert not owner.attempts[0]["published"] and not owner.attempts[0]["complete"]


def start_journal_failure():
    owner = make_owner(journal=MemoryJournal("node_ingress_started"))
    rejected(lambda: run_stage(owner), Fault, "journal:node_ingress_started")
    assert owner.counts["structural_units_charged"] == 7 and owner.first_error


def call_stage(owner):
    with owner._stage("ingress", 7) as row:
        row["input_id"] = "d"*64
        owner._call(row, "division", (0.0, 1.0), (0.0,), "contract-only-return")


def returned_receipt_then_journal_failure():
    owner = make_owner(journal=MemoryJournal("node_leaf_return_retained"),
                       native=NoNative(return_receipt=True))
    rejected(lambda: call_stage(owner), Fault, "node_leaf_return_retained")
    step = owner.attempts[0]["steps"][0]
    assert step["native_returned"] and step["receipt"]["return_u64"] == "0"
    assert not owner.attempts[0]["published"] and owner.first_error


def returned_receipt_then_checkpoint_failure():
    owner = make_owner(meter=MemoryMeter(fail_checkpoint=3),
                       native=NoNative(return_receipt=True))
    rejected(lambda: call_stage(owner), Fault, "checkpoint")
    step = owner.attempts[0]["steps"][0]
    assert step["native_returned"] and step["domain_accepted"]
    assert owner.counts["structural_units_charged"] == 7 and owner.first_error


def final_journal_failure():
    owner = make_owner(journal=MemoryJournal("node_ingress_complete"))
    rejected(lambda: run_stage(owner), Fault, "node_ingress_complete")
    assert not owner.attempts[0]["complete"] and not owner.attempts[0]["published"]
    assert owner.counts["ingress_completed"] == 0


def normal_same_meter():
    meter = MemoryMeter()
    first, second = make_owner(meter=meter), make_owner(meter=meter)
    run_stage(first, 7)
    run_stage(second, 11)
    assert first.meter is second.meter is meter and meter.charges == [7, 11]
    assert first.counts["structural_units_charged"] == 7
    assert second.counts["structural_units_charged"] == 11
    assert first.first_error is None and first.attempts[0]["complete"]


def reentrant_refusal():
    owner = make_owner()
    def nested():
        with owner._stage("ingress", 7):
            run_stage(owner, 11)
    rejected(nested, RuntimeError, "in flight")
    assert owner.meter.charges == [7] and owner.first_error


def shared_account_failure():
    meter = MemoryMeter()
    first = make_owner(meter=meter, journal=MemoryJournal("node_ingress_started"))
    second = make_owner(meter=meter)
    rejected(lambda: run_stage(first), Fault, "node_ingress_started")
    rejected(lambda: run_stage(second, 11), Fault, "shared account already rejected")
    assert meter.charges == [7] and first.first_error and second.first_error
    assert second.counts["structural_units_charged"] == 0


class RestoreFaultPort(NativeLeaves):
    def __init__(self):
        # Intentionally bypass the real libc/ELF constructor in this mock only.
        self.prepared, self.first_error = True, None
        self.late_errors, self.error_objects = [], []
        self.e, self.current = MemoryJournal(), 0x3f80

    def get(self):
        return self.current

    def set(self, value):
        if value == 0x3f80:
            raise Fault("restoration")
        self.current = value


def primary_survives_cleanup():
    port, original = RestoreFaultPort(), Fault("original body")
    def invoke():
        with port.reference_environment():
            raise original
    assert rejected(invoke, Fault, "original body") is original
    assert port.first_error["where"] == "reference-body"
    assert len(port.late_errors) == 1 and port.late_errors[0]["where"] == "reference-mxcsr-restore"


def cleanup_becomes_first():
    port = RestoreFaultPort()
    def invoke():
        with port.reference_environment():
            pass
    rejected(invoke, Fault, "restoration")
    assert port.first_error["where"] == "reference-mxcsr-restore" and not port.late_errors


def null_admission():
    port = NativeLeaves.__new__(NativeLeaves)
    port.binding = None
    rejected(lambda: port.prepare({"root_admission": None}), ValueError, "Root admission")


CASES = (valid_inputs, bad_mass, nonfinite, driver_domain, json_tape, foreign_owner,
         cloned_tape, wrong_identity, already_consumed, changed_source, changed_saved,
         terminal_mismatch, missing_owned_child, changed_child_value, changed_child_parameters,
         charge_failure, checkpoint_after_charge, start_journal_failure,
         returned_receipt_then_journal_failure, returned_receipt_then_checkpoint_failure,
         final_journal_failure, normal_same_meter, reentrant_refusal, shared_account_failure,
         primary_survives_cleanup, cleanup_becomes_first, null_admission)


def run_contracts(report, checkpoint):
    report.update(complete=False, scope="mock contracts only; 0 actual ELF/model/root entries", cases=[])
    for case in CASES:
        checkpoint()
        row = {"name": case.__name__, "started": True, "complete": False}
        report["cases"].append(row)
        try:
            case()
        except BaseException as error:
            row["first_error"] = {"type": type(error).__name__, "message": str(error)}
            raise
        row["complete"] = True
    report["complete"] = True
    return report
