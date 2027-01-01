"""Terminal-only mixture of two actual decoder prefixes. SOURCE_ONLY.

No target/input/quality table, optimizer, H, RNG or model call is used.
The owner retains private tensors and failure prefixes in finally.
Trusted single-threaded API; not an authority or Python sandbox.
"""
from dataclasses import dataclass
from fractions import Fraction
import torch
from context_stream import ContextStream
from training_models import tensor_identity
from composite_refinement import KINDS, MACS

WEIGHT_BITS = 16
WEIGHT_DENOMINATOR = 1 << WEIGHT_BITS
SHAPES = {"image": (1, 28, 28), "speech": (1, 4096)}
BOUNDS = {"image": (0., 1.), "speech": (-1., 1.)}


def _sha(value):
    return (type(value) is str and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


@dataclass(frozen=True)
class BlendTariff:
    clone_byte_price: Fraction
    multiply_element_price: Fraction
    add_element_price: Fraction
    clamp_element_price: Fraction
    prepaid_setup_fee: Fraction
    prepaid_setup_invoice_sha256: str

    def __post_init__(self):
        prices = (self.clone_byte_price, self.multiply_element_price,
                  self.add_element_price, self.clamp_element_price)
        if any(type(v) is not Fraction or v <= 0
               or max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > 256
               for v in prices):
            raise ValueError("explicit positive declared copy and mixture tariffs")
        if (type(self.prepaid_setup_fee) is not Fraction
                or self.prepaid_setup_fee < 0
                or max(abs(self.prepaid_setup_fee.numerator).bit_length(),
                       self.prepaid_setup_fee.denominator.bit_length()) > 256
                or not _sha(self.prepaid_setup_invoice_sha256)):
            raise ValueError("whole prepaid setup invoice, not measured hardware cost")


class TerminalOutputBlend:
    def __init__(self, generation, tariff):
        if not _sha(generation) or type(tariff) is not BlendTariff:
            raise ValueError("frozen generation and exact blend tariff")
        self.generation, self.tariff = generation, tariff
        self.assets = {kind: [] for kind in KINDS}
        self._private, self._bound = {}, {}
        self._prepared, self._prepared_bound = None, None
        self.journal = {
            "status": "CREATED", "generation": generation,
            "capture_attempts": [], "operations": [], "first_error": None,
            "commit_effect": False, "target_reads": 0, "model_calls": 0,
            "H_calls": 0, "isqrt_calls": 0,
            "clone_bytes_completed": 0,
            "multiply_elements_completed": 0, "add_elements_completed": 0,
            "clamp_elements_completed": 0, "validation_checks_completed": 0,
            "prepaid_setup_invoice_sha256": tariff.prepaid_setup_invoice_sha256,
            "prepaid_setup_fee_declared_in_original_extra_setup": tariff.prepaid_setup_fee,
            "prepaid_setup_fee_charged_again_by_this_port": Fraction(0),
            "cost_scope": "DECLARED_TARIFF_UNPRICED_HOST_MEMORY_IO_REMAINS",
            "complete_physical_cost_established": False,
            "external_prepaid_setup_application_verified_by_this_port": False,
            "live_numeric_bridge": "PENDING_IEEE_KERNEL_OR_SAVED_WORD_VALIDATION",
            "conditional_element_roundoff_bound": Fraction(1, 1 << 51),
            "original_value_graph_compatible_without_new_terminal_backup": False,
        }

    def abort(self, error):
        if self.journal["first_error"] is None:
            self.journal["first_error"] = {
                "type": type(error).__name__, "message": str(error)}
        for row in self.journal["operations"]:
            if row["status"] in ("STARTED", "RETURNED"):
                row["failed_partial_kernel_work_unknown"] = row["status"] == "STARTED"
                row["status"] = "FAILED"
                row["error_type"], row["error"] = type(error).__name__, str(error)
        for row in self.journal["capture_attempts"]:
            if row["status"] == "STARTED":
                row.update(status="FAILED", error_type=type(error).__name__, error=str(error))
        self.journal["status"] = "FAILED"
        self.journal["declared_port_fee"] = self.completed_fee()

    def _no_graph(self):
        if torch.is_grad_enabled() or torch.is_inference_mode_enabled():
            raise ValueError("no_grad with versioned ordinary tensors required")

    def _valid(self, kind, value, bounded=True):
        if (kind not in KINDS or type(value) is not torch.Tensor
                or tuple(value.shape) != SHAPES[kind]
                or value.device.type != "cpu" or value.dtype != torch.float64
                or not bool(torch.isfinite(value).all())):
            raise ValueError("one finite CPU binary64 modality-shaped output")
        lo, hi = BOUNDS[kind]
        if bounded and not bool(((value >= lo) & (value <= hi)).all()):
            raise ValueError("explicit decoder asset/output range")
        self.journal["validation_checks_completed"] += 1

    def _bind(self, kind, value):
        self._valid(kind, value)
        return (id(value), value._version, tensor_identity(value))

    def _check_bound(self, kind, value, binding):
        if self._bind(kind, value) != binding:
            raise ValueError("output identity/version/content changed")

    def observe_start(self, outputs):
        if self.journal["status"] != "CREATED" or set(outputs) != set(KINDS):
            raise ValueError("one initial live output observation")
        self._no_graph()
        self._bound = {k: self._bind(k, outputs[k]) for k in KINDS}
        self.journal["initial_nonasset_outputs"] = {
            k: self._bound[k][2] for k in KINDS}
        self.journal["status"] = "COLLECTING"

    def check_current(self, outputs):
        if self.journal["status"] != "COLLECTING" or set(outputs) != set(KINDS):
            raise ValueError("an unsealed bank and current output pair")
        for kind in KINDS:
            self._check_bound(kind, outputs[kind], self._bound[kind])

    def _clone(self, key, kind, value):
        self._valid(kind, value)
        before = self._bind(kind, value)
        count = value.numel() * value.element_size()
        row = {"phase": "CLONE", "key": key, "status": "STARTED",
               "bytes_requested": count, "bytes_completed": 0}
        self.journal["operations"].append(row)
        result = value.detach().clone(memory_format=torch.contiguous_format)
        self._private[key] = result
        row.update(status="RETURNED", bytes_completed=count)
        self.journal["clone_bytes_completed"] += count
        self._valid(kind, result)
        self._check_bound(kind, value, before)
        if tensor_identity(result) != before[2] or result.data_ptr() == value.data_ptr():
            raise ValueError("independent exact output clone")
        row.update(status="SUCCEEDED", identity=tensor_identity(result))
        return result

    def capture_successful_tick(self, row, outputs, streams):
        if self.journal["status"] != "COLLECTING" or row.get("status") != "SUCCEEDED":
            raise ValueError("capture only a successful live tick")
        self._no_graph()
        enabled = tuple(k for k, b in zip(KINDS, row["mask"]) if b)
        if tuple(row["selected_modalities_completed"]) != enabled:
            raise ValueError("complete actual selected decoder prefix")
        for kind in KINDS:
            if kind not in enabled:
                self._check_bound(kind, outputs[kind], self._bound[kind])
        for kind in enabled:
            attempt = {"kind": kind, "tick_index": row["index"], "status": "STARTED"}
            self.journal["capture_attempts"].append(attempt)
            if sum(map(len, self.assets.values())) >= 2:
                raise ValueError("original two-advance live budget")
            stream = streams[kind]
            prefix = getattr(row["state_after"], kind + "_steps")
            if type(stream) is not ContextStream or stream.generation != self.generation:
                raise ValueError("actual ContextStream generation")
            if len(stream.events) < 2 or stream.slot != prefix or prefix not in (1, 2):
                raise ValueError("actual first or second live decoder prefix")
            advance, decode = stream.events[-2:]
            if (advance.get("phase") != "advance" or decode.get("phase") != "decode"
                    or advance.get("status") != "SUCCEEDED"
                    or decode.get("status") != "SUCCEEDED"
                    or advance.get("slot_after") != prefix
                    or decode.get("slot_after") != prefix
                    or decode.get("index") != advance.get("index") + 1
                    or decode.get("declared_dense_macs_for_completed_call") != MACS[kind]["decode"]
                    or advance.get("declared_dense_macs_for_completed_call") != MACS[kind]["advance"]
                    or prefix != len(self.assets[kind]) + 1):
                raise ValueError("actual advance/decode receipt chain")
            key = kind + ".decoder_prefix." + str(prefix)
            tensor = self._clone(key, kind, outputs[kind])
            binding = self._bind(kind, tensor)
            asset = {"key": key, "prefix": prefix, "tick_index": row["index"],
                     "advance": dict(advance), "decode": dict(decode),
                     "binding": binding, "tensor": tensor}
            self.assets[kind].append(asset)
            self._bound[kind] = self._bind(kind, outputs[kind])
            attempt.update(status="SUCCEEDED", key=key, prefix=prefix,
                           identity=binding[2], asset_origin="ACTUAL_DECODER_ONLY")

    def _operation(self, phase, key, kind, function, bounded=False):
        count = SHAPES[kind][-1] * (28 if kind == "image" else 1)
        row = {"phase": phase, "key": key, "status": "STARTED",
               "elements_requested": count, "elements_completed": 0}
        self.journal["operations"].append(row)
        result = function()
        self._private[key] = result
        row.update(status="RETURNED", elements_completed=count)
        self.journal[phase.lower() + "_elements_completed"] += count
        self._valid(kind, result, bounded=bounded)
        row.update(status="SUCCEEDED", identity=tensor_identity(result))
        return result

    def prepare(self, kind, weight_numerator, outputs):
        self.check_current(outputs)
        self._no_graph()
        if (kind not in KINDS or type(weight_numerator) is not int
                or not 0 <= weight_numerator <= WEIGHT_DENOMINATOR):
            raise ValueError("one modality and a dyadic weight numerator")
        if (len(self.assets[kind]) != 2
                or [a["prefix"] for a in self.assets[kind]] != [1, 2]
                or sum(map(len, self.assets.values())) != 2):
            raise ValueError("UNSUPPORTED: two real prefixes of the same modality required")
        for k in KINDS:
            for asset in self.assets[k]:
                self._check_bound(k, asset["tensor"], asset["binding"])
        # All admissions precede sealing and all arithmetic. No retry after seal.
        self.journal.update(
            status="SEALED", selected_kind=kind,
            weight_numerator=weight_numerator, weight_denominator=WEIGHT_DENOMINATOR,
            source_asset_keys=[a["key"] for a in self.assets[kind]],
            all_assets_completed_before_control_application=True,
            no_hidden_or_gate_feedback=True,
        )
        other = "speech" if kind == "image" else "image"
        retained = self._clone("unmixed." + other, other, outputs[other])
        first, second = (a["tensor"] for a in self.assets[kind])
        w0 = (WEIGHT_DENOMINATOR - weight_numerator) / WEIGHT_DENOMINATOR
        w1 = weight_numerator / WEIGHT_DENOMINATOR
        self.journal["weight_binary64_hex"] = (w0.hex(), w1.hex())
        if w0 + w1 != 1. or not (0. <= w0 <= 1. and 0. <= w1 <= 1.):
            raise ArithmeticError("exactly normalized representable dyadic weights")
        self.journal["distinct_asset_values"] = not bool(torch.equal(first, second))
        # Separate eager operations: no endpoint shortcut and no fused lerp.
        left = self._operation("MULTIPLY", "mix.left", kind, lambda: first.mul(w0))
        right = self._operation("MULTIPLY", "mix.right", kind, lambda: second.mul(w1))
        total = self._operation("ADD", "mix.sum", kind, lambda: left.add(right))
        lo, hi = BOUNDS[kind]
        mixed = self._operation("CLAMP", "mix.output", kind,
                                lambda: total.clamp(min=lo, max=hi), bounded=True)
        for k in KINDS:
            for asset in self.assets[k]:
                self._check_bound(k, asset["tensor"], asset["binding"])
        # Source live outputs are unchanged while sealed.
        for k in KINDS:
            self._check_bound(k, outputs[k], self._bound[k])
        self._prepared = {kind: mixed, other: retained}
        self._prepared_bound = {k: self._bind(k, self._prepared[k]) for k in KINDS}
        self.journal.update(
            status="MIXED", prepared_output_identities={
                k: self._prepared_bound[k][2] for k in KINDS},
            declared_port_fee=self.completed_fee(),
            numeric_equality_with_real_convex_combination_established=False)
        return dict(self._prepared)

    def check_prepared(self, outputs):
        if self.journal["status"] != "MIXED" or set(outputs) != set(KINDS):
            raise ValueError("one complete prepared output pair")
        for kind in KINDS:
            self._check_bound(kind, outputs[kind], self._prepared_bound[kind])

    def note_commit(self):
        if self.journal["status"] != "MIXED":
            raise ValueError("commit only once after successful preparation")
        self._bound = self._prepared_bound
        self.journal.update(status="COMMITTED", commit_effect=True)

    def check_committed(self, outputs):
        if self.journal["status"] != "COMMITTED" or set(outputs) != set(KINDS):
            raise ValueError("one committed pair awaiting evaluation")
        for kind in KINDS:
            self._check_bound(kind, outputs[kind], self._bound[kind])

    def completed_fee(self):
        j, t = self.journal, self.tariff
        return (j["clone_bytes_completed"] * t.clone_byte_price
                + j["multiply_elements_completed"] * t.multiply_element_price
                + j["add_elements_completed"] * t.add_element_price
                + j["clamp_elements_completed"] * t.clamp_element_price)

    def private_tensors_to_retain(self):
        """Owner saves full private bytes for success and failure prefixes."""
        return dict(self._private)
