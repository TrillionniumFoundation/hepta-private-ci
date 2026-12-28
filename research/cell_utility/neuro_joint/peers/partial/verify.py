"""Independent masks and masked-expert comparator for the fixed eight-stream setup."""
import numpy as np

from ..online import metrics, soft, sparse
from ..runtime.study import error, flatten
from ..runtime.worker import F64, K, N, PERIOD, check


def allowed(policy, block, i):
    if policy.mode == "off":
        return set()
    peers = set(range(N)) - {i}
    if not block:
        return peers
    if policy.mode == "blackout" or (policy.faults and block in (5, 6)):
        return set()
    if policy.mode == "pair":
        start = 2 * block - 1 + policy.phase
        peers = {j for j in peers if ((j - i) % N - start) % 7 < 2}
    if policy.faults and (i - block) % N < (2 if block == 1 else 3):
        peers.discard((i + 1) % N)
    return set() if policy.mode == "group" and len(peers) != 7 else peers


def compare(tasks, policy, actual):
    info, scores, decisions, received, final, uploads = actual
    local = np.zeros((N, K))
    links = np.zeros((N, N))
    comparator = np.zeros_like(links)
    expected = []
    record = np.full_like(scores, np.nan)
    snapshots = []
    counts = np.array([[len(x) for x, _ in row] for row in tasks])
    for t, batch in enumerate(tasks):
        current = soft(local)
        if t % PERIOD == 0:
            bank = current.copy()
            if t and policy.mode != "off":
                for i in range(N):
                    snapshots.append(error(np.frombuffer(uploads[t, i], dtype=F64), bank[i]))
        share = soft(links)
        step = []
        for i, (x, y) in enumerate(batch):
            keep = allowed(policy, t // PERIOD, i)
            check(received[t, i] == sum(1 << j for j in keep), "wrong peer group")
            lookup = np.stack([bank[j] if j in keep else current[i] for j in range(N)])
            votes = x @ lookup.T
            frozen = not keep and policy.mode in ("off", "group")
            if frozen:
                own = x @ current[i]
                candidates = [x[:, 0], own, own, own, own]
            else:
                candidates = [x[:, 0], votes[:, i], votes.mean(axis=1),
                              votes @ share[i], votes @ sparse(share[i], i)[0]]
            step.append(candidates[3])
            if len(y):
                record[t, i] = [metrics(f, y) for f in candidates]
                local[i] += ((x - y[:, None])**2).mean(axis=0)
                loss = ((votes - y[:, None])**2).mean(axis=0)
                comparator[i] += loss
                if not frozen:
                    links[i] += loss
        expected.append(step)
    check(len(snapshots) == len(uploads) == info["traffic"]["U"]["frames"], "upload count")
    linked = np.nansum(scores[:, :, 3, 0], axis=0)
    against_peer = linked - comparator.min(axis=1)
    against_local = linked - local.min(axis=1)
    check(np.max(against_peer) <= 2 * np.log(N) + 1e-10 and
          np.max(against_local) <= 2 * np.log(N * K) + 1e-10, "regret bound")
    degrees = np.array([[int(v).bit_count() for v in row] for row in received])
    peer_ops = info["traffic"]
    return dict(
        max_error=max(error(record, scores), error(flatten(expected), flatten(decisions)),
                      error(soft(comparator), final), max(snapshots, default=0)),
        worst_cumulative_minus_fixed_peer=float(against_peer.max()),
        worst_cumulative_minus_fixed_graph=float(against_local.max()),
        no_peer_decisions=int(counts[degrees == 0].sum()),
        retained_edges=int(degrees[PERIOD::PERIOD].sum()),
        uploaded=peer_ops["U"]["frames"], relayed=peer_ops["M"]["frames"],
        exchange_bytes=info["exchange_bytes"], total_bytes=info["total_bytes"],
        discarded=info["discarded"], schedule=info["schedule"])


def contrast(a, reference):
    # The same 4,000 whole-task draws for every method. Both use the same rows.
    output = {}
    for teacher, start in (("o4", 0), ("gpt", 4)):
        s, control = (m[:, start:start + 4, 3] for m in (a, reference))
        check(np.array_equal(np.isnan(s), np.isnan(control)), "coverage mismatch")
        diff = s - control
        draws = np.random.default_rng(2412267).integers(0, len(s), (4000, len(s)))
        n = np.isfinite(s[:, :, 0]).sum(axis=1)[draws].sum(axis=1)
        values = np.nansum(diff[:, :, 0], axis=1)[draws].sum(axis=1) / n
        lo, hi = np.quantile(values, [0.025, 0.975])
        loss, accuracy = np.nanmean(s, axis=(0, 1))
        delta, hit_change = np.nanmean(diff, axis=(0, 1))
        output[teacher] = dict(brier=float(loss), accuracy=float(accuracy), delta=float(delta),
                               interval=[float(lo), float(hi)], accuracy_delta=float(hit_change),
                               passes=bool(delta < 0 and hi < 0 and hit_change >= 0))
    return output
