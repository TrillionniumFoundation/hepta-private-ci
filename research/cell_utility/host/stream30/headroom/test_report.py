"""Replay the physical bill and check reachability under every compatible gate pattern."""
from collections import defaultdict
from functools import lru_cache
from itertools import product
from random import Random
from unittest import TestCase

from .pricing import KINDS, MODES, PATHS, bill, compare, periods, read, scheduled, windows


def panels(fn):
    def test(self):
        for key in KINDS:
            with self.subTest(panel=key):
                self.kind, self.x = key, read(key)
                fn(self)
    return test


def group(x):
    return tuple(sum(x[j:j+2]) for j in range(0, 6, 2))


@lru_cache(None)
def possibilities(batch, kind, mode, episode, short_group):
    drift = Random(296347+batch)
    moves = ([(4, 1, 3, 2, 0, 5)[batch]]*6 if kind == "common"
             else [drift.randrange(6) for _ in range(6)])
    order = Random(732573+batch)
    for _ in range((episode+1)*2):
        entries = order.sample(range(6), 6)
    y = [moves[e] if episode else 0 for e in entries]
    result = defaultdict(set)
    for profile in product((0, 1, 2) if mode in "HODN" else (1, 2), repeat=6):
        changes, used = set(), set()
        passed, issued, hits, counts, learned = [], [], [], [], []
        peak = 0
        for j in range(6):
            allow = (mode != "Z" and profile[j] != 0 and
                     (mode not in "FV" or j//2 != short_group))
            passed.append(int(allow))
            live = {i for i in range(j) if (1, 2, 5, 7, 5, 6)[i] <= j}
            restored = len(used & live) if mode in "PHFAD" else 0
            emit = int(allow and (mode not in "PHFAD" or sum(issued)-restored < 2))
            issued.append(emit)
            peak = max(peak, sum(issued)-restored)
            shift = 0 if not live else y[max(live)]
            free = 1-len(changes-live)+len(changes & live & used)
            free -= sum(y[i] == 0 for i in changes & live)
            if not free or mode in "ADN":
                shift = 0
            if emit and shift:
                changes.add(j)
            hit = emit and y[j] == shift
            hits.append(int(hit))
            took = int(hit and profile[j] == 2)
            counts.append(took)
            learned.append(took if j != 3 else 0)
            if took:
                used.add(j)
        signature = (sum(issued), sum(counts), sum(learned), peak, sum(passed)-sum(issued), counts[3])
        result[signature].add(group(passed)+group(issued)+group(hits)+group(counts)+group(learned))
    return result


class Report(TestCase):
    def test_reach(self):
        from .reach import solve
        for cross in (False, True):
            self.assertEqual(solve(2, cross)[-1], {0: 38408, 1: 7166, 2: 1034, 3: 48})
            self.assertEqual(solve(6, cross), [
                {0: 18}, {0: 324}, {0: 5664, 1: 168}, {0: 100200, 1: 4740, 2: 36},
                {0: 1789740, 1: 98676, 2: 1152},
                {0: 32113224, 1: 1809186, 2: 88662, 3: 1152},
            ])

    @panels
    def test_execution(self):
        x = self.x
        self.assertEqual((x["sdk"], x["measured"], x["runners"], x["withdrawn"]),
                         ("0.30.0", 19008, 19014, 7))
        self.assertEqual(x["teacher"]["counts"]["accepted"], 6)
        total = 0
        for src, (schedule, first, last, arms, common) in x["panel"].items():
            kind, batch = src.split("_")
            self.assertCountEqual(schedule, MODES)
            self.assertEqual(len(arms), 132)
            opened, stopped, usage, traffic = common
            self.assertGreater(usage["cpu"], sum(a[5]["cpu"] for a in arms))
            self.assertTrue(opened["wall"] >= usage["launch"] and
                            stopped["wall"] >= usage["close_full"])
            self.assertEqual(traffic["arrived"], 3+sum(a[6]["arrived"] for a in arms))
            self.assertEqual(traffic["packets"], 2+sum(a[6]["packets"] for a in arms))
            self.assertGreater(min(first[:2]+last[:2]), 0)
            prior = {}
            for mode, item in zip(schedule+schedule[::-1], arms, strict=True):
                elapsed, frames, delivery, work, counts, costs, pipe, stats, events = item
                total += 1
                self.assertEqual(counts["claimed"], 24)
                self.assertEqual(counts["served"], 24)
                self.assertNotIn("arrivals", counts)
                self.assertEqual(pipe["arrived"], 51)
                self.assertEqual(pipe["packets"], 51+counts.get("tables", 0))
                self.assertGreater(pipe["sent"], 0)
                self.assertEqual(sum(d["count"] for d in stats.values()), 24)
                self.assertEqual(sum(d["post"] for d in stats.values()), counts.get("post_ack", 0))
                self.assertEqual(sum(d["function"] for d in stats.values()), elapsed[2])
                self.assertGreaterEqual(elapsed[0], costs["begin"]+costs["end"])
                n = work[0]+work[1]
                self.assertEqual(n, counts.get("tables", 0))
                self.assertTrue(0 <= n <= 12)
                if mode[0] in "GZLV":
                    self.assertEqual(n, dict(G=0, Z=0, L=12, V=8)[mode[0]])
                delivered = sum(stats.get(k, {}).get("count", 0) for k in
                                ("taken", "wrong", "busy", "late"))
                self.assertEqual(n, delivered)
                taken = stats.get("taken", {}).get("count", 0)
                self.assertEqual(24-taken, counts.get("direct", 0))
                self.assertLessEqual(taken, work[0])
                self.assertLessEqual(taken, counts.get("vectors", 0))
                self.assertLessEqual(counts.get("vectors", 0), n)
                self.assertLess(pipe["sent"], 24000)
                if mode[0] == "G":
                    self.assertEqual(frames[0], 51)
                    self.assertFalse(delivery)
                else:
                    self.assertEqual(delivery[:5], [24, 22, 22, 0, 1])
                    self.assertEqual(frames[0], 53)
                    self.assertEqual(n+work[2]+work[4], 24)
                    if mode[0] == "Z":
                        self.assertEqual(prior.setdefault(mode, work[:3]), work[:3])
                    self.assertEqual(events["predicted_not_taken"], work[0]-taken)
                    self.assertEqual(events["staged"], 22)
                    self.assertEqual(events.get("redeemed", 0), events["accepted_used"])
                    self.assertTrue(taken-2 <= events["accepted_used"] <= taken)
        self.assertEqual(total, 792)

    @panels
    def test_clocks(self):
        for _, _, _, arms, _ in self.x["panel"].values():
            for entry in arms:
                for name, d in entry[7].items():
                    a = [0, d["wake"], d["ready"], d["receipt"], d["after"]]
                    self.assertEqual(a, sorted(a))
                    self.assertEqual(d["start"]+d["dispatch"]+d["transport"], d["receipt"])
                    self.assertEqual(d["dispatch"]+d["transport"]+d["resume"], d["function"])
                    self.assertEqual(d["start"]+d["function"]+d["tail"]+d["drain"], d["after"])
                    self.assertGreaterEqual(min(d[v] for v in ("tail", "drain", "dispatch", "resume")), 0)
                    if name == "late":
                        self.assertGreater(d["arrival"], 0)
                    else:
                        self.assertLessEqual(d["arrival"], 0)
                        self.assertEqual(d["post"], 0)

    @panels
    def test_bill(self):
        for k in (self.kind,):
            for mode in MODES:
                t = bill(self.x, k, mode)
                self.assertEqual(t["channel"]+t["pipe"], t["bytes"])
                self.assertGreater(t["cpu"], t["host"]+t["child"])
                spec = t["vectors"]
                self.assertEqual(t["scans"], 144+spec-t["taken"])
                self.assertGreaterEqual(t["scans"], 144)
                for key, rec in compare(self.x, k, mode, "G"+mode[1]).items():
                    terms = sum(rec["batches"])
                    self.assertAlmostEqual(terms, rec["delta"], delta=.01)

    @panels
    def test_controls(self):
        c = self.x["control"]
        self.assertEqual(c["match"]["vectors"], 1)
        self.assertNotIn("direct", c["match"])
        self.assertNotIn("tables", c["reuse"])
        self.assertEqual(c["off"]["denied"], 1)
        self.assertEqual(c["ordinary"][1]["direct"], 7)
        self.assertNotIn("taken", c["ordinary"][0])
        for case in ("reuse", "late", "withdraw"):
            for item in ("direct", "repeat", "claimed", "served"):
                self.assertEqual(c[case][item], 1)

        g = c["gates"]
        self.assertEqual(set(g), {"T", "P", "omitted", "stop", "scheduling"})
        block = g["scheduling"]
        self.assertEqual(block["suppressed"], 3)
        self.assertEqual(block["counts"]["claimed"], 11)
        self.assertEqual(block["counts"]["direct"], 11)
        self.assertEqual(block["counts"]["tables"], 1)
        self.assertEqual(block["released"]["purged"], 1)
        self.assertEqual(block["released"]["removed"], 1)
        self.assertEqual(g["omitted"]["balances"], [1, 0, 0])
        self.assertEqual(g["omitted"]["counts"]["tables"], 2)
        self.assertEqual(g["omitted"]["counts"]["claimed"], 9)
        self.assertEqual(g["stop"]["denied"], 1)
        self.assertEqual(g["stop"].get("direct", 0), 0)
        self.assertEqual(g["stop"].get("served", 0), 0)
        for result in (g["T"], g["P"]):
            self.assertEqual(result["status"], [True]*9+[False, False])
            self.assertEqual(result["counts"]["claimed"], 11)
            self.assertEqual(result["counts"]["served"], 11)
            self.assertEqual(result["released"]["immediate"], 8)
            self.assertEqual(result["released"]["purged"], 1)
            self.assertEqual(result["released"]["removed"], 1)
            self.assertEqual(result["released"].get("delayed", 0), 0)
            self.assertEqual(result["cases"]["missing"], 7)

    @panels
    def test_delivery(self):
        for kind in (self.kind,):
            for mode in MODES:
                t = bill(self.x, kind, mode)
                if mode[0] != "G":
                    late = 12
                    self.assertEqual(t["e_delayed"], late)
                    self.assertEqual(t["e_immediate"], 132-late)
                    self.assertGreater(t["e_immediate_cpu"], 0)
                    self.assertGreater(t["e_immediate_work"], 0)
                    if late:
                        self.assertGreater(t["e_delayed_wait"], t["e_delayed_work"])
                    self.assertEqual(t["e_staged"], 132)
                    self.assertGreater(t["e_stage_ns"], 0)
                    self.assertGreater(t["e_stage_cpu"], 0)

    @panels
    def test_support(self):
        for key, (order, _, _, arms, _) in self.x["panel"].items():
            kind, batch = key.split("_")
            for code, arm in zip(order+order[::-1], arms, strict=True):
                mode = code[0]
                if mode == "G":
                    continue
                # Archive clock groups are 3, 5, 12. Audit candidates use positional blocks.
                schedule = ("012", "021", "102", "120", "201", "210")[int(code[1])]
                c, events = arm[4], arm[8]
                rows, times = events["versions"], events["window"]
                self.assertEqual(len(rows), 2)
                self.assertEqual(len(times), 3)
                compatible = []
                for episode, (s, v, h, confirmed, peak, blocked, denied, timed) in enumerate(rows):
                    self.assertTrue(0 <= h <= v <= s <= 6 and 0 <= timed <= s-v)
                    self.assertTrue(v-h <= s-confirmed <= peak)
                    if mode in "PHFAD":
                        self.assertLessEqual(peak, 2)
                    else:
                        self.assertEqual(blocked, 0)
                    actual = (s, h, confirmed, peak, blocked, denied)
                    short = schedule.index("0") if mode in "FV" else -1
                    compatible.append(possibilities(int(batch), kind, mode, episode, short)[actual])
                observed = tuple(times[int(i)][n] for n in (0, 1, 2, 5, 6) for i in schedule)
                self.assertTrue(any(tuple(x-y for x, y in zip(observed, p, strict=True))
                                    in compatible[1] for p in compatible[0]))
                for delay, values in zip((3, 5, 12), times, strict=True):
                    ok, sent, hit, denied, scan, used, accepted, samples, rem, checked = values
                    self.assertTrue(accepted <= used <= hit <= sent <= ok <= 4)
                    self.assertTrue(used <= scan <= scan+denied <= checked <= sent)
                    if mode in "FVHODN":
                        self.assertEqual(samples, 4)
                        self.assertLessEqual(rem, delay*4_000_000)
                        if mode not in "FV" and ok == 4:
                            self.assertGreaterEqual(rem, 6_000_000)
                    else:
                        self.assertEqual((samples, rem), (0, 0))
                add = lambda i: sum(q[i] for q in rows)
                count = lambda i: sum(q[i] for q in times)
                self.assertEqual((add(0), add(1), add(2), add(3), add(7)),
                                 (count(1), count(4), count(5), count(6), count(3)))
                self.assertEqual(count(2), arm[3][0])
                self.assertEqual(add(0), c.get("tables", 0))
                self.assertEqual(add(1), c.get("vectors", 0))
                self.assertEqual(add(2), arm[7].get("taken", {}).get("count", 0))
                self.assertEqual(add(3), events["accepted_used"])
                self.assertEqual(add(3)+add(6), add(2))
                self.assertEqual(events["checked"], add(1)+c.get("skipped", 0))
                self.assertEqual(events["checked"], count(9))

    @panels
    def test_caps(self):
        k = self.kind
        for path in PATHS:
            days = [periods(self.x, k, path+str(n)) for n in range(6)]
            q = scheduled(self.x, k, path)
            self.assertEqual(sum(x["segments"] for x in days), 144)
            self.assertAlmostEqual(sum(x["extra"] for x in days), 12*(q["scans"]-144))
            panel = windows(self.x, k, path)
            self.assertAlmostEqual(sum(p[1] for p in panel), 12*q["candidates"])
            self.assertAlmostEqual(sum(p[5] for p in panel), 12*q["taken"])
            if path in "PHFAD":
                self.assertLessEqual(max(x["worst"] for x in days), 2)
                self.assertLessEqual(sum(x["extra"] for x in days), 288)
                for code in (path+str(n) for n in range(6)):
                    for d in (0, 1):
                        a = periods(self.x, k, code, d)
                        self.assertLessEqual(a["extra"], 24)
                        self.assertEqual(a["segments"], 12)
