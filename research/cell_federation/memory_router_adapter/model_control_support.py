"""Finite control scope, durable action prefixes, and separately counted host pairs."""
from dataclasses import asdict
from pathlib import Path
from threading import Lock
import os
import time
import traceback
from unittest import mock

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.native_renewal import exact_integer_step
from . import builder as builder_module
from .authority import AuthorityRegistry
from .bound_owner import BoundSession
from .builder import BuildRefused, MemoryBuilder
from .compiled_build import BUILD_SHA256
from .io_bound import publish_json, write_new
from .model_fixtures import authority_keys, endpoint
from .model_observation import owner_view, origin_view, tally_builds, transition_view
from .records import decoded, digest, encoded, require


class ReferenceWorker:
    def __init__(self, control, label, *, legacy=False):
        self.control, self.label, self.legacy = control, label, legacy
        self.entries = self.pair_attempts = self.pair_returns = self.errors = 0
        self.busy = self.unknown = False
        self.failure, self.before_pair = None, None

    def quiescent(self):
        return not self.busy and not self.unknown

    def step(self, state, coefficients, *, location):
        require(self.quiescent(), "control_worker_reentry")
        self.control.reserve_host("legacy" if self.legacy else "bound")
        self.busy = True
        self.entries += 1
        began, cpu = time.monotonic_ns(), time.thread_time_ns()
        self.control.event("host_backend_request", dict(worker=self.label, legacy=self.legacy,
            state=state, coefficients=coefficients, location=location))
        try:
            if self.before_pair is not None:
                self.before_pair()
            if self.failure is not None:
                self.unknown = self.failure == "unknown"
                raise RuntimeError("registered_host_backend_"+self.failure)
            self.control.reserve_host("pair")
            self.pair_attempts += 1
            self.control.event("exact_pair_request", dict(worker=self.label))
            result = exact_integer_step(state, coefficients)
            self.pair_returns += 1
            self.control.event("exact_pair_return", dict(worker=self.label, result=result))
            return result
        except BaseException as error:
            self.errors += 1
            self.control.event("host_backend_failure", dict(worker=self.label,
                error_type=type(error).__name__, error=str(error), completion_unknown=self.unknown))
            raise
        finally:
            self.busy = False
            self.control.event("host_backend_end", dict(worker=self.label,
                wall_ns=time.monotonic_ns()-began, thread_cpu_ns=time.thread_time_ns()-cpu,
                quiescent=self.quiescent()))

    def observation(self):
        return dict(label=self.label, legacy=self.legacy, entries=self.entries,
            pair_attempts=self.pair_attempts, pair_returns=self.pair_returns,
            incomplete_pair_evaluations=None if self.pair_attempts != self.pair_returns else 0,
            error_returns=self.errors, quiescent=self.quiescent())


