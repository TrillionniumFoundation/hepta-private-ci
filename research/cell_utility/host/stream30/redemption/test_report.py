"""Check each physical clock decomposition independently from any SDK package."""
from unittest import TestCase
from random import Random
from .pricing import MODES, KINDS, bill, compare, read


def support(batch, kind, mode):
    """Independent method audit after aggregation. No need to publish a per-call clock trace."""
    order = Random(732573+batch)
    drift = Random(296347+batch)
    shifts = ([(4, 1, 3, 2, 0, 5)[batch]]*6 if kind == "common"
              else [drift.randrange(6) for _ in range(6)])
    for _ in range(4):
        arrivals = order.sample(range(6), 6)
    labels = [shifts[i] for i in arrivals]
    due = (1, 2, 5, 7, 5, 6)
    # All stable entries share their method with R. Only the second version can substitute.
    result = set()
    for mask in range(64):
        choices = []
        used = []
        missed = 0
        for j, y in enumerate(labels):
            live = [i for i in range(j) if due[i] <= j]
            hold = sum(i not in live for i, a in enumerate(choices) if a != 0)
            earned = sum(int(used[i] if mode == "U" else choices[i] == labels[i])-
                         int(labels[i] == 0) for i in live if choices[i] != 0)
            q = labels[max(live)] if live else 0
            if mode in "RC":
                a = 0
            elif earned < hold:
                a = 0
                missed += int(q != 0)
            else:
                a = q
            choices.append(a)
            used.append(a == y and bool(mask & (1 << j)))
        hits = sum(a == y for a, y in zip(choices, labels, strict=True))
        changes = [i for i, a in enumerate(choices) if a != 0]
        debt = peak = 0
        for i in changes:
            debt += int(labels[i] == 0)-int(used[i])
            peak = max(debt, peak)
        result.add((6+hits, missed, len(changes), sum(int(used[i]) for i in changes),
                    sum(int(labels[i] == 0) for i in changes), peak))
    return result


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = read()

    def test_execution(self):
        x = self.x
        self.assertEqual((x["sdk"], x["measured"], x["runners"], x["withdrawn"]),
                         ("0.30.0", 6912, 6918, 7))
        self.assertEqual(x["teacher"]["counts"]["accepted"], 6)
        total = 0
        for src, (schedule, first, last, arms, common) in x["panel"].items():
            kind, batch = src.split("_")
            self.assertCountEqual(schedule, MODES)
            self.assertEqual(len(arms), 24)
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
                    if mode[0] != "U":
                        self.assertEqual(prior.setdefault(mode, work[:3]), work[:3])
                    self.assertEqual(events["predicted_not_taken"], work[0]-taken)
                    self.assertEqual(events["staged"], 22)
                    self.assertEqual(events.get("redeemed", 0), events["accepted_used"])
                    self.assertTrue(taken-2 <= events["accepted_used"] <= taken)
        self.assertEqual(total, 288)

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

        self.assertEqual(set(c["gates"]), set("UB"))
        for result in c["gates"].values():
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

    def test_pairs(self):
        for key, (order, _, _, arms, _) in self.x["panel"].items():
            kind, batch = key.split("_")
            for j, (code, arm) in enumerate(zip(order+order[::-1], arms, strict=True)):
                mode = code[0]
                if mode not in "CBU":
                    continue
                ref_index = order.index("R"+code[1:])
                ref = arms[ref_index if j < len(order) else -1-ref_index]
                p = arm[8]["pair"]
                self.assertEqual(p.get("same_n", 0)+p.get("change_n", 0), 24)
                # Counter emits no change_* entries when zero calls chose a different method.
                suffixes = {"n", "lower", "upper", "loss", "both", "only_arm", "only_r",
                            "receipt", "wait", "ready"}
                expected = {"same_"+name for name in suffixes}
                if p.get("change_n", 0):
                    expected |= {"change_"+name for name in suffixes}
                self.assertEqual({n for n in p if n.startswith(("same_", "change_"))}, expected)
                self.assertEqual(p.get("change_both", 0), 0)
                if mode == "C":
                    self.assertEqual(p.get("change_n", 0), 0)
                if mode == "U":
                    self.assertLessEqual(p["cap"], 1)
                self.assertLessEqual(p["peak"], p["cap"])
                for k in ("peak", "whole", "cap"):
                    self.assertTrue(0 <= p[k+"_over"] <= 2)
                    self.assertEqual(p[k] > 1, p[k+"_over"] > 0)
                for k in ("receipt", "ready", "wait"):
                    metric = "function" if k == "wait" else k
                    def cost(row):
                        return sum(t[metric] for t in row[7].values())
                    self.assertEqual(p.get("change_"+k, 0)+p.get("same_"+k, 0),
                                     cost(arm)-cost(ref))
                for part in ("change_", "same_"):
                    self.assertEqual(p.get(part+"only_r", 0)-p.get(part+"only_arm", 0),
                                     p.get(part+"loss", 0))
                    self.assertLessEqual(p.get(part+"lower", 0), p.get(part+"loss", 0))
                    self.assertLessEqual(p.get(part+"loss", 0), p.get(part+"upper", 0))
                assumed = p.get("change_upper", 0)-p.get("change_lower", 0)
                self.assertIn((arm[3][0], arm[8].get("blocked", 0), p.get("change_n", 0),
                               -p.get("change_lower", 0), assumed, p["cap"]),
                              support(int(batch), kind, mode))
                self.assertEqual(p.get("change_upper", 0)+p["same_upper"],
                                 ref[3][0]-arm[7].get("taken", {}).get("count", 0))
                self.assertEqual(p.get("change_loss", 0)+p["same_loss"],
                                 ref[7].get("taken", {}).get("count", 0)-
                                 arm[7].get("taken", {}).get("count", 0))
