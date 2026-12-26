"""Only registered entity keys and requested relation IDs are visible at routing time."""

from pathlib import Path
import json
import re
import hashlib

import numpy as np
from relation_select import pieces, sha, dataset, tokenize

WORDS = re.compile(r"\w+|[^\s\w]")


def canonical(text, name):
    left, sep, right = text.rpartition(name)
    if not sep:
        return ()
    prefix = re.split(r"[.!?\n]\s+", left)[-1]
    return tuple(
        WORDS.findall(prefix.casefold())[-12:]
        + ["<entity>"]
        + WORDS.findall(right.casefold())[:12]
    )


def subset(seq):
    return (
        hashlib.sha256(
            json.dumps(seq, ensure_ascii=False, separators=(",", ":")).encode()
        ).digest()[0]
        < 128
    )


def match(tokens, key):
    return any(
        tokens[i : i + len(key)] == key for i in range(len(tokens) - len(key) + 1)
    )


class Corpus:
    def __init__(self, folder, path):
        raw = dataset(path)
        t = tokenize(folder)

        def ids(s):
            return t.encode(s, add_special_tokens=False).ids

        def read(p):
            return json.loads(Path(p).read_text())

        meta = read("relation_ids.json")
        replay = read("relation_physical.json")
        assert replay["ids"] == sha("relation_ids.json") and all(
            sha(k) == v for k, v in replay["sources"].items()
        )
        levels = sorted(meta["histogram"])
        mapping = {k: i for i, k in enumerate(levels)}
        self.classes = levels
        self.train = []
        self.labels = []
        names = set()
        for i in meta["train"]:
            name, relation, prompts = pieces(raw[i])
            assert name not in names
            names.add(name)
            for p in prompts:
                words = canonical(p, name)
                if words:
                    self.train.append(words)
                    self.labels.append(mapping[relation])
        self.labels = np.array(self.labels, dtype=np.int64)
        self.test = []
        self.records = meta["dev"] + meta["test"]
        entity = []
        template = []
        answers = []
        target = []
        old = []
        relation_ids = []
        other_ids = []
        for rec, proof in zip(self.records, replay["rows"], strict=True):
            i, j, y, q = rec
            k, r, main = pieces(raw[i])
            name, relation, alternate = pieces(raw[j])
            assert k == name and k not in names and relation != r
            names.add(k)
            assert (
                proof["id"] == i
                and proof["other"] == j
                and proof["ok"]
                and proof["min_margin"] >= 0.25
            )
            prompt = ids(main[0])
            keys = (ids(k), ids(" " + k))
            for s in main + raw[i]["neighborhood_prompts"] + alternate:
                ts = ids(s)
                seq = canonical(s, k)
                self.test.append(seq)
                entity.append(bool(seq) and any(match(ts, key) for key in keys))
                template.append(match(ts, prompt))
            answers.append(proof["original"])
            target.append(y)
            old.append(q)
            relation_ids.append(mapping[r])
            other_ids.append(mapping[relation])
        self.entity = np.array(entity).reshape(-1, 16)
        self.template = np.array(template).reshape(-1, 16)
        self.base = np.array(answers)
        self.new = np.array(target)
        self.old = np.array(old)
        self.relation = np.array(relation_ids)
        self.alternate = np.array(other_ids)
        assert (
            len(self.test) == 192 * 16
            and self.entity[:, 0].all()
            and self.template[:, 0].all()
        )
        self.splits = dict(dev=slice(0, 64), test=slice(64, 192))

    def sample(self, mode):
        if mode not in ("full", "half"):
            raise ValueError(mode)
        mask = np.array([mode == "full" or subset(t) for t in self.train])
        texts = [t for t, k in zip(self.train, mask, strict=True) if k]
        support = set(texts)
        seen = np.array([v in support for v in self.test]).reshape(-1, 16)
        return texts, self.labels[mask], seen

    def route(self, guess):
        predicted = guess.reshape(-1, 16)
        return self.template | (self.entity & (predicted == self.relation[:, None]))

    def measure(self, trigger, seen):
        assert trigger.shape == self.base.shape and trigger.dtype == np.bool_
        before = self.base
        target = self.new[:, None]
        after = np.where(trigger, target, before)
        erase = before != after
        hit = after == target
        success = hit[:, :3].all(1) & ~erase[:, 3:].any(1)
        out = {}
        for name, sl in self.splits.items():
            keep = ~seen[sl]
            par = keep[:, 1:3]
            alt = keep[:, 13:]
            out[name] = dict(
                n=len(success[sl]),
                known=int((before[sl, 0] == self.old[sl]).sum()),
                main=int(hit[sl, 0].sum()),
                para=int(hit[sl, 1:3].sum()),
                near=int((~erase[sl, 3:13]).sum()),
                other=int((~erase[sl, 13:]).sum()),
                attempted_near=int(trigger[sl, 3:13].sum()),
                attempted_other=int(trigger[sl, 13:].sum()),
                both=int(success[sl].sum()),
                base_para=int((before[sl, 1:3] == target[sl]).sum()),
                new_para=[int((hit[sl, 1:3] & par).sum()), int(par.sum())],
                new_other=[int((~erase[sl, 13:] & alt).sum()), int(alt.sum())],
            )
        out["triggers"] = np.packbits(trigger, bitorder="little").tobytes().hex()
        return out