class Control:
    def __init__(self, directory, plan, compiled_receipt):
        self.directory, self.plan = Path(directory), plan
        self.directory.mkdir()
        self.began, self.cpu = time.monotonic_ns(), time.process_time_ns()
        self.cache_before = router.exp_bounds.cache_info()._asdict()
        self._log = (self.directory/"EVENTS.jsonl").open("xb")
        self._lock, self._budget_lock = Lock(), Lock()
        self._records = self._bytes = self.dispatch_entries = 0
        self.concurrent_unresolved = ()
        self._workers, self._owners = [], []
        self._host_entries = dict(bound=0, legacy=0, pair=0)
        self.case, self.scheduler = plan["id"], plan["scheduler"]
        self.registry = AuthorityRegistry(digest(("controlled-model-case:"+str(self.directory)).encode()),
                                          authority_keys(self.case, BUILD_SHA256))
        self.builder = MemoryBuilder(self.registry, compiled_receipt, self.directory/"builder")
        self._original_child = builder_module.run_child
        self._patch = mock.patch.object(builder_module, "run_child", self._child)
        self._patch.start()
        self.event("control_open", dict(case=self.case, limits=plan,
            memory_prediction_backend="actual frozen Rust binary", cell_backend="host exact reference",
            hia_calls=0, synthetic_weights_not_learned=True))

    def event(self, name, data):
        with self._lock:
            raw = encoded(dict(sequence=self._records, monotonic_ns=time.monotonic_ns(),
                               event=name, data=data))+b"\n"
            require(len(raw) <= 65536 and self._records < 2048
                    and self._bytes+len(raw) <= 16*1048576, "control_journal_budget")
            require(self._log.write(raw) == len(raw), "control_journal_short_write")
            self._log.flush()
            os.fsync(self._log.fileno())
            self._records += 1
            self._bytes += len(raw)

    def reserve_host(self, kind):
        field = dict(bound="bound_cell_entries", legacy="legacy_cell_entries", pair="integer_pairs")[kind]
        with self._budget_lock:
            require(self._host_entries[kind] < self.plan[field], "registered_host_"+kind+"_ceiling")
            self._host_entries[kind] += 1

    def _child(self, *args, **kwargs):
        with self._budget_lock:
            require(self.dispatch_entries < self.plan["rust_children"], "registered_rust_child_ceiling")
            self.dispatch_entries += 1
            ordinal = self.dispatch_entries
        self.event("actual_rust_child_entry", dict(ordinal=ordinal, executable=str(args[0])))
        try:
            receipt = self._original_child(*args, **kwargs)
            self.event("actual_rust_child_return", dict(ordinal=ordinal,
                pid=receipt["pid"], confirmed=receipt["confirmed_quiescent"],
                reason=receipt["reason"], wait4_rusage=receipt["wait4_rusage"]))
            return receipt
        except BaseException as error:
            self.event("actual_rust_child_exception", dict(ordinal=ordinal,
                error_type=type(error).__name__, error=str(error), actual_entry_or_exit_remainder=None))
            raise

    def action(self, label, function, *, error=None, contains=None):
        began, cpu = time.monotonic_ns(), time.thread_time_ns()
        self.event("action_request", dict(label=label))
        try:
            result = function()
        except BaseException as caught:
            self.event("action_exception", dict(label=label, error_type=type(caught).__name__,
                error=str(caught), traceback="".join(traceback.format_exception(caught))[:16384],
                wall_ns=time.monotonic_ns()-began, thread_cpu_ns=time.thread_time_ns()-cpu))
            if error is None or not isinstance(caught, error) or (contains is not None and contains not in str(caught)):
                raise
            return caught
        self.event("action_return", dict(label=label, wall_ns=time.monotonic_ns()-began,
                                        thread_cpu_ns=time.thread_time_ns()-cpu))
        require(error is None, "registered_refusal_did_not_occur:"+label)
        return result

    def initial(self, label="initial", value=None, *, error=None, contains=None):
        value = endpoint(self.case) if value is None else value
        result = self.action(label, lambda: self.builder.initial(value,
            scheduler=self.scheduler, label=label), error=error, contains=contains)
        if error is None:
            publish_json(self.directory/(label+".origin.json"), origin_view(result))
        return result

    def proposal(self, owner, label, value, *, mode="uniform_same_query", error=None, contains=None):
        expected = owner.snapshot()
        result = self.action(label, lambda: self.builder.propose(expected, value,
            scheduler=self.scheduler, mode=mode, label=label), error=error, contains=contains)
        if error is None:
            publish_json(self.directory/(label+".proposal.json"), dict(identity=result.identity,
                active_version=result.active_version, active_origin=result.active_origin,
                mode=result.mode, mode_bound=result.mode_bound, origin=origin_view(result.origin),
                head_bound=decoded(result.head_bound_json)))
        return result

    def worker(self, label, *, legacy=False):
        worker = ReferenceWorker(self, label, legacy=legacy)
        self._workers.append(worker)
        return worker

    def owner(self, origin, *, label="bound"):
        workers = tuple(self.worker(label+"-"+str(i))
                        for i in range(1 if self.scheduler == "serial" else 2))
        owner = BoundSession(self.builder, origin, workers, self.scheduler)
        self._owners.append((label, owner))
        self.capture(label+"-initial", owner)
        return owner, workers

    def capture(self, label, owner):
        value = owner_view(owner)
        publish_json(self.directory/(label+".snapshot.json"), value)
        return value

    def stage(self, owner, proposal, label, reason="admitted", accepted=True):
        verdict = self.action(label, lambda: owner.stage(proposal, expected=owner.snapshot()))
        self.event("stage_observation", dict(label=label, verdict=asdict(verdict)))
        require(verdict.accepted is accepted and verdict.reason == reason, "unexpected_stage_verdict:"+label)
        return verdict

    def advance(self, owner, label, *, value_ages=(0,)*8, feature_ages=(0,)*8,
                parameter_age=0, error=None, contains=None):
        result = self.action(label, lambda: owner.advance(value_ages=value_ages,
            feature_ages=feature_ages, parameter_age=parameter_age, expected=owner.snapshot()),
            error=error, contains=contains)
        if error is None:
            publish_json(self.directory/(label+".transition.json"), transition_view(result))
        return result

    def finish(self):
        if self.concurrent_unresolved:
            # Never acquire a possibly held owner/builder/registry lock or claim
            # a sealed cost prefix after a finite join failed. No later case runs.
            self._patch.stop()
            result = dict(case=self.case, concurrent_unresolved=self.concurrent_unresolved,
                accounting=None, counts=None, workers=None, cleanup_errors=[
                    dict(phase="threads", error="governed_use_completion_unknown")],
                actual_child_or_call_remainder=None, authority_state="unknown_or_held; not reset",
                journal_sealed=False, wall_ns=time.monotonic_ns()-self.began,
                parent_cpu_ns=time.process_time_ns()-self.cpu, hia_native_cell_scalar_calls=0,
                scope="partial failure observation; do not infer zero actual calls")
            publish_json(self.directory/"COST_AND_FINAL.json", result)
            return result
        errors, accounting = [], None
        def save(phase, function):
            try:
                return function()
            except BaseException as error:
                errors.append(dict(phase=phase, error_type=type(error).__name__, error=str(error),
                                   traceback="".join(traceback.format_exception(error))[:16384]))
                return None
        save("restore_child_entry", self._patch.stop)
        for label, owner in self._owners:
            save(label+"_snapshot", lambda label=label, owner=owner:
                 self.capture(label+"-final", owner))
            save(label+"_events", lambda label=label, owner=owner:
                 write_new(self.directory/(label+".owner.jsonl"),
                           b"\n".join(owner.events())+b"\n", 4*1048576))
        save("authority_events", lambda: write_new(self.directory/"AUTHORITY.jsonl",
             b"\n".join(self.registry.events())+b"\n", 4*1048576))
        save("authority_final", lambda: publish_json(self.directory/"AUTHORITY_FINAL.json",
             dict(status=self.registry.status())))
        accounting = save("actual_build_readback", lambda: tally_builds(self.builder, self.directory))
        workers = tuple(worker.observation() for worker in self._workers)
        counts = dict(bound_backend_entries=sum(w["entries"] for w in workers if not w["legacy"]),
            legacy_backend_entries=sum(w["entries"] for w in workers if w["legacy"]),
            exact_pair_attempts=sum(w["pair_attempts"] for w in workers),
            exact_pair_returns=sum(w["pair_returns"] for w in workers),
            backend_error_returns=sum(w["error_returns"] for w in workers),
            bound_state_publications=sum(owner.snapshot().transition for _, owner in self._owners))
        for phase, operation in (("journal_flush", self._log.flush),
                ("journal_fsync", lambda: os.fsync(self._log.fileno())), ("journal_close", self._log.close)):
            save(phase, operation)
        result = dict(case=self.case, dispatch_entries=self.dispatch_entries, accounting=accounting,
            workers=workers, counts=counts, cleanup_errors=errors, cache_before=self.cache_before,
            cache_after=router.exp_bounds.cache_info()._asdict(),
            wall_ns=time.monotonic_ns()-self.began, parent_cpu_ns=time.process_time_ns()-self.cpu,
            scope="complete control through observation; outer runner separately includes final writes",
            hia_native_cell_scalar_calls=0, ordinary_execute_receipts=0, old_trajectory_replays=0)
        publish_json(self.directory/"COST_AND_FINAL.json", result)
        return result
