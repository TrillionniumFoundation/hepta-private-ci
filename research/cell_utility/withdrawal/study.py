"""Numerical final-use observations under a real local IPC disconnection."""

import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path
import tempfile
from time import monotonic_ns, sleep

from prefix import DOMAINS

from .authority import Refused, Service, check
from .fixture import make_plan
from .ipc import CTX, Offline, Peer

MS = 1_000_000
ATTEMPTS = 26
GAP_MS = 20


def refused(reason, fn, *args):
    try:
        fn(*args)
    except Refused as exc:
        check(str(exc) == reason, "unexpected refusal")
        return
    raise AssertionError("expected refusal")


def compete(a, b, rejection, name, *args):
    for peer in (a, b):
        peer.send(name, *args, parallel=True)
    accepted, failures = [], []
    for peer in (a, b):
        try:
            accepted.append(peer.receive())
        except Refused as exc:
            failures.append(str(exc))
    check(len(accepted) == 1 and failures == [rejection], "concurrent operation mismatch")
    return accepted[0]


def partition(a, b, hosts, original, original_answer):
    leases = []
    for i, (host, ttl_ms) in enumerate(hosts):
        grant = a.call("issue", i, ttl_ms * MS, original, host.session)
        host.call("install", grant)
        leases.append(grant)
    a.disconnect()  # No failover on this replica. b is the separate admin link.
    current = b.call("update", original, "claude")
    lo, hi = b.start, b.finish
    check(current.commitment != original.commitment, "unchanged probe")
    attempts = [[] for _ in hosts]
    offline = 0
    for j in range(ATTEMPTS):
        due = hi + j * GAP_MS * MS
        if due > monotonic_ns():
            sleep(max(0, due - monotonic_ns()) / 1e9)
        try:
            a.call("commit", 3, 1000 + j, original)
        except Offline:
            offline += 1
        else:
            raise AssertionError("strict admission without service")
        for i, (host, _) in enumerate(hosts):
            try:
                answer, checked = host.call("use", 1000 + j)
            except Refused as exc:
                check(str(exc) in ("expired", "expired after reservation"), "unexpected lease refusal")
                attempts[i].append((host.finish - hi, False))
            else:
                check(answer == original_answer and hi <= checked < leases[i].expires, "timing or answer")
                attempts[i].append((checked - hi, True))
    results = []
    for i, (_, ttl) in enumerate(hosts):
        stale = [t for t, ok in attempts[i] if ok]
        blocked = [t for t, ok in attempts[i] if not ok]
        check(blocked and (not stale or max(stale) < min(blocked)), "window did not close")
        results.append({
            "ttl_ms": ttl, "stale": len(stale), "unavailable": len(blocked),
            "last_stale_check_ms_from_update_ack": max(stale) / MS if stale else None,
            "first_denial_ms_from_update_ack": min(blocked) / MS,
            "expiry_ms_from_update_start": (leases[i].expires - lo) / MS,
            "unavailable_fraction": len(blocked) / ATTEMPTS,
        })
    return current, dict(attempts_per_policy=ATTEMPTS, target_spacing_ms=GAP_MS,
                         strict_unavailable=offline, strict_stale=0, leases=results,
                         update_duration_ms=(hi - lo) / MS)


def run(plan, directory):
    db = directory / "authority.db"
    with closing(Service(db, plan, initialize=True)) as bootstrap:
        original = bootstrap.view()
    with ExitStack() as stack:
        barrier = CTX.Barrier(2)

        def authority():
            return stack.enter_context(closing(Peer("service", db, plan, expected=original.issuer,
                                                    barrier=barrier)))

        def replica(i, create):
            return stack.enter_context(closing(Peer("host", directory / f"peer-{i}.db", i,
                                                    original.issuer, plan.digest, initialize=create)))

        a, b = authority(), authority()
        hosts = [(replica(i, True), ttl) for i, ttl in enumerate((100, 300))]
        initial, retained = plan.table[0][0], plan.table[1][2]
        check(initial.action != retained.action and retained == plan.table[0][2], "probe invariant")
        check(compete(a, b, "replay", "commit", 3, 1, original) == initial, "strict baseline")
        withdrawn, stats = partition(a, b, hosts, original, initial)
        refused("stale or empty", b.call, "commit", 3, 2, original)
        check(b.call("commit", 3, 2, withdrawn) == retained, "fresh retry")
        c = authority()
        later = compete(b, c, "stale view", "update", withdrawn, "advance")
        check(later.generation == 1 and later.removed == 2 and later.commitment == withdrawn.commitment,
              "withdrawal not inherited")
        refused("stale or empty", c.call, "commit", 3, 3, withdrawn)
        # Simulate a response lost after the service has committed.
        try:
            b.call("commit", 3, 3, later, lose_ack=True)
        except Offline:
            pass
        else:
            raise AssertionError("lost acknowledgment unexpectedly succeeded")
        reopened = authority()
        check(reopened.call("view") == later, "service restart")
        refused("replay", reopened.call, "commit", 3, 3, later)
        check(reopened.call("commit", 3, 4, later) == retained, "recovery failure")
        host = hosts[0][0]
        host.call("observe", later)
        refused("regressed view", host.call, "observe", original)
        host.call("install", c.call("issue", 0, 2_000 * MS, later, host.session))
        check(host.call("use", 77)[0] == retained, "lease recovery")
        old_session = c.call("issue", 0, 2_000 * MS, later, host.session)
        host.disconnect()
        replacement = replica(0, False)
        refused("no lease", replacement.call, "use", 78)
        refused("wrong lease", replacement.call, "install", old_session)
        replacement.call("install", c.call("issue", 0, 2_000 * MS, later, replacement.session))
        refused("replay", replacement.call, "use", 77)
        check(replacement.call("use", 78)[0] == retained, "host restart")
    with closing(Service(db, plan, expected=original.issuer)) as final:
        admissions = final.db.execute("SELECT node,nonce,revision FROM admissions ORDER BY nonce").fetchall()
        check(admissions == [(3, 1, 0), (3, 2, 1), (3, 3, 2), (3, 4, 2)], "unexpected strict log")
    return dict(plan=plan.digest, epochs=plan.epochs, before=initial.heads,
                after=retained.heads, action_changed=True, inherited=later.removed == 2,
                partition=stats, strict_admissions=len(admissions), lost_ack_replay_denied=True,
                restarted_host_stale_session_denied=True, concurrent_single_winners=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("weights", type=Path)
    args = parser.parse_args()
    weights = json.loads(args.weights.read_bytes())
    out = {}
    for domain in DOMAINS:
        plan = make_plan(args.archive, weights, domain)
        with tempfile.TemporaryDirectory() as tmp:
            out[domain] = run(plan, Path(tmp))
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
