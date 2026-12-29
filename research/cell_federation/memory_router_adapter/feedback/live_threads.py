"""One Event-coordinated real revocation race; no sleeps or added work."""
from threading import Event, Thread, get_ident
import time
import traceback
from unittest import mock

from .live_cases import _retained_old_science
from ..authority import AuthorityError
from ..io_bound import publish_json
from ..records import require


class ThreadCompletionUnknown(RuntimeError):
    pass


def L04(control):
    label = control.case["context_query"]["label"]
    control.enter(label, adopt=True)
    before = control.capture("before-race")
    paused, release, revoke_blocked, revoke_done = Event(), Event(), Event(), Event()
    results, errors, started, probe_records = {}, {}, [], []
    underlying_lock, revoker_ident = control.inputs.registry._lock, [None]
    class ContentionProbe:
        def acquire(self, *args, **kwargs):
            return underlying_lock.acquire(*args, **kwargs)
        def release(self):
            return underlying_lock.release()
        def locked(self):
            return underlying_lock.locked()
        def __enter__(self):
            if get_ident() == revoker_ident[0]:
                require(not probe_records, "feedback_duplicate_revocation_lock_probe")
                acquired = underlying_lock.acquire(blocking=False)
                probe_records.append(dict(thread_ident=get_ident(),
                    underlying_lock_id=id(underlying_lock),
                    registry_identity=control.inputs.registry.identity,
                    nonblocking_acquire_succeeded=acquired,
                    probe_monotonic_ns=time.monotonic_ns()))
                if acquired:
                    underlying_lock.release()
                    raise ValueError("feedback_actual_revocation_lock_not_contended")
                revoke_blocked.set()
            return underlying_lock.__enter__()
        def __exit__(self, *exc):
            return underlying_lock.__exit__(*exc)
    original = control.owner._record
    def hold(event, data):
        value = original(event, data)
        if event == "feedback_transition_publication_ready":
            paused.set()
            require(release.wait(30), "registered_feedback_pause_wait_expired")
        return value
    def advance():
        try:
            results["advance"] = control.action("race_first_transition",
                                                lambda: control.advance(zero=True))
        except BaseException as error:
            errors["advance"] = dict(type=type(error).__name__, error=str(error),
                traceback="".join(traceback.format_exception(error))[:16384])
    def revoke():
        try:
            revoker_ident[0] = get_ident()
            epoch = control.inputs.revoke(control.inputs.permit(label))
            results["revoke"] = dict(epoch=epoch, returned_monotonic_ns=time.monotonic_ns())
        except BaseException as error:
            errors["revoke"] = dict(type=type(error).__name__, error=str(error),
                traceback="".join(traceback.format_exception(error))[:16384])
        finally:
            revoke_done.set()
    # A surviving daemon thread remains explicitly unknown; process exit cannot
    # turn it into a reusable or quiescent owner.
    transition_thread = Thread(target=advance, name="feedback-owned-transition", daemon=True)
    revoke_thread = Thread(target=revoke, name="feedback-input-revocation", daemon=True)
    patches = (mock.patch.object(control.owner, "_record", hold),
               mock.patch.object(control.inputs.registry, "_lock", ContentionProbe()))
    active_patches = []
    primary, joins, lifecycle_errors = None, [], []
    try:
        for patch in patches:
            patch.start()
            active_patches.append(patch)
        started.append(transition_thread)
        transition_thread.start()
        require(paused.wait(10), "feedback_publication_pause_not_observed")
        require(control.inputs.registry._lock.locked() and control.registry._lock.locked()
                and control.port._lock.locked() and control.owner._lock.locked(),
                "feedback_real_use_through_publication_locks")
        started.append(revoke_thread)
        revoke_thread.start()
        require(revoke_blocked.wait(10), "feedback_actual_revocation_lock_contention_not_observed")
        require(len(probe_records) == 1
                and probe_records[0]["nonblocking_acquire_succeeded"] is False
                and underlying_lock.locked(), "feedback_same_underlying_lock_contention")
        require(not revoke_done.is_set(), "feedback_revocation_bypassed_held_input_guard")
    except BaseException as error:
        primary = error
    finally:
        try:
            release.set()
        except BaseException as error:
            lifecycle_errors.append(dict(phase="release", type=type(error).__name__, error=str(error)))
        for thread in started:
            try:
                thread.join(45)
                joins.append(dict(name=thread.name, join_returned=True))
            except BaseException as error:
                joins.append(dict(name=thread.name, join_returned=False,
                                  join_error_type=type(error).__name__, join_error=str(error)))
    alive = []
    for thread, row in zip(started, joins, strict=True):
        try:
            row["alive"] = thread.is_alive()
        except BaseException as error:
            row["alive"] = None
            lifecycle_errors.append(dict(phase="liveness", name=thread.name,
                                         type=type(error).__name__, error=str(error)))
        if row["alive"] is not False:
            alive.append(thread.name)
    alive = tuple(alive)
    if alive:
        control.unresolved_threads = alive
        # No shared journal, owner, port, worker, risk or registry method here.
        publish_json(control.root/"THREAD_COMPLETION_UNKNOWN.json", dict(
            schema="hepta.memory-feedback.thread-completion-unknown.v1",
            alive=alive, joins=joins, lifecycle_errors=lifecycle_errors,
            shared_results_not_read=True,
            counts=None, governed_completion_confirmed=False,
            primary=None if primary is None else dict(type=type(primary).__name__,
                                                     error=str(primary)),
            patch_retained=True, owner_reuse_authorized=False,
            native_overlap_or_training_speedup_claimed=False))
        raise ThreadCompletionUnknown("feedback_actual_thread_completion_unknown") from primary
    for index, patch in enumerate(reversed(active_patches)):
        try:
            patch.stop()
        except BaseException as error:
            lifecycle_errors.append(dict(phase="patch_restore", index=index,
                                        type=type(error).__name__, error=str(error)))
    observed = dict(results=results, errors=errors, joins=joins, lifecycle_errors=lifecycle_errors,
        actual_lock_probe=probe_records, underlying_lock_id=id(underlying_lock),
        primary=None if primary is None else dict(type=type(primary).__name__, error=str(primary)),
        confirmed_all_threads_joined=True)
    publish_json(control.root/"THREAD_RESULTS.json", observed)
    if primary is not None:
        raise primary
    require(not errors and not lifecycle_errors and all(not row.get("alive", True) and "join_error_type" not in row
                               for row in joins), "feedback_race_thread_failure")
    require(len(probe_records) == 1 and probe_records[0]["nonblocking_acquire_succeeded"] is False
            and set(results) == {"advance", "revoke"} and results["revoke"]["epoch"] == 1,
            "feedback_race_actual_return_scope")
    published = control.capture("after-race-publication")
    stamp = published["global_publications"][-1]
    require(stamp[2] == "transition" and stamp[4] == 1
            and stamp[1] <= results["revoke"]["returned_monotonic_ns"]
            and published["context"]["local_transition"] == 1
            and not published["poisoned"], "feedback_revocation_ordered_after_publication")
    counts = dict(control.counts)
    control.action("revoked_followup", lambda: control.advance(zero=True),
        expected_type=AuthorityError, exact_reason="source_or_runtime_authority_denied")
    denied = control.capture("after-revoked-followup")
    _retained_old_science(published, denied)
    require(control.counts == counts and len(denied["consumed_readouts"]) == 2
            and len(denied["readout_attempts"]) == 3,
            "feedback_revoked_followup_has_no_new_backend_work")
    return dict(actual_revocation_epoch=1, first_transition_published=1,
        held_input_guard_observed=True, actual_contended_lock_acquire_observed=True,
        nonblocking_contention_probes=1,
        contention_probe_ns=probe_records[0]["probe_monotonic_ns"],
        publication_observed_ns=stamp[1],
        revoke_return_ns=results["revoke"]["returned_monotonic_ns"],
        denied_followup_new_Rust_or_pair_calls=0, consumed_owner_attempts=3,
        actual_Memory_readouts=2, all_threads_joined=True)
