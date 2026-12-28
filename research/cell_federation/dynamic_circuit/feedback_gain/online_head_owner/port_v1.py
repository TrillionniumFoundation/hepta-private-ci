"""Held-lease access to the separately compiled native editable feedback bridge."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
from threading import Lock, get_ident

from research.cell_federation.memory_router_adapter.authority import AuthorityRegistry
from research.cell_federation.memory_router_adapter.io_bound import publish_json, sync_directory
from research.cell_federation.memory_router_adapter.records import (
    AuthorityKey, MemoryOrigin, encoded, identity, require)
from .build_v1 import load_compiled_build
from .records_v1 import GainEvidence, NativeDecision, NativeRefusal, WITNESS_QUERY

MAX_ATTEMPTS, MAX_ATTEMPT_BYTES = 64, 65536
CALL_DEADLINE_NS = 30_000_000_000


class EditableReadoutPort:
    def __init__(self, registry, compiled_receipt, pin, directory):
        require(type(registry) is AuthorityRegistry, "editable_actual_model_registry")
        root = Path(directory)
        require(root.is_absolute() and len(str(root).encode()) <= 3800,
                "editable_port_directory")
        compiled = load_compiled_build(compiled_receipt, pin)
        root.mkdir(mode=0o700)
        sync_directory(root.parent)
        compiled.retain(root)
        self._root, self._compiled, self._registry = root, compiled, registry
        self.identity = identity(dict(schema="hepta.editable-feedback.port.v1",
            directory=str(root), build=compiled.identity, registry=registry.identity))
        self._lock, self._issuer = Lock(), object()
        self._owner = self._owner_token = self._active_lease = None
        self._failed, self._last_error = False, None
        self._labels, self._attempts = set(), []
        self._origins, self._gains, self._decisions = {}, {}, {}
        publish_json(root/"PORT.json", dict(identity=self.identity, build=compiled.identity,
            registry=registry.identity, maximum_native_attempts=MAX_ATTEMPTS,
            deadline_ns=CALL_DEADLINE_NS, ordinary_execute_receipt=False,
            ownership="private owner token and current held lease",
            registry_order="ascending id(actual registry object), union keys",
            no_source_grant_or_crash_recovery=True))

    @property
    def registry(self):
        return self._registry

    @property
    def build_identity(self):
        return self._compiled.identity

    def claim(self, label):
        with self._lock:
            require(self._owner is None and not self._failed, "editable_port_already_claimed")
            require(type(label) is str and 0 < len(label) <= 64, "editable_port_owner_label")
            self._owner, self._owner_token = label, object()
            return self._owner_token

    def status(self):
        with self._lock:
            return dict(identity=self.identity, owner=self._owner, failed=self._failed,
                last_error=self._last_error, consumed_labels=tuple(sorted(self._labels)),
                issued_origins=tuple(self._origins), issued_gains=tuple(self._gains),
                issued_decisions=tuple(self._decisions), attempts=tuple(self._attempts),
                governed_lease_active=self._active_lease is not None)

    def _owned(self, value, kind, objects):
        return (type(value) is kind and value.issuer is self._issuer
                and objects.get(value.identity) is value)

    def _append_attempt(self, value):
        raw = encoded(value)
        require(len(self._attempts) < MAX_ATTEMPTS and len(raw) <= MAX_ATTEMPT_BYTES,
                "editable_attempt_record_capacity")
        self._attempts.append(raw)

    @contextmanager
    def governed(self, token, input_registry, input_keys, model_keys, *, attempt):
        with self._lock:
            require(token is self._owner_token and token is not None
                    and not self._failed and self._active_lease is None,
                    "editable_native_port_unavailable")
            require(type(input_registry) is AuthorityRegistry
                    and input_registry is not self._registry
                    and input_registry.identity != self._registry.identity,
                    "editable_separate_input_registry")
            for keys in (input_keys, model_keys):
                require(type(keys) is tuple and 1 <= len(keys) <= 64
                        and all(type(key) is AuthorityKey and key.build == self.build_identity
                                for key in keys), "editable_complete_authority_keys")
            lease = None
            try:
                groups = {}
                for registry, keys, role in ((input_registry, input_keys, "input"),
                        (self._registry, model_keys, "model")):
                    group = groups.setdefault(id(registry),
                        dict(registry=registry, keys=set(), roles=[]))
                    group["keys"].update(keys)
                    group["roles"].append(role)
                with ExitStack() as held:
                    guards = {}
                    for address in sorted(groups):
                        group = groups[address]
                        guard = held.enter_context(group["registry"].guard(
                            tuple(sorted(group["keys"])), phase="editable_feedback_use",
                            attempt=attempt, event_budget=64))
                        for role in group["roles"]:
                            guards[role] = guard
                    lease = _Lease(self, guards["input"], guards["model"])
                    self._active_lease = lease
                    yield lease
                    lease.publication()
            except BaseException as error:
                self._failed = True
                self._last_error = dict(type=type(error).__name__, message=str(error)[:1024],
                    attempted_scope=attempt, scope_returned_successfully=False,
                    prior_error=self._last_error)
                raise
            finally:
                if lease is not None:
                    lease._closed = True
                self._active_lease = None

    def _invoke(self, lease, operation, models, query, anchor, frontier, label):
        from .invoke_v1 import invoke
        return invoke(self, lease, operation, models, query, anchor, frontier, label)


class _Lease:
    def __init__(self, port, input_guard, model_guard):
        self._port, self._thread = port, get_ident()
        self._input_guard, self._model_guard = input_guard, model_guard
        self._closed = False

    def _current(self):
        require(not self._closed and self._port._active_lease is self
                and not self._port._failed and get_ident() == self._thread,
                "editable_current_thread_held_lease")

    @property
    def input_guard(self):
        self._current()
        return self._input_guard

    @property
    def model_guard(self):
        self._current()
        return self._model_guard

    def check(self, phase):
        self._current()
        self._input_guard.check(phase)
        self._model_guard.check(phase)

    def publication(self):
        self._current()
        self._input_guard.publication()
        self._model_guard.publication()

    def owns_origin(self, value):
        self._current()
        return self._port._owned(value, MemoryOrigin, self._port._origins)

    def owns_gain(self, value):
        self._current()
        return self._port._owned(value, GainEvidence, self._port._gains)

    def owns_decision(self, value):
        self._current()
        return any(self._port._owned(value, kind, self._port._decisions)
                   for kind in (NativeDecision, NativeRefusal))

    def anchor(self, model, query, *, label):
        self._current()
        require(query == WITNESS_QUERY, "editable_registered_anchor_query")
        return self._port._invoke(self, "anchor", {"initial":model}, query, None, None, label)

    def readout(self, model, query, *, label):
        self._current()
        return self._port._invoke(self, "readout", {"initial":model}, query, None, None, label)

    def compare(self, active, candidate, anchor, frontier, *, label):
        self._current()
        require(active != candidate, "editable_complete_identical_model_alias_precedes_native")
        return self._port._invoke(self, "compare", {"active":active, "candidate":candidate},
                                 WITNESS_QUERY, anchor, frontier, label)
