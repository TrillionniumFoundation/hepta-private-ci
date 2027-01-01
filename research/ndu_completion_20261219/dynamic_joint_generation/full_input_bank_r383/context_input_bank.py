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

    def capture_once(self, inputs, valid_samples, expected_input_sha256):
        """Copy exactly one normalized input; no input encoder or model forward."""
        def compute(row):
            if self._bank is not None:
                raise ValueError("one charged immutable input capture")
            if not self._admitted:
                self._admit(row)
            if (type(inputs) is not torch.Tensor or not finite64(inputs) or
                    tuple(inputs.shape) != SHAPES[self.kind] or not inputs.is_contiguous() or
                    inputs.requires_grad):
                raise ValueError("one contiguous fixed-shape CPU float64 non-gradient input")
            input_version = (id(inputs), inputs._version)
            if self.kind == "image":
                if valid_samples is not None:
                    raise ValueError("image has exactly 784 valid coordinates")
                length, length_version = 784, None
            else:
                if (type(valid_samples) is not torch.Tensor or
                        valid_samples.dtype != torch.int64 or valid_samples.device.type != "cpu" or
                        tuple(valid_samples.shape) != (1,)):
                    raise ValueError("one original CPU int64 speech length")
                length_version = (id(valid_samples), valid_samples._version)
                length = self._meter(row, "read-valid-length", dict(integrity_read_bytes=8),
                                     lambda: int(valid_samples.item()))
            nbytes = ELEMENTS[self.kind] * 8
            original_words = self._meter(row, "copy-normalized-input", dict(copied_bytes=nbytes),
                                        lambda: _raw(inputs))
            units = FrozenInputBank.construction_work(self.kind)
            units["bank_retained_bytes"] = units.pop("retained_payload_bytes")
            bank = self._meter(
                row, "validate-and-pack-immutable-bank", units,
                lambda: FrozenInputBank.from_normalized_words(
                    self.kind, original_words, length, expected_input_sha256))
            def verify_input_again():
                after = _raw(inputs)
                if after != original_words or (id(inputs), inputs._version) != input_version:
                    raise ValueError("source words changed during immutable bank capture")
                if valid_samples is not None and (
                        (id(valid_samples), valid_samples._version) != length_version or
                        int(valid_samples.item()) != length):
                    raise ValueError("source valid length changed during capture")
            self._meter(row, "source-after-copy",
                        dict(copied_bytes=nbytes, integrity_read_bytes=2 * nbytes +
                             (8 if valid_samples is not None else 0)),
                        verify_input_again)
            states = self._meter(
                row, "initialize-new-episode-fast-state", dict(initialized_state_bytes=1024),
                lambda: tuple((torch.full((1, 32), .5, dtype=torch.float64, device="cpu"),
                               torch.full((1, 32), .5, dtype=torch.float64, device="cpu"))
                              for _ in range(2)))
            state_records, state_words = self._state_snapshot(row, states)
            generation = hashlib.sha256(canonical(dict(
                plant=PLANT, contract_sha256=hashlib.sha256(self._contract_json).hexdigest(),
                parent_generation=self.parent_generation, bank=bank.manifest()))).hexdigest()
            def commit():
                row["state_commit_effect"] = "STARTED_OUTCOME_UNKNOWN"
                row["state_commit_started"] = True
                self._bank, self._states = bank, states
                self._state_records, self._state_words = state_records, state_words
                self._cursor, self._generation = 0, generation
                self._state_history.append((0, state_words))
                row["state_commit_effect"] = "COMPLETED"
            self._meter(row, "commit-initial-bank-and-state",
                        dict(logical_state_commit_bytes=1024,
                             state_evidence_retained_bytes=1024), commit)
            row.update(bank=bank.manifest(), generation=generation,
                       original_input_projection_calls=0, original_context_head_calls=0,
                       checkpoint_reinitialized=False, checkpoint_container_read_here=False,
                       old_two_read_coverage=bank.covered_coordinates(min(2, bank.required_reads)))
            return dict(bank.manifest(), generation=generation, read_budget=self.read_budget)
        return self._run("capture", compute)

    def advance_one(self):
        """Consume exactly the next raw32 token through the unchanged HCSN body."""
        def compute(row):
            if self._bank is None or self._cursor >= self._bank.required_reads:
                raise ValueError("unconsumed valid-coordinate token required")
            if self._cursor >= self.read_budget:
                raise ValueError("new-plant read budget exhausted")
            def read_token():
                token = self._bank.token(self._cursor)
                return token, token.descriptor()
            token, descriptor = self._meter(
                row, "read-next-immutable-token",
                dict(token_read_bytes=256, copied_bytes=256, integrity_read_bytes=256), read_token)
            def materialize():
                mutable_copy = bytearray(token.words_le)
                return torch.frombuffer(mutable_copy, dtype=torch.float64).clone().reshape(1, 1, 32)
            embedded = self._meter(row, "materialize-private-token", dict(copied_bytes=512), materialize)
            before_versions = tuple((id(v), v._version) for pair in self._states for v in pair)
            hidden, proposed, caches = self._meter(
                row, "actual-original-two-block-forward",
                dict(recurrent_calls=1, dense_macs=8192),
                lambda: self.model.stem._forward_blocks(
                    embedded, self._states, True, (0,), "sequential"))
            if (not finite64(hidden) or tuple(hidden.shape) != (1, 1, 32) or
                    type(caches) is not dict or set(caches) != {0} or
                    caches[0].get("input") is not embedded):
                raise ArithmeticError("actual first-block input/read-port join")
            consumed, consumed_words = self._tensor_record(
                row, "actual-first-block-input", caches[0]["input"])
            if consumed_words != token.words_le:
                raise ArithmeticError("original first block did not consume the frozen token words")
            if before_versions != tuple((id(v), v._version) for pair in self._states for v in pair):
                raise ValueError("original forward mutated the predecessor fast state")
            states = tuple(tuple(pair) for pair in proposed)
            records, state_words = self._state_snapshot(row, states)
            row.update(prepared_token=descriptor, prepared_actual_first_block_input=consumed,
                       prepared_successor_state_records=list(records))
            def commit():
                row["state_commit_effect"] = "STARTED_OUTCOME_UNKNOWN"
                row["state_commit_started"] = True
                self._states, self._state_records, self._state_words = states, records, state_words
                self._cursor += 1
                self._state_history.append((self._cursor, state_words))
                self._consumed_history.append((token.ordinal, consumed_words))
                row["state_commit_effect"] = "COMPLETED"
            self._meter(row, "commit-one-forward-state",
                        dict(logical_state_commit_bytes=1024,
                             state_evidence_retained_bytes=1024,
                             read_evidence_retained_bytes=256), commit)
            row.update(token=descriptor, actual_first_block_input=consumed,
                       covered_coordinates=self._bank.covered_coordinates(self._cursor),
                       full_valid_coverage=self._cursor == self._bank.required_reads,
                       remaining_read_budget=self.read_budget - self._cursor,
                       original_block_calls=2, original_input_projection_calls=0,
                       original_context_head_calls=0)
            return dict(cursor=self._cursor, token=descriptor,
                        covered_coordinates=row["covered_coordinates"],
                        full_valid_coverage=row["full_valid_coverage"])
        return self._run("advance", compute)

    def decode_terminal(self):
        """One original decoder call, only after complete valid-input coverage."""
        def compute(row):
            if self._bank is None or self._cursor != self._bank.required_reads:
                raise ValueError("complete valid-coordinate read coverage before terminal decode")
            latent = self._meter(row, "concatenate-original-fast-state",
                                 dict(copied_bytes=1024),
                                 lambda: torch.cat([v for pair in self._states for v in pair], dim=-1))
            output = self._meter(row, "actual-original-decoder",
                                 dict(decoder_calls=1, dense_macs=DECODE_MACS[self.kind]),
                                 lambda: self.model.decode(latent))
            if (not finite64(output) or tuple(output.shape) != SHAPES[self.kind] or
                    not bool(((output >= (0 if self.kind == "image" else -1)) &
                              (output <= 1)).all())):
                raise ArithmeticError("bounded original same-modality decoder output")
            identity, words = self._tensor_record(row, "preserve-terminal-decoder-words", output)
            def commit():
                row["terminal_output_effect"] = "STARTED_OUTCOME_UNKNOWN"
                self._terminal_words, self._terminal_identity = words, identity
                self._closed = True
                row["terminal_output_effect"] = "COMPLETED"
            self._meter(row, "retain-terminal-output", dict(output_retained_bytes=len(words)), commit)
            row.update(output=identity, generated_output_source="original model.decode(fast_states)",
                       input_or_target_copy_used_as_output=False,
                       target_quality_reads=0, original_input_projection_calls=0,
                       original_context_head_calls=0)
            return dict(reconstruction=output, output_identity=dict(identity),
                        generation=self.generation,
                        complete_valid_input_coverage=True)
        return self._run("decode_terminal", compute)

    def report(self):
        """Historical work uses the accepted contract; current labels are observations."""
        accepted = json.loads(self._contract_json)
        accepted_tariff = accepted["tariff"]
        prices = {key: Fraction(int(value[0]), int(value[1]))
                  for key, value in accepted_tariff["prices"].items()}
        prepaid = Fraction(*(int(v) for v in accepted_tariff["prepaid_shared_model_fee"]))
        charged = sum((prices[k] * self._completed[k] for k in WORK_KEYS), Fraction(0))
        observed = dict(available=False, matches_accepted=False)
        try:
            current_raw = self._current_contract()
            observed.update(available=True, matches_accepted=current_raw == self._contract_json,
                            contract=json.loads(current_raw))
        except BaseException as error:
            try:
                message = str(error)[:4096]
            except BaseException:
                message = "<current-contract observation error message unavailable>"
            observed["error"] = dict(type=type(error).__name__, message=message)
        data = dict(schema=PLANT, kind=accepted["kind"], generation=self.generation,
                    parent_generation=accepted["parent_generation"],
                    checkpoint_container_sha256=accepted["checkpoint_container_sha256"],
                    checkpoint_container_read_here=False,
                    full_state_registry_sha256=accepted["expected_full_state_sha256"],
                    original_configuration_sha256=accepted["expected_configuration_sha256"],
                    accepted_contract=accepted,
                    accepted_contract_sha256=hashlib.sha256(self._contract_json).hexdigest(),
                    observed_current_contract=observed,
                    state_of_execution=("FAILED" if self._poisoned else
                                        "TERMINAL" if self._closed else
                                        "READY" if self._bank is not None else "NEW"),
                    read_budget=accepted["read_budget"], completed_reads=self._cursor,
                    bank=None if self._bank is None else self._bank.manifest(),
                    work_started=self._started, work_completed=self._completed,
                    completed_operation_fee=_fraction(charged),
                    prepaid_shared_model_fee=accepted_tariff["prepaid_shared_model_fee"],
                    known_declared_subtotal=_fraction(charged + prepaid),
                    complete_stream_declared_fee=(
                        _fraction(charged + prepaid)
                        if self._closed and not self._poisoned else None),
                    additional_failed_work_unquantified=self._poisoned,
                    do_not_sum_duplicate_whole_invoice_shares=True,
                    tariff=accepted_tariff, first_error=self._first_error,
                    failed_commit_observation=self._failure_observation,
                    commit_effects_are_not_atomic_transactions=True,
                    events=self._events, target_quality_reads=0,
                    graph_mode=self._grad_mode,
                    mathematical_exact_reconstruction_claim=False,
                    physical_total_time_or_RSS_claim=False)
        return json.loads(canonical(data))

    def retained_evidence_bytes(self):
        """Frozen last-commit evidence only; not a resume API or decoded input skip."""
        return dict(bank=None if self._bank is None else self._bank.payload_le,
                    retained_fast_state_words_field=self._state_words,
                    failure_observed_fast_states=self._failure_state_words,
                    state_history_entries=tuple(self._state_history),
                    consumed_input_history_entries=tuple(self._consumed_history),
                    history_is_complete_only_if_report_succeeded=not self._poisoned,
                    terminal_decoder_words=self._terminal_words,
                    report=self.report())
