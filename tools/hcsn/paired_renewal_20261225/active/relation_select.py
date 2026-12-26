"""Subject-disjoint CounterFact task with an actual competing requested relation."""

import json
import hashlib
from collections import Counter, defaultdict
import random
from pathlib import Path
import sys

from tokenizers import Tokenizer

SEED = 891007
EXPECTED = "d017056125178a13728594e66a801357a8db9ed7973a7425554bb4271de9fc6f"
TOKEN = "870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dataset(path):
    if sha(path) != EXPECTED:
        raise ValueError("data")
    data = json.loads(Path(path).read_text())
    assert len(data) == 21919 and all(i == r["case_id"] for i, r in enumerate(data))
    return data


def tokenize(folder):
    p = Path(folder) / "tokenizer.json"
    if sha(p) != TOKEN:
        raise ValueError("tokenizer")
    return Tokenizer.from_file(str(p))


def pieces(row):
    a = row["requested_rewrite"]
    key = a["subject"]
    raw = [a["prompt"].format(key), *row["paraphrase_prompts"]]
    assert len(raw) == 3
    return key, a["relation_id"], raw


def select(path, folder):
    data = dataset(path)
    tok = tokenize(folder)

    def encode(t):
        return tok.encode(t, add_special_tokens=False).ids

    def valid(raw):
        return all(0 < len(encode(s)) <= 96 for s in raw)

    files = ["external_ids.json", "known_cases.json", "robust_ids.json"]
    a, b, c = [json.loads(Path(f).read_text()) for f in files]
    old = a["items"] + b["known"] + b["fresh"] + c["items"]
    used = {pieces(data[r["id"]])[0] for r in old}
    assert len(used) == 245
    order = list(range(len(data)))
    random.Random(SEED).shuffle(order)
    index = defaultdict(list)
    for i in order:
        index[pieces(data[i])[0]].append(i)
    cases = []
    for idx in order:
        row = data[idx]
        k, r, raw = pieces(row)
        if k in used or len(index[k]) < 2:
            continue
        orig = row["requested_rewrite"]
        y, t = [encode(" " + orig[s]["str"]) for s in ("target_new", "target_true")]
        if (
            len(y) != 1
            or len(t) != 1
            or y == t
            or not valid(raw + row["neighborhood_prompts"])
        ):
            continue
        for j in index[k]:
            s, a, compete = pieces(data[j])
            if k != s:
                raise ValueError("subject")
            if a != r and valid(compete):
                cases.append([idx, j, y[0], t[0]])
                used.add(k)
                break
        if len(cases) == 192:
            break
    assert len(cases) == 192
    train = []
    counts = Counter()
    for i in order:
        k, r, raw = pieces(data[i])
        if k in used or counts[r] >= 64 or not valid(raw):
            continue
        train.append(i)
        counts[r] += 1
        used.add(k)
    assert len(counts) == 34 and min(counts.values()) >= 24
    assert len(used) == 245 + 192 + len(train)
    return dict(
        data=EXPECTED,
        tokenizer=TOKEN,
        seed=SEED,
        previous={p: sha(p) for p in files},
        source=sha(__file__),
        train=train,
        histogram=counts,
        dev=cases[:64],
        test=cases[64:],
    )


if __name__ == "__main__":
    print(json.dumps(select(*sys.argv[1:]), separators=(",", ":")))
