"""Independent operator logs, matched on item IDs to Sparks. No text generation."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from audit import cut_right, holm, signed_test
from release import (BASE, HERE, REV, RUNS, SAMPLING, TASKS, canonical, digest, from_disk,
                     local_reader, require)

REPLICA = "levenluo/weight-space-programming-reproduction"
COMMIT = "f303319976f04c7ae5d33c406841683b8bdf6a04"
SETS = {"math500": "MATH", "gsm8k": "GSM", "ifeval": "IFEVAL"}
JOIN = "ab7a6c83b509ce163e59a4fa0508d07650575dab9fcc66fcd876a0cdc0547508"
HIST = "a0dfe4b16f0046d3d4cbf4e65e0c74a3e2ebb319a7087a3a8322e69621e84051"


def replica_reader(root):
    def read(name):
        with (root / name).open("rb") as f:
            data = f.read(1_000_001)
        require(len(data) <= 1_000_000, name)
        git = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        doc = json.loads(data)
        if name.endswith("RAW_AUDIT.json"):
            out = {}
            for run, arm in doc["arms"].items():
                rows = []
                for rec in arm["per_question"]:
                    y = rec["correct"]
                    require(isinstance(rec["id"], str) and isinstance(y, list)
                            and all(type(v) is int and v in (0, 1) for v in y), name)
                    rows.append([rec["id"], len(y), sum(y)])
                out[run] = [arm["n"], arm["correct"], arm["length_capped"], arm["tokens"], rows]
            doc = out
        return git, doc
    return read


def indexed(rows, n, k):
    d = {}
    for key, m, val in rows:
        require(key not in d and k == m and type(val) is int and 0 <= val <= k, "keys")
        d[key] = val
    require(len(d) == n, "coverage")
    return d


def envelope(hist):
    """Allow the public operator to differ by item and by arm, within the two logs."""
    low = high = win = loss = spread = 0
    for b, e, c, f, m in hist:
        lo = min(e, f) - max(b, c)
        hi = max(e, f) - min(b, c)
        low += lo * m
        high += hi * m
        win += m * (lo > 0)
        loss += m * (hi < 0)
        spread += m * (abs(e - f) + abs(b - c))
    require(high - low == spread, "operator range")
    return dict(net_range=[low, high], uniform_wins=win, uniform_losses=loss)


def join(origin, replica):
    blobs = {}

    def get(kind, filename):
        name = kind + "/" + filename
        sha, v = (origin if kind == "src" else replica)(filename)
        require(len(bytes.fromhex(sha)) == 20 and name not in blobs, name)
        blobs[name] = sha
        return v

    original = from_disk()
    settings = get("ext", "e8/settings.json")
    patches = get("ext", "A1_PATCH_MANIFEST_COMPARISON.json")
    require(settings["model_revision"] == BASE and settings["source_revision"] == patches["commit"] == REV
            and settings["thinking"] is True and settings["sampling"] == SAMPLING, "model or sampling")
    for run in RUNS[1:]:
        desc = patches["arms"][run]
        path = f"runs/{run}/edit/manifest.json"
        m = get("src", path)
        require(desc["upstream_blob"] == blobs["src/"+path] and m["n"] == desc["changed"]
                and m["t"] == desc["tensors"]
                and digest(sorted(m["tensors"])) == original["patches"][run]["tensor_descriptor_sha256"],
                "declared patch mismatch")
    summary = {}
    for task, label in SETS.items():
        ns, size, k = TASKS[task]
        require(settings["samples_per_problem"][task] == k, "samples per item")
        extra = get("ext", "e8/"+label+"_RAW_AUDIT.json")
        if task == "math500":
            aux = get("ext", "e8/AUX_MATH_RAW_AUDIT.json")
            require(aux["base"][:4] == extra["base"][:4] and
                    sorted(aux["base"][4]) == sorted(extra["base"][4]), "aux reused base")
            extra.update(aux)
        arms = RUNS if task == "math500" else ("unedited", "p50c")
        means, symbols = {}, {}
        for run in arms:
            source = []
            for i in range(ns):
                path = f"eval/{run}/parts/{task}_s{i}of{ns}/{task}_per_problem.json"
                source.extend(get("src", path))
            n, ok, c, tokens, rows = extra["base" if run == "unedited" else run]
            ids, rep = indexed(source, size, k), indexed(rows, size, k)
            require(ids.keys() == rep.keys() and n == size*k and ok == sum(rep.values())
                    and 0 <= c <= n and c * 32768 <= tokens <= n * 32768, "paired inputs")
            if run != "unedited":
                require(base.keys() == ids.keys(), "base keys")
                freq = Counter((base[q], ids[q], other[q], rep[q]) for q in ids)
                symbols[run] = [[*key, count] for key, count in sorted(freq.items())]
            else:
                base, other = ids, rep
            means[run] = [ok, c, tokens]
        summary[task] = dict(replica_stats=means, paired=symbols)
    require(len(blobs) == 79 and digest(blobs) == JOIN, "79-blob join")
    return dict(source=REV, other_repo=REPLICA, other_commit=COMMIT, joined_sha256=JOIN, tasks=summary)


def analyze(counts):
    require(digest(counts) == HIST, "derived joint histogram")
    out, tests = {}, []
    for task, doc in counts["tasks"].items():
        _, size, k = TASKS[task]
        n = size*k
        stats = doc["replica_stats"]
        out[task] = {}
        for run, hist in doc["paired"].items():
            signs = [[0]*3 for _ in range(3)]
            drift = Counter()
            raw = [0, 0]
            both_zero = [0, 0, 0, 0]
            for b, e, c, f, m in hist:
                x, y = e - b, f - c
                signs[1+(x>0)-(x<0)][1+(y>0)-(y<0)] += m
                raw[0] += x*m
                raw[1] += y*m
                drift[y-x] += m
                if b == c == 0:
                    for i, event in enumerate([True, e > 0, f > 0, e > 0 and f > 0]):
                        both_zero[i] += m*event
            tests.append(signed_test(drift))
            a, z = stats["unedited"], stats[run]
            lo0, hi0 = cut_right(n, [*a, None, None])
            lo1, hi1 = cut_right(n, [*z, None, None])
            require(raw[1] == z[0] - a[0] and sum(drift.values()) == size, "drift totals")
            out[task][run] = dict(delta=raw, delta_pp=[round(100*d/n, 6) for d in raw],
                                  sign_table_down_tie_up=signs, no_base_success_total_first_second_both=both_zero,
                                  operator_envelope=envelope(hist),
                                  replica_cut_is_wrong_delta=[raw[1]-hi1+lo0, raw[1]-lo1+hi0])
    for obj, p in zip((x for row in out.values() for x in row.values()), holm(tests)):
        obj["paired_drift_holm"] = float(f"{p:.9g}")
    return dict(inference=False, separate_operator_same_benchmarks=True, tasks=out,
                external_judgments=sum(TASKS[t][1]*TASKS[t][2]*len(d["replica_stats"])
                                       for t, d in counts["tasks"].items()))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        obj = join(local_reader(Path(sys.argv[1])), replica_reader(Path(sys.argv[2])))
        require(digest(obj) == HIST, "histogram")
        print(canonical(obj).decode())
    elif len(sys.argv) == 1:
        d = json.loads((HERE / "replica_counts.json").read_bytes())
        print(json.dumps(analyze(d), indent=2))
    else:
        sys.exit("Usage: python -B replica.py [exp8_math results]")
