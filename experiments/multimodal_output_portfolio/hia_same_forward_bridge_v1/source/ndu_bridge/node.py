"""Owned hybrid moment-NDU: host moments/root, native residual then pullback."""
from contextlib import contextmanager
from dataclasses import dataclass
import math

from .root_loop import solve_root
from .identity import (NodeInputs, PublicContext, RECORD_BYTE_CAP, ROOT_TOLERANCE, canonical,
                       digest, forward_charge, hash64, hex_words, number,
                       terminal_id, word, words)


@dataclass(frozen=True)
class _SavedNode:
    value: float
    a: float
    b: float
    ell: float
    mass: float
    mean: float
    variance: float
    scale: float
    scale_minus_one: float
    penalty: float
    rhs: float
    residual: float

    def wire(self):
        return {name: f"{word(getattr(self, name)):016x}"
                for name in self.__dataclass_fields__}


class _ForwardTape:
    __slots__ = ("_owner", "_ordinal", "_inputs", "_context", "_record",
                 "_saved", "_forward_id", "_consumed")

    def __init__(self, owner, ordinal, inputs, context, record, saved, forward_id):
        self._owner, self._ordinal = owner, ordinal
        self._inputs, self._context = inputs, context
        self._record, self._saved = record, saved
        self._forward_id, self._consumed = forward_id, False

    @property
    def forward_id(self):
        return self._forward_id

    @property
    def value(self):
        return self._saved.value


def _error(error):
    return {"type": type(error).__name__, "message": str(error)}


