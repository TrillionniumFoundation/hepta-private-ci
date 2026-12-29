"""M13/M14: bounded Event-coordinated lock/authority controls, not speed tests."""
from contextlib import contextmanager
from threading import Event, Thread
import sys
import time
import traceback
from unittest import mock

from . import authority as authority_module
from . import builder as builder_module
from .authority import AuthorityError
from .builder import MemoryBuilder
from .io_bound import MAX_CONTROL, publish_json, read_bounded, write_new
from .model_fixtures import endpoint
from .model_observation import owner_view, retained_live_except_poison
from .readback import inspect
from .records import decoded, digest, encoded, require

WAIT_SECONDS = 10
JOIN_SECONDS = 40


class Threads:
    def __init__(self, control):
        self.control, self.started, self.releases = control, [], []
        self.results, self.errors = {}, {}

    def start(self, name, function):
        done = Event()
        def run():
            try:
                self.results[name] = function()
            except BaseException as error:
                self.errors[name] = dict(type=type(error).__name__, error=str(error),
                    traceback="".join(traceback.format_exception(error))[:16384])
            finally:
                done.set()
        thread = Thread(target=run, name=name, daemon=True)
        self.started.append((name, thread, done))
        thread.start()
        return done

    def finish(self):
        enclosing = sys.exception()
        for release in self.releases:
            release.set()
        deadline = time.monotonic()+JOIN_SECONDS
        joins, alive = [], []
        for name, thread, _ in self.started:
            try:
                thread.join(max(0, deadline-time.monotonic()))
            except BaseException as error:
                joins.append(dict(thread=name, type=type(error).__name__, error=str(error)))
            try:
                if thread.is_alive():
                    alive.append(name)
            except BaseException as error:
                joins.append(dict(thread=name, type=type(error).__name__, error=str(error)))
                alive.append(name)
        self.control.concurrent_unresolved = tuple(alive)
        enclosing_record = None if enclosing is None else dict(type=type(enclosing).__name__,
            error=str(enclosing), traceback="".join(traceback.format_exception(enclosing))[:16384])
        if alive:
            # No shared journal/owner/builder/registry lock, and no read of the
            # still-changing worker results/errors, is permitted on this path.
            publish_json(self.control.directory/"THREAD_COMPLETION_UNKNOWN.json",
                dict(unresolved_threads=alive, started_threads=[name for name, _, _ in self.started],
                    join_observations=joins, enclosing_exception=enclosing_record,
                    shared_results_not_read=True, journal_sealed=False,
                    governed_use_completion=None, authority_reset=False))
            raise RuntimeError("controlled_thread_completion_unknown")
        self.control.event("thread_completion", dict(alive=[], errors=self.errors, join_errors=joins,
            enclosing_exception=enclosing_record,
            joined=[name for name, _, done in self.started if done.is_set()],
            artificial_coordination_not_throughput=True))
        require(not self.errors and not joins, "controlled_thread_exception:"+repr((self.errors, joins)))


def wait(event, reason):
    require(event.wait(WAIT_SECONDS), reason)


