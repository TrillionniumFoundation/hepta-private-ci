"""Check each physical clock decomposition independently from any SDK package."""
from unittest import TestCase
from random import Random
from .pricing import MODES, KINDS, bill, compare, read


def prediction(batch, kind, code):
    mode, lag = code
    order = Random(732573+batch)
    drift = Random(296347+batch)
    changes = ([(4, 1, 3, 2, 0, 5)[batch]]*6 if kind == "common"
               else [drift.randrange(6) for _ in range(6)])
    right = wrong = 0
    difference, blocked, losses, wins, peak = 0, 0, 0, 0, 0
    for period in range(4):
        entries = order.sample(range(6), 6)
        if period not in (1, 3) or mode in "GZ":
            continue
        shifts = [0]*6 if period == 1 else [changes[e] for e in entries]
        due = [1, 2, 5 if lag == "D" else 3, 7, 5, 6]
        b = 1
        bets, visible = {}, {}
        total = 0
        for i in range(6):
            for j in range(i):
                if due[j] != i:
                    continue
                visible[j] = shifts[j]
                if j in bets:
                    b += 1+int(bets[j] == shifts[j])-int(shifts[j] == 0)
                    if mode == "S":
                        b = min(1, b)
            q = visible[max(visible)] if visible else 0
            if mode == "R" or (mode == "K" and len(set(visible.values())) > 1):
                guess = 0
            elif mode in "SB" and not b and q:
                blocked += 1
                guess = 0
            else:
                guess = q
            if guess:
                difference += 1
                losses += int(shifts[i] == 0)
                wins += int(guess == shifts[i])
                if mode in "SB":
                    b -= 1
                    bets[i] = guess
            right += int(guess == shifts[i])
            wrong += int(guess != shifts[i])
            total += int(shifts[i] == 0)-int(guess == shifts[i])
            peak = max(peak, total)
    return [right, wrong], dict(different=difference, blocked=blocked, peak_loss=peak,
                                losses=losses, wins=wins, loss=losses-wins)


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = read()

    def test_execution(self):
        x = self.x
        self.assertEqual((x["sdk"], x["measured"], x["runners"], x["withdrawn"]),
                         ("0.30.0", 8064, 8070, 7))
        self.assertEqual(x["teacher"]["counts"]["accepted"], 6)
        total = 0
        for src, (schedule, first, last, arms, common) in x["panel"].items():
            kind, batch = src.split("_")
            self.assertCountEqual(schedule, MODES)
            self.assertEqual(len(arms), 28)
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
                expected, decisions = prediction(int(batch), kind, mode)
                self.assertEqual(work[:2], expected)
                for key, val in decisions.items():
                    self.assertEqual(events.get(key, 0), val)
                if mode[0] in "SB":
                    self.assertLessEqual(events["peak_loss"], 1)
                self.assertEqual(n, counts.get("tables", 0))
                self.assertEqual(n, 0 if mode[0] in "GZ" else 12)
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
                    self.assertEqual(prior.setdefault(mode, work[:3]), work[:3])
        self.assertEqual(total, 336)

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

        self.assertEqual(set(c["gates"]), set("SB"))
        for result in c["gates"].values():
            self.assertEqual(result["status"], [True]*9+[False, False])
            self.assertEqual(result["counts"]["claimed"], 11)
            self.assertEqual(result["counts"]["served"], 11)
            self.assertEqual(result["released"]["immediate"], 8)
            self.assertEqual(result["released"]["purged"], 1)
            self.assertEqual(result["released"].get("delayed", 0), 0)
            self.assertEqual(result["cases"]["missing"], 7)

    def test_delivery(self):
        for kind in KINDS:
            for mode in MODES:
                t = bill(self.x, kind, mode)
                if mode[0] != "G":
                    late = 12 if mode[1] == "D" else 0
                    self.assertEqual(t["e_delayed"], late)
                    self.assertEqual(t["e_immediate"], 132-late)
                    self.assertGreater(t["e_immediate_cpu"], 0)
                    self.assertGreater(t["e_immediate_work"], 0)
                    if late:
                        self.assertGreater(t["e_delayed_wait"], t["e_delayed_work"])
                    if mode[0] != "Z":
                        self.assertEqual(t["correct"]+t["e_loss"], t["e_local_hit"])
                        self.assertLessEqual(t["e_resumed_taken"], t["e_resumed"])
                        self.assertLessEqual(t["e_resumed"], t["e_last"])
                        self.assertLessEqual(t["e_used"], t["e_wins"])
