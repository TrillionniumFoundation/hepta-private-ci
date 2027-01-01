"""Full-input token consumer for the pinned two-layer HCSN; SOURCE_ONLY.

A new plant and clock. Old input_projection and ContextHead remain checkpoint
members but are not called. Only decoder outputs are returned as reconstructions.
"""
from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import json
import sys
import time
import torch
from context_stream import ContextHead, ContextStream, file_digest, finite64
from frozen_input_bank import FrozenInputBank, SHAPES, ELEMENTS, canonical, hex_sha

CONTEXT_SOURCE_SHA256 = "6de4820634392621a6a8192baaa65345174ee99865b89622f62bfbd8411021f1"
PLANT = "hepta.full-input-token-context.v1"
WORK_KEYS = (
    "admission_calls", "validated_input_words", "copied_bytes",
    "bank_retained_bytes", "token_read_bytes", "integrity_read_bytes",
    "recurrent_calls", "decoder_calls", "dense_macs",
    "initialized_state_bytes", "logical_state_commit_bytes", "state_evidence_retained_bytes",
    "read_evidence_retained_bytes", "output_retained_bytes",
)
DECODE_MACS = {"image": 58368, "speech": 270336}
FULL_PARAMETER_BYTES = {"image": 778368, "speech": 2804736}


def _raw(value):
    return value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()


def _fraction(value):
    return [str(value.numerator), str(value.denominator)]


@dataclass(frozen=True)
class InputBankTariff:
    """Exact tariffs and one assigned prepaid share, not measured hardware prices."""
    prices: tuple
    prepaid_shared_model_fee: Fraction
    prepaid_shared_model_invoice_sha256: str

    def validate(self):
        if (type(self.prices) is not tuple or len(self.prices) != len(WORK_KEYS) or
                tuple(k for k, _ in self.prices) != WORK_KEYS):
            raise ValueError("one ordered price for every explicit work category")
        for _, value in self.prices:
            if (type(value) is not Fraction or value <= 0 or
                    max(value.numerator.bit_length(), value.denominator.bit_length()) > 256):
                raise ValueError("strictly positive bounded exact work prices")
        fee = self.prepaid_shared_model_fee
        if (type(fee) is not Fraction or fee < 0 or
                max(fee.numerator.bit_length(), fee.denominator.bit_length()) > 256 or
                not hex_sha(self.prepaid_shared_model_invoice_sha256)):
            raise ValueError("whole shared-model setup invoice and exact prepaid fee")

    def manifest(self):
        return dict(prices={k: _fraction(v) for k, v in self.prices},
                    prepaid_shared_model_fee=_fraction(self.prepaid_shared_model_fee),
                    prepaid_shared_model_invoice_sha256=self.prepaid_shared_model_invoice_sha256,
                    invoice_application_verified_here=False,
                    prepaid_fee_is_assigned_to_this_stream=True,
                    whole_invoice_must_be_paid_once_or_split_before_multi_stream_use=True,
                    prices_are_declared_tariffs_not_measured_hardware_cost=True)


