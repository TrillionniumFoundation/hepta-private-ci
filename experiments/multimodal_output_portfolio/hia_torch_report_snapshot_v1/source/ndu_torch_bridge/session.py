"""Typed CPU-f64 graph handles; original numeric NodeOwner is unchanged."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import math

import torch

from ndu_bridge.identity import PublicContext, canonical, digest, hex_words, terminal_id


@dataclass(frozen=True)
class NodeTensor:
    value: torch.Tensor
    forward_id: str


@dataclass(frozen=True)
class TerminalTensor:
    value: torch.Tensor
    receipt: bytes


def tensor_wire(tensor, limit=1024):
    if (not isinstance(tensor, torch.Tensor) or tensor.device.type != "cpu"
            or tensor.dtype != torch.float64 or tensor.layout != torch.strided
            or not tensor.is_contiguous()):
        raise TypeError("dense contiguous CPU float64 tensor required")
    count = tensor.numel()
    if not 1 <= count <= limit:
        raise ValueError("bounded nonempty tensor required")
    version = int(tensor._version)
    shape, requires_grad = list(tensor.shape), bool(tensor.requires_grad)
    values = tuple(tensor.detach().reshape(-1).tolist())
    if any(type(x) is not float or not math.isfinite(x) for x in values):
        raise ValueError("finite actual binary64 tensor values required")
    if (version != int(tensor._version) or shape != list(tensor.shape)
            or requires_grad != bool(tensor.requires_grad)):
        raise RuntimeError("tensor changed during bounded snapshot")
    return {"shape": shape, "dtype": "float64", "device": "cpu",
            "version": version, "requires_grad": requires_grad,
            "object_id": str(id(tensor)), "words": hex_words(values)}


def _error(error):
    return {"type": type(error).__name__, "message": str(error)}


class TorchSession:
    """Borrow an existing owner/meter; never authenticate upstream law truth."""
    def __init__(self, owner, parameters, guard_reservation):
        self.owner, self.guard_reservation = owner, guard_reservation
        self._parameters, self._handles, self.calls, self.pullbacks = [], [], [], []
        self.first_error, self.late_errors = None, []
        self.guard_units, self.snapshot_words = 0, 0
        self.counts = {"guards_started": 0, "guards_completed": 0,
                       "forward_started": 0, "forward_completed": 0,
                       "backward_entered": 0, "backward_completed": 0}
        if not callable(guard_reservation):
            raise TypeError("existing aggregate guard reservation required")
        with self.guard("parameter-registration", 512) as row:
            if (type(parameters) is not tuple or not 1 <= len(parameters) <= 16
                    or any(type(x) is not tuple or len(x) != 2 for x in parameters)):
                raise TypeError("ordered named actual parameter tuple required")
            names, total = set(), 0
            for name, tensor in parameters:
                if (type(name) is not str or not name.isascii()
                        or not 1 <= len(name) <= 64 or name in names):
                    raise ValueError("unique bounded ASCII parameter name required")
                if not isinstance(tensor, torch.Tensor) or total+tensor.numel() > 512:
                    raise ValueError("total parameter snapshot cap before copy")
                wire = self.snapshot(tensor, 512)
                total += len(wire["words"])
                if total > 512:
                    raise ValueError("total parameter snapshot cap")
                names.add(name)
                self._parameters.append({"name": name, "tensor": tensor, "wire": wire})
            self.parameter_bytes = canonical({
                "schema": "ndu.torch.actual-parameter-snapshot.v1",
                "parameters": [{"name": x["name"], "tensor": x["wire"]}
                               for x in self._parameters]})
            row["parameter_snapshot"] = self.parameter_bytes.decode("ascii")

    def snapshot(self, tensor, limit=1024):
        wire = tensor_wire(tensor, limit)
        self.snapshot_words += len(wire["words"])
        return wire

    def reject(self, phase, error, row=None):
        item = {"stage": "torch:"+phase, **_error(error)}
        if self.first_error is None:
            self.first_error = item
        if self.owner.first_error is None:
            self.owner.first_error = item
        if row is not None:
            row.update(complete=False, first_error=item)
        try:
            self.owner.meter.reject(error)
        except BaseException as late:
            self.late_errors.append({"where": "episode-reject", **_error(late)})
        try:
            self.owner.journal.event("torch_adapter_rejected", item)
        except BaseException as late:
            self.late_errors.append({"where": "rejection-journal", **_error(late)})

    @contextmanager
    def guard(self, phase, words):
        if self.owner.first_error is not None or self.owner.in_flight:
            raise RuntimeError("failed or in-flight same episode; no retry")
        if type(words) is not int or not 0 <= words <= 4096:
            raise ValueError("bounded guard reservation")
        units = 128+16*words
        row = {"kind": "torch_guard", "phase": phase, "started": True,
               "complete": False, "first_error": None}
        self.owner.attempts.append(row)
        self.owner.in_flight = True
        self.counts["guards_started"] += 1
        self.owner.counts["ingress_started"] += 1
        try:
            self.owner.meter.charge(units)
            self.owner.counts["structural_units_charged"] += units
            row["structural_precharge"] = units
            self.guard_units += units
            self.guard_reservation(units)
            self.owner.meter.checkpoint()
            self.owner.journal.event("torch_guard_started", dict(row))
            # Guard copies/versions do not enter the native floating environment.
            # A user graph/version rejection poisons this episode, not all images.
            yield row
            self.owner.meter.checkpoint()
            row["complete"] = True
            self.owner.journal.event("torch_guard_complete", {
                "phase": phase, "retained_guard": digest("ndu.torch.guard.v1", row)})
            self.counts["guards_completed"] += 1
            self.owner.counts["ingress_completed"] += 1
        except BaseException as error:
            self.reject(phase, error, row)
            raise
        finally:
            self.owner.in_flight = False

    def guard_words(self, extra=0):
        return sum(len(x["wire"]["words"]) for x in self._parameters)+len(self._handles)+extra

    def check_parameters(self, row):
        observed = []
        row["parameter_checks"] = observed
        for record in self._parameters:
            if list(record["tensor"].shape) != record["wire"]["shape"]:
                raise RuntimeError("registered shared parameter shape/version changed")
            wire = self.snapshot(record["tensor"], len(record["wire"]["words"]))
            observed.append({"name": record["name"], "tensor": wire})
            if wire != record["wire"]:
                raise RuntimeError("registered shared parameter version/content changed")

    def check_handles(self, row):
        observed = []
        row["handle_checks"] = observed
        for record in self._handles:
            handle = record["handle"]
            if handle.value is not record["tensor"]:
                raise ValueError("registered handle tensor identity changed")
            wire = self.snapshot(record["tensor"], 1)
            observed.append({"kind": record["kind"], "tensor": wire})
            if wire != record["wire"]:
                raise RuntimeError("registered node/terminal tensor version/content changed")
            if record["kind"] == "node" and handle.forward_id != record["forward_id"]:
                raise ValueError("registered forward ID changed")
            if record["kind"] == "terminal" and handle.receipt != record["receipt"]:
                raise ValueError("registered terminal receipt changed")

    def terminal(self, tensor, receipt):
        with self.guard("terminal-registration", self.guard_words(1)) as row:
            self.check_parameters(row)
            if (type(receipt) is not bytes or not 1 <= len(receipt) <= 4096
                    or len(self._handles) >= 64):
                raise ValueError("bounded immutable terminal receipt/handle required")
            wire = self.snapshot(tensor, 1)
            if wire["shape"] != []:
                raise ValueError("terminal must be a scalar tensor")
            handle = TerminalTensor(tensor, receipt)
            record = {"handle": handle, "tensor": tensor, "wire": wire,
                      "kind": "terminal", "receipt": receipt}
            row["terminal"] = {"tensor": wire, "receipt_hex": receipt.hex()}
        self._handles.append(record)
        return handle

    def _child(self, handle):
        matches = [row for row in self._handles if row["handle"] is handle]
        if len(matches) != 1:
            raise ValueError("child is not the exact privately registered handle")
        return matches[0]

    def node(self, probabilities, children, driver, *, bound, public_history,
             action_receipt, clock_receipt, law_source, law_role):
        from .autograd import apply_node
        try:
            if type(children) is not tuple or not 1 <= len(children) <= 1024:
                raise ValueError("bounded ordered child handles required")
            with self.guard("typed-child-assembly", self.guard_words(2*len(children)+5)) as row:
                self.check_parameters(row)
                self.check_handles(row)
                if len(self._handles) >= 64:
                    raise ValueError("finite typed handle retention cap")
                if not torch.is_grad_enabled():
                    raise RuntimeError("typed child assembly requires enabled autograd")
                records = [self._child(handle) for handle in children]
                # Stack outside custom Function.forward preserves the child edge.
                y = torch.stack(tuple(record["tensor"] for record in records))
                ids, kinds, receipts = [], [], []
                for record in records:
                    if record["kind"] == "node":
                        ids.append(record["forward_id"])
                        kinds.append("owned_node")
                        receipts.append(b"")
                    else:
                        from ndu_bridge.identity import number
                        value = number(int(record["wire"]["words"][0], 16))
                        ids.append(terminal_id(record["receipt"], value))
                        kinds.append("external_terminal")
                        receipts.append(record["receipt"])
                context = PublicContext(
                    public_history, action_receipt, clock_receipt,
                    self.parameter_bytes, law_source, tuple(ids), law_role,
                    tuple(kinds), tuple(receipts))
                row["child_ids"], row["child_kinds"] = ids, kinds
                row["assembled_y"] = self.snapshot(y)
            slot = {"count": len(children)}
            value = apply_node(probabilities, y, driver, bound, context, self, slot)
            with self.guard("node-output-registration", self.guard_words(1)) as row:
                self.check_parameters(row)
                wire = self.snapshot(value, 1)
                if wire["shape"] != [] or wire["words"] != [slot["value_word"]]:
                    raise ArithmeticError("actual returned tensor/root word join failed")
                handle = NodeTensor(value, slot["forward_id"])
                record = {"handle": handle, "tensor": value, "wire": wire,
                          "kind": "node", "forward_id": slot["forward_id"]}
                row["node_output"] = {"tensor": wire, "forward_id": slot["forward_id"]}
            self._handles.append(record)
            return handle
        except BaseException as error:
            if self.first_error is None:
                self.reject("node-adapter", error)
            raise

    def report(self):
        return deepcopy({"counts": dict(self.counts), "guard_units": self.guard_units,
                "snapshot_words": self.snapshot_words,
                "first_error": self.first_error, "late_errors": list(self.late_errors),
                "parameter_snapshot": getattr(self, "parameter_bytes", b"").decode("ascii"),
                "calls": list(self.calls), "pullbacks": list(self.pullbacks),
                "handle_records": [{"kind": x["kind"], "tensor": x["wire"],
                                    "forward_id": x.get("forward_id"),
                                    "receipt_hex": x.get("receipt", b"").hex()}
                                   for x in self._handles],
                "upstream_truth_or_model_training_certified": False})
