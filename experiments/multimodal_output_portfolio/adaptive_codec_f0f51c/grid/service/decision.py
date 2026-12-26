"""One HIA action per authenticated state. No unreleased signals are arguments."""

import hashlib
import json
from dataclasses import dataclass

import certificate
import contracts
import executable
import native_heads
import numpy as np
import pricing


def digest(*chunks):
    h = hashlib.sha256()
    for item in chunks:
        if type(item) is not bytes:
            raise ValueError("bytes only")
        h.update(len(item).to_bytes(8, "little"))
        h.update(item)
    return h.hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


@dataclass(frozen=True)
class Action:
    total: int
    owned: int
    order: int
    heads: int

    def wire(self):
        return (self.total << 8) | (self.heads << 4) | (self.owned << 2) | self.order


class Schedule:
    def __init__(self, family, directory, plan, roots, seed):
        self.family = family
        self.plan = plan
        self.roots = tuple(map(int, roots))
        if (
            type(seed) is not int or seed < 0
            or not np.isin(roots, range(4)).all()
            or np.bincount(self.roots, minlength=4).tolist() != plan["counts"]
            or max(plan["counts"]) > 65535
        ):
            raise ValueError("cohort")
        n = len(self.roots)
        if family == "heads":
            self.native = native_heads.Native(directory)
            self.cost = pricing.menu.COST
            pricing.mix(plan)
            unit = 256
            encode = native_heads.pack
        elif family == "market":
            self.native = executable.Native(directory)
            self.cost = contracts.COST
            certificate.mixture(plan)
            if plan["budget"] != n // 2:
                raise ValueError("market capacity")
            unit = 16
            encode = executable.encode
        else:
            raise ValueError("family")
        rng = np.random.default_rng(seed)
        ticket = int(rng.integers(2**32, dtype=np.int64))
        chosen = int(np.searchsorted(np.cumsum(plan["tickets"]), ticket, side="right"))
        table = plan["histograms"][chosen]
        raw = encode(table)
        pairs = [None] * n
        for b in range(4):
            seq = [j for j, k in enumerate(table[b]) for _ in range(k)]
            members = [i for i, g in enumerate(self.roots) if g == b]
            rng.shuffle(members)
            for rank, (i, j) in enumerate(zip(members, seq, strict=True)):
                got = self.native.admit(raw, b, rank, plan["counts"])
                if got == executable.BAD or got != unit * self.cost[j] + j:
                    raise ArithmeticError("assignment")
                pairs[i] = (j, self.cost[j])
        self.assign = tuple(pairs)
        self.held = sum(k for _, k in pairs)
        if self.held > plan["budget"]:
            raise ArithmeticError("overbooked")
        lock = native_heads.LOCK if family == "heads" else executable.LOCK
        self.signature = digest(
            canonical([family, seed, ticket, plan, self.roots, pairs]), lock.read_bytes()
        )

    def step(self, request, first, second):
        if type(request) is not int or request not in range(len(self.assign)):
            raise ValueError("unknown request")
        j, held = self.assign[request]
        if self.family == "heads":
            code = self.native.step(j, held, first, second)
            debit, tag = divmod(code, 256)
            heads, bits = divmod(tag, 16)
        else:
            code = self.native.next(j, held, first, second)
            debit, bits = divmod(code, 16)
            heads = 15 if bits % 4 == 0 else 0
        seen, buy = divmod(bits, 4)
        count = int(first != 0) + int(second != 0)
        extra = heads.bit_count() if self.family == "heads" else 0
        if (
            code == executable.BAD or debit > held or buy > 2 or seen > 3
            or (buy and heads) or (buy & seen) or heads > 15
            or debit != count + int(buy != 0) + extra
        ):
            raise ValueError("unfunded or invalid state")
        return Action(debit, seen, buy, heads)
