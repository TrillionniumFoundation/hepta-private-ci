"""Uses the already frozen old models. No new mixture or hyperparameter selection."""
from hashlib import sha256
import json
from pathlib import Path

from .......data import require
from ..cachebit.model import ENCODERS, Predictor, RECOVER
from ..observation.model import MASK, MISSING, QUERIES, symbols, predict
from ..quotient.codec import MAPS, REASONS
from ..quotient.study import Compiled

OLD = Path(__file__).resolve().parent.parent
DIRECT = ("U", "S", "D")
PROJECT = (*MAPS, "ur", "raw")
ARMS = (*ENCODERS, *MAPS, "none", "U", "R", "S", "D", "C", "ur", "two", "raw",
        "expired", "mismatch", "no_store", "limited", "deny")
COUNTS = ("none", "U", "R", "S", "D", "C", "ur", "raw")
PARTS = ("all", "group", "speed", "service")
OBJECTIVES = ("utility", "mode")


def prior(name, key):
    return json.loads((OLD/name/"lock.json").read_text())[key]


class Frozen:
    def __init__(self, rows):
        self.p = Predictor(rows)
        self.q = Compiled(rows)
        self.ur = {}
        for r in REASONS:
            data = [(x & 3, y) for i, x, y in rows if i == r]
            for x in range(4):
                pair, _ = predict(data, "UD", x)
                require(pair[0] == self.q.ur[r][x], "old reduced forecast")
                self.ur[r, x] = pair
        self.digests = self.check()

    def check(self):
        """Rebuild all three historical table commitments in their original order."""
        one, two, three = sha256(), sha256(self.p.upload()), sha256()
        local = self.p.local
        for k in MAPS:
            three.update(self.q.q.encoder[k])
            three.update(self.q.q.decoder[k])
        for r in REASONS:
            code = QUERIES.index(local.selected[r])
            one.update(bytes([r, code]))
            for k in QUERIES:
                for x in symbols(k):
                    pair, missing = local.forecast(r, k, x)
                    one.update(bytes((*pair, int(missing))))
            for x in symbols(local.selected[r]):
                one.update(local.control(r, x))
            for arm in ENCODERS:
                two.update(bytes(self.p.tables[r][arm].answers))
            two.update(bytes([code]))
            for arm in ("none", "C", "R", "full"):
                kind = "UD" if arm == "full" else local.query(r, arm)
                two.update(bytes(self.p.forecast(r, arm, x) for x in symbols(kind)))
            three.update(bytes([self.q.reason[r]]+self.q.raw[r]+self.q.ur[r]))
        digests = dict(observation=one.hexdigest(), cachebit=two.hexdigest(), quotient=three.hexdigest())
        for k, v in digests.items():
            require(v == prior(k, "decision" if k == "observation" else "digest"), "unaltered learner")
        return digests

    def receive(self, k, r, value):
        if value == MISSING:
            return self.p.local.forecast(r, "none", 0)[0], True, 0
        if k in MAPS:
            y, word = self.q.read(k, None if k == "sender" else r, value)
            return (y, y), False, len(word)
        if k in ENCODERS:
            y = self.p.forecast(r, k, value)
            return (y, y), False, 1
        if k == "ur":
            return self.ur[r, value], False, 2
        q = k if k in COUNTS and k != "raw" else "UD"
        pair, missing = self.p.local.forecast(r, q, value)
        return pair, missing, MASK[self.p.local.query(r, q)].bit_count()