def m13(c):
    owner, workers = c.owner(c.initial())
    proposal8 = c.proposal(owner, "prepared8", endpoint(c.case, bias=8))
    original_snapshot = owner.snapshot()
    entered, release, build_waiting = Event(), Event(), Event()
    group = Threads(c)
    group.releases.append(release)
    actual_publication = authority_module._Guard.publication
    actual_guard = authority_module.AuthorityRegistry.guard
    def publication(guard):
        if guard._registry is c.registry and guard.phase == "stage":
            entered.set()
            wait(release, "stage_publication_gate_timeout")
        return actual_publication(guard)
    @contextmanager
    def guarded(registry, keys, **kwargs):
        if registry is c.registry and kwargs["phase"] == "memory_build":
            require(c.builder._lock.locked(), "build_must_own_builder_before_registry")
            build_waiting.set()
        with actual_guard(registry, keys, **kwargs) as guard:
            yield guard
    with mock.patch.object(authority_module._Guard, "publication", publication), \
            mock.patch.object(authority_module.AuthorityRegistry, "guard", guarded):
        try:
            group.start("m13-stage", lambda: c.stage(owner, proposal8, "concurrent-stage8"))
            wait(entered, "stage_did_not_reach_publication")
            done = group.start("m13-build", lambda: c.action("concurrent-build16",
                lambda: c.builder.propose(original_snapshot, endpoint(c.case, bias=16),
                    scheduler=c.scheduler, mode="uniform_same_query", label="concurrent16")))
            wait(build_waiting, "build_did_not_reach_held_registry")
            require(c.builder._lock.locked() and c.registry._lock.locked() and not done.is_set(),
                    "required_builder_registry_interleaving_not_observed")
            c.event("lock_order_interleaving", dict(owner_and_registry_held_by_stage=True,
                builder_held_by_build=True, build_complete=False))
        finally:
            group.finish()
    proposal16 = group.results["m13-build"]
    c.stage(owner, proposal16, "stage16-after-join")
    backend_entered, backend_release, revoke_waiting = Event(), Event(), Event()
    group2 = Threads(c)
    group2.releases.append(backend_release)
    def before_pair():
        backend_entered.set()
        wait(backend_release, "actual_reference_gate_timeout")
    workers[0].before_pair = before_pair
    actual_revoke = authority_module.AuthorityRegistry.revoke
    def revoke(registry, key):
        if registry is c.registry:
            revoke_waiting.set()
        return actual_revoke(registry, key)
    with mock.patch.object(authority_module.AuthorityRegistry, "revoke", revoke):
        try:
            group2.start("m13-advance", lambda: c.advance(owner, "advance-under-revocation"))
            wait(backend_entered, "reference_backend_not_entered")
            done = group2.start("m13-revoke", lambda: c.action("concurrent-revoke",
                lambda: c.registry.revoke(proposal16.origin.authority_key)))
            wait(revoke_waiting, "revoker_not_started")
            require(c.registry._lock.locked() and not done.is_set(),
                    "revocation_must_wait_for_guarded_use")
        finally:
            group2.finish()
    workers[0].before_pair = None
    require(owner.snapshot().transition == 1 and workers[0].pair_returns == 1,
            "exactly_one_guarded_publication")
    events = tuple(decoded(raw) for raw in c.registry.events())
    revoked = next(item["sequence"] for item in events if item["event"] == "revoked")
    checks = [item["sequence"] for item in events if item["event"] == "checked"
              and item["data"]["phase"] == "advance"
              and item["data"].get("check") == "final_publication"]
    require(len(checks) == 1 and checks[0] < revoked, "publication_guard_precedes_revocation")
    before = c.capture("before-revoked-advance", owner)
    c.advance(owner, "advance-after-revocation", error=AuthorityError,
              contains="source_or_runtime_authority_denied")
    retained_live_except_poison(before, owner_view(owner))
    return dict(lock_order_interleaving_observed=True, one_publication_before_revocation=True,
                artificial_waits_not_parallel_speed_evidence=True)


