"""Blinded queue constructor. Does not open answers, audit tables or test label fields."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import unicodedata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMMIT = "828f8093932c8fe6ca7936c3d2e52903b1c523de"
BLOBS = {"data_full": "7a7b26c5f2dfbbf213f3e67d2dd0727e1af545aa",
         "data_oos_plus": "35f422a52317d413b366d7a4dd8fbf6e56aca826",
         "domains": "60a74358e52060e60b6128ae4efe679e9d6ba69c"}
RISK = "57a5f2438a266ff3800700729f0b0bd5d75bc6db58488db9e4c6fa751392c07f"
SHORT = {"user_name", "where_are_you_from"}   # Published aggregate counts only.
N, K = 5498, 549


def sha(data):
    return hashlib.sha256(data).hexdigest()


def corpus(repo, stem):
    obj = COMMIT + ":data/" + stem + ".json"
    data = subprocess.check_output(["git", "-C", repo, "cat-file", "blob", obj])
    ident = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    assert ident == BLOBS[stem]
    return json.loads(data)


def norm(s):
    return " ".join(unicodedata.normalize("NFKC", s).lower().split())


def project(repo):
    """Use validation/test text only. Merge test partitions before sorting."""
    vocab = sorted(v for group in corpus(repo, "domains").values() for v in group)
    assert len(vocab) == len(set(vocab)) == 150
    full = corpus(repo, "data_full")
    groups = {s: [norm(row[0]) for key in (s, "oos_" + s) for row in full[key]]
              for s in ("train", "val", "test")}
    tr, va, te = [set(groups[s]) for s in ("train", "val", "test")]
    assert "" not in tr | va | te
    assert all(len(set(g)) == len(g) for g in groups.values())
    texts = sorted(te - tr - va, key=lambda x: sha(x.encode()))
    assert len(texts) == N
    train = {}
    excludes = va | te
    for key in ("train", "oos_train"):
        for t, y in full[key]:
            if norm(t) not in excludes:
                train[norm(t)] = y
    extra = {norm(row[0]) for row in corpus(repo, "data_oos_plus")["oos_train"]}
    extra -= tr | va | te | {""}
    assert len(extra) == 151
    train.update(dict.fromkeys(extra, "oos"))
    return vocab, texts, train


def frame(text):
    # Enumerate nonempty contiguous gaps [start, stop) with both endpoints fixed.
    t = tuple(re.findall("[a-z0-9']+|[^ ]", text))
    for start in range(1, len(t) - 1):
        for stop in range(start + 1, len(t)):
            yield t[:start], t[stop:]


def match(train, texts, auto):
    # Index the candidates instead of all training phrases.
    requests = defaultdict(list)
    for i in auto:
        for pair in frame(texts[i]):
            requests[pair].append(i)
    hits = defaultdict(Counter)
    for text, label in train.items():
        for pair in frame(text):
            if pair in requests:
                hits[pair][label] += 1
    return sorted((i, len(key[0]), len(key[1]), sum(m.values()))
                  for key, m in hits.items() if len(m) == 1 and "oos" not in m
                  for i in requests[key])


def create(repo):
    names, texts, train = project(repo)
    data = (ROOT / "retention/incumbent.bin").read_bytes()
    assert sha(data) == RISK
    rank, iz, iw = zip(*struct.iter_unpack(">HBB", data))
    assert sorted(rank) == list(range(N)) and max(iz + iw) < 150
    z, w = [[names[j] for j in col] for col in (iz, iw)]
    order = sorted(range(N), key=rank.__getitem__)
    caps = {k: 2 if k in SHORT else 3 for k in names}
    auto = set()
    used = Counter()
    for i in order[:1220]:
        if used[z[i]] < caps[z[i]]:
            used[z[i]] += 1
            auto.add(i)
    paid = set([i for i in order if i not in auto][:K])
    assert len(auto) == 394
    tagged = {i for i,l,r,n in match(train,texts,auto|paid) if l+r >= 3}
    lift = tagged & auto
    assert len(lift) == 35
    candidates = defaultdict(list)
    for i in paid:
        candidates[z[i]].append(i)
    plans = {"original": (auto,paid)}
    first = set(sorted(paid,key=rank.__getitem__)[:len(lift)])
    plans["uncapped"] = ((auto-lift)|first,(paid-first)|lift)
    for mode, key in [
            ("rank", lambda i: rank[i]),
            ("disagree", lambda i: (z[i] == w[i], rank[i])),
            ("bare", lambda i: (i in tagged, rank[i])),
            ("both", lambda i: (i in tagged, z[i] == w[i], rank[i]))]:
        supply = {k: sorted(v, key=key, reverse=True) for k,v in candidates.items()}
        take, move = set(), set()
        for i in sorted(lift,key=rank.__getitem__,reverse=True):
            if supply.get(z[i]):
                take.add(i)
                move.add(supply[z[i]].pop())
        assert len(take) == len(move) == 15
        plans["pair_"+mode] = ((auto-take)|move,(paid-move)|take)
        plans["release_"+mode] = ((auto-lift)|move,(paid-move)|take)
        for scheme, keep_key in [
               ("tail", lambda i: -rank[i]),
               ("evidence", lambda i: (i not in tagged, z[i]!=w[i], -rank[i]))]:
            free = set(sorted(paid-move,key=keep_key)[:len(lift-take)])
            plans[scheme+"_"+mode] = ((auto-lift)|move,(paid-move-free)|lift)
    for k,(a,p) in plans.items():
        assert len(p) == K and not a & p and a|p <= auto|paid and p <= paid|lift
        assert max(rank[i] for i in a) < 1220
        if k != "uncapped":
            assert not (Counter(z[i] for i in a) - Counter(caps))
    return names, texts, z, caps, lift, plans


def payload(texts, paid):
    return "".join(f"{j} {texts[i]}\n" for j,i in enumerate(sorted(paid),1)).encode()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo",type=Path)
    parser.add_argument("--plan",default="pair_rank")
    parser.add_argument("--out",type=Path,help="Optional private queue path outside evidence tree")
    args = parser.parse_args()
    _,texts,_,_,_,plans = create(args.repo)
    if args.plan not in plans:
        parser.error("Available plans: " + ", ".join(plans))
    a,p = plans[args.plan]
    data = payload(texts,p)
    if args.out:
        if args.out.resolve().is_relative_to(ROOT):
            parser.error("Do not put private text into the evidence tree")
        with args.out.open("xb") as output:
            output.write(data)
    print(args.plan,len(a),len(p),sha(data))
