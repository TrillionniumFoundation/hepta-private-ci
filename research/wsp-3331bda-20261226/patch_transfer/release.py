"""Fold a pinned experiment-8 checkout into anonymous, paired count histograms.

Input is read-only. Outputs contain no item keys, tests, answers or tensor entries.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

REPO = "RikiyaT/lm_understand-logs"
REV = "4d09ba6d6a7e891dd8063974dfe81b3d78e3494f"
BASE = "2fc06364715b967f1860aea9cf38778875588b17"
RUNS = ("unedited", "p10c", "p25c", "p50c")
# shards, distinct problems, generations per problem
TASKS = {
    "math500": (10, 500, 4), "gsm8k": (10, 1319, 2), "amc23": (4, 40, 16),
    "minerva": (6, 272, 4), "olympiad": (12, 674, 4), "mmlupro1k": (5, 1000, 1),
    "gpqa": (4, 198, 4), "ifeval": (5, 541, 2), "aime24": (3, 30, 16), "aime25": (3, 30, 16),
}
SAMPLING = dict(temperature=0.6, top_p=0.95, top_k=20, presence_penalty=1.5,
                max_tokens=32768, seed=0)
HERE = Path(__file__).resolve().parent
BUNDLE = "3bac193bb9efb5953ae3f1f4a79f5110892e709aa361b1d2b98d306dd46b4dfd"
FOLDED = "7c434a6f2a5c877e0b8fc95793df23d23e885bd1dbac96e10958a7a38ec34408"


def require(ok, name):
    if not ok:
        raise ValueError(name)


def canonical(x):
    return json.dumps(x, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()


def local_reader(root):
    def read(name):
        with (root / name).open('rb') as f:
            data = f.read(1_000_001)
        require(len(data) <= 1_000_000, name)
        git = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        x = json.loads(data)
        if name.endswith('per_problem.json'):
            rows = []
            for rec in x:
                y = rec["correct"]
                require(isinstance(rec["id"], str) and isinstance(y, list)
                        and all(type(a) is int and a in (0, 1) for a in y), name)
                rows.append([rec["id"], len(y), sum(y)])
            x = rows
        if name.endswith("manifest.json"):
            x = dict(n=x["changed_entries_total"], t=x["changed_tensors"], tensors=[
                [w["name"], w["base_sha256"], w["edited_sha256"], w["changed_entries"],
                 w["form"], w.get("rank")] for w in x["tensors"]])
        return git, x
    return read


def manifests(get):
    replay = json.loads((HERE.parent / "reproduction" / "tensor_replay.json").read_text())
    require(replay["weights_identical_after_restore"] and BASE in replay["source"], "previous replay")
    bases = {}
    counts = {}
    for j, run in enumerate(RUNS[1:]):
        m = get(f"runs/{run}/edit/manifest.json")
        rows = m["tensors"]
        require(m["n"] == sum(row[3] for row in rows) == (72986982, 262144, 130188)[j]
                and m["t"] == len(rows) == len(set(w[0] for w in rows)) == (30, 1, 2)[j], run)
        seen = 0
        for name, src, dst, n, form, rank in rows:
            require(len(bytes.fromhex(src)) == len(bytes.fromhex(dst)) == 32 and src != dst, run)
            require((form, rank) == (("lowrank", 1) if j == 0 else ("sparse", None)), run)
            seen += int(name in bases)
            require(bases.setdefault(name, src) == src, "different source tensor")
            if run == "p50c":
                layer = name.split(".")[3]
                prev = replay["tensors"][layer]
                require(name == f"model.language_model.layers.{layer}.mlp.down_proj.weight"
                        and (src, dst, n) == (prev["base"], prev["edited"], prev["support"]["unique_bf16_writes"])
                        and prev["reverted"], "previous replay != manifest")
        require(seen == (0, 1, 2)[j], "base overlap")
        counts[run] = dict(tensors=m['t'], writes=m['n'], same_source_hashes_seen=seen,
                           tensor_descriptor_sha256=digest(sorted(rows)))
    return counts


def as_counts(doc, records, run, task, shard, k, mtimes):
    meta, p, s = doc["_job"], doc["_protocol"], doc[task]
    model = "models/Qwen3.5-0.8B-text" if run == "unedited" else f"ckpt/{run}"
    require(meta["ckpt"] == p["ckpt"] == "<data>/mathedit/" + model
            and mtimes.setdefault(run, meta["ckpt_mtime"]) == meta["ckpt_mtime"]
            and meta["protocol"] == p["name"] == "think35" and p["thinking"] is True
            and p["sampling"] == SAMPLING and meta["shard"] == s["shard"] == shard
            and p["samples"][task] == k == s["samples"], "checkpoint or protocol")
    counts = {}
    for key, number, good in records:
        require(key not in counts and number == k and type(good) is int and 0 <= good <= k, "id or score")
        counts[key] = good
    n, ok, cut, tok = (s[x] for x in ("total", "ok", "cut", "tokens_sum"))
    require(all(type(x) is int for x in (n, ok, cut, tok))
            and n == len(records) * k == s["n_problems"] * k and ok == sum(counts.values())
            and 0 <= cut <= n and cut * 32768 <= tok <= n * 32768
            and abs(ok / n - s["acc"]) < 1e-12 and abs(cut / n - s["cut_share"]) < 1e-12
            and abs(tok / n - s["mean_tokens"]) < 1e-9, "shard mismatch")
    a, l = s.get("no_answer_finished"), s.get("ok_lenient")
    if a is not None:
        require(type(a) is int and 0 <= a <= min(n - cut, n - ok), "no answer count")
    if l is not None:
        require(a is not None and type(l) is int and ok <= l <= n and l - ok <= a + cut, "auxiliary")
        if task in ("mmlupro1k", "gpqa", "ifeval"):
            require(l == ok, "unexpected alternate non-math score")
    return counts, [ok, cut, tok, a, l]


def fold(read):
    blobs, mtimes = {}, {}

    def get(path):
        sha, data = read(path)
        require(path not in blobs and len(bytes.fromhex(sha)) == 20, "source")
        blobs[path] = sha
        return data

    patches = manifests(get)
    merged = [get(f"eval/{run}/merged.json") for run in RUNS]
    all_tasks = {}
    for task, (ns, size, k) in TASKS.items():
        seen, blocks = set(), []
        for i in range(ns):
            per_run, summaries = [], []
            for run in RUNS:
                stem = f"eval/{run}/parts/{task}_s{i}of{ns}/"
                s = get(stem + "scores.json")
                y = get(stem + task + "_per_problem.json")
                rows, aux = as_counts(s, y, run, task, f"{i}/{ns}", k, mtimes)
                require(not per_run or rows.keys() == per_run[0].keys(), "unmatched IDs")
                per_run.append(rows)
                summaries.append(aux)
            ids = per_run[0].keys()
            require(not seen.intersection(ids), "duplicate across shards")
            seen.update(ids)
            hist = Counter(tuple(group[i] for group in per_run) for i in ids)
            blocks.append(dict(hist=[[*key, val] for key, val in sorted(hist.items())], stats=summaries))
        require(len(seen) == size, "missing problems")
        for ri, m in enumerate(merged):
            record = m[task]
            o, c, t, _, loose = zip(*(b["stats"][ri] for b in blocks))
            n = size * k
            require(record["complete"] and record["problems"] == size
                    and abs(sum(o) / n - record["acc"]) < 1e-12
                    and abs(sum(c) / n - record["cut_share"]) < 1e-12
                    and abs(sum(t) / n - record["mean_tokens"]) < 1e-9, "aggregate mismatch")
            require((record["acc_lenient"] is None if None in loose
                     else abs(sum(loose) / n - record["acc_lenient"]) < 1e-12), "auxiliary mismatch")
        all_tasks[task] = blocks
    require(len(blobs) == 503 and digest(blobs) == BUNDLE, "file set or git blob digest")
    return dict(repo=REPO, revision=REV, base_revision=BASE, bundlesha256=digest(blobs),
                files=len(blobs), patches=patches, runs=list(RUNS), tasks=all_tasks)


def check_counts(value):
    require(digest(value) == FOLDED, "paired histogram mismatch")
    return value


def from_disk():
    return check_counts(json.loads((HERE / "counts.json").read_bytes()))


def pretty(value):
    # One line per anonymous histogram, to keep diffs localized to each shard.
    attrs = {k: v for k, v in value.items() if k != "tasks"}
    lines = [json.dumps(attrs, ensure_ascii=True, indent=2)[:-2] + ',\n  "tasks": {']
    sections = []
    for task in TASKS:
        rows = ",\n".join("      " + canonical(b).decode() for b in value["tasks"][task])
        sections.append(f'    "{task}": [\n{rows}\n    ]')
    return '\n'.join([*lines, ',\n'.join(sections), '  }', '}'])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -B release.py /path/to/exp8_math")
    print(pretty(check_counts(fold(local_reader(Path(sys.argv[1]))))))
