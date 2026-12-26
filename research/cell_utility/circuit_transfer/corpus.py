"""Pinned BFCL structure-only experiment. Never evaluate a tool string."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from scipy import sparse

NAME = "BFCL_v4_multi_turn_base.json"
SOURCES = {
    NAME: "1a21a995d06fd6f20ba55de7bced30ef953ec35e998f502ec2ecf4d66ef1c43a",
    "possible_answer/" + NAME: "1fee67823b317571649177dd89d63969feaae4e810cc7448ee55ba797fb7c8fc",
}
WIDTH = 2048
CAP = 8


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("ascii")


def tokens(text):
    return tuple(re.findall("[a-z0-9]+", text.lower()))


def components(dialogues):
    """Union entire dialogues, including transitive shared utterances."""
    parents = list(range(len(dialogues)))
    seen = {}

    def find(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, turns in enumerate(dialogues):
        for text in turns:
            if text:
                a, b = find(i), find(seen.setdefault(text, i))
                parents[max(a, b)] = min(a, b)
    return [find(i) for i in range(len(dialogues))]


def read(path, name):
    data = (Path(path) / name).read_bytes()
    if digest(data) != SOURCES[name]:
        raise ValueError("pinned inputs required")
    return [json.loads(line) for line in data.splitlines()]


@dataclass(frozen=True)
class Turn:
    group: int
    dialog: int
    words: tuple
    calls: tuple


def labels(turn):
    names = tuple(s.partition("(")[0] for s in turn)
    if any(not re.fullmatch(r"[a-zA-Z_]\w*", x, flags=re.ASCII) for x in names):
        raise ValueError("expected plain function names")
    return names


def corpus(path, score=False):
    queries, answers = (read(path, k) for k in SOURCES)
    if len(queries) != 200 or len(answers) != 200:
        raise ValueError("dialogue count")
    texts = []
    for i, query in enumerate(queries):
        if query["id"] != f"multi_turn_base_{i}" or query["id"] != answers[i]["id"]:
            raise ValueError("source order")
        turns = query["question"]
        if not all(len(t) == 1 and t[0]["role"] == "user" for t in turns):
            raise ValueError("unsupported dialogue")
        texts.append([tokens(t[0]["content"]) for t in turns])
    roots = components(texts)
    order = sorted(set(roots), key=lambda i: digest(f"hepta-bfcl-v1/{i}".encode()))
    if len(order) != 199:
        raise ValueError("component count")
    rank = {k: i for i, k in enumerate(order)}
    blocks = ([], [], [])
    for i, group in enumerate(roots):
        g = rank[group]
        block = int(g >= 119) + int(g >= 159)
        truth = answers[i]["ground_truth"]
        for words, calls in zip(texts[i], truth, strict=True):
            observed = labels(calls) if score or block != 2 else None
            blocks[block].append(Turn(g, i, words, observed))
    return tuple(sorted(block, key=lambda t: t.group) for block in blocks)


def features(turns):
    """Signed hash of word unigrams/bigrams and character 3/4-grams."""
    rows, cols, vals = [], [], []
    for i, t in enumerate(turns):
        sentence = " " + " ".join(t.words) + " "
        phrases = list(t.words) + [a + " " + b for a, b in zip(t.words, t.words[1:])]
        grams = [sentence[j:j+n] for n in (3, 4) for j in range(len(sentence)-n+1)]
        for offset, items in ((0, phrases), (WIDTH//2, grams)):
            counts = {}
            for term in items:
                h = int(digest(term.encode())[:8], 16)
                k = offset + h % (WIDTH//2)
                counts[k] = counts.get(k, 0) + (1 if h >> 31 else -1)
            norm = (2 * sum(x*x for x in counts.values()))**0.5
            if norm:
                for k, x in sorted(counts.items()):
                    if x:
                        rows.append(i)
                        cols.append(k)
                        vals.append(x/norm)
    return sparse.csr_matrix((vals, (rows, cols)), shape=(len(turns), WIDTH))


def design(x, last, position, classes):
    n = x.shape[0]
    if len(last) != n or len(position) != n or np.any(np.asarray(position) >= CAP):
        raise ValueError("state shape")
    # Last zero is START. Generated STOP (also zero) terminates before another step.
    row = np.repeat(np.arange(n), 3)
    col = np.column_stack((last, np.asarray(position)+classes,
                           np.full(n, classes+CAP))).ravel()
    val = np.tile([0.9, 0.65, 0.2], n)
    extra = sparse.csr_matrix((val, (row, col)), shape=(n, classes+CAP+1))
    return sparse.hstack([x, extra], format="csr")


def supervised(train, x):
    vocab = ["<stop>"] + sorted({name for t in train for name in t.calls})
    lookup = {token: i for i, token in enumerate(vocab)}
    index, last, position, targets = [], [], [], []
    for i, t in enumerate(train):
        previous = 0
        for p, token in enumerate((*t.calls, vocab[0])):
            index.append(i)
            last.append(previous)
            position.append(p)
            previous = lookup[token]
            targets.append(previous)
    z = design(x[index], last, position, len(vocab))
    return vocab, np.array(index), z, np.eye(len(vocab))[targets]
