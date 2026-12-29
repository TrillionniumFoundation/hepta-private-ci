"""Finite live-owner controls, forwarding each actual backend call once."""
from fractions import Fraction as F
from pathlib import Path
from threading import Lock
import struct
import time
import traceback
from unittest import mock

from risk_budget_ledger import RiskLedger, RiskPlan
from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from . import fixtures, gain, owner_port
from .owner import FeedbackOwner
from .owner_input import FeedbackInputAuthority
from .owner_records import FeedbackContract, InputGrant
from .live_views import owner_view
from .. import epoch_worker
from ..authority import AuthorityRegistry
from ..compiled_build import load_compiled_build
from ..epoch_control_journal import ControlJournal
from ..epoch_risk import RiskContinuity
from ..epoch_worker import EpochHostWorker
from ..io_bound import publish_json, sync_directory
from ..records import decoded, digest, require


class GlobalWork:
    def __init__(self):
        self._lock, self._counts = Lock(), dict(rust_entries=0, host_entries=0)

    def enter(self, kind):
        cap = {"rust_entries":128, "host_entries":245}[kind]
        with self._lock:
            require(self._counts[kind] < cap, "live_feedback_global_work_cap:"+kind)
            self._counts[kind] += 1

    def snapshot(self):
        with self._lock:
            return dict(self._counts)