class NodeOwner:
    """One owner and the caller's existing charge/checkpoint work port.

    No EpisodeCounter is created. Native must be an admitted retained-image
    port; explicit fault ports are confined to contract-only tests.
    """
    def __init__(self, native, meter, journal, source_binding, session_id):
        hash64(session_id, "session_id")
        if any(not callable(getattr(meter, name, None))
               for name in ("charge", "checkpoint", "reject")):
            raise TypeError("caller charge/checkpoint/reject work port required")
        self.native, self.meter, self.journal = native, meter, journal
        if source_binding.get("retained_image_binding") != native.binding:
            raise ValueError("source binding must name the actual retained-image binding")
        self.source_id = digest("ndu.node.source-binding.v1", source_binding)
        self._source_bytes = canonical(source_binding)
        self.session_id = session_id
        self._token, self._tapes = object(), []
        self.attempts, self.late_errors = [], []
        self.first_error, self.in_flight = None, False
        self.counts = {"forward_started": 0, "forward_completed": 0,
                       "backward_started": 0, "backward_completed": 0,
                       "ingress_started": 0, "ingress_completed": 0,
                       "hybrid_root_calls": 0, "leaf_calls": 0,
                       "structural_units_charged": 0}

    def _event(self, kind, payload):
        self.journal.event(kind, payload)

    @contextmanager
    def _stage(self, kind, charge):
        if self.first_error is not None or self.in_flight:
            raise RuntimeError("owner is failed or in flight; no retry")
        row = {"kind": kind, "ordinal": len(self.attempts), "started": True,
               "complete": False, "published": False, "source_id": self.source_id,
               "session_id": self.session_id, "first_error": None, "steps": []}
        self.attempts.append(row)
        self.in_flight = True
        self.counts[kind+"_started"] += 1
        try:
            self.meter.charge(charge)
            self.counts["structural_units_charged"] += charge
            row["structural_precharge"] = charge
            self.meter.checkpoint()
            self._event("node_"+kind+"_started", {k: v for k, v in row.items() if k != "steps"})
            with self.native.reference_environment():
                yield row
            self.meter.checkpoint()
            row["complete"] = True
            self._event("node_"+kind+"_complete", {
                "ordinal": row["ordinal"], "source_id": self.source_id,
                "forward_id": row.get("forward_id"), "pullback_id": row.get("pullback_id"),
                "complete": True, "published": False, "steps": len(row["steps"]),
                "retained_attempt_sha256": digest("ndu.node.retained-attempt.v1", row)})
            self.counts[kind+"_completed"] += 1
        except BaseException as error:
            row["complete"] = False
            row["first_error"] = _error(error)
            if self.first_error is None:
                self.first_error = {"stage": kind, **_error(error)}
            try:
                self.meter.reject(error)
            except BaseException as later:
                self.late_errors.append({"where": "shared-work-reject", **_error(later)})
            try:
                self._event("node_"+kind+"_failed", {
                    "ordinal": row["ordinal"], "source_id": self.source_id,
                    "forward_id": row.get("forward_id"), "steps": len(row["steps"]),
                    "first_error": row["first_error"], "published": False})
            except BaseException as later:
                self.late_errors.append({"where": "failure-journal", **_error(later)})
            raise
        finally:
            self.in_flight = False

    def _call(self, row, kind, values, expected, label):
        self.meter.checkpoint()
        step = {"kind": kind, "label": label, "input_words": hex_words(values),
                "expected_output_words": None if expected is None else hex_words(expected),
                "native_returned": False, "domain_accepted": False}
        row["steps"].append(step)
        self.counts["leaf_calls"] += 1
        actual = self.native.call(kind, words(values), {
            "session_id": self.session_id, "source_id": self.source_id,
            "attempt_ordinal": row["ordinal"], "input_id": row["input_id"],
            "forward_id": row.get("forward_id"), "step": len(row["steps"])-1,
            "label": label})
        step.update(native_returned=True, receipt=actual)
        self._event("node_leaf_return_retained", {
            "kind": kind, "label": label, "attempt_ordinal": row["ordinal"],
            "native_returned": True, "return_u64": actual["return_u64"],
            "receipt_sha256": digest("ndu.node.native-receipt.v1", actual)})
        if actual["return_u64"] != "0":
            raise ArithmeticError("HIA leaf refused: "+kind+" status="+actual["return_u64"])
        output = tuple(int(value, 16) for value in actual["output_words"])
        if expected is not None and output != words(expected):
            raise ArithmeticError("native/reference ordered F64 word disagreement: "+label)
        if any(not math.isfinite(number(value)) for value in output):
            raise ArithmeticError("nonfinite native success output")
        step["domain_accepted"] = True
        self.meter.checkpoint()
        return tuple(number(value) for value in output)

    def _admit_children(self, inputs, context):
        for ident, kind, receipt, value in zip(context.child_forward_ids, context.child_kinds,
                                               context.child_receipts, inputs.continuations):
            if kind == "external_terminal":
                if ident != terminal_id(receipt, value):
                    raise ValueError("terminal receipt/value content join failed")
                continue
            if receipt:
                raise ValueError("owned child must use the retained actual record, not caller replacement bytes")
            matches = [tape for tape in self._tapes if tape.forward_id == ident]
            if len(matches) != 1 or word(matches[0].value) != word(value):
                raise ValueError("child forward/value is not an actual published node of this owner")
            child = matches[0]
            self._check_content(child)
            if child._context.parameter_snapshot != context.parameter_snapshot:
                raise ValueError("parent/child parameter snapshot bytes differ")

    def forward(self, inputs, context):
        if type(inputs) is not NodeInputs or type(context) is not PublicContext:
            raise TypeError("explicit immutable node inputs and public context required")
        if type(inputs.probabilities) is not tuple or type(inputs.continuations) is not tuple:
            raise TypeError("immutable complete ordered law tuples required")
        count = len(inputs.probabilities)
        if not 1 <= count <= 1024 or len(inputs.continuations) != count:
            raise ValueError("equal bounded atom count required before reservation")
        if len(self._tapes) >= 32:
            raise ValueError("bounded same-owner tape retention cap")
        tape = None
        with self._stage("forward", forward_charge(count)) as row:
            input_wire, context_wire = inputs.wire(), context.wire(count)
            row.update(inputs=input_wire, context=context_wire)
            row["input_id"] = digest("ndu.node.actual-input.v1", {
                "inputs": input_wire, "context": context_wire,
                "source_id": self.source_id, "root_tolerance": ROOT_TOLERANCE.hex()})
            mass = inputs.validate()
            self._admit_children(inputs, context)
            p, y = inputs.probabilities, inputs.continuations
            a, b = 1.0+inputs.delta*inputs.rho, inputs.delta*inputs.lam
            if not a > b >= 0 or not all(math.isfinite(v) for v in (a, b)):
                raise ArithmeticError("nonrepresentable driver coefficients")
            mean = math.fsum(pi*yi for pi, yi in zip(p, y))
            variance = math.fsum(pi*(yi-mean)**2 for pi, yi in zip(p, y))
            scale = math.sqrt(1.0+variance/inputs.delta)
            scale_minus_one = (variance/inputs.delta)/(scale+1.0)
            penalty = inputs.beta*variance/(scale+1.0)
            rhs = math.fsum((mean, -penalty, inputs.additive_reward))
            if not all(math.isfinite(v) for v in (mean, variance, scale, scale_minus_one,
                                                   penalty, rhs)):
                raise ArithmeticError("nonfinite complete moment preparation")
            stats = {"implicit_root_calls": 0, "implicit_iterations": 0,
                     "maximum_observed_root_residual": 0.0}
            row["hybrid_root"] = {"started": True, "returned": False, "stats": stats,
                "control_parent": "frozen_reference/scalar_control.py",
                "scope": "host loop/bracket/transcendentals; HIA residual/slope/Newton division"}
            self.counts["hybrid_root_calls"] += 1
            value, residual, iterations, h_native, ell = solve_root(self, row, rhs, a, b, stats)
            row["hybrid_root"].update(returned=True, value_hex=f"{word(value):016x}",
                                    residual_hex=f"{word(residual):016x}", iterations=iterations)
            if not -inputs.bound <= value <= 0:
                raise ValueError("actual solved value left original [-M,0] domain")
            row["witnesses"] = {"provider": "pinned-host-Python-reference",
                "fields": ["mass", "mean", "variance", "scale", "scale_minus_one",
                           "penalty", "rhs", "V", "a", "b", "logcosh_V"],
                "words": hex_words((mass, mean, variance, scale, scale_minus_one,
                                    penalty, rhs, value, a, b, ell)),
                "root_residual_hex": f"{word(residual):016x}",
                "full_covariance_moment": True, "native_transcendentals": False}
            r_native = residual
            threshold = ROOT_TOLERANCE*(1.0+abs(value))
            row["residual_gate"] = {"native_h_hex": f"{word(h_native):016x}",
                "native_residual_hex": f"{word(r_native):016x}",
                "threshold_hex": f"{word(threshold):016x}",
                "accepted": abs(r_native) <= threshold,
                "no_pullback_before_final_acceptance": True,
                "each_newton_slope_follows_its_own_residual_gate": True}
            if abs(r_native) > threshold:
                raise ArithmeticError("actual final residual gate rejected")
            # Acceptance does not require tanh or native slope/division/VJP.
            saved = _SavedNode(value, a, b, ell, mass, mean, variance, scale,
                               scale_minus_one, penalty, rhs, r_native)
            record = {"input_id": row["input_id"], "inputs": input_wire,
                      "context": context_wire, "witnesses": row["witnesses"],
                      "residual_gate": row["residual_gate"], "saved": saved.wire(),
                      "source_id": self.source_id, "session_id": self.session_id,
                      "ordinal": len(self._tapes), "hybrid_root": row["hybrid_root"],
                      "root_iterations": row["root_iterations"],
                      "residual_receipt": row["steps"][-1]["receipt"]}
            forward_id = digest("ndu.node.actual-forward.v1", record)
            if len(canonical(record)) > RECORD_BYTE_CAP:
                raise ValueError("bounded immutable node record exceeded")
            row["forward_id"] = forward_id
            tape = _ForwardTape(self._token, len(self._tapes), inputs, context,
                                record, saved, forward_id)
        self._tapes.append(tape)
        row["published"] = True
        return tape

    def _locate_tape(self, tape, expected_forward_id):
        hash64(expected_forward_id, "expected_forward_id")
        if (type(tape) is not _ForwardTape or tape._owner is not self._token
                or not 0 <= tape._ordinal < len(self._tapes)
                or self._tapes[tape._ordinal] is not tape or tape._consumed):
            raise ValueError("live same-owner unconsumed tape required; JSON is not a tape")
        if tape.forward_id != expected_forward_id:
            raise ValueError("backward forward identity mismatch")

    def _check_content(self, tape):
        if (tape._record.get("source_id") != self.source_id
                or tape._record.get("session_id") != self.session_id):
            raise ValueError("retained source/session binding changed")
        if digest("ndu.node.actual-forward.v1", tape._record) != tape.forward_id:
            raise ValueError("retained forward record changed")
        if tape._inputs.wire() != tape._record["inputs"]:
            raise ValueError("retained input content changed")
        if tape._context.wire(len(tape._inputs.probabilities)) != tape._record["context"]:
            raise ValueError("retained public/parameter/child context changed")
        if tape._saved.wire() != tape._record["saved"]:
            raise ValueError("saved root/moment words changed")

    def backward(self, tape, seed, *, expected_forward_id):
        from .pullback import backward
        return backward(self, tape, seed, expected_forward_id=expected_forward_id)
