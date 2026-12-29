"""Held-lease readout port for an actual feedback owner.

Separate from the eight frozen kernel controls and their qualification.
The original Rust projection is retained; outer feedback coupling is elsewhere.
"""
from contextlib import ExitStack, contextmanager
from pathlib import Path
from threading import Lock, get_ident
import time

from ..authority import AuthorityRegistry
from ..builder import BuildRefused, MemoryBuilder
from ..compiled_build import load_compiled_build
from ..io_bound import MAX_CONTROL, publish_json, read_bounded, sync_directory, write_new
from ..process_runner import run_child
from ..readback import failed_prefix, inspect
from ..records import (AuthorityKey, Endpoint, MemoryOrigin, decoded, digest, encoded,
                       identity, require)
from ..verify_binding import verify_calls, verify_initial

MAX_READOUTS = 128
MAX_ATTEMPT_BYTES = 65536
READOUT_DEADLINE_NS = 30_000_000_000


class FeedbackReadoutPort:
    def __init__(self, registry, compiled_receipt, directory):
        require(type(registry) is AuthorityRegistry, "feedback_model_registry")
        root = Path(directory)
        require(root.is_absolute() and len(str(root).encode()) <= 3800,
                "feedback_port_directory")
        compiled = load_compiled_build(compiled_receipt)
        root.mkdir(mode=0o700)
        sync_directory(root.parent)
        compiled.retain(root)
        self._root, self._compiled, self._registry = root, compiled, registry
        self.identity = identity(dict(schema="hepta.memory-feedback.readout-port.v1",
            directory=str(root), build=compiled.identity, registry=registry.identity))
        self._lock, self._issuer = Lock(), object()
        self._owner = self._owner_token = self._active_lease = None
        self._failed, self._last_error = False, None
        self._labels, self._attempts, self._origins = set(), [], {}
        publish_json(root/"PORT.json", dict(identity=self.identity, build=compiled.identity,
            registry=registry.identity, maximum_readouts=MAX_READOUTS,
            per_readout_deadline_ns=READOUT_DEADLINE_NS,
            ownership="private owner token and current held lease",
            registry_acquisition_order="ascending id(actual registry object) in this process",
            no_crash_recovery_or_external_authority_grant=True))

    @property
    def registry(self):
        return self._registry

    @property
    def build_identity(self):
        return self._compiled.identity

    def claim(self, owner_label):
        with self._lock:
            require(self._owner is None and not self._failed, "feedback_port_already_claimed")
            require(type(owner_label) is str and 0 < len(owner_label) <= 64,
                    "feedback_owner_label")
            self._owner, self._owner_token = owner_label, object()
            return self._owner_token

    def status(self):
        with self._lock:
            return dict(identity=self.identity, owner=self._owner, failed=self._failed,
                last_error=self._last_error, consumed_labels=tuple(sorted(self._labels)),
                issued_origins=tuple(self._origins), attempts=tuple(self._attempts),
                governed_lease_active=self._active_lease is not None)

    def owns_origin(self, token, origin):
        with self._lock:
            require(token is self._owner_token and token is not None, "feedback_port_owner")
            return self._owned(origin)

    def _owned(self, origin):
        return (type(origin) is MemoryOrigin and origin.issuer is self._issuer
                and self._origins.get(origin.identity) is origin)

    def _append_attempt(self, value):
        raw = encoded(value)
        require(len(self._attempts) < MAX_READOUTS and len(raw) <= MAX_ATTEMPT_BYTES,
                "feedback_attempt_record_capacity")
        self._attempts.append(raw)

    @contextmanager
    def governed(self, token, input_registry, input_keys, model_keys, *, attempt):
        with self._lock:
            require(token is self._owner_token and token is not None
                    and not self._failed and self._active_lease is None,
                    "feedback_readout_port_unavailable")
            require(type(input_registry) is AuthorityRegistry
                    and input_registry is not self._registry
                    and input_registry.identity != self._registry.identity,
                    "feedback_separate_input_registry")
            for keys in (input_keys, model_keys):
                require(type(keys) is tuple and 1 <= len(keys) <= 64
                        and all(type(key) is AuthorityKey and key.build == self.build_identity
                                for key in keys), "feedback_complete_authority_keys")
            lease = None
            try:
                # Strong object references stabilize this in-process total order.
                # Group by the actual object, never by its role or external name.
                groups = {}
                for registry, keys, role in ((input_registry, input_keys, "input"),
                        (self._registry, model_keys, "model")):
                    item = groups.setdefault(id(registry),
                        dict(registry=registry, keys=set(), roles=[]))
                    item["keys"].update(keys)
                    item["roles"].append(role)
                with ExitStack() as held:
                    guards = {}
                    for address in sorted(groups):
                        item = groups[address]
                        guard = held.enter_context(item["registry"].guard(
                            tuple(sorted(item["keys"])), phase="feedback_use",
                            attempt=attempt, event_budget=64))
                        for role in item["roles"]:
                            guards[role] = guard
                    input_guard, model_guard = guards["input"], guards["model"]
                    lease = _Lease(self, input_guard, model_guard)
                    self._active_lease = lease
                    yield lease
                    lease._current()
                    input_guard.publication()
                    model_guard.publication()
            except BaseException as error:
                self._failed = True
                self._last_error = dict(type=type(error).__name__, message=str(error)[:1024],
                    attempted_scope=attempt, scope_successful_return=False,
                    prior_retained_error=self._last_error)
                raise
            finally:
                if lease is not None:
                    lease._closed = True
                self._active_lease = None

    def _prepare(self, directory, execution_id, endpoint, scheduler):
        artifact, manifest = directory/"initial.artifact.bin", directory/"initial.manifest.json"
        write_new(artifact, endpoint.artifact, len(endpoint.artifact))
        write_new(manifest, endpoint.manifest, 32768)
        write_new(directory/"initial.selected.raw", endpoint.selected_json, 16384)
        write_new(directory/"initial.query.bin", endpoint.query, 1024)
        request = encoded(dict(schema="hepta.memory-router.builder.request.v1",
            execution_id=execution_id, payload=dict(operation="initial", arguments=dict(
                endpoint=endpoint.wire(artifact, manifest), scheduler=scheduler))))+b"\n"
        write_new(directory/"REQUEST.json", request, 65536)
        return request

    def _origin(self, observed, endpoint, rb, execution_id):
        result, journal = digest(rb.result_bytes), digest(rb.journal_bytes)
        key = identity(dict(schema="hepta.memory-feedback.owned-readout.v1",
            port=self.identity, execution_id=execution_id, endpoint=endpoint.identity,
            rust_origin=observed.rust_identity, build=self.build_identity,
            result=result, journal=journal))
        require(key not in self._origins, "feedback_duplicate_origin")
        return MemoryOrigin(key, endpoint, observed.drive, observed.logits,
            observed.rust_identity, observed.body, self.build_identity, result, journal,
            execution_id, observed.call_id, self._issuer)

    def _readout(self, lease, endpoint, label, scheduler):
        lease._current()
        require(type(endpoint) is Endpoint and scheduler in ("serial", "atomic_batch"),
                "feedback_readout_endpoint_or_scheduler")
        require(endpoint.authority_key(self.build_identity) in lease._model_guard.keys,
                "feedback_readout_source_missing_from_whole_scope")
        require(type(label) is str and 0 < len(label) <= 96
                and all(c.isascii() and (c.isalnum() or c in "._-") for c in label)
                and label not in (".", ".."), "feedback_readout_label")
        require(label not in self._labels and len(self._labels) < MAX_READOUTS,
                "feedback_consumed_label_or_global_capacity")
        self._labels.add(label)
        execution = self.identity[:16]+"."+label
        directory, child, rb, origin = self._root/label, None, None, None
        started, cpu = time.monotonic_ns(), time.thread_time_ns()
        deadline = started+READOUT_DEADLINE_NS
        dispatch_entered, input_token, completion_errors = False, None, []
        try:
            directory.mkdir(mode=0o700)
            sync_directory(self._root)
            request = self._prepare(directory, execution, endpoint, scheduler)
            publish_json(directory/"ATTEMPT_START.json", dict(execution_id=execution,
                owner=self._owner, port=self.identity, endpoint=endpoint.identity,
                build=self.build_identity, scheduler=scheduler, start_ns=started,
                deadline_ns=deadline, input_authority=lease._input_guard.observation(),
                model_authority=lease._model_guard.observation(),
                maximum_outer_methods=3, maximum_predictions=1))
            self._compiled.check()
            lease.check("before_actual_readout")
            require(time.monotonic_ns() < deadline, "feedback_readout_deadline_before_child")
            input_token = lease._input_guard.dispatch("feedback_memory_readout", execution)
            dispatch_entered = True
            try:
                child = run_child(self._compiled.binary_path, directory/"REQUEST.json",
                    directory/"rust", directory, lease._model_guard, execution, deadline)
            finally:
                if child is None and (directory/"CHILD_FINISH.json").is_file():
                    try:
                        retained = decoded(read_bounded(directory/"CHILD_FINISH.json", MAX_CONTROL))
                        require(retained["schema"] == "hepta.memory-router.rust-child.v2"
                                and retained["execution_id"] == execution,
                                "feedback_retained_child_identity")
                        child = retained
                    except BaseException as error:
                        completion_errors.append(dict(phase="retained_child_confirmation",
                            type=type(error).__name__, error=str(error)[:1024]))
                if (input_token is not None and child is not None
                        and child.get("confirmed_quiescent") is True
                        and type(child.get("pid")) is int
                        and type(child.get("wait4_rusage")) is dict
                        and child["wait4_rusage"].get("pid") == child["pid"]):
                    try:
                        lease._input_guard.complete(input_token, status="returned"
                            if child.get("returncode") == 0 and child.get("reason") is None
                            else "failed_confirmed_quiescent")
                        input_token = None
                    except BaseException as error:
                        completion_errors.append(dict(phase="input_completion_record",
                            type=type(error).__name__, error=str(error)[:1024]))
            self._compiled.check()
            rb = inspect(directory/"rust", request, execution)
            verify_calls(rb, {"initial":endpoint})
            require(child is not None and child["schema"] == "hepta.memory-router.rust-child.v2"
                    and child["returncode"] == 0 and child["reason"] is None
                    and child["confirmed_quiescent"] is True
                    and child["authority_completion_recorded"] is True
                    and child["wait4_rusage"] is not None
                    and child["wait4_rusage"]["pid"] == child["pid"]
                    and input_token is None and not completion_errors,
                    "feedback_actual_child_not_fully_confirmed")
            MemoryBuilder._stdout(directory, directory/"rust", rb, execution, child)
            if rb.result["outcome"]["status"] == "refused":
                reason = rb.result["outcome"].get("reason")
                require(type(reason) is str, "feedback_rust_refusal_reason")
                raise BuildRefused(reason, directory)
            observed = verify_initial(rb, endpoint, execution, scheduler)
            origin = self._origin(observed, endpoint, rb, execution)
            require(time.monotonic_ns() < deadline, "feedback_readout_deadline_after_validation")
            lease.publication()
            receipt = dict(schema="hepta.memory-feedback.readout-attempt.v1",
                status="verified_before_private_issuance", execution_id=execution,
                directory=str(directory), child=child, endpoint=endpoint.identity,
                origin=origin.identity, rust_origin=origin.rust_identity,
                result_digest=origin.result_digest, journal_digest=origin.journal_digest,
                counters=rb.result["counters"], input_authority=lease._input_guard.observation(),
                model_authority=lease._model_guard.observation(), dispatch_entered=True,
                validation_wall_ns=time.monotonic_ns()-started,
                validation_thread_cpu_ns=time.thread_time_ns()-cpu,
                cost_scope="readout entry through validation; excludes receipt publication and return")
            publish_json(directory/"VERIFIED.json", receipt)
            require(time.monotonic_ns() < deadline, "feedback_readout_deadline_before_issuance")
            lease.publication()
            self._origins[origin.identity] = origin
            self._append_attempt(dict(receipt, status="privately_issued",
                returned_wall_ns=time.monotonic_ns()-started,
                returned_thread_cpu_ns=time.thread_time_ns()-cpu))
            return origin
        except BaseException as primary:
            self._failed = True
            if not dispatch_entered:
                observed_calls = dict(actual_model_calls=0, scope="no child invocation entered")
            elif rb is not None:
                observed_calls = dict(counters=rb.result["counters"], unknown_actual_tail=0)
            else:
                try:
                    observed_calls = failed_prefix(directory/"rust", execution)
                except BaseException as error:
                    observed_calls = dict(unknown_actual_tail=None,
                        readback_error=dict(type=type(error).__name__, message=str(error)[:1024]))
            failure = dict(schema="hepta.memory-feedback.readout-attempt.v1", status="failed",
                execution_id=execution, directory=str(directory), child=child,
                endpoint=endpoint.identity, dispatch_entered=dispatch_entered,
                observed_calls=observed_calls, input_dispatch_pending=input_token is not None,
                completion_errors=completion_errors, private_origin_preserved=(
                    origin.identity if origin is not None and self._owned(origin) else None),
                error_type=type(primary).__name__, error=str(primary)[:2048],
                wall_ns=time.monotonic_ns()-started, thread_cpu_ns=time.thread_time_ns()-cpu,
                retry_allowed=False, automatic_origin_or_registry_reset=False)
            if not self._attempts or decoded(self._attempts[-1]).get("execution_id") != execution:
                try:
                    self._append_attempt(failure)
                except BaseException as error:
                    failure["in_memory_retention_error"] = dict(
                        type=type(error).__name__, message=str(error)[:1024])
            try:
                publish_json(directory/"FAILURE.json", failure)
            except BaseException as error:
                self._last_error = dict(type=type(primary).__name__, message=str(primary)[:1024],
                    secondary_retention_error=(type(error).__name__, str(error)[:1024]),
                    attempt_failure=failure)
            raise


class _Lease:
    def __init__(self, port, input_guard, model_guard):
        self._port, self._thread = port, get_ident()
        self._input_guard, self._model_guard = input_guard, model_guard
        self._closed = False

    def _current(self):
        require(not self._closed and self._port._active_lease is self
                and not self._port._failed and get_ident() == self._thread,
                "feedback_live_held_lease_required")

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

    def owns_origin(self, origin):
        self._current()
        return self._port._owned(origin)

    def readout(self, endpoint, *, label, scheduler):
        self._current()
        return self._port._readout(self, endpoint, label, scheduler)

    def publication(self):
        self._current()
        self._input_guard.publication()
        self._model_guard.publication()
