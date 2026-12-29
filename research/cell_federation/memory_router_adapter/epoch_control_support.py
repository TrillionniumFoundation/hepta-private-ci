"""Measured finite query controls; instrumentation forwards each real call once."""
from dataclasses import asdict
from pathlib import Path
from threading import Lock
import time
import traceback
from unittest import mock

from risk_budget_ledger import RiskLedger
from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from . import builder as builder_module
from . import epoch_step, epoch_worker
from .authority import AuthorityRegistry
from .builder import MemoryBuilder
from .compiled_build import BUILD_SHA256
from .epoch_control_fixtures import configured_grants, endpoint, input_name, reserved_contract, risk_plan
from .epoch_control_journal import ControlJournal
from .epoch_control_views import owner_view, publication_counts
from .epoch_input import InputAuthority
from .epoch_owner import EpochOwner
from .epoch_risk import RiskContinuity
from .epoch_worker import EpochHostWorker
from .io_bound import MAX_BINARY, publish_json, write_new
from .model_observation import tally_builds
from .records import decoded, digest, encoded, require


class QueryControl:
    def __init__(self, directory, plan, compiled_receipt):
        self.directory, self.plan = Path(directory), plan
        self.directory.mkdir(mode=0o700)
        self.case, self.scheduler = plan["id"], plan["scheduler"]
        self.compiled_receipt = compiled_receipt
        self.began, self.cpu = time.monotonic_ns(), time.process_time_ns()
        self.cache_before = router.exp_bounds.cache_info()._asdict()
        self.journal = ControlJournal(self.directory/"EVENTS.jsonl")
        self._budget_lock, self.counts = Lock(), {}
        self._patches, self.workers = [], []
        self.ledger = self.risk = self.registry = self.inputs = self.builder = self.owner = None
        self.before_pair = None
        self.concurrent_unresolved = ()
        self.event("case_open", dict(case=self.case, protocol_limits=plan,
            actual_memory_backend="frozen Rust binary", cell_backend="host exact HCSN pair",
            native_calls=0, ordinary_execute_calls=0, semantic_training=False))

    def event(self, event, data):
        self.journal.event(event, data)

    def reserve(self, name, maximum):
        with self._budget_lock:
            count = self.counts.get(name, 0)
            require(count < maximum, "query_registered_ceiling:"+name)
            self.counts[name] = count+1
            return count+1

    def returned(self, name):
        with self._budget_lock:
            self.counts[name] = self.counts.get(name, 0)+1

    def action(self, name, function, *, error=None, contains=None):
        began, cpu = time.monotonic_ns(), time.thread_time_ns()
        self.event("action_request", dict(name=name))
        try:
            value = function()
        except BaseException as caught:
            self.event("action_exception", dict(name=name, type=type(caught).__name__,
                error=str(caught), traceback="".join(traceback.format_exception(caught))[:16384],
                wall_ns=time.monotonic_ns()-began, thread_cpu_ns=time.thread_time_ns()-cpu))
            if error is None or not isinstance(caught, error) or (contains and contains not in str(caught)):
                raise
            return caught
        self.event("action_return", dict(name=name, wall_ns=time.monotonic_ns()-began,
                                         thread_cpu_ns=time.thread_time_ns()-cpu))
        require(error is None, "query_expected_refusal_missing:"+name)
        return value

    def reserve_fixture(self, kind):
        maximum = 2 if self.case == "Q01" else 1
        self.reserve("fixture_reservation_requests", maximum)
        trial = "query-control-"+self.case+"-"+kind
        self.event("fixture_risk_reservation_request", dict(trial=trial, kind=kind))
        allocation = self.ledger.reserve(trial, reserved_contract(self.case, kind))
        self.returned("fixture_reservation_returns")
        self.event("fixture_risk_reservation_return", asdict(allocation))
        return allocation

    def prepare(self):
        self.reserve("fixture_ledger_create_requests", 1)
        self.event("fixture_ledger_create_request", dict(path=str(self.directory/"RISK.sqlite")))
        self.ledger = RiskLedger.create(self.directory/"RISK.sqlite", risk_plan(self.case))
        self.returned("fixture_ledger_create_returns")
        self.event("fixture_ledger_create_return", dict(created=True, query_owner_not_created_yet=True))
        self.reserve_fixture("seed")
        planned = endpoint(0)
        self.registry = AuthorityRegistry(digest(("query-model:"+str(self.directory)).encode()),
                                          (planned.authority_key(BUILD_SHA256),))
        self.inputs = InputAuthority(digest(("query-input:"+str(self.directory)).encode()),
                                     BUILD_SHA256, configured_grants(self.plan))
        self.builder = MemoryBuilder(self.registry, self.compiled_receipt, self.directory/"builder")
        self.risk = RiskContinuity(self.ledger)
        for slot in range(1 if self.scheduler == "serial" else 2):
            self.workers.append(EpochHostWorker(self.directory/("worker-"+str(slot)), slot))
        self._install_instrumentation()
        self.owner = EpochOwner(self.builder, self.inputs, self.risk, tuple(self.workers),
                                self.scheduler, planned)
        self.capture("created")
        return self.owner

    def _install_instrumentation(self):
        original_child = builder_module.run_child
        original_execute = EpochHostWorker.execute
        original_slot = epoch_step.execute_pair
        original_pair = epoch_worker.exact_integer_step
        original_observe = RiskContinuity.observe
        budget = self.plan["budget"]

        def child(*args, **kwargs):
            ordinal = self.reserve("rust_child_entries", budget["rust_child_entries_max"])
            self.event("rust_child_request", dict(ordinal=ordinal, executable=str(args[0])))
            try:
                value = original_child(*args, **kwargs)
            except BaseException as error:
                self.event("rust_child_exception", dict(ordinal=ordinal,
                    type=type(error).__name__, error=str(error), unreturned_child_tail=None))
                raise
            self.returned("rust_child_returns")
            self.event("rust_child_return", dict(ordinal=ordinal, pid=value["pid"],
                confirmed=value["confirmed_quiescent"], reason=value["reason"],
                exact_pid_rusage=value["wait4_rusage"]))
            return value

        def owned_worker(worker, request, *, token):
            require(any(worker is item for item in self.workers), "query_foreign_instrumented_worker")
            self.reserve("owned_host_worker_entries", budget["owned_host_worker_entries_max"])
            self.event("owned_worker_request", dict(worker=worker.identity, request=request.identity))
            try:
                value = original_execute(worker, request, token=token)
            except BaseException as error:
                self.event("owned_worker_exception", dict(worker=worker.identity,
                    request=request.identity, type=type(error).__name__, error=str(error)))
                raise
            self.returned("owned_host_worker_returns")
            self.event("owned_worker_return", dict(worker=worker.identity, request=request.identity,
                                                  response=value.identity))
            return value

        def slot(*args, **kwargs):
            request = args[2]
            self.reserve("owner_slot_invocations", budget["owner_slot_invocations_max"])
            self.event("owner_slot_request", dict(request=request.identity))
            try:
                value = original_slot(*args, **kwargs)
            except BaseException as error:
                self.event("owner_slot_exception", dict(request=request.identity,
                    type=type(error).__name__, error=str(error)))
                raise
            self.returned("owner_slot_returns")
            self.event("owner_slot_return", dict(request=request.identity, response=value.identity))
            return value

        def pair(state, coefficients):
            self.reserve("host_pair_requests", budget["host_pair_function_requests_max"])
            self.event("host_pair_request", dict(state=state, coefficients=coefficients))
            if self.before_pair is not None:
                self.before_pair()
            self.returned("forwarded_original_pair_requests")
            value = original_pair(state, coefficients)
            self.returned("forwarded_original_pair_returns")
            self.returned("host_pair_returns")
            self.event("host_pair_return", dict(result=value))
            return value

        def observe(observer, token, *, phase):
            require(observer is self.risk, "query_foreign_risk_observer")
            self.reserve("risk_observe_requests", budget["risk_observer_snapshot_requests_max"])
            self.event("risk_observe_request", dict(phase=phase))
            try:
                value = original_observe(observer, token, phase=phase)
            except BaseException as error:
                self.event("risk_observe_exception", dict(phase=phase,
                    type=type(error).__name__, error=str(error)))
                raise
            self.returned("risk_observe_returns")
            self.event("risk_observe_return", dict(phase=phase, observation=digest(value)))
            return value

        for owner, name, replacement in (
                (builder_module, "run_child", child),
                (EpochHostWorker, "execute", owned_worker),
                (epoch_step, "execute_pair", slot),
                (epoch_worker, "exact_integer_step", pair),
                (RiskContinuity, "observe", observe)):
            patch = mock.patch.object(owner, name, replacement)
            patch.start()
            self._patches.append(patch)

    def permit(self, query):
        return self.inputs.permit(input_name(query))

    def capture(self, name):
        value = owner_view(self.owner)
        publish_json(self.directory/(name+".owner.json"), value)
        return value

    def enter(self, query, name, *, adopt=False):
        method = self.owner.adopt_and_enter if adopt else self.owner.enter
        result = self.action(name, lambda: method(self.permit(query), name,
                                                  expected=self.owner.snapshot()))
        self.capture(name+"-entered")
        return result

    def advance(self, name):
        k = self.owner.snapshot().context.transition
        mod = min(k, 2)+1
        result = self.action(name, lambda: self.owner.advance(
            value_ages=tuple((k+r)%mod for r in range(8)),
            feature_ages=tuple((k+2*r+1)%mod for r in range(8)),
            expected=self.owner.snapshot()))
        publish_json(self.directory/(name+".transition.json"), result)
        self.capture(name+"-after")
        return result

    def finish_context(self, name):
        value = self.action(name, lambda: self.owner.finish(expected=self.owner.snapshot()))
        publish_json(self.directory/(name+".stop.json"), value)
        self.capture(name+"-after")
        return value

    def finish(self):
        if self.concurrent_unresolved:
            errors = []
            for patch in reversed(self._patches):
                try:
                    patch.stop()
                except BaseException as error:
                    errors.append(dict(type=type(error).__name__, error=str(error)[:1024]))
            result = dict(case=self.case, completion_unknown=True,
                unresolved_threads=self.concurrent_unresolved, counts=None, accounting=None,
                owner=None, workers=None, authority=None, risk=None, journal_sealed=False,
                patch_cleanup_errors=errors, no_retries_authorized=True,
                wall_ns=time.monotonic_ns()-self.began, own_cpu_ns=time.process_time_ns()-self.cpu)
            publish_json(self.directory/"COST_AND_FINAL_UNKNOWN.json", result)
            return result
        errors = []
        def save(phase, operation):
            try:
                return operation()
            except BaseException as error:
                errors.append(dict(phase=phase, type=type(error).__name__, error=str(error),
                    traceback="".join(traceback.format_exception(error))[:16384]))
                return None
        for index, patch in enumerate(reversed(self._patches)):
            save("restore_patch_"+str(index), patch.stop)
        view = save("final_owner", lambda: self.capture("final")) if self.owner is not None else None
        if self.owner is not None:
            save("owner_events", lambda: write_new(self.directory/"OWNER.jsonl",
                b"".join(raw+b"\n" for raw in self.owner.events()), MAX_BINARY))
        for name, registry in (("MODEL", self.registry),
                               ("INPUT", None if self.inputs is None else self.inputs.registry)):
            if registry is not None:
                save(name+"_events", lambda name=name, registry=registry:
                    write_new(self.directory/(name+".jsonl"),
                              b"".join(raw+b"\n" for raw in registry.events()), MAX_BINARY))
                save(name+"_final", lambda name=name, registry=registry:
                    publish_json(self.directory/(name+"_FINAL.json"), dict(status=registry.status())))
        risk_events = save("risk_event_decode", lambda: tuple(decoded(raw)
            for raw in self.risk.events())) if self.risk is not None else ()
        if self.risk is not None:
            save("risk_events", lambda: write_new(self.directory/"RISK.jsonl",
                b"".join(raw+b"\n" for raw in self.risk.events()), MAX_BINARY))
            save("risk_final", lambda: publish_json(self.directory/"RISK_FINAL.json", self.risk.status()))
        workers = []
        for worker in self.workers:
            value = save("worker_status", worker.status)
            if value is not None:
                converted = save("worker_status_decode", lambda value=value:
                    dict(value, attempts=tuple(decoded(raw) for raw in value["attempts"])))
                if converted is not None:
                    workers.append(converted)
                    save("worker_status_file", lambda worker=worker, converted=converted:
                        publish_json(self.directory/(worker.identity+".status.json"), converted))
        accounting = None
        if self.builder is not None:
            folder = self.directory/"actual-builds"
            made = save("original_build_folder", lambda: (folder.mkdir(), True)[1])
            if made:
                accounting = save("original_build_readback", lambda: tally_builds(self.builder, folder))
        returned_risk = None if risk_events is None else sum(
            event.get("actual_ledger_snapshot_returned") is True for event in risk_events)
        risk_unknown = (risk_events is None
            or len(risk_events) != self.counts.get("risk_observe_requests", 0)
            or any(event.get("actual_ledger_snapshot_returned") is not True for event in risk_events))
        worker_unknown = len(workers) != len(self.workers)
        actual = dict(self.counts)
        actual.update(actual_risk_snapshot_returns=returned_risk,
            actual_risk_snapshot_requests=None if risk_unknown else returned_risk,
            risk_snapshot_unreturned_remainder=None if risk_unknown else 0,
            worker_pair_requests=None if worker_unknown else sum(
                item["actual_pair_requests"] for item in workers),
            worker_pair_returns=None if worker_unknown else sum(
                item["actual_pair_returns"] for item in workers),
            worker_status_unobserved=len(self.workers)-len(workers),
            **({} if view is None else publication_counts(view)))
        save("case_final_observed", lambda: self.event("case_final_observed",
            dict(counts=actual, readback_errors=tuple(errors))))
        sealed = save("journal_seal", self.journal.seal)
        result = dict(case=self.case, counts=actual, accounting=accounting,
            owner=view, workers=workers, risk_events=None if risk_events is None else len(risk_events),
            cleanup_errors=errors,
            event_prefix=sealed, cache_before=self.cache_before,
            cache_after=router.exp_bounds.cache_info()._asdict(),
            wall_ns=time.monotonic_ns()-self.began, own_cpu_ns=time.process_time_ns()-self.cpu,
            scope="through final observation; outer runner includes final writes and complete shutdown",
            hia_native_cell_scalar_calls=0, ordinary_execute_calls=0, old_trajectory_replays=0)
        publish_json(self.directory/"COST_AND_FINAL.json", result)
        return result
