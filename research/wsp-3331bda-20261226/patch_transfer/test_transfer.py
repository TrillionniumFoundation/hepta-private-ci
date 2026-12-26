import itertools as it
import json
import unittest
from collections import Counter, defaultdict

import audit
import release
import replica


def counts(mask, k, q):
    return tuple(((mask >> (k*i)) & ((1 << k)-1)).bit_count() for i in range(q))


def block(grades, stats):
    groups = Counter(zip(*grades))
    return {"hist": [[*items, m] for items, m in groups.items()], "stats": stats}


def row(y, c, a=None, l=None):
    return (sum(y), c, 0, a, l)


def candidates(k, q, aux):
    """Enumerate individual outcome flags. No use of the derived bounds."""
    # correct, cut, finished unparsed, loose
    kinds = [(1, 0, 0, 1), (1, 1, 0, 1), (0, 0, 0, 0), (0, 1, 0, 0)]
    if aux:
        kinds.extend([(0, 0, 1, 0), (0, 0, 1, 1), (0, 1, 0, 1)])
    for sample in it.product(kinds, repeat=q*k):
        g, c, a, l = zip(*sample)
        b = sum(v << i for i, v in enumerate(g))
        cut = sum(v << i for i, v in enumerate(c))
        y = counts(b, k, q)
        yield b, cut, y, row(y, sum(c), sum(a) if aux else None, sum(l) if aux else None)


def pair_check(k, q, aux):
    groups = {}
    choices = list(candidates(k, q, aux))
    for (b, c0, x, src), (e, c1, y, dst) in it.product(choices, repeat=2):
        key = (x, y, src, dst)
        release_slots = c0 & ~c1
        g, l = e & ~b, b & ~e
        obs = (g.bit_count(), l.bit_count(), ((b ^ e) & ~release_slots).bit_count(),
               (g & ~release_slots).bit_count(), (l & ~release_slots).bit_count(),
               (g & ~c0 & ~c1).bit_count(), (e & ~c1).bit_count() - (b & ~c0).bit_count())
        if key in groups:
            lo, hi = groups[key]
            groups[key] = tuple(map(min, lo, obs)), tuple(map(max, hi, obs))
        else:
            groups[key] = (obs, obs)
    for (x, y, src, dst), (lo, hi) in groups.items():
        expected = dict(gain=[lo[0], hi[0]], loss=[lo[1], hi[1]], min_changes_outside_cut_to_finish=lo[2],
                        min_gains_outside_cut_to_finish=lo[3], min_losses_outside_cut_to_finish=lo[4],
                        both_finish_gain=[lo[5], hi[5]], cut_is_wrong_delta=[lo[6], hi[6]])
        got = audit.bounds([(a, b, 1) for a, b in zip(x, y)], k, src, dst)
        if got != expected:
            raise AssertionError((x, y, src, dst, got, expected))


def joint_check(k, q, arms):
    choices = list(candidates(k, q, False))
    groups = defaultdict(lambda: [q*k, q*k, 0, False])
    for b, c0, x, src in choices:
        # Within each problem all source answers can be relabelled identically.
        canonical = sum(((1 << t) - 1) << (i*k) for i, t in enumerate(x))
        if b != canonical:
            continue
        # Collapse repeated target masks yielding the same public data and verdict.
        states = set()
        for e, c1, y, dst in choices:
            diff = b ^ e
            states.add((diff, not (diff & ~(c0 & ~c1)), y, dst))
        for alternatives in it.product(states, repeat=arms):
            diff, valid = 0, True
            for flip, allowed, _, _ in alternatives:
                diff |= flip
                valid &= allowed
            at = groups[(x, src, *(v[2:] for v in alternatives))]
            affected = (diff & ~c0).bit_count()
            at[0] = min(at[0], diff.bit_count())
            at[1] = min(at[1], affected)
            at[2] = max(at[2], affected)
            at[3] |= valid
    for (x, src, *alts), expected in groups.items():
        scores, stats = zip(*alts)
        d = block([x, *scores], [src, *stats])
        got = audit.joint(d, k, range(1, arms+1))
        if tuple(expected) != got:
            raise AssertionError((d, got, expected))


