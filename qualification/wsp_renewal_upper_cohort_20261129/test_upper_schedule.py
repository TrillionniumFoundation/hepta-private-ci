"""Deterministic manufactured seed blocks, not a fresh scientific random draw."""
import unittest
from unittest.mock import patch
import numpy as np
import upper_schedule as T
import upper_cohort as U

FIELDS = tuple(sorted(T.P.DOMAINS["IID"])) + ("prior_distance",)


def fixture():
    seeds = b"".join((i + 1).to_bytes(32, "little") for i in range(2048))
    history = sorted(U.digest(("manufactured-history/" + str(i)).encode()) for i in range(4276))
    raw = U.canonical(history) + b"\n"
    return seeds, raw, dict(bytes=len(raw), sha256=U.digest(raw))


class ScheduleTests(unittest.TestCase):
    def test_complete_fixed_order_and_independent_original_seed_replay(self):
        seeds, history, pin = fixture(); rows, work = [], {}
        report, raw = T.build_table(seeds, history, pin, "a" * 64, FIELDS, rows, work)
        table = U.decode(raw)
        self.assertEqual(table["cases"], rows)
        self.assertEqual(report["table_sha256"], U.digest(raw))
        self.assertEqual((work["public_samplers_completed"], work["pcg64_initializations_completed"],
            work["tables_completed"]), (2048, 2048, 1))
        self.assertEqual(len({r["fingerprint"] for r in rows}), 2048)
        for ordinal in (0, 512, 1024, 2047):
            row = rows[ordinal]; seed = seeds[32 * ordinal:32 * (ordinal + 1)]
            rng = np.random.Generator(np.random.PCG64(int.from_bytes(seed, "little")))
            expected = T.S.public_world(rng, T.sampler_domain(row["domain"]),
                (.125, .375, .75), row["public"]["id"])
            self.assertEqual(row["public"], expected)
            self.assertEqual((row["fit"], row["domain"]), T.STRATA[ordinal // 512])
            self.assertEqual(row["seed_offset"], ordinal * 32)
        for i, part in enumerate(report["partitions"]):
            self.assertEqual(part["schedule_rows_sha256"],
                U.digest(U.canonical(rows[512 * i:512 * (i + 1)]) + b"\n"))
        self.assertFalse(report["all_schedules_durably_sealed"])
        self.assertFalse(report["statistical_claim_eligible"])

    def test_collision_preserves_rejected_row_and_never_resamples(self):
        seeds, history, pin = fixture(); rows, work = [], {}
        repeated = seeds[:32] * 2048
        with self.assertRaisesRegex(ValueError, "whole draw rejected"):
            T.build_table(repeated, history, pin, "a" * 64, FIELDS, rows, work)
        self.assertEqual((len(rows), work["public_samplers_completed"], work["collisions"]), (2, 2, 1))
        self.assertEqual(rows[-1]["status"], "HISTORY_OR_WITHIN_DRAW_COLLISION")
        self.assertEqual(rows[0]["fingerprint"], rows[1]["fingerprint"])
        self.assertNotIn("tables_completed", work)

    def test_historical_collision_and_bad_input_refuse_without_replacement(self):
        seeds, history, pin = fixture()
        first = T.S.public_world(np.random.Generator(np.random.PCG64(1)),
            T.sampler_domain("IID"), (.125, .375, .75), "manufactured-reference")
        fingerprint = U.digest(U.canonical({key: first[key] for key in FIELDS}))
        entries = U.decode(history); entries[0] = fingerprint
        raw = U.canonical(sorted(entries)) + b"\n"; rows, work = [], {}
        with self.assertRaisesRegex(ValueError, "whole draw rejected"):
            T.build_table(seeds, raw, dict(bytes=len(raw), sha256=U.digest(raw)),
                "a" * 64, FIELDS, rows, work)
        self.assertEqual((len(rows), work["public_samplers_completed"]), (1, 1))
        with patch.object(T.S, "public_world", side_effect=AssertionError("must not sample")):
            for bad_seeds, bad_pin in ((seeds[:-1], pin), (seeds, dict(bytes=len(history), sha256="0" * 64))):
                with self.assertRaises(ValueError):
                    T.build_table(bad_seeds, history, bad_pin, "a" * 64, FIELDS, [], {})

    def test_budget_failure_keeps_three_returned_rows_and_no_complete_table(self):
        seeds, history, pin = fixture(); rows, work = [], {}
        def budget():
            if len(rows) == 3:
                raise TimeoutError("manufactured budget")
        with self.assertRaisesRegex(TimeoutError, "manufactured budget"):
            T.build_table(seeds, history, pin, "a" * 64, FIELDS, rows, work, budget)
        self.assertEqual((len(rows), work["public_samplers_attempted"],
            work["public_samplers_completed"], work["fingerprints_completed"]), (3, 3, 3, 3))
        self.assertNotIn("tables_completed", work)
        with self.assertRaisesRegex(ValueError, "no resume"):
            T.build_table(seeds, history, pin, "a" * 64, FIELDS, rows, work)


if __name__ == "__main__":
    unittest.main()
