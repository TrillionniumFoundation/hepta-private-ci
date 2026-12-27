"""Read only pinned CC BY 4.0 benchmark projections. No SDK or model dependency."""
from base64 import b64decode
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
from struct import iter_unpack
import zlib

N = 712
KEYS = "sqm"
PIN = "24425038a3e0ca91a102786860d12a482c99f80a"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(v):
    return sha256(json.dumps(v, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def reader(folder):
    info = json.loads(Path(__file__).with_name("sources.json").read_bytes())
    require(info["commit"] == PIN, "wrong commit")
    pins = info["audit_data"]

    def read(name):
        data = (Path(folder) / name).read_bytes()
        oid = sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        require(oid == pins[name], "wrong data " + name)
        return json.loads(data)
    return read


def scores(read, key, stage, meta):
    record = meta["streams"][stage]
    width = [18] if stage == "domain" else [2, 9]
    require(record["shape"] == [3504]+width, "shape")
    parts = []
    for offset in range(0, record["stored_bytes"], 33000):
        name = "massive_%s_%s_%02d.json" % (key, stage, offset//33000)
        start, expected, encoded = read(name)
        chunk = b64decode(encoded, validate=True)
        require(start == offset and sha256(chunk).hexdigest() == expected, "piece")
        parts.append(chunk)
    data = b"".join(parts)
    require(len(data) == record["stored_bytes"] and
            sha256(data).hexdigest() == record["stored_sha256"], "compressed stream")
    raw = zlib.decompress(data)
    require(len(raw) == 3504*18*4 and
            sha256(raw).hexdigest() == record["unpacked_sha256"], "raw stream")
    return list(iter_unpack("<18i", raw))


def center(vectors, size):
    columns = [0]*size
    for x in vectors:
        for j in range(size):
            columns[j] += x[j]
    return len(vectors), columns


def winner(x, ref=None):
    if ref is None or ref[0] < 2:
        return max(range(len(x)), key=x.__getitem__)
    n, sums = ref
    return max(range(len(x)), key=lambda j: n*x[j]-sums[j])


def assignment(panel):
    # Only training labels are touched. Inference sees neither IDs nor positions.
    counts = Counter()
    rows = []
    for number, label in panel["ids"]["train"]:
        rows.append([str(number), counts[label] % 4, label])
        counts[label] += 1
    rows.sort(key=lambda r: sha256(("massive-528c-93/"+r[0]).encode()).digest())
    require(len(rows) == len({r[0] for r in rows}) == N and
            digest(rows) == panel["samples"]["train"]["selection"], "training order")
    queues = [[i for i, r in enumerate(rows) if r[1] == j] for j in range(4)]
    require(all(len(q) == 178 for q in queues), "peer split")
    return list(zip(*queues)), [r[2] for r in rows]


def menus(owners):
    return [[j for j, owner in enumerate(owners) if owner == d]
            for d in range(max(owners)+1)]


def reconstruct(read, meta, groups):
    key = meta["key"]
    domain = scores(read, key, "domain", meta)
    leaf = scores(read, key, "action", meta)
    ref = center(domain[:N], 18)
    paths = [(winner(x), winner(x, ref)) for x in domain]
    details = []
    for row, pair in zip(leaf, paths):
        observed = {}
        for j, d in enumerate(pair):
            v = row[j*9:(j+1)*9]
            w = len(groups[d])
            require(v[0] == 0 and not any(v[w:]) and
                    observed.get(d, v[:w]) == v[:w], "branch binding")
            observed[d] = v[:w]
        details.append(observed)
    refs = [center([details[i][d] for i in range(N) if paths[i][1] == d], len(g))
            for d, g in enumerate(groups)]
    require([n for n, _ in refs] == meta["calibration"], "menu support sizes")
    choices = [[groups[a][winner(row[a])], groups[b][winner(row[b], refs[b])]]
               for (a, b), row in zip(paths, details)]
    require(digest(choices) == meta["teacher"], "teacher decisions")
    # Hold the calibration routing partition fixed. Removing the scored vector
    # leaves the same centered numerator when the remaining reference has size >= 2.
    def omit(x, ref):
        return winner(x, (ref[0]-1, [u-v for u, v in zip(ref[1], x)]))
    for i, (_, d) in enumerate(paths[:N]):
        require(omit(domain[i], ref) == d and
                groups[d][omit(details[i][d], refs[d])] == choices[i][1], "own center")
    return domain[:N], details[:N], [b for a, b in choices[:N]]


def prefix(domain, details, groups, schedule):
    """Partial identification, with no substitution for absent second menus."""
    history = []
    prior = [[] for _ in groups]
    output = []
    for batch in schedule:
        ref = center(history, len(groups))
        staged = []
        for i in batch:
            d = winner(domain[i], ref)
            g = groups[d]
            y = details[i].get(d)
            # A singleton has a deterministic answer without a stored forward.
            choice = None
            if len(g) == 1:
                choice = g[0]
            elif y is not None and (len(prior[d]) < 2 or None not in prior[d]):
                control = center(prior[d], len(g)) if len(prior[d]) >= 2 else None
                choice = g[winner(y, control)]
            output.append((i, d, choice, y is None))
            staged.append((i, d, y))
        for i, d, y in staged:
            history.append(domain[i])
            prior[d].append(y)
    return output


def timing(domain, details, groups, owners, truth, original, schedule):
    out = prefix(domain, details, groups, schedule)
    changed = lost = gained = missing = uncertain = switched = 0
    possible = set()
    forced = set()
    good = set()
    for i, d, action, unavailable in out:
        correct = d == owners[truth[i]]
        archived = owners[original[i]] == owners[truth[i]]
        changed += d != owners[original[i]]
        lost += archived and not correct
        gained += correct and not archived
        missing += unavailable
        uncertain += action is None
        switched += action is not None and action != original[i]
        if correct:
            good.add(i)
            if action == truth[i]:
                forced.add(i)
            if action is None or action == truth[i]:
                possible.add(i)
    result = dict(omit_self_disagreements=0, route_changed=changed, route_lost=lost,
                  route_gained=gained, route_success=len(good), branch_absent=missing,
                  action_unresolved=uncertain, known_action_changes=switched,
                  action_success_interval=[len(forced), len(possible)])
    return result, (good, forced, possible)