class InputBankContextStream:
    """Single-threaded trusted API; one capture, ordered reads, one terminal decode.

    Parameters and their requires_grad flags remain unchanged. Grad mode is fixed
    per episode; a future training driver may backpropagate from reconstruction,
    but original active-gradient and optimizer qualifications do not transfer.
    """
    def __init__(self, model, head, kind, parent_generation, checkpoint_container_sha256,
                 expected_full_state, expected_configuration, read_budget, tariff):
        if kind not in ELEMENTS or type(read_budget) is not int or not 1 <= read_budget <= 128:
            raise ValueError("fixed modality and bounded read budget")
        if not hex_sha(parent_generation) or not hex_sha(checkpoint_container_sha256):
            raise ValueError("pinned ancestor generation and original checkpoint container")
        if type(tariff) is not InputBankTariff:
            raise TypeError("exact new-plant tariff")
        tariff.validate()
        if type(expected_full_state) is not dict or len(expected_full_state) != 24:
            raise ValueError("complete 22 original model plus 2 head tensor registry")
        self.model, self.head, self.kind = model, head, kind
        self.parent_generation = parent_generation
        self.checkpoint_container_sha256 = checkpoint_container_sha256
        self.expected_state_json = canonical(expected_full_state)
        if type(expected_configuration) is not dict:
            raise ValueError("frozen complete original configuration")
        self.expected_configuration_json = canonical(expected_configuration)
        self._read_budget, self.tariff = read_budget, tariff
        self._events = []
        self._started = {k: 0 for k in WORK_KEYS}
        self._completed = {k: 0 for k in WORK_KEYS}
        self._poisoned, self._closed, self._admitted = False, False, False
        self._bank, self._states, self._state_records = None, None, None
        self._state_words = None
        self._state_history, self._consumed_history = [], []
        self._versions, self._configuration, self._grad_mode = None, None, None
        self._cursor, self._generation = 0, None
        self._terminal_words, self._terminal_identity = None, None
        self._first_error = None
        self._failure_observation, self._failure_state_words = None, None
        self._contract_json = self._current_contract()

    @property
    def read_budget(self):
        return self._read_budget

    @property
    def generation(self):
        return self._generation

    def _current_contract(self):
        return canonical(dict(kind=self.kind, parent_generation=self.parent_generation,
                              checkpoint_container_sha256=self.checkpoint_container_sha256,
                              expected_full_state_sha256=hashlib.sha256(self.expected_state_json).hexdigest(),
                              expected_configuration_sha256=hashlib.sha256(self.expected_configuration_json).hexdigest(),
                              read_budget=self.read_budget, tariff=self.tariff.manifest()))

    def _meter(self, row, label, units, body):
        if any(k not in WORK_KEYS or type(v) is not int or v < 0 for k, v in units.items()):
            raise ValueError("explicit nonnegative integer work units")
        stage = dict(label=label, units=dict(units), status="STARTED")
        row["stages"].append(stage)
        for key, value in units.items():
            self._started[key] += value
        try:
            result = body()
        except BaseException as error:
            stage.update(status="FAILED_WORK_PREFIX_UNKNOWN",
                         error_type=type(error).__name__, error=str(error))
            raise
        for key, value in units.items():
            self._completed[key] += value
        stage["status"] = "COMPLETED"
        return result

    def _tensor_record(self, row, label, value):
        if not finite64(value) or not value.is_contiguous():
            raise ValueError("finite contiguous CPU binary64 tensor")
        nbytes = value.numel() * 8
        def copy_and_hash():
            words = _raw(value)
            return words, hashlib.sha256(words).hexdigest()
        words, word_sha = self._meter(row, label, dict(copied_bytes=nbytes,
                                                      integrity_read_bytes=nbytes),
                                     copy_and_hash)
        identity = dict(shape=list(value.shape), dtype=str(value.dtype),
                        device=str(value.device), sha256=word_sha)
        return identity, words

    def _parameters_and_buffers(self):
        result = [(self.kind + "." + n, p) for n, p in self.model.named_parameters()]
        result += [(self.kind + ".context_head." + n, p) for n, p in self.head.named_parameters()]
        result += [(self.kind + ".buffer." + n, p) for n, p in self.model.named_buffers()]
        result += [(self.kind + ".context_head.buffer." + n, p) for n, p in self.head.named_buffers()]
        return result

    def _current_versions(self):
        return tuple((n, id(p), p._version, p.requires_grad, str(p.dtype), str(p.device))
                     for n, p in self._parameters_and_buffers())

    def _current_configuration(self):
        return canonical(dict(model=self.model.configuration, stem=asdict(self.model.stem.config),
                              head=dict(kind=self.head.kind, seed=self.head.seed, steps=self.head.steps),
                              model_training=[m.training for m in self.model.modules()],
                              head_training=[m.training for m in self.head.modules()]))

    def _check_parameters(self, row):
        if self._current_versions() != self._versions or self._current_configuration() != self._configuration:
            raise ValueError("checkpoint objects, flags, configuration or values changed")
        values = {}
        items = [(self.kind + "." + n, v) for n, v in self.model.state_dict().items()]
        items += [(self.kind + ".context_head." + n, v) for n, v in self.head.state_dict().items()]
        if len(items) != 24 or sum(v.numel() * v.element_size() for _, v in items) != FULL_PARAMETER_BYTES[self.kind]:
            raise ValueError("exact complete checkpoint tensor allocation")
        for name, value in items:
            values[name], _ = self._tensor_record(row, "checkpoint-integrity:" + name, value)
        if canonical(values) != self.expected_state_json:
            raise ValueError("actual full parameter words differ from frozen checkpoint registry")

    def _state_snapshot(self, row, states):
        result, words = [], []
        if type(states) is not tuple or len(states) != 2:
            raise ValueError("two private original HCSN state pairs")
        for layer, pair in enumerate(states):
            if type(pair) is not tuple or len(pair) != 2:
                raise ValueError("boundary/ready state pair")
            for component, value in enumerate(pair):
                if not finite64(value) or tuple(value.shape) != (1, 32):
                    raise ValueError("single-context width32 fast state")
                identity, raw = self._tensor_record(row, "fast-state:%d:%d" % (layer, component), value)
                result.append((str(id(value)), value._version, identity))
                words.append(raw)
        return tuple(result), tuple(words)

    def _check_states(self, row):
        if self._states is not None:
            observed, _ = self._state_snapshot(row, self._states)
            if observed != self._state_records:
                raise ValueError("private fast state changed outside the committed prefix")

    def _admit(self, row):
        def original_admission():
            if sys.byteorder != "little":
                raise ValueError("explicit little-endian normalized-word ABI")
            if file_digest(ContextStream) != CONTEXT_SOURCE_SHA256:
                raise ValueError("original ContextStream source pin")
            ContextStream(self.model, self.head, self.kind, self.parent_generation)
        self._meter(row, "pinned-original-admission", dict(admission_calls=1), original_admission)
        self._versions = self._current_versions()
        self._configuration = self._current_configuration()
        if self._configuration != self.expected_configuration_json or any(
                not p.requires_grad for p in self.head.parameters()):
            raise ValueError("original configuration and active ContextHead flags")
        self._check_parameters(row)
        self._admitted = True

    def _run(self, phase, body):
        if self._poisoned or self._closed:
            raise RuntimeError("failed or terminal stream cannot continue or retry")
        if len(self._events) >= 130:
            self._poisoned = True
            raise RuntimeError("bounded capture/read/decode journal exhausted")
        row = dict(index=len(self._events), phase=phase, status="STARTED",
                   cursor_before=self._cursor, stages=[], state_commit_started=False,
                   state_commit_effect="NOT_ATTEMPTED", terminal_output_effect="NOT_ATTEMPTED")
        self._events.append(row)
        started = None
        try:
            started = time.monotonic()
            if self._current_contract() != self._contract_json:
                raise ValueError("new plant, budget, checkpoint or tariff contract changed")
            if torch.is_inference_mode_enabled():
                raise ValueError("versioned tensors required; use no_grad for inference")
            mode = torch.is_grad_enabled()
            if self._grad_mode is None:
                self._grad_mode = mode
            elif mode != self._grad_mode:
                raise ValueError("fixed autograd mode within one new-plant episode")
            if self._admitted:
                self._check_parameters(row)
                self._check_states(row)
            result = body(row)
            self._check_parameters(row)
            self._check_states(row)
            row.update(status="SUCCEEDED", cursor_after=self._cursor)
            return result
        except BaseException as error:
            self._poisoned = True
            issue = dict(type=type(error).__name__, message=str(error), phase=phase)
            if self._first_error is None:
                self._first_error = issue
            row.update(status="FAILED", error=issue, cursor_after=self._cursor)
            if (row["state_commit_effect"] != "NOT_ATTEMPTED" or
                    row["terminal_output_effect"] != "NOT_ATTEMPTED"):
                try:
                    self._observe_failed_commit(row)
                except BaseException as observation_error:
                    try:
                        row["failure_commit_observation_error"] = dict(
                            type=type(observation_error).__name__, message=str(observation_error))
                    except BaseException:
                        pass
            raise
        finally:
            try:
                row["host_seconds"] = None if started is None else time.monotonic() - started
            except BaseException as clock_error:
                try:
                    row["elapsed_clock_error"] = dict(type=type(clock_error).__name__, message=str(clock_error))
                except BaseException:
                    pass

    def _observe_failed_commit(self, row):
        """Best-effort evidence of real fields; never converts UNKNOWN to no effect."""
        observation = dict(complete=False, cursor=self._cursor, closed=self._closed,
                           bank_present=self._bank is not None,
                           state_history_entries=len(self._state_history),
                           consumed_history_entries=len(self._consumed_history))
        self._failure_observation = observation
        row["failure_commit_observation"] = observation
        try:
            observation["bank"] = None if self._bank is None else self._bank.manifest()
            if self._states is not None:
                records, words = self._state_snapshot(row, self._states)
                self._failure_state_words = words
                observation["actual_state_records"] = list(records)
            else:
                observation["actual_state_records"] = None
            if self._terminal_words is not None:
                observation["actual_terminal_word_sha256"] = self._meter(
                    row, "observe-failed-terminal-commit",
                    dict(integrity_read_bytes=len(self._terminal_words)),
                    lambda: hashlib.sha256(self._terminal_words).hexdigest())
                observation["actual_terminal_word_bytes"] = len(self._terminal_words)
            else:
                observation["actual_terminal_word_sha256"] = None
                observation["actual_terminal_word_bytes"] = 0
            observation["complete"] = True
        except BaseException as observation_error:
            observation["observation_error"] = dict(
                type=type(observation_error).__name__, message=str(observation_error))