class LiveControl:
    def __init__(self, directory, case, compiled_receipt, risk_record, global_work):
        self.root, self.case = Path(directory), case
        self.root.mkdir(mode=0o700)
        sync_directory(self.root.parent)
        self.compiled_receipt, self.risk_record = compiled_receipt, risk_record
        self.global_work = global_work
        self.began, self.cpu = time.monotonic_ns(), time.process_time_ns()
        self.cache_before = router.exp_bounds.cache_info()._asdict()
        self.journal = ControlJournal(self.root/"EVENTS.jsonl")
        self._count_lock, self.counts, self._patches = Lock(), {}, []
        self.owner = self.port = self.inputs = self.registry = self.risk = None
        self.workers, self.authority_hooks = [], []
        self.failed = self.journal_failed = False
        self.unresolved_threads = ()
        self.event("case_open", dict(case=case["id"], registered=case["maximum"],
            actual_memory_backend="frozen Rust binary",
            actual_cell_backend="sequential host exact_integer_step",
            new_statistical_reservations=0, new_hia_calls=0))

    def event(self, event, data):
        require(not self.journal_failed, "live_control_journal_failed")
        try:
            self.journal.event(event, data)
        except BaseException:
            self.failed = self.journal_failed = True
            raise

    def count(self, key, maximum=None):
        with self._count_lock:
            current = self.counts.get(key, 0)
            require(maximum is None or current < maximum, "live_control_registered_cap:"+key)
            self.counts[key] = current+1

    def action(self, label, operation, *, expected_type=None, exact_reason=None):
        began, cpu = time.monotonic_ns(), time.thread_time_ns()
        self.event("owner_action_request", dict(label=label))
        try:
            value = operation()
        except BaseException as error:
            try:
                self.event("owner_action_exception", dict(label=label,
                    type=type(error).__name__, error=str(error),
                    traceback="".join(traceback.format_exception(error))[:16384],
                    wall_ns=time.monotonic_ns()-began,
                    thread_cpu_ns=time.thread_time_ns()-cpu))
            except BaseException as retention_error:
                raise error from retention_error
            require(expected_type is not None and isinstance(error, expected_type)
                    and (exact_reason is None or str(error) == exact_reason),
                    "live_control_unexpected_action_failure:"+label)
            return error
        self.event("owner_action_return", dict(label=label,
            wall_ns=time.monotonic_ns()-began, thread_cpu_ns=time.thread_time_ns()-cpu))
        require(expected_type is None, "live_control_expected_exception_missing:"+label)
        return value

    def check(self, condition, label):
        self.event("check", dict(label=label, passed=condition is True))
        require(condition is True, label)

    def _authority_hook(self, registry, kind):
        original = registry._append
        def append(event, data):
            try:
                original(event, data)
                raw = registry._events[-1]
                self.event("actual_"+kind+"_authority", dict(
                    original=decoded(raw), original_sha256=digest(raw)))
            except BaseException:
                registry._failed = True
                raise
        patch = mock.patch.object(registry, "_append", append)
        patch.start()
        self._patches.append(patch)

    def _instrument(self):
        original_child, original_pair = owner_port.run_child, epoch_worker.exact_integer_step
        cap = self.case["maximum"]
        def child(*args, **kwargs):
            self.count("child_wrapper_attempts", cap["rust_children"])
            self.event("actual_rust_child_request", dict(executable=str(args[0]),
                                                       execution=args[5]))
            self.global_work.enter("rust_entries")
            self.count("rust_function_entries", cap["rust_children"])
            try:
                value = original_child(*args, **kwargs)
            except BaseException as error:
                self.event("actual_rust_child_raised", dict(
                    execution=args[5], type=type(error).__name__,
                    error=str(error), returned_tail=None))
                raise
            self.count("rust_function_returns")
            self.event("actual_rust_child_return", dict(execution=args[5], pid=value["pid"],
                confirmed=value["confirmed_quiescent"], reason=value["reason"],
                exact_pid_usage=value["wait4_rusage"]))
            return value
        def pair(state, coefficients):
            self.count("pair_wrapper_attempts", cap["host_pair_requests"])
            self.event("actual_host_pair_request", dict(state=state, coefficients=coefficients))
            self.global_work.enter("host_entries")
            self.count("host_function_entries", cap["host_pair_requests"])
            value = original_pair(state, coefficients)
            self.count("host_function_returns")
            self.event("actual_host_pair_return", dict(result=value))
            return value
        for module, name, replacement in ((owner_port, "run_child", child),
                                          (epoch_worker, "exact_integer_step", pair)):
            patch = mock.patch.object(module, name, replacement)
            patch.start()
            self._patches.append(patch)

    def prepare(self):
        compiled = load_compiled_build(self.compiled_receipt)
        original = fixtures.protocol()
        artifact = fixtures.artifact(original["fixtures"]["U"])
        base, _ = fixtures.endpoint("U", artifact, (gain.Q//2,)*8)
        contract = FeedbackContract(base.artifact, base.manifest, base.selected_json, compiled.identity)
        specifications = self.case.get("context_queries", (self.case.get("context_query"),))
        grants = tuple(InputGrant(item["label"],
            digest(("controlled-live-feedback-input:"+self.case["id"]+":"+item["label"]).encode()),
            struct.pack("<8h", *item["q12"])) for item in specifications)
        self.registry = AuthorityRegistry(
            digest(("live-feedback-model:"+str(self.root)).encode()),
            (base.authority_key(compiled.identity),))
        self.inputs = FeedbackInputAuthority(
            digest(("live-feedback-input:"+str(self.root)).encode()), contract, grants)
        self._authority_hook(self.registry, "model")
        self._authority_hook(self.inputs.registry, "input")
        self.port = owner_port.FeedbackReadoutPort(
            self.registry, self.compiled_receipt, self.root/"port")
        record = self.risk_record
        require(record["plan"] == dict(plan_id="query-owner-control-Q01",
            protocol_sha256="cb5ebd5d091668b51b52dd3236f33d84cdeb4448b929f5c96caf42c7844f7a18",
            global_alpha="1/100", maximum_trials=8), "live_feedback_existing_risk_plan")
        plan = RiskPlan(record["plan"]["plan_id"], record["plan"]["protocol_sha256"],
                        F(record["plan"]["global_alpha"]), record["plan"]["maximum_trials"])
        # Constructor only. First real file read is the owner's actual observer.
        ledger = RiskLedger(Path(record["path"]), plan)
        self.risk = RiskContinuity(ledger)
        self.workers = [EpochHostWorker(self.root/("worker-"+str(slot)), slot)
                        for slot in range(2)]
        self._instrument()
        self.owner = FeedbackOwner(self.port, self.inputs, self.risk, tuple(self.workers),
                                   contract, self.root/"owner")
        self.event("prepared", dict(contract=contract.identity, model=contract.function.identity,
            build=compiled.identity, existing_risk_path=record["path"],
            new_ledger_creates=0, new_reservations=0, actual_memory_calls_so_far=0,
            actual_host_pair_calls_so_far=0, derived_input_scopes=tuple(
                self.inputs.permit(grant.label).identity for grant in grants)))
        return self.capture("created")

    def capture(self, label):
        value = owner_view(self.owner)
        publish_json(self.root/(label+".owner.json"), value)
        return value

    def enter(self, label, *, adopt=False):
        method = self.owner.adopt_and_enter if adopt else self.owner.enter
        value = self.action("enter:"+label, lambda: method(self.inputs.permit(label),
                                                       expected=self.owner.snapshot()))
        self.capture(label+"-entered")
        return value

    def advance(self, *, zero=False):
        snapshot = self.owner.snapshot()
        k = snapshot.context.transition
        ages = ((0,)*8,)*3 if zero else (
            tuple(min(k, (k+r)%3) for r in range(8)),
            tuple(min(k, (2*k+r+1)%3) for r in range(8)),
            tuple(min(k, (k+2*r+2)%3) for r in range(8)))
        return self.owner.advance(value_ages=ages[0], feature_ages=ages[1],
            memory_ages=ages[2], parameter_age=0, expected=snapshot)

    def finish(self):
        from .live_retention import finish
        return finish(self)
