"""One-shot native producer with actual local guards and no owner mutation."""
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
import sys
import time
import traceback

from research.cell_federation.memory_router_adapter.authority import AuthorityRegistry
from research.cell_federation.memory_router_adapter.io_bound import publish_json, sync_directory
from research.cell_federation.memory_router_adapter.records import AuthorityKey
from .build_v1 import BuildPin, load_compiled_build
from .codec_v1 import digest, encoded, require
from .invoke_v1 import invoke
from .plan_v1 import Plan, prepare
from .readback_v1 import failed_prefix

DEADLINE_NS = 45_000_000_000


@dataclass(frozen=True)
class Production:
    status: str
    candidate: object
    original_snapshot: object
    execution_id: str
    result_bytes: bytes
    journal_sha256: str
    issuer: object = field(repr=False, compare=False)


class Producer:
    """Finite controlled research caller, not a production lease or source grant.

    Lock order is this private producer, then registry objects in ascending id.
    No owner method is invoked while these registry guards are held. The caller
    later stages an actual candidate with the original Snapshot; stale frontier
    and current authority remain the existing owner's responsibility.
    """
    def __init__(self, root, receipt_path, pin, *, input_registry, model_registry, input_key):
        require(type(pin) is BuildPin and type(input_registry) is AuthorityRegistry
                and type(model_registry) is AuthorityRegistry and type(input_key) is AuthorityKey,
                "ridge_actual_guard_objects_and_build_pin")
        require(input_registry is not model_registry
                and input_registry.identity != model_registry.identity,
                "ridge_distinct_input_and_model_registries")
        self._root, self._receipt_path, self._pin = Path(root), Path(receipt_path), pin
        require(self._root.is_absolute(), "ridge_owned_absolute_output_root")
        self._input_registry, self._model_registry, self._input_key = (
            input_registry, model_registry, input_key)
        self._lock, self._issuer = Lock(), object()
        self._attempted, self._accepted, self._failed = False, False, False
        self._result, self._last_error = None, None

    def run(self, plan, *, label):
        # Includes waiting on this lock, all build checks, file setup and both
        # registry waits. Whole-owned-command accounting also encloses object
        # construction, this final receipt persistence and the actual return.
        began, cpu = time.monotonic_ns(), time.thread_time_ns()
        context = dict(directory=self._root, execution_id=label, created=False,
            child=None, readback=None, input_token=None, dispatch_entered=False,
            completion_errors=[], authority=None)
        try:
            with self._lock:
                require(not self._attempted and not self._failed, "ridge_producer_already_consumed")
                self._attempted = True
                require(type(plan) is Plan, "ridge_original_plan")
                require(type(label) is str and 1 <= len(label) <= 64
                        and label not in (".", "..")
                        and all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"
                                for c in label), "ridge_label")
                self._root.mkdir(mode=0o700)
                context["created"] = True
                sync_directory(self._root.parent)
                compiled = load_compiled_build(self._receipt_path, self._pin)
                compiled.retain(self._root)
                deadline = began+DEADLINE_NS
                publish_json(self._root/"PRODUCER_START.json", dict(
                    schema="hepta.memory-ridge.producer.attempt.v1", execution_id=label,
                    status="started", expected_frontier=plan.snapshot.frontier,
                    source_model_identity=plan.model.identity, producer_build=compiled.identity,
                    begin_monotonic_ns=began, deadline_ns=deadline,
                    maximum_explicit_native_calls=7, maximum_predictions=1,
                    maximum_ridge_proposals=1, retry_allowed=False,
                    timing_scope="run entry before private lock; outer command covers construction and return"))
                require(time.monotonic_ns() < deadline, "ridge_deadline_after_setup")
                source_keys = plan.authority_keys(compiled.identity)
                require(self._input_key == source_keys[1],
                        "ridge_input_key_must_bind_exact_synthetic_source_recipe_digest")
                registries = [(self._input_registry, (self._input_key,)),
                              (self._model_registry, source_keys)]
                # Strong references survive the complete ordered scope.
                with ExitStack() as stack:
                    guards = {}
                    for registry, keys in sorted(registries, key=lambda item:id(item[0])):
                        guards[id(registry)] = stack.enter_context(registry.guard(keys,
                            phase="native_ridge_producer", attempt=label, event_budget=64))
                    input_guard, model_guard = (guards[id(self._input_registry)],
                                                guards[id(self._model_registry)])
                    require(time.monotonic_ns() < deadline, "ridge_deadline_after_guard_wait")
                    request_raw, request = prepare(plan, self._root, label, compiled.identity)
                    candidate, checked = invoke(context, compiled, plan, request_raw, request,
                                                input_guard, model_guard, deadline)
                    input_guard.publication()
                    model_guard.publication()
                    require(time.monotonic_ns() < deadline, "ridge_deadline_before_guard_release")
                # Successful guard close is required; an exception in either
                # __exit__ reaches the failure path instead of private acceptance.
                compiled.check()
                readback = context["readback"]
                publish_json(self._root/"RETURN_READY.json", dict(
                    schema="hepta.memory-ridge.producer.return-ready.v1",
                    status="guards_closed_before_return", execution_id=label,
                    outcome=checked["status"],
                    candidate_identity=None if candidate is None else candidate.identity,
                    original_frontier=plan.snapshot.frontier,
                    result_sha256=digest(readback.result_bytes),
                    journal_sha256=digest(readback.journal_bytes),
                    child=context["child"], original_authority_observations=context["authority"],
                    sampled_wall_ns=time.monotonic_ns()-began,
                    sampled_thread_cpu_ns=time.thread_time_ns()-cpu,
                    timing_scope="entry before private lock through post-guard build check; excludes this marker publication and return",
                    full_lifecycle_cost_complete=False, owner_adoption_authorized=False,
                    historical_source_observation_is_not_a_current_grant=True))
                require(time.monotonic_ns() < deadline, "ridge_deadline_before_return")
                result = Production(checked["status"], candidate, plan.snapshot, label,
                    readback.result_bytes, digest(readback.journal_bytes), self._issuer)
                self._result = result
                self._accepted = True
                return result
        except BaseException as primary:
            self._failed, self._accepted = True, False
            original = "".join(traceback.format_exception(primary))
            try:
                sys.stderr.write("RIDGE_PRODUCER_ORIGINAL_FAILURE\n"+original)
                sys.stderr.flush()
            except BaseException:
                pass
            readback = context["readback"]
            if not context["dispatch_entered"]:
                calls = dict(actual_explicit_native_methods=0, actual_predictions=0,
                             scope="native child invocation was not entered")
            elif readback is not None:
                calls = dict(counters=readback.result["counters"], unknown_tail=0)
            else:
                try:
                    calls = failed_prefix(self._root/"rust", label)
                except BaseException as secondary:
                    calls = dict(unknown_actual_tail=None,
                        readback_error_type=type(secondary).__name__,
                        readback_error=str(secondary))
            failure = dict(schema="hepta.memory-ridge.producer.attempt.v1",
                status="failed", execution_id=label,
                error_type=type(primary).__name__, error=str(primary), traceback=original,
                child=context["child"], dispatch_entered=context["dispatch_entered"],
                input_dispatch_pending=context["input_token"] is not None,
                completion_errors=context["completion_errors"], observed_calls=calls,
                private_result_retained=self._result is not None,
                accepted=False, retry_allowed=False, owner_or_registry_reset=False,
                sampled_wall_ns=time.monotonic_ns()-began,
                sampled_thread_cpu_ns=time.thread_time_ns()-cpu,
                timing_scope="entry through failure assembly; outer command includes retention and raising")
            self._last_error = failure
            if context["created"]:
                try:
                    publish_json(self._root/"FAILURE.json", failure)
                except BaseException as secondary:
                    self._last_error = dict(original=failure,
                        retention_error_type=type(secondary).__name__, retention_error=str(secondary))
                    try:
                        sys.stderr.write("RIDGE_PRODUCER_SECONDARY_RETENTION_FAILURE\n"
                            + "".join(traceback.format_exception(secondary)))
                        sys.stderr.flush()
                    except BaseException:
                        pass
            raise

    def verified_candidate(self, production):
        """Return retained actual bytes; this method grants no current permission."""
        with self._lock:
            require(not self._failed and self._accepted
                    and type(production) is Production and production is self._result
                    and production.issuer is self._issuer, "ridge_private_terminal_result")
            require(production.status == "candidate_ready" and production.candidate is not None,
                    "ridge_no_adoptable_candidate")
            return production.candidate
