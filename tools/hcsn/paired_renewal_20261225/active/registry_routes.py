"""Route raw strings against a simultaneous register. No caller-selected edit ID."""

from pathlib import Path
import sys, json
import numpy as np
from relation_data import Corpus, sha, canonical, match
from relation_select import dataset, pieces, tokenize
from relation_physical import inputs
from relation_hia_check import problem, predict
from phase_words import lookup
from relation_results import decode, read
from vocab_model import timer

ARMS = ("entity", "template", "full", "half")
RULES = ("abstain", "last", "first")


def encode(entries, model):
    out = {}
    for label, (word, keys, weights) in model.items():
        row = np.zeros(34, dtype="<i8")
        last = 0
        for w in entries:
            token = word.get(w, 1)
            if token in keys:
                row += weights[keys[token]]
            pair = 1024 * last + token
            if last and pair in keys:
                row += weights[keys[pair]]
            last = token
        out[label] = int(predict(row[None])[0])
    return out


def candidates(tok, entries, prompts, models):
    def ids(text):
        return tok.encode(text, add_special_tokens=False).ids

    index = []
    for name, relation, text, goal in entries:
        index.append((name, relation, ids(text), [ids(name), ids(" " + name)]))
    cache = {}
    effects = []
    for text in prompts:
        pieces = ids(text)
        row = []
        for j, (key, relation, template, aliases) in enumerate(index):
            exact = match(pieces, template)
            entity = key in text and any(match(pieces, t) for t in aliases)
            if not exact and not entity:
                continue
            pred = {}
            if entity:
                z = canonical(text, key)
                assert z
                if z not in cache:
                    cache[z] = encode(z, models)
                pred = cache[z]
            row.append(
                (
                    j,
                    int(exact),
                    int(entity),
                    int(pred.get("full") == relation),
                    int(pred.get("half") == relation),
                )
            )
        effects.append(row)
    return effects


def select(hits, arm):
    if arm == 0:
        return [j for j, _, e, *_ in hits if e]
    primary = [j for j, t, *_ in hits if t]
    if arm == 1 or primary:
        return primary
    return [item[0] for item in hits if item[2] and item[arm + 1]]


def choices(rows, targets):
    n = len(targets)
    variants = {}
    for count in (1, n // 4, n // 2, n):
        for k, arm in enumerate(ARMS):
            group = []
            for i, hs in enumerate(rows):
                pool = [
                    v for v in hs if (v[0] == i // 16 if count == 1 else v[0] < count)
                ]
                group.append(select(pool, k))
            options = [sorted(set(targets[j] for j in z)) for z in group]
            rules = dict(
                abstain=[o[0] if len(o) == 1 else -1 for o in options],
                first=[targets[z[0]] if z else -1 for z in group],
                last=[targets[z[-1]] if z else -1 for z in group],
            )
            variants[str(count) + "_" + arm] = dict(
                counts=[len(z) for z in group],
                multiple=sum(len(z) > 1 for z in group),
                conflict=sum(len(o) > 1 for o in options),
                rules=rules,
            )
    return variants


def run(small, path, dest):
    clock = {}
    with timer(clock, "load"):
        c = Corpus(small, path)
        data = dataset(path)
        vocab = tokenize(small)
    models = {}
    book, _ = lookup()
    anchor = read("relation_fit.json")
    with timer(clock, "tables"):
        for mode in ("full", "half"):
            _, _, _, table, _, _, _, _ = problem(c, mode, book)
            vocab_train = sorted({v for row in c.sample(mode)[0] for v in row})
            models[mode] = (
                {v: j + 2 for j, v in enumerate(vocab_train)},
                {k: j for j, k in enumerate(table[:, 0])},
                table[:, 1:],
            )
    m = {
        "sources": {
            f: sha(f)
            for f in [
                "registry_routes.py",
                "REGISTRY_PLAN.md",
                "relation_ids.json",
                "relation_hia_check.py",
                "relation_fit.json",
                "relation_data.py",
                "relation_physical.py",
            ]
        },
        "clock": clock,
        "splits": {},
    }
    for split, sl in c.splits.items():
        with timer(clock, split):
            cases = c.records[sl]
            entries = []
            prompts = []
            for rec in cases:
                key, r, task = inputs(data, rec)
                assert pieces(data[rec[0]])[0] == key
                entries.append((key, c.classes.index(r), task[0], rec[2]))
                prompts += task
            y = [e[-1] for e in entries]
            rows = candidates(vocab, entries, prompts, models)
            variants = choices(rows, y)
            for arm in ARMS:
                expected = (
                    c.entity[sl]
                    if arm == "entity"
                    else c.template[sl]
                    if arm == "template"
                    else np.array(
                        decode(
                            anchor["modes"][arm]["arms"]["directed_ridge"]["triggers"]
                        )
                    )[sl]
                )
                raw = np.array(variants["1_" + arm]["rules"]["abstain"]).reshape(-1, 16)
                assert np.array_equal(raw, np.where(expected, np.array(y)[:, None], -1))
            print(split, len(prompts), sum(len(v) > 1 for v in rows), flush=True)
            m["splits"][split] = dict(targets=y, candidates=rows)
            for k, rec in variants.items():
                if k.startswith(str(len(y)) + "_"):
                    print(k, rec["multiple"], rec["conflict"], flush=True)
    dest.write_text(json.dumps(m, separators=(",", ":"), allow_nan=False) + "\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
