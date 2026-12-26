"""BFCL multiple and parallel multiple. Read literal metadata only. Never call or evaluate tools."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np

HERE = Path(__file__).parent
DATA = {
    "BFCL_v4_multiple.json": "aef168155ebd74b7ac2401198b201343bc7d16d7a3d7e0d4e6d8ee82c6969b2a",
    "BFCL_v4_parallel_multiple.json": "8863ea8433239f55c5f016154cf0830853c89f693c6ea270396a2fa121960579",
    "possible_answer/BFCL_v4_multiple.json":
        "244e00ce9395df948bcafc7bee64e8f9c87ef70887587d83cae45b13699f3047",
    "possible_answer/BFCL_v4_parallel_multiple.json":
        "5ebf24f458c1f16300c05505d83d6f0a1b68b79be273a033febd0d4f840507e3",
}
KEYS = ("N", "D", "P")
MODELS = ("N", "D", "P", "ND", "NP", "NDP")
SCALE = 64
Q = 1 << 24


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(v):
    return sha256(json.dumps(v, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read(path, file):
    b = (Path(path)/file).read_bytes()
    need(sha256(b).hexdigest() == DATA[file], "different public input")
    lines = [json.loads(line) for line in b.splitlines()]
    need(len(lines) == 200, "size")
    return lines


def tokens(text):
    return tuple(re.findall("[a-z0-9]+", text.lower()))


def normalize(text):
    return " ".join(tokens(text))


@dataclass(frozen=True)
class Prompt:
    question: str
    options: tuple

    @property
    def keys(self):
        return ([(0, normalize(self.question))] +
                [(j+1, normalize(entry[j])) for entry in self.options for j in range(2)])


@dataclass(frozen=True)
class Task:
    number: int
    group: int
    fold: int
    prompt: Prompt
    target: tuple

    @property
    def answer(self):
        return self.target[0]


def clusters(prompts):
    par = list(range(len(prompts)))
    seen = {}

    def root(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for i, prompt in enumerate(prompts):
        for key in prompt.keys:
            if key[1]:
                a, b = root(i), root(seen.setdefault(key, i))
                par[max(a, b)] = min(a, b)
    return [root(i) for i in range(len(par))]


def load(folder):
    queries, labels = [], []
    for typ in ("multiple", "parallel_multiple"):
        path = "BFCL_v4_"+typ+".json"
        questions = read(folder, path)
        for i, (q, a) in enumerate(zip(questions, read(folder, "possible_answer/"+path), strict=True)):
            need(q["id"] == a["id"] == f"{typ}_{i}", "id")
            ((turn,),) = q["question"]
            need(turn["role"] == "user", "role")
            options = tuple(sorted((v["name"], v["description"], " ".join(sorted(v["parameters"]["properties"])))
                                   for v in q["function"]))
            names = [v[0] for v in options]
            need(2 <= len(names) <= 4 and len(names) == len(set(names)), "options")
            target = tuple(names.index(next(iter(item))) for item in a["ground_truth"] if len(item) == 1)
            need(0 < len(target) == len(a["ground_truth"]), "labels")
            queries.append(Prompt(turn["content"], options))
            labels.append(target)
    group = clusters(queries)
    (large, size), = Counter(group).most_common(1)
    need(size == 175 and len(set(group)) == 137, "connected components")
    order = sorted(set(group)-{large}, key=lambda k: digest(["hepta-schema-v1", k]))
    assignment = {k: i % 4+1 for i, k in enumerate(order)}
    assignment[large] = 0
    return [Task(i, g, assignment[g], queries[i], labels[i]) for i, g in enumerate(group)]


def split(data, held):
    cal = held % 4 + 1
    need(held in range(5), "panel")
    parts = ([r for r in data if r.fold not in (cal, held)], [r for r in data if r.fold == cal],
             [r for r in data if r.fold == held])
    keys = [{k for t in part for k in t.prompt.keys if k[1]} for part in parts]
    need(all(not k.intersection(other) for i, k in enumerate(keys) for other in keys[:i]), "leakage")
    return parts


def grouped(rows, choices):
    values = defaultdict(list)
    for r, chosen in zip(rows, choices, strict=True):
        values[r.group].append(int(chosen == r.answer))
    return sum((Fraction(sum(v), len(v)) for v in values.values()), Fraction(0))/len(values)


def simple(prompt):
    a = set(tokens(prompt.question))
    def jaccard(i):
        b = set(tokens(prompt.options[i][0]))
        return Fraction(len(a & b), max(1, len(a | b)))
    return max(range(len(prompt.options)), key=jaccard)
