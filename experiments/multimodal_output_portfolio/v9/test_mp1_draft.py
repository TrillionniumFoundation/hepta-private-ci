"""Check draft policy bounds with 512 integer-weighted worlds and all plans."""
import itertools
import json
import math
import unittest
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

import mp1_draft
from test_law_control import M, P, bits, work

CAP = F(3, 100)


def actions(feedback):
    # Entries are the final masks for all 16 potential observation words.
    if not feedback:
        return [(m,) * 16 for m in range(16) if m.bit_count() <= 2]
    menus = [(0,) * 16]
    for head in (1, 2, 4, 8):
        choices = [b for b in (0, 1, 2, 4, 8) if b != head]
        for low, high in itertools.product(choices, repeat=2):
            menus.append(tuple(head | (high if head & r else low) for r in range(16)))
    return menus


@lru_cache(None)
def scores(sensor, feedback):
    target = [0] * 16
    worlds = []
    for z, t, r in itertools.product(range(2), range(16), range(16)):
        freq = ((82, 16, 76, 18), (20, 84, 22, 73))[z]
        w = ((12, 8, 12, 8), (8, 12, 8, 12))[z]
        p = (55, 45)[z]
        for i in range(4):
            p *= freq[i] if t >> i & 1 else 100 - freq[i]
            p *= 100 - sensor[i] if (t ^ r) >> i & 1 else sensor[i]
        target[t] += p
        penalty = []
        for y in range(16):
            err = bits(t ^ y)
            conflict = (err[0] ^ err[2]) + (err[1] ^ err[3])
            penalty.append(18 * any(err) + 6 * conflict + sum(x*y for x,y in zip(w,err)))
        worlds.append((t, r, p, penalty))
    assert sum(target) == P
    costs = list(map(work, range(16)))
    power = [103**u * 100**(90-u) for u in range(91)]
    matrix = []
    for d in range(16):
        row = []
        for plan in actions(feedback):
            v = [0] * 20
            for t, r, p, penalties in worlds:
                m = plan[r]
                y = d ^ ((r ^ d) & m)
                v[0] += p * power[penalties[y] + costs[m]]
                v[1+y] += p
                v[17] += p * costs[m]
                v[18] += p * (t != y)
                v[19] += p * (m.bit_count() < 2)
            assert sum(v[1:17]) == P
            row.append(v)
        matrix.append(row)
    return matrix, target


def proof(table, target, key, spec):
    """Bound over every competing mixture, respecting prior draft marginals."""
    entries = (spec if isinstance(key, int) else
               [(p["policy"],p["weight"]) for p in spec["mixture"]])
    probs = [F(str(t)) for _, t in entries]
    total = sum(probs)
    assert min(probs) > 0 and abs(total-1) < F(1, 10**12)

    def pairs(choice):
        if isinstance(key, int):
            yield F(1), table[key][choice]
        elif key == "prior":
            assert len(choice) == 16
            for d, j in enumerate(choice):
                yield F(target[d], P), table[d][j]
        else:
            d, j = choice
            yield F(1), table[d][j]

    mixed = [0] * 20
    for (choice, _), p in zip(entries, probs, strict=True):
        for q, v in pairs(choice):
            mixed = [x + p*q*y/total for x, y in zip(mixed, v, strict=True)]
    diff = [(mixed[1+i] - target[i]) / P for i in range(16)]
    h = sum(u*u for u in diff)
    single = isinstance(key, int)
    price = F(1) if single else F(str(spec["price"]))
    work_price = 0 if single else F(str(spec.get("work_price",0)))
    assert price >= 0 and work_price >= 0

    def tangent(v):
        dot = sum(d*(v[1+i]-target[i]) for i,d in enumerate(diff)) / P
        return (0 if single else F(v[0], M)) + price*(2*dot - h) + work_price*F(v[17],P)

    floor = lambda row: min(tangent(v) for v in row)
    if single:
        bound = floor(table[key])
        assert CAP < bound <= h and h - bound < F(1,10**10)
        return bound
    if key == "prior":
        bound = sum(F(t,P)*floor(row) for t,row in zip(target,table,strict=True))
    else:
        bound = min(map(floor, table))
    bound -= price * CAP + work_price*mixed[17]/P
    m = mixed[0]/M
    assert h <= CAP and 0 <= m - bound < F(1,10**9)
    for actual, name in ((h, "mmd2"), (m, "moment"), (bound, "lower"),
                         (math.log(float(m))/(40*math.log1p(.03)), "loss_ce"),
                         (mixed[17]/P, "expected_work"), (mixed[18]/P, "joint_error"),
                         (mixed[19]/P, "slack_probability")):
        assert abs(float(actual) - spec[name]) < 1.e-11
    return m


class DraftTests(unittest.TestCase):
    def test_bounds(self):
        frozen = json.loads(Path(__file__).with_name("mp1_draft_results.json").read_text())
        trial = mp1_draft.experiment()
        self.assertEqual((frozen["fixed"], frozen["adaptive"]), (11, 65))
        self.assertEqual(len(frozen["cases"]), 4)
        open_loop = {}
        for case, actual in zip(frozen["cases"], trial["cases"], strict=True):
            sensor, feedback = tuple(case["accuracy_pct"]), case["feedback"]
            self.assertEqual((sensor,feedback),(actual["accuracy_pct"],actual["feedback"]))
            table, target = scores(sensor, feedback)
            floors = [proof(table, target, d, w)
                      for d, w in enumerate(case["single_witnesses"])]
            self.assertEqual(len(floors),16)
            self.assertLess(abs(float(min(floors))-case["best_single_floor"]),1.e-11)
            self.assertLess(abs(float(floors[0])-case["zero_floor"]),1.e-11)
            for key in ("prior","joint"):
                m = proof(table, target, key, case[key])
                self.assertLess(abs(float(m)-actual[key]["moment"]),1.e-9)
                if not feedback:
                    open_loop[sensor,key] = case[key]
                else:
                    capped = case["capped_" + key]
                    reference = open_loop[sensor,key]
                    proof(table, target, key, capped)
                    self.assertLess(capped["moment"], reference["lower"])
                    self.assertLess(capped["expected_work"], reference["expected_work"])
                    self.assertLess(abs(capped["moment"]-actual["capped_"+key]["moment"]),1.e-9)


if __name__ == "__main__":
    unittest.main()
