"""Process-local ownership for explicit contexts over immutable phase models.

This adapter does not implement the Rust HeptaCell or a durable lease service.
Callers supply context identity; observations never select the context.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import re
import threading


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identifier(value):
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value) is None:
        raise ValueError("invalid bounded identifier")
    return value


def positive_integer(value):
    if type(value) is not int or not 1 <= value < 2**63:
        raise ValueError("expected positive bounded integer")
    return value


@dataclass(frozen=True)
class ContextBinding:
    context_id: str
    artifact_sha256: str
    model_id: str
    runtime_id: str
    initial_epoch: int

    def __post_init__(self):
        identifier(self.context_id)
        positive_integer(self.initial_epoch)
        for value in (self.artifact_sha256, self.model_id, self.runtime_id):
            if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
                raise ValueError("invalid artifact/model/runtime identity")


@dataclass(frozen=True)
class OwnerToken:
    owner_id: str
    registry_digest: str
    context_id: str
    artifact_sha256: str
    model_id: str
    runtime_id: str
    epoch: int
    stream_id: str
    revision: int
    state_digest: str


@dataclass(frozen=True)
class UpdateReceipt:
    token: OwnerToken
    operation_id: str
    request_digest: str
    evidence: float


class PhaseContextOwner:
    """Single-process immutable registry with per-context/stream model states.

    Host code must authenticate its own callers. Identity matching here is a
    consistency check, not a substitute for authorization or a durable journal.
    All successful state replacement is serialized under one process-local lock.
    """

    def __init__(self, model_module, owner_id, entries, *, max_streams=128, max_operations=1024):
        self.owner_id = identifier(owner_id)
        if type(max_streams) is not int or not 1 <= max_streams <= 1024:
            raise ValueError("invalid stream bound")
        if type(max_operations) is not int or not 1 <= max_operations <= 4096:
            raise ValueError("invalid operation bound")
        self._max_streams, self._max_operations = max_streams, max_operations
        self._bindings, self._models, self._epochs = {}, {}, {}
        if not 1 <= len(entries) <= 32:
            raise ValueError("expected 1..32 explicit contexts")
        for binding, raw in entries:
            if not isinstance(binding, ContextBinding) or type(raw) is not bytes:
                raise ValueError("expected immutable binding and artifact bytes")
            if binding.context_id in self._bindings:
                raise ValueError("duplicate context")
            if digest(raw) != binding.artifact_sha256 or model_module.RUNTIME_ID != binding.runtime_id:
                raise ValueError("artifact or consumer runtime mismatch")
            model = model_module.Model.loads(raw)
            if model.identity != binding.model_id or model.dumps() != raw:
                raise ValueError("model identity or canonical encoding mismatch")
            self._bindings[binding.context_id] = binding
            self._models[binding.context_id] = model
            self._epochs[binding.context_id] = binding.initial_epoch
        self.registry_digest = digest(canonical({
            "schema": "hepta.phase-context.registry.v1",
            "bindings": [asdict(self._bindings[key]) for key in sorted(self._bindings)],
        }))
        self._streams = {}
        self._lock = threading.RLock()
        self._counts = {"initial": 0, "observe_attempts": 0, "observe_successes": 0,
                        "forecast_attempts": 0, "forecast_successes": 0, "idempotent_retries": 0}

    def _token(self, context, stream_id, record):
        binding = self._bindings[context]
        state_digest = digest(canonical({
            "owner_id": self.owner_id, "registry_digest": self.registry_digest,
            "context_id": context, "epoch": self._epochs[context], "stream_id": stream_id,
            "revision": record["revision"],
            "model_checkpoint_sha256": digest(self._models[context].checkpoint(record["state"])),
        }))
        return OwnerToken(self.owner_id, self.registry_digest, context,
                          binding.artifact_sha256, binding.model_id, binding.runtime_id,
                          self._epochs[context], stream_id, record["revision"],
                          state_digest)

    def _locate(self, token):
        if type(token) is not OwnerToken or type(token.epoch) is not int or type(token.revision) is not int:
            raise ValueError("invalid owner token")
        if token.owner_id != self.owner_id or token.registry_digest != self.registry_digest:
            raise ValueError("owner or registry mismatch")
        binding = self._bindings.get(token.context_id)
        if binding is None or (token.artifact_sha256, token.model_id, token.runtime_id) != (
                binding.artifact_sha256, binding.model_id, binding.runtime_id):
            raise ValueError("context artifact/model/runtime mismatch")
        if token.epoch != self._epochs[token.context_id]:
            raise ValueError("epoch mismatch")
        record = self._streams.get((token.context_id, token.stream_id))
        if record is None:
            raise ValueError("unknown stream in this context")
        return record

    def _current(self, token):
        record = self._locate(token)
        if token != self._token(token.context_id, token.stream_id, record):
            raise ValueError("stale revision or state digest")
        return record

    def open_stream(self, context_id, stream_id, *, expected_artifact_sha256, epoch):
        with self._lock:
            identifier(stream_id)
            positive_integer(epoch)
            binding = self._bindings.get(context_id)
            if binding is None or expected_artifact_sha256 != binding.artifact_sha256:
                raise ValueError("unknown context or unexpected artifact")
            if epoch != self._epochs[context_id]:
                raise ValueError("epoch mismatch")
            key = (context_id, stream_id)
            if key in self._streams:
                raise ValueError("stream already exists")
            if len(self._streams) >= self._max_streams:
                raise ValueError("stream capacity exceeded")
            self._counts["initial"] += 1
            record = {"state": self._models[context_id].initial(), "revision": 0, "operations": {}}
            self._streams[key] = record
            return self._token(context_id, stream_id, record)

    def observe(self, token, observation, sensor, elapsed, *, operation_id):
        with self._lock:
            identifier(operation_id)
            record = self._locate(token)
            request = digest(canonical({"token": asdict(token), "operation_id": operation_id,
                                        "observation": observation, "sensor": sensor, "elapsed": elapsed}))
            prior = record["operations"].get(operation_id)
            if prior is not None:
                if prior.request_digest != request:
                    raise ValueError("operation identifier reused with different semantics")
                self._counts["idempotent_retries"] += 1
                return prior
            self._current(token)
            if len(record["operations"]) >= self._max_operations:
                raise ValueError("operation capacity exceeded")
            model = self._models[token.context_id]
            self._counts["observe_attempts"] += 1
            updated, evidence = model.observe(record["state"], observation, sensor, elapsed)
            next_record = {"state": updated, "revision": record["revision"] + 1,
                           "operations": record["operations"].copy()}
            receipt = UpdateReceipt(self._token(token.context_id, token.stream_id, next_record),
                                    operation_id, request, evidence)
            next_record["operations"][operation_id] = receipt
            self._streams[(token.context_id, token.stream_id)] = next_record
            self._counts["observe_successes"] += 1
            return receipt

    def forecast(self, token, elapsed, delay=0):
        with self._lock:
            record = self._current(token)
            self._counts["forecast_attempts"] += 1
            prediction = self._models[token.context_id].forecast(record["state"], elapsed, delay)
            self._counts["forecast_successes"] += 1
            return prediction

    def checkpoint(self, token):
        """Audit bytes only. There is deliberately no public state-import method."""
        with self._lock:
            record = self._current(token)
            return canonical({"schema": "hepta.phase-context.checkpoint.v1", "token": asdict(token),
                              "model_checkpoint": json.loads(self._models[token.context_id].checkpoint(record["state"]))})

    def advance_epoch(self, context_id, *, expected_epoch, new_epoch):
        with self._lock:
            positive_integer(expected_epoch)
            positive_integer(new_epoch)
            if context_id not in self._epochs or self._epochs[context_id] != expected_epoch:
                raise ValueError("current epoch mismatch")
            if new_epoch <= expected_epoch:
                raise ValueError("epoch must strictly increase")
            next_streams = {key: value for key, value in self._streams.items() if key[0] != context_id}
            self._epochs[context_id] = new_epoch
            self._streams = next_streams

    def call_counts(self):
        with self._lock:
            return self._counts.copy()
