"""Reconstruct each aggregate from the admitted service history, independent of the SDK."""
from functools import lru_cache
from random import Random
from unittest import TestCase

from .pricing import KINDS, MODES, bill, compare, periods, read


@lru_cache(None)
def support(batch, kind, mode, episode):
    drift = Random(296347+batch)
    moves = ([(4, 1, 3, 2, 0, 5)[batch]]*6 if kind == "common"
             else [drift.randrange(6) for _ in range(6)])
    order = Random(732573+batch)
    for _ in range((episode+1)*2):
        entries = order.sample(range(6), 6)
    y = [moves[e] if episode else 0 for e in entries]
    result = set()
    for bits in range(64):
        changes, issued, hits, uses = set(), set(), set(), set()
        peak = 0
        for j in range(6):
            live = {i for i in range(j) if (1, 2, 5, 7, 5, 6)[i] <= j}
            restored = len(uses & live) if mode in "TPA" else 0
            if mode == "Z" or mode in "FTPA" and len(issued)-restored == 2:
                continue
            issued.add(j)
            peak = max(peak, len(issued)-restored)
            shift = 0 if not live else y[max(live)]
            safe = 1-len(changes-live)+len(changes & live & uses)
            safe -= sum(y[i] == 0 for i in changes & live)
            if not safe or mode in "NA":
                shift = 0
            if shift != 0:
                changes.add(j)
            if y[j] == shift:
                hits.add(j)
                if bits & (1 << j):
                    uses.add(j)
        denied = int(3 in uses)
        result.add((len(issued), len(uses), len(uses)-denied, peak, denied, len(hits)))
    return result


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = read()

    def test_execution(self):
        x = self.x
        self.assertEqual((x["sdk"], x["measured"], x["runners"], x["withdrawn"]),
                         ("0.30.0", 15552, 15558, 7))
        self.assertEqual(x["teacher"]["counts"]["accepted"], 6)
        total = 0
        for src, (schedule, first, last, arms, common) in x["panel"].items():
            kind, batch = src.split("_")
            self.assertCountEqual(schedule, MODES)
            self.assertEqual(len(arms), 54)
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
                if mode[0] not in "TPA":
                    self.assertEqual(n, 0 if mode[0] in "GZ" else (4 if mode[0] == "F" else 12))
                else:
                    self.assertTrue(4 <= n <= 12)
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
                    if mode[0] in "ZNF":
                        self.assertEqual(prior.setdefault(mode, work[:3]), work[:3])
                    self.assertEqual(events["predicted_not_taken"], work[0]-taken)
                    self.assertEqual(events["staged"], 22)
                    self.assertEqual(events.get("redeemed", 0), events["accepted_used"])
                    self.assertTrue(taken-2 <= events["accepted_used"] <= taken)
        self.assertEqual(total, 648)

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

    def test_bill(self):
        for k in KINDS:
            for mode in MODES:
                t = bill(self.x, k, mode)
                self.assertEqual(t["channel"]+t["pipe"], t["bytes"])
                self.assertGreater(t["cpu"], t["host"]+t["child"])
                spec = t["vectors"]
                self.assertEqual(t["scans"], 144+spec-t["taken"])
                self.assertGreaterEqual(t["scans"], 144)
                for key, rec in compare(self.x, k, mode).items():
                    terms = sum(rec["batches"])
                    self.assertAlmostEqual(terms, rec["delta"], delta=.01)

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
        self.assertEqual(set(g), {"T", "P", "omitted", "stop"})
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

    def test_delivery(self):
        for kind in KINDS:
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

    def test_support(self):
        for key, (order, _, _, arms, _) in self.x["panel"].items():
            kind, batch = key.split("_")
            for code, arm in zip(order+order[::-1], arms, strict=True):
                mode = code[0]
                if mode == "G":
                    continue
                c, events = arm[4], arm[8]
                rows = events["versions"]
                self.assertEqual(len(rows), 2)
                compatible = []
                for episode, (s, v, h, confirmed, peak, blocked, denied, timed) in enumerate(rows):
                    self.assertTrue(0 <= h <= v <= s <= 6 and 0 <= timed <= s-v)
                    self.assertTrue(v-h <= s-confirmed <= peak)
                    if mode in "FTPA":
                        self.assertEqual(blocked+s, 6)
                        self.assertLessEqual(peak, 2)
                    else:
                        self.assertEqual(blocked, 0)
                    if mode not in "LPNA":
                        self.assertEqual(timed, 0)
                    actual = (s, h, confirmed, peak, denied)
                    compatible.append({u[-1] for u in support(int(batch), kind, mode, episode)
                                       if u[:-1] == actual})
                self.assertIn(arm[3][0], {a+b for a in compatible[0] for b in compatible[1]})
                add = lambda i: sum(q[i] for q in rows)
                self.assertEqual(add(0), c.get("tables", 0))
                self.assertEqual(add(1), c.get("vectors", 0))
                self.assertEqual(add(2), arm[7].get("taken", {}).get("count", 0))
                self.assertEqual(add(3), events["accepted_used"])
                self.assertEqual(add(3)+add(6), add(2))
                self.assertEqual(events["checked"], add(1)+c.get("skipped", 0))
                if mode in "LPNA":
                    self.assertEqual(events["checked"]-events["over_floor"], add(7))
                    self.assertGreaterEqual(events["over_floor"], add(1))

    def test_caps(self):
        for kind in KINDS:
            for code in MODES:
                p = periods(self.x, kind, code)
                x = bill(self.x, kind, code)
                self.assertEqual(p["segments"], 24)
                self.assertEqual(p["extra"], 2*(x["scans"]-144))
                self.assertEqual(p["sent"], 2*x["candidates"])
                self.assertEqual(p["used"], 2*x["taken"])
                self.assertEqual(p["scans"], 2*x["vectors"])
                directions = [periods(self.x, kind, code, d) for d in (0, 1)]
                self.assertEqual(p["extra"], sum(r["extra"] for r in directions))
                if code[0] in "FTPA":
                    self.assertLessEqual(p["worst"], 2)
                    self.assertLessEqual(p["extra"], 48)
                    for d in directions:
                        self.assertLessEqual(d["extra"], 24)
                        self.assertEqual(d["segments"], 12)
                    self.assertEqual(p["over_two"], 0)