class TransferTests(unittest.TestCase):
    def test_auxiliary_sharp_pair_bounds(self):
        pair_check(3, 1, True)

    def test_two_problems_pair_bounds(self):
        pair_check(2, 2, False)

    def test_joint_sharp_and_feasible(self):
        joint_check(2, 1, 3)
        joint_check(1, 2, 3)
        joint_check(2, 2, 2)

    def test_distinct_single_arm_illusions(self):
        # Either of two source slots can be cut, but only one can be cut.
        xs = [(0, 0), (1, 0), (0, 1)]
        s = block(xs, [row(x, int(i == 0)) for i, x in enumerate(xs)])
        for j in (1, 2):
            self.assertEqual(audit.joint(s, 1, [j]), (1, 0, 1, True))
        self.assertEqual(audit.joint(s, 1, (1, 2)), (2, 1, 1, False))

    def test_exact_signed_and_adjusted(self):
        for d in ((-4, 0, 2, 2, 3, -1), (3, 4, 2), (0, 0), (-1, 1)):
            tails = sum(abs(sum(i*x for i, x in zip(signs, d))) >= abs(sum(d))
                        for signs in it.product((-1, 1), repeat=len(d)))
            self.assertEqual(audit.signed_test(Counter(d)), tails / 2**len(d))
        self.assertEqual(audit.holm([.075, .001, .06, .99]), [.18, .004, .18, .99])

    def test_snapshot_and_integrity(self):
        data = release.from_disk()
        result = audit.analyze(data)
        self.assertEqual(audit.render(result) + "\n", (release.HERE / "results.json").read_text())
        self.assertEqual(json.loads(audit.render(result)), result)
        self.assertEqual(result['judgments'], 51584)
        self.assertEqual(result['tests_per_family'], 60)
        x = result["tasks"]["mmlupro1k"]
        self.assertEqual(x["joint"]["p10c+p25c+p50c"]["changed_among_source_finished"], [103, 392])
        self.assertTrue(all(x["pairs"][r + "-unedited"]["min_changes_outside_cut_to_finish"] == 0
                            for r in audit.RUNS[1:]))
        data["tasks"]["gpqa"][0]["hist"][0][-1] += 1
        with self.assertRaises(ValueError):
            release.check_counts(data)

    def test_decline_inconsistent_input(self):
        with self.assertRaises(ValueError):
            audit.cut_right(10, (7, 1, 0, 0, 10))
        with self.assertRaises(ValueError):
            audit.bounds([(0, 0, 1)], 1, (1, 0), (0, 0))

    def test_operator_envelope(self):
        h = [[0, 2, 1, 2, 1], [2, 1, 1, 0, 1], [2, 0, 2, 1, 1]]
        possibilities = [[e-b for b in (x, y) for e in (a, z)] for x, a, y, z, _ in h]
        total = [sum(values) for values in it.product(*possibilities)]
        self.assertEqual(replica.envelope(h), dict(net_range=[min(total), max(total)],
                                                    uniform_wins=1, uniform_losses=1))

    def test_joined_replica(self):
        hist = json.loads((release.HERE / "replica_counts.json").read_text())
        out = replica.analyze(hist)
        self.assertEqual(out, json.loads((release.HERE / "replication.json").read_text()))
        self.assertEqual(out["external_judgments"], 15440)
        expected = audit.analyze(release.from_disk())["tasks"]
        for task, rows in out["tasks"].items():
            for run, row in rows.items():
                src = expected[task]["pairs"][run + "-unedited"]
                self.assertEqual(src["delta"], row["delta"][0])
                self.assertEqual(src["up_tie_down"],
                                 [sum(x) for x in row["sign_table_down_tie_up"]][::-1])
        hist["tasks"]["ifeval"]["paired"]["p50c"][0][0] += 1
        with self.assertRaises(ValueError):
            replica.analyze(hist)

    def test_earlier_math_recount(self):
        old = json.loads((release.HERE.parent / "reproduction" / "sparks_audit.json").read_text())
        new = audit.analyze(release.from_disk())["tasks"]["math500"]
        for run, record in old["math500_recount"].items():
            self.assertEqual(new["runs"][run]["ok"], record["correct_of_2000"])
            if run != "unedited":
                self.assertEqual(new["pairs"][run + "-unedited"]["up_tie_down"],
                                 [record[key] for key in ("better", "tied", "worse")])


if __name__ == "__main__":
    unittest.main()
