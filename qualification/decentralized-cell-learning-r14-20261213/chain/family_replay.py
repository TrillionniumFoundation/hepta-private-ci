"""Read-only offline family replay for Chain V2, using the standard library."""
import argparse
from contextlib import closing
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import re
import sqlite3

RISK = "trnm-local-native-panel-mixture-risk-namespace-v1"
PROFILE = "trnm-local-native-panel-cluster-join-v2"
SCHEMA = "trnm-conditional-clustered-net-usefulness-v2"
BETTING_SHA = "63aa54b4de4d0144408a2f30c7a02a65ce17d54ad79b479805d4b3fc567829d8"
MAX_BYTES = 64 * 1024 * 1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False,
                      ensure_ascii=False)


def decode(raw):
    value = json.loads(raw)
    require(encode(value) == raw, "noncanonical record")
    return value


def pin(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "digest")
    return value


def wire(value):
    return [format(value.numerator, "x"), format(value.denominator, "x")]


def ratio(pair):
    require(type(pair) is list and len(pair) == 2
            and all(type(x) is str and 1 <= len(x) <= 11 for x in pair), "rational input")
    num, den = (int(x, 16) for x in pair)
    require(abs(num) <= 10**12 and 0 < den <= 10**12, "rational bounds")
    value = Q(num, den)
    require(wire(value) == pair, "rational encoding")
    return value


def terms(raw, trial):
    t = decode(raw)
    require(set(t) == set("schema rational_encoding parent candidate sampling loss_and_cost "
                          "cost_weight cost_cap net_margin minimum_clusters maximum_clusters "
                          "aggregation betting".split())
            and digest(raw.encode()) == trial and t["schema"] == SCHEMA
            and t["rational_encoding"] == "signed-hex-ratio"
            and t["aggregation"] == "equal-member-mean-one-step-per-closed-cluster"
            and digest(encode(t["betting"]).encode()) == BETTING_SHA, "terms identity")
    for key in ("parent", "candidate", "sampling", "loss_and_cost"):
        pin(t[key])
    weight, cap, margin = (ratio(t[k]) for k in ("cost_weight", "cost_cap", "net_margin"))
    lo, hi = t["minimum_clusters"], t["maximum_clusters"]
    require(type(lo) is type(hi) is int and 1 <= lo <= hi <= 4096
            and weight >= 0 and cap > 0 and 0 <= margin < 1 + weight * cap, "terms bounds")
    return weight, cap, margin, lo, hi


def measure(row, member, cap, weight):
    keys = ("parent_loss", "candidate_loss", "parent_cost", "candidate_cost")
    require(set(row) == {"member", *keys} and row["member"] == member, "measurement order")
    spans = []
    for field, limit in zip(keys, (1, 1, cap, cap)):
        require(type(row[field]) is list and len(row[field]) == 2, "interval")
        lo, hi = map(ratio, row[field])
        require(0 <= lo <= hi <= limit, "interval bounds")
        spans.append((lo, hi))
    p, c, pc, cc = spans
    return (p[0] - c[1] - weight * (cc[1] - pc[0]),
            p[1] - c[0] - weight * (cc[0] - pc[1]))