def m14(c):
    actual_time = builder_module.time
    class PredispatchClock:
        calls = 0
        @classmethod
        def monotonic_ns(cls):
            cls.calls += 1
            return actual_time.monotonic_ns()+(31_000_000_000 if cls.calls > 1 else 0)
        process_time_ns = staticmethod(actual_time.process_time_ns)
    c.event("synthetic_clock_scope", dict(scope="builder module only; no actual child",
        not_latency_measurement=True, outer_cost_uses_actual_clock=True))
    with mock.patch.object(builder_module, "time", PredispatchClock):
        c.initial("pre-dispatch-clock", error=ValueError, contains="build_deadline_before_actual_child")
    require(c.dispatch_entries == 0, "synthetic_deadline_dispatched")
    entered, release, revoke_waiting = Event(), Event(), Event()
    group = Threads(c)
    group.releases.append(release)
    actual_child = builder_module.run_child
    actual_publish = builder_module.publish_json
    actual_revoke = authority_module.AuthorityRegistry.revoke
    def child(*args, **kwargs):
        require(c.registry._lock.locked(), "actual_build_guard_not_held")
        entered.set()
        wait(release, "actual_build_gate_timeout")
        return actual_child(*args, **kwargs)
    def publication(path, value):
        if path.name == "VERIFIED.json":
            c.event("registered_verified_publication_failure", dict(path=str(path),
                full_rust_result_and_stdout_already_verified=True))
            raise OSError("registered_caller_verified_publication_failure")
        return actual_publish(path, value)
    def revoke(registry, key):
        if registry is c.registry:
            revoke_waiting.set()
        return actual_revoke(registry, key)
    with mock.patch.object(builder_module, "run_child", child), \
            mock.patch.object(builder_module, "publish_json", publication), \
            mock.patch.object(authority_module.AuthorityRegistry, "revoke", revoke):
        try:
            group.start("m14-build", lambda: c.initial("publication-failure",
                error=OSError, contains="registered_caller_verified_publication_failure"))
            wait(entered, "actual_build_not_guarded_before_dispatch")
            done = group.start("m14-revoke", lambda: c.action("revoke-during-build",
                lambda: c.registry.revoke(endpoint(c.case).authority_key(c.builder.build_identity))))
            wait(revoke_waiting, "build_revoker_not_started")
            require(c.registry._lock.locked() and not done.is_set(),
                    "revocation_crossed_actual_memory_guard")
        finally:
            group.finish()
    require(not c.builder._origins and not c.builder._proposals
            and c.dispatch_entries == 1 and not c.registry.status()[2],
            "publication_failure_must_not_issue_origin_or_forget_use")
    c.initial("publication-failure", error=ValueError, contains="build_label_already_consumed_no_retry")
    require(c.dispatch_entries == 1, "same_origin_label_reexecuted")
    directory = c.builder._root/"publication-failure"
    failure = decoded(read_bounded(directory/"FAILURE.json", MAX_CONTROL))
    request = read_bounded(directory/"REQUEST.json", 65536)
    rb = inspect(directory/"rust", request, failure["execution_id"])
    MemoryBuilder._stdout(directory, directory/"rust", rb, failure["execution_id"], failure["child"])
    raw_stdout = read_bounded(directory/"child.stdout", 65536)
    altered = decoded(raw_stdout)
    altered["status"] = "proposal_ready"
    altered_raw = encoded(altered)+b"\n"
    copied = c.directory/"copied-altered-stdout"
    copied.mkdir()
    write_new(copied/"child.stdout", altered_raw, 65536)
    write_new(copied/"child.stderr", read_bounded(directory/"child.stderr", 65536), 65536)
    child_copy = dict(failure["child"], stdout=dict(failure["child"]["stdout"],
        seen=len(altered_raw), stored=len(altered_raw), sha256=digest(altered_raw)))
    c.action("altered-stdout-refused", lambda: MemoryBuilder._stdout(copied, directory/"rust", rb,
        failure["execution_id"], child_copy), error=ValueError,
        contains="actual_child_stdout_result_binding")
    require(read_bounded(directory/"child.stdout", 65536) == raw_stdout,
            "actual_stdout_changed_by_copy_control")
    publish_json(c.directory/"COPIED_STDOUT_OBSERVATION.json", dict(original_sha256=digest(raw_stdout),
        altered_sha256=digest(altered_raw), copied_receipt=child_copy, new_model_calls=0,
        scope="untrusted copy control; not an original child receipt"))
    return dict(actual_rust_predictions=1, issued_origins=0, same_label_retries_dispatched=0,
                actual_model_use_remained_guarded=True, synthetic_deadline_is_not_latency=True)
