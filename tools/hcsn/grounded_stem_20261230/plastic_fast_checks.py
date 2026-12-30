"""Standard-library ledger checks. Full physical negatives run inside both workers."""
from copy import deepcopy
import json
import unittest
if __package__:
    from . import plastic_fast_verify as v
else:
    import plastic_fast_verify as v


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = json.loads((v.HERE/"plastic_fast_results.json").read_bytes())

    def test_complete(self):
        result = v.verify(self.original)
        self.assertEqual(result["checked"],32)
        self.assertFalse(result["native_rerun"])

    def test_supplement(self):
        self.assertEqual(len(v.verify_untraced()),2)
        snapshot = json.loads((v.HERE/"plastic_fast_untraced_results.json").read_bytes())
        for key in ("p95_le_1000000","p99_le_5000000"):
            bad = deepcopy(snapshot)
            bad["passes"][1][key] ^= True
            with self.assertRaises(ValueError):
                v.verify_untraced(bad)
        bad = deepcopy(snapshot)
        bad["passes"][0]["rows_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            v.verify_untraced(bad)

    def test_domain_and_position(self):
        a = [[0]*8 for _ in range(4)]
        b = deepcopy(a)
        a[0][1] = 1
        b[1][0] = 1
        self.assertNotEqual(v.block_root(a),v.block_root(b))
        self.assertNotEqual(v.block_root(a),v.table_hash(a))

    def test_bad_transition_even_with_resealed_envelope(self):
        for key in ("before","restored","after","replayed","table_sha256","table","slot"):
            x = deepcopy(self.original)
            ledger = x["fast"]["ledger"]
            row = ledger["rows"][7]
            if key == "table":
                row[key][1][1] += 1
                row["table_sha256"] = v.table_hash(row["table"])
                row["after"] = row["replayed"] = v.block_root(row["table"])
            elif key == "slot":
                row[key] = (row[key]+1)%8
            else:
                row[key] = "0"*64
            x["fast"]["ledger_sha256"] = x["cold_full"]["ledger_sha256"] = v.old.digest(ledger)
            with self.assertRaises(ValueError):
                v.verify(x)

    def test_missing_or_wrong_full_digest(self):
        for i in range(4):
            x = deepcopy(self.original)
            x["cold_full"]["flat_checks"][12][i] = "0"*64
            with self.assertRaises(ValueError):
                v.verify(x)
        x = deepcopy(self.original)
        x["cold_full"]["flat_checks"].pop()
        with self.assertRaises(ValueError):
            v.verify(x)

    def test_scope_and_timing(self):
        for key in ("independent_observer","admission","native_rerun"):
            x = deepcopy(self.original)
            x[key] = True
            with self.assertRaises(ValueError):
                v.verify(x)
        for mode in ("fast","cold_full"):
            x = deepcopy(self.original)
            x[mode]["nearest_rank"]["model_us"]["p95"] += 1
            with self.assertRaises(ValueError):
                v.verify(x)
            y = deepcopy(self.original)
            y[mode]["python_only_comparison"]["p95_le_1000000"] ^= True
            with self.assertRaises(ValueError):
                v.verify(y)
            z = deepcopy(self.original)
            z[mode]["negatives"].pop()
            with self.assertRaises(ValueError):
                v.verify(z)


if __name__=="__main__":
    unittest.main(verbosity=2)
