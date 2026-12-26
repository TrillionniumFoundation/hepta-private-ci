"""Deterministic verification for legal witnesses, bounds, and paired results."""
import json
import sys
from pathlib import Path
import unittest
from collections import Counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from basis import (np, digest, catalog, prefixes, exact_support, hash_array, restore,
                   pending, worlds, s, P, KIND, store, DOSES)
from confirmation import read_bank, prioritize, LABELS, BUDGETS


def read(name):
    return json.loads((HERE/name).read_text())


class CoverageTests(unittest.TestCase):
    def test_pins(self):
        for name, key in [("basis.json", "sha256"), ("compact.json","pins"),
                          ("confirmation.json","pins"), ("verify.json","pins")]:
            for file, digest_ref in read(name)[key].items():
                self.assertEqual(digest(HERE/file), digest_ref)

    def test_reachable_prefixes(self):
        x, triples = prefixes()
        self.assertEqual(len(set(triples)),193)
        self.assertTrue((x[:,5] == 2*x[:,6]).all())
        self.assertTrue((P["w1"][:,3] == 0).all())
        p = worlds(0)[0]
        # Delay one is removed on the very same transition.
        single = dict(p, read_delay=[1]*6)
        state = s.CTX.successor(single, s.CTX.initial(single), 2,
                                dict(observation=1, observation_tick=1))
        self.assertIsNone(state["pending"])
        self.assertIsNone(pending(single))
        # Delay two persists exactly one observed state.
        double = dict(p, read_delay=[2]*6)
        state = s.CTX.successor(double, s.CTX.initial(double), 2)
        self.assertEqual(state["pending"]["due_tick"]-state["tick"], 1)
        self.assertFalse(s.CTX.legal(double, state)[2])
        for branch in s.children(double, state, 1):
            self.assertIsNone(branch["pending"])

    def test_exhaustive_effects_and_certificates(self):
        base, compressed = read("basis.json"), read("compact.json")
        events, cls = catalog()
        self.assertEqual(cls, base["catalog"])
        self.assertEqual(cls["all_injections"], 48*len(DOSES))
        self.assertEqual(cls["equivalent"]+cls["observable_candidates"], 48*len(DOSES))
        states, n = read_bank()
        expected = base["library"]["certified_by_prefix"]
        gap = exact_support(states[:n],events)
        cumulative = events[:,2] @ np.logical_or.accumulate(gap > 0, axis=1)
        self.assertEqual(cumulative.tolist(), expected)
        self.assertEqual(hash_array(gap>0,"u1"),base["library"]["support_sha256"])
        self.assertTrue((gap.max(1)>0).all())
        x = restore(compressed["selected"])
        self.assertEqual(hash_array(x,"<f4"),compressed["selected_sha256"])
        self.assertGreater(exact_support(x,events).max(1).min(),0)
        audit = compressed["direct_audit"]
        self.assertEqual(audit["word_pairs"], cls["distinct_stored_pairs"])
        self.assertTrue(np.all(np.asarray(audit["first_cover_counts"]) >= cumulative))
        self.assertEqual(audit["compressed_counts"][-1], cls["observable_candidates"])
        self.assertEqual(compressed["canonical_counts"][-1], cls["observable_candidates"])

    def test_bound_arithmetic(self):
        comp = read("compact.json")
        for key in ("lower_for_actual", "lower_for_robust_threshold"):
            proof = comp[key]
            self.assertEqual(sum(proof["integer_weights"]),proof["total"])
            self.assertEqual(len(proof["integer_weights"]),96)
            self.assertLess((proof["min_queries"]-1)*proof["max_per_state"],proof["total"])
            self.assertGreaterEqual(proof["min_queries"]*proof["max_per_state"],proof["total"])
        verified = read("verify.json")["checks"]
        self.assertEqual(verified["canonical"]["minimum"], comp["canonical_size"])
        self.assertEqual(verified["robust"]["minimum"], comp["upper_for_both"])
        self.assertEqual(comp["lower_for_actual"]["min_queries"],comp["canonical_size"])
        self.assertEqual(comp["lower_for_robust_threshold"]["min_queries"],comp["upper_for_both"])

    def test_prior_order_dominance(self):
        rng = np.random.default_rng(841293)
        for _ in range(100):
            x = np.zeros((128,85))
            x[:,5] = rng.integers(0,2,128)
            x[:,6] = x[:,5]/2
            prior, order = rng.permutation(128)[:8], rng.permutation(128)
            alt = prioritize(x, prior, order)
            for b in range(1,9):
                old = prior[:b]
                self.assertTrue(set(old[x[old,5] == 1]).issubset(set(alt[:b])))
        x[0,5] = .25
        with self.assertRaises(ValueError):
            prioritize(x, prior, order)

    def test_records(self):
        ref = read("confirmation.json")
        rows, meta = ref["compact"], ref["summary"]
        self.assertEqual(Counter(rows["status"]),meta["counts"])
        eligible = [i for i,k in enumerate(rows["status"]) if k in ("equivalent","separable")]
        for i in eligible:
            self.assertEqual(rows["effect"][i]==0, rows["status"][i]=="equivalent")
            self.assertEqual(rows["cover_hits"][i]==0, rows["effect"][i]==0)
        for b in BUDGETS:
            row = meta["budgets"][str(b)]
            for method in LABELS:
                ids = {i for i in eligible if 0<int(rows["first"][method][i])<=b}
                self.assertEqual(row[method]["detected"],len(ids))
            self.assertEqual(row["paired"]["filtered"]["only_reference"],0)


if __name__ == "__main__":
    unittest.main()
