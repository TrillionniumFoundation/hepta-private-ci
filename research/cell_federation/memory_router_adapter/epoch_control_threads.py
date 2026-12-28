"""Three real Event-coordinated threads; no timing/speed claim or synthetic work."""
from threading import Event, Thread
import sys
import traceback
from unittest import mock

from .authority import AuthorityError
from .epoch_control_positive import entered
from .epoch_control_views import live_preserved, owner_view
from .io_bound import publish_json
from .records import decoded, require

WAIT_SECONDS, JOIN_SECONDS, CLEANUP_JOIN_SECONDS = 10, 10, 3


class Threads:
    def __init__(self, control):
        self.control, self.started, self.releases = control, [], []
        self.results, self.errors = {}, {}

    def start(self, name, function):
        require(len(self.started) < 3, "registered_three_thread_ceiling")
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
        self.control.event("thread_start_request", dict(name=name))
        thread.start()
        self.control.event("thread_start_return", dict(name=name, ident=thread.ident))
        return done

    def finish(self):
        enclosing, joins, alive = sys.exception(), [], []
        enclosing_record = None if enclosing is None else dict(type=type(enclosing).__name__,
            error=str(enclosing), traceback="".join(traceback.format_exception(enclosing))[:16384])
        for release in self.releases:
            release.set()
        # Both passes have explicit per-thread upper bounds; no unbounded join.
        for seconds in (JOIN_SECONDS, CLEANUP_JOIN_SECONDS):
            for name, thread, _ in self.started:
                try:
                    thread.join(seconds)
                except BaseException as error:
                    joins.append(dict(thread=name, phase_seconds=seconds,
                                      type=type(error).__name__, error=str(error)))
        for name, thread, _ in self.started:
            try:
                if thread.is_alive():
                    alive.append(name)
            except BaseException as error:
                joins.append(dict(thread=name, type=type(error).__name__, error=str(error)))
                alive.append(name)
        self.control.concurrent_unresolved = tuple(alive)
        if alive:
            # Read only static names; never acquire journal/owner/registry/builder
            # locks or inspect shared evolving results after unconfirmed joins.
            publish_json(self.control.directory/"THREAD_COMPLETION_UNKNOWN.json", dict(
                unresolved_threads=alive, started_threads=[name for name, _, _ in self.started],
                join_observations=joins, enclosing_exception=enclosing_record,
                shared_results_not_read=True, governed_completion=None,
                journal_sealed=False, retry_authorized=False, authority_reset=False))
            raise RuntimeError("query_control_thread_completion_unknown")
        self.control.event("thread_completion", dict(
            joined=[name for name, _, done in self.started if done.is_set()],
            errors=self.errors, joins=joins, enclosing_exception=enclosing_record,
            controlled_gates_not_throughput=True))
        require(not self.errors and not joins,
                "query_control_thread_exception:"+repr((self.errors, joins)))


def wait(event, reason):
    require(event.wait(WAIT_SECONDS), reason)


def held_without_wait(lock):
    obtained = lock.acquire(blocking=False)
    if obtained:
        lock.release()
    return not obtained


def thread_order(control):
    owner = control.owner
    entered(control, 1024, "thread-context", adopt=True)
    original = owner.snapshot()
    paused, release, revoke_entered, stale_entered = Event(), Event(), Event(), Event()
    group = Threads(control)
    group.releases.append(release)
    def before_pair():
        paused.set()
        wait(release, "query_actual_pair_gate_timeout")
    def advance():
        return control.action("thread-advance", lambda: owner.advance(
            value_ages=(0,)*8, feature_ages=(0,)*8, expected=original))
    def revoke():
        return control.action("thread-input-revoke",
                              lambda: control.inputs.revoke(control.permit(1024)))
    def stale():
        error = control.action("thread-stale-enter", lambda: owner.enter(control.permit(512),
            "stale-context", expected=original), error=ValueError,
            contains="stale_or_foreign_epoch_snapshot")
        return dict(refusal_type=type(error).__name__, refusal=str(error))
    original_revoke, original_enter = control.inputs.registry.revoke, owner.enter
    def observe_revoke(key):
        revoke_entered.set()
        return original_revoke(key)
    def observe_enter(permit, name, *, expected):
        stale_entered.set()
        return original_enter(permit, name, expected=expected)
    control.before_pair = before_pair
    with mock.patch.object(control.inputs.registry, "revoke", observe_revoke), \
            mock.patch.object(owner, "enter", observe_enter):
        try:
            group.start("query-advance", advance)
            wait(paused, "actual_host_pair_not_paused")
            probes = dict(owner=held_without_wait(owner._lock),
                input_authority=held_without_wait(control.inputs.registry._lock),
                model_authority=held_without_wait(control.registry._lock),
                worker=held_without_wait(control.workers[0]._lock))
            require(all(probes.values()), "registered_guarded_worker_interleaving")
            revoked = group.start("query-revoke", revoke)
            stale_done = group.start("query-stale", stale)
            wait(revoke_entered, "actual_revoker_not_entered")
            wait(stale_entered, "actual_stale_owner_request_not_entered")
            require(not revoked.is_set() and not stale_done.is_set(),
                    "blocked_call_bypassed_held_owner_or_guard")
            control.event("actual_lock_order_observed", dict(probes=probes,
                revoker_entered=True, stale_entered=True, revoked_done=False, stale_done=False,
                no_sleep_or_busy_work=True))
        finally:
            try:
                group.finish()
            finally:
                control.before_pair = None
    require(len(group.started) == 3 and set(group.results)
            == {"query-advance", "query-revoke", "query-stale"}, "exact_three_joined_thread_results")
    result = group.results["query-advance"]
    publish_json(control.directory/"THREAD_TRANSITION.json", result)
    before_denial = control.capture("thread-published")
    require(owner.snapshot().context.transition == 1
            and control.workers[0].status()["actual_pair_returns"] == 1
            and result["next_state"] == owner.snapshot().context.state
            and control.permit(1024).authority_key not in control.inputs.registry.status()[1],
            "one_actual_publication_before_completed_revoke")
    events = tuple(decoded(raw) for raw in control.inputs.registry.events())
    revoked_sequence = next(item["sequence"] for item in events if item["event"] == "revoked")
    publications = tuple(item["sequence"] for item in events
        if item["event"] == "checked" and item["data"]["phase"] == "epoch_advance"
        and item["data"].get("check") == "final_publication")
    require(len(publications) == 1 and publications[0] < revoked_sequence,
            "guard_publication_precedes_actual_revoke")
    control.action("next-advance-after-revoke", lambda: owner.advance(
        value_ages=tuple((1+r)%2 for r in range(8)),
        feature_ages=tuple((1+2*r+1)%2 for r in range(8)), expected=owner.snapshot()),
        error=AuthorityError, contains="source_or_runtime_authority_denied")
    live_preserved(before_denial, control.capture("thread-revoked-failed"))
    require(control.workers[0].status()["actual_pair_returns"] == 1,
            "revoked_followup_executed_no_new_pair")
    return dict(actual_threads=3, exact_publications=1, stale_refusal=group.results["query-stale"],
        final_guard_before_revoke=True, new_pair_after_revoke=0,
        artificial_gate_not_parallel_performance=True)
