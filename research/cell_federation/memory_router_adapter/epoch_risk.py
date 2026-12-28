"""Read-only continuity of one actual pinned RiskLedger across query contexts.

This observer has no create, reserve, refund, reveal or evaluator API. It is not
an atomic reservation, a risk grant, a rollback anchor or statistical approval.
The original ledger's trusted-local-file assumptions continue to apply.
"""
from dataclasses import asdict
from pathlib import Path
from threading import Lock
import time
import uuid

import risk_budget_ledger as ledger_api
import sequential_utility as utility_api

from .io_bound import read_bounded
from .records import digest, encoded, is_digest, require

SOURCE_COMMIT = "a73fdef1fe48b88b9affe115d74988acc121c34a"
SOURCE_PINS = (
    ("tools/cell_learning/risk_budget_ledger.py", "7bb741217df85cb3e6fa82efb7775c89228816e5",
     "de29fcd583cce4622fb073267f74531c766c5ab6d40ee850b950df7dd98de566"),
    ("tools/cell_learning/sequential_utility.py", "25c9cd7ad3de621096621c0c81fd3de1e4d7ef96",
     "9c0999b172030505562fb9d05f81bedd511e35970d2e7f4f6fdd40ce13a9d573"),
)
MAX_OBSERVATIONS = 2048
MAX_OBSERVATION_BYTES = 8192
_ACTUAL_LEDGER_TYPE = ledger_api.RiskLedger
_ACTUAL_SNAPSHOT = ledger_api.RiskLedger.snapshot


def source_binding():
    result = []
    for module, (repo_path, blob, sha) in zip(
            (ledger_api, utility_api), SOURCE_PINS, strict=True):
        path = Path(module.__file__).absolute()
        require(path.name == Path(repo_path).name, "risk_loaded_module_name")
        raw = read_bounded(path, 65536)
        require(digest(raw) == sha, "risk_loaded_source_changed")
        result.append(dict(module=module.__name__, loaded_path=str(path),
            repository_path=repo_path, source_commit=SOURCE_COMMIT, blob=blob,
            sha256=sha, bytes=len(raw)))
    require(ledger_api.RiskLedger is _ACTUAL_LEDGER_TYPE
            and ledger_api.RiskLedger.snapshot is _ACTUAL_SNAPSHOT,
            "risk_loaded_snapshot_api_changed")
    return tuple(result)


class RiskContinuity:
    def __init__(self, ledger):
        require(type(ledger) is _ACTUAL_LEDGER_TYPE, "actual_existing_risk_ledger_required")
        self._source = source_binding()
        self._ledger, self._lock = ledger, Lock()
        self.identity = uuid.uuid4().hex
        self._owner, self._token = None, None
        self._last, self._events, self._failed = None, [], False

    def claim(self, owner_label):
        require(type(owner_label) is str and 0 < len(owner_label) <= 64,
                "risk_observer_owner_label")
        with self._lock:
            require(self._owner is None and not self._failed, "risk_observer_already_claimed")
            self._owner, self._token = owner_label, object()
            return self._token

    def events(self):
        with self._lock:
            return tuple(self._events)

    def status(self):
        with self._lock:
            return dict(identity=self.identity, owner=self._owner,
                observations=len(self._events), failed=self._failed,
                last=None if self._last is None else asdict(self._last))

    def observe(self, token, *, phase):
        with self._lock:
            require(token is self._token and token is not None
                    and not self._failed, "risk_observer_unavailable")
            require(type(phase) is str and 0 < len(phase) <= 64, "risk_observation_phase")
            require(len(self._events) < MAX_OBSERVATIONS, "risk_observation_capacity")
            started, cpu = time.monotonic_ns(), time.thread_time_ns()
            current = None
            try:
                require(source_binding() == self._source, "risk_loaded_path_binding_changed")
                current = _ACTUAL_SNAPSHOT(self._ledger)
                require(type(current) is ledger_api.Snapshot
                        and is_digest(current.plan_binding), "actual_risk_snapshot_type")
                if self._last is not None:
                    prior = self._last
                    require(current.plan == prior.plan
                            and current.plan_binding == prior.plan_binding
                            and len(current.allocations) >= len(prior.allocations)
                            and current.allocations[:len(prior.allocations)] == prior.allocations
                            and current.spent_alpha >= prior.spent_alpha
                            and current.remaining_alpha <= prior.remaining_alpha,
                            "risk_prefix_shrank_or_changed")
                require(source_binding() == self._source, "risk_source_changed_after_observation")
                value = dict(schema="hepta.memory-router.query-risk-observation.v1",
                    observer=self.identity, owner=self._owner, sequence=len(self._events),
                    phase=phase, plan_binding=current.plan_binding,
                    allocation_count=len(current.allocations),
                    allocation_prefix_sha256=digest(encoded(current.allocations)),
                    spent_alpha=current.spent_alpha, remaining_alpha=current.remaining_alpha,
                    actual_ledger_snapshot_returned=True, prefix_continuity=True,
                    evaluation_execution_authorized=False, production_adoption_authorized=False,
                    production_reward_authorized=False, atomic_reservation=False,
                    created_or_refunded_trials=0,
                    wall_ns=time.monotonic_ns()-started,
                    thread_cpu_ns=time.thread_time_ns()-cpu)
                raw = encoded(value)
                require(len(raw) <= MAX_OBSERVATION_BYTES, "risk_observation_bytes")
                self._events.append(raw)
                self._last = current
                return raw
            except BaseException as error:
                self._failed = True
                raw = encoded(dict(schema="hepta.memory-router.query-risk-failure.v1",
                    observer=self.identity, owner=self._owner, sequence=len(self._events),
                    phase=phase, error_type=type(error).__name__, error=str(error)[:1024],
                    actual_ledger_snapshot_returned=current is not None,
                    observed_allocation_count=None if current is None else len(current.allocations),
                    prefix_continuity=False, prior_prefix_retained=True,
                    wall_ns=time.monotonic_ns()-started,
                    thread_cpu_ns=time.thread_time_ns()-cpu))
                require(len(raw) <= MAX_OBSERVATION_BYTES, "risk_failure_observation_bytes")
                self._events.append(raw)
                raise
