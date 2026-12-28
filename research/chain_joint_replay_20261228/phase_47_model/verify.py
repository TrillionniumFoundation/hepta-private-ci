"""Offline check of one exposed, historical prediction window."""
import hashlib
import itertools
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
N = 190
KEYS = ("base", "composed", "expert0", "expert1", "expert2", "merge", "remove0", "remove1", "remove2")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(filename, digest):
    data = (HERE / filename).read_bytes()
    need(hashlib.sha256(data).hexdigest() == digest, filename)
    return data


def score(pairs, receipt):
    y = pairs["labels"]
    group = pairs["cluster"]
    need(len(y) == len(group) == N and set(y) <= set("012"), "layout")
    need(all(type(i) is int for i in group) and set(group) == set(range(26)), "clusters")
    counts = Counter(group)
    need(max(counts.values()) == 61 and list(counts.values()).count(1) == 14, "clusters")
    p = receipt["predictions"]
    need(sorted(p) == sorted(KEYS), "columns")
    packed = json.dumps(p, sort_keys=True, separators=(",", ":")).encode()
    need(hashlib.sha256(packed).hexdigest() == receipt["output_sha256"], "outputs")
    for col in p.values():
        need(type(col) is str and len(col) == N and set(col) <= set("012"), "predictions")
    need(p["composed"] == pairs["original_composed"] and p["base"] == pairs["original_base"], "reference rows")
    hits = {k: {i for i, v in enumerate(col) if v == y[i]} for k, col in p.items()}
    original = dict(base_correct=len(hits["base"]), composed_correct=len(hits["composed"]),
                    expert_correct=[len(hits[f"expert{i}"]) for i in range(3)],
                    simple_merge_correct=len(hits["merge"]))
    need(original == pairs["original_counts"], "historical controls")
    for i, c in enumerate(p["composed"]):
        need(c in [p[f"expert{j}"][i] for j in range(3)], "routed class")
        need(sorted(p[f"remove{j}"][i] for j in range(3)) == sorted([p["base"][i], c, c]), "ablation")
    left, right = hits["composed"], hits["expert1"]
    both, a, b, neither = len(left & right), len(left-right), len(right-left), N-len(left | right)
    need([both, a, b, neither] == [118, 1, 7, 64], "paired totals")
    diff = [int(i in left)-int(i in right) for i in range(N)]
    by_file = [(counts[k], sum(diff[i] for i in range(N) if group[i] == k)) for k in range(26)]
    weighted = sum(Fraction(d,n) for n,d in by_file)
    macro = weighted / len(counts)
    macro_drop = [(weighted-Fraction(d,n))/(len(counts)-1) for n,d in by_file]
    micro_drop = [Fraction(a-b-d,N-n) for n,d in by_file]
    need(macro == Fraction(-54151,2474160) and max(macro_drop + micro_drop) < 0, "leave-one-file-out")
    # These retrospective upper bounds allow the selector to see the true label.
    controls = ("expert0", "expert1", "expert2", "base", "merge")

    def ceiling(arms):
        return len(set().union(*(hits[k] for k in arms)))

    frontier = []
    for k in range(1, len(controls)+1):
        sizes = {s: ceiling(s) for s in itertools.combinations(controls, k)}
        best = max(sizes.values())
        frontier.append(dict(k=k, ceiling=best, sets=[s for s,v in sizes.items() if v == best]))
    need(ceiling(controls[:3]) == 130 and ceiling(controls[:4]) == 143, "expert coverage")

    def pp(x):
        return round(float(100*x), 6)

    return dict(historical_only=True, decision="NO_UPDATE", n=N, scores=original,
                both=both, composed_only=a, expert1_only=b, neither=neither,
                paired_ceiling=len(left | right), macro_pp=pp(macro), micro_pp=pp(Fraction(a-b,N)),
                drop_file_macro_pp=[pp(min(macro_drop)), pp(max(macro_drop))],
                drop_file_micro_pp=[pp(min(micro_drop)), pp(max(micro_drop))],
                three_expert_ceiling=ceiling(controls[:3]), with_parent_ceiling=ceiling(controls[:4]),
                subset_oracle_bounds=frontier)


def main():
    read("job47.py", "02dabd22638a0e24bf702cf78a3fc25f743ffc954e1f6251a35e926de8f1183c")
    pairs = json.loads(read("pairs.json", "c9023579049e9edb50f51d67122278921b1b7ce34374417e6a164d4174ad85bd"))
    receipt = json.loads(read("receipt47.json", "d2215c8eb9e9c18c1d1ff7c974590ebc049cb5846130f7e6b40739789c9c32f3"))
    if len(sys.argv) == 2:
        other = json.loads(Path(sys.argv[1]).read_bytes())
        for k in ("schema", "pins", "predictions", "output_sha256"):
            need(receipt[k] == other[k], "new replay " + k)
    else:
        need(len(sys.argv) == 1, "optional argument is a fresh receipt")
    print(json.dumps(score(pairs, receipt), sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