def replay_trial(db, trial, alpha, clusters, panels):
    tid = pin(trial["id"])
    weight, cap, margin, minimum, maximum = terms(trial["terms"], tid)
    require(trial["alpha"] == encode(wire(alpha)), "trial alpha")
    capitals = [Q(1)] * 8
    total = Q(0)
    n, pending, crossing, status = 0, False, None, "open"
    for c in db.execute("SELECT * FROM clusters WHERE trial=? ORDER BY ordinal", (tid,)):
        cid = pin(c["id"])
        require(status == "open" and not pending and c["ordinal"] == n + 1, "cluster order")
        require(cid not in clusters, "repeat cluster")
        clusters.add(cid)
        members = decode(c["members"])
        require(type(members) is list and 1 <= len(members) <= 64, "cluster size")
        for member in members:
            require(pin(member) not in panels, "repeat member")
            panels.add(member)
            present = db.execute("SELECT cluster FROM members WHERE id=?", (member,)).fetchall()
            require([r[0] for r in present] == [cid], "member assignment")
        if c["state"] == "pending":
            require(all(c[k] is None for k in ("measurements", "lower_bound", "upper_bound")),
                    "pending outcome")
            pending = True
            continue
        rows = decode(c["measurements"])
        require(c["state"] == "complete" and type(rows) is list
                and len(rows) == len(members), "cluster completion")
        gains = [measure(r, m, cap, weight) for r, m in zip(rows, members)]
        low, high = (sum(s) / len(members) for s in zip(*gains))
        require(c["lower_bound"] == encode(wire(low)) and c["upper_bound"] == encode(wire(high)),
                "cluster interval")
        # The adaptive account uses earlier scores only.
        grid = 1 << (n + 1).bit_length()
        adaptive = Q(max(0, min(grid // 2, (total * grid) // (2 * n))), grid) if n else Q(0)
        score = (low - margin) / (1 + weight * cap + margin)
        stakes = [Q(1, 2**j) for j in range(1, 8)] + [adaptive]
        capitals = [v * (1 + s * score) for v, s in zip(capitals, stakes)]
        total += score
        n += 1
        if n >= minimum and sum(capitals) * alpha >= 8:
            status, crossing = "crossed", n
        elif n == maximum:
            status = "exhausted"
    require((trial["closed"], trial["first_crossing"], trial["status"], trial["wealth"])
            == (n, crossing, status, encode(wire(sum(capitals) / 8))), "trial result")
    state = db.execute("SELECT capitals,score_sum,updates FROM mixture_state WHERE trial=?",
                       (tid,)).fetchall()
    require([tuple(s) for s in state] == [
        (encode(list(map(wire, capitals))), encode(wire(total)), n)], "component state")
    return dict(trial_sha256=tid, alpha=wire(alpha), closed=n, pending=pending,
                conditional_status=status, first_crossing=crossing)


def replay_db(data, allocation, clusters, panels):
    nc, np = len(clusters), len(panels)
    out = []
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(data)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.row_factory = sqlite3.Row
        budget = db.execute("SELECT schema,alpha,next_trial FROM budget").fetchall()
        for j, trial in enumerate(db.execute("SELECT * FROM trials ORDER BY ordinal"), 1):
            require(trial["ordinal"] == j <= 1_000_000, "trial order")
            out.append(replay_trial(db, trial, allocation / (j * (j + 1)), clusters, panels))
        require([tuple(r) for r in budget] == [
            (SCHEMA, encode(wire(allocation)), len(out) + 1)], "ledger budget")
        counts = db.execute("SELECT (SELECT count(*) FROM clusters), "
                            "(SELECT count(*) FROM members), "
                            "(SELECT count(*) FROM mixture_state)").fetchone()
        require(tuple(counts) == (len(clusters) - nc, len(panels) - np, len(out)), "orphan records")
    return out


def bounded_read(path, limit):
    require(path.is_file() and path.stat().st_size <= limit, "snapshot size")
    with path.open("rb") as file:
        data = file.read(limit + 1)
    require(0 < len(data) <= limit, "snapshot size")
    return data


def inventory(roots, cap):
    require(1 <= len(roots) <= 256 and type(cap) is Q and 0 < cap <= Q(1, 20), "family limits")
    allocations = {}
    scopes = set()
    for root in roots:
        raw = bounded_read(root / "RISK_NAMESPACE.json", 32768)
        ns = decode(raw.decode())
        alloc = ns["allocation"]
        aid = pin(alloc["allocation_id_sha256"])
        scopes.add(pin(alloc["declared_owner_scope_sha256"]))
        alpha = ratio(alloc["alpha"])
        require(0 < alpha <= cap and aid not in allocations, "allocation duplicate or range")
        require(ns == dict(schema=RISK, profile=PROFILE, allocation=alloc,
                           root=str(root), ledger=str(root / "ledger.sqlite3"))
                and alloc["schema"] == "trnm-local-declared-risk-allocation-v1"
                and set(alloc) == {"schema", "declared_owner_scope_sha256",
                                   "allocation_id_sha256", "alpha"}, "namespace")
        ready = decode(bounded_read(root / "READY.json", 32768).decode())
        require(ready == dict(schema=RISK + "/ready", namespace_sha256=digest(raw)), "ready")
        allocations[aid] = (digest(raw), alpha, root)
    require(len(scopes) == 1, "mixed risk scopes")
    require(sum(a for _, a, _ in allocations.values()) <= cap, "family overspend")
    plan = ["hepta-pouw-family-v1", wire(cap), sorted(v[0] for v in allocations.values())]
    return digest(encode(plan).encode()), allocations


def audit(roots, cap, family_sha256, checkpoint_sha256=None):
    family, allocations = inventory(roots, cap)
    require(pin(family_sha256) == family, "family membership")
    clusters, panels, observations, hashes = set(), set(), [], []
    remaining = MAX_BYTES
    for aid, (_, alpha, root) in sorted(allocations.items()):
        ledger = root / "ledger.sqlite3"
        require(not any(Path(str(ledger) + s).exists() for s in ("-wal", "-shm", "-journal")),
                "requires quiescent snapshot")
        data = bounded_read(ledger, remaining)
        remaining -= len(data)
        hashes.append([aid, digest(data)])
        observations.append(dict(allocation=aid, trials=replay_db(data, alpha, clusters, panels)))
    checkpoint = digest(encode(["hepta-pouw-checkpoint-v1", family, hashes]).encode())
    if checkpoint_sha256 is not None:
        require(pin(checkpoint_sha256) == checkpoint, "checkpoint changed")
    return dict(family_sha256=family, checkpoint_sha256=checkpoint,
                checkpoint_compared=checkpoint_sha256 is not None, observations=observations,
                clusters=len(clusters), members=len(panels), family_alpha_cap=wire(cap),
                owner_authenticated=False, physical_cost_verified=False,
                sampling_verified=False, useful_work_authorized=False, settlement_authorized=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path)
    parser.add_argument("--cap", type=Q, default=Q(1, 20))
    parser.add_argument("--family-sha256")
    parser.add_argument("--checkpoint-sha256")
    args = parser.parse_args()
    paths = [p.resolve(strict=True) for p in args.roots]
    if args.family_sha256 is None:
        if args.checkpoint_sha256 is not None:
            parser.error("checkpoint comparison requires --family-sha256")
        print(encode(dict(proposed_family_sha256=inventory(paths, args.cap)[0])))
    else:
        print(encode(audit(paths, args.cap, args.family_sha256, args.checkpoint_sha256)))
