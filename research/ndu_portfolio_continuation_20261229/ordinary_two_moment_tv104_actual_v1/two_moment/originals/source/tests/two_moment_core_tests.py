"""Eight finite behavior groups. SOURCE_ONLY until a separately retained Runtime run."""
import unittest
from dataclasses import FrozenInstanceError
from fractions import Fraction
import two_moment_stitched_v1 as core

D = 1 << 24
NMAX = 1 << 40
EMAX = (1 << 64) - 1


class TwoMomentCoreTests(unittest.TestCase):
    def epoch(self, **changes):
        args = dict(task_id="task-1", encoder_id="encoder-1", model_id="model-bundle-1",
                    objective_id="objective-1", epoch_id="epoch-1", row_ids=("row-1",),
                    function_ids=("function-1",), alpha=Fraction(1))
        args.update(changes)
        return core.freeze_epoch(**args, work={}, checkpoint=lambda: None)

    def empty(self, epoch):
        return core.empty_state(epoch, row_index=0, function_index=0,
                                work={}, checkpoint=lambda: None)

    def imported(self, epoch, n, s1, s2, last):
        return core.import_statistics(epoch, row_index=0, function_index=0,
            n=n, s1=s1, s2=s2, last_event_id=last, work={}, checkpoint=lambda: None)

    def test_empty_unknown_without_empirical_center(self):
        epoch = self.epoch()
        state = self.empty(epoch)
        work = {}
        result = core.enclose_moments(epoch, state, work=work, checkpoint=lambda: None)
        self.assertEqual((result.status, result.empirical_mean, result.empirical_second,
            result.radius, result.mean_interval, result.second_interval,
            work["integer_sqrt_calls"]), ("UNKNOWN_NO_OBSERVATIONS", None, None,
            None, None, None, 0))

    def test_actual_append_and_atomic_rejections(self):
        epoch = self.epoch()
        empty = self.empty(epoch)
        first = core.append_observation(epoch, empty, event_id=4, u=D // 2,
                                        work={}, checkpoint=lambda: None)
        state = core.append_observation(epoch, first, event_id=9, u=D,
                                        work={}, checkpoint=lambda: None)
        record = state.record()
        self.assertEqual(tuple(record[k] for k in ("N", "S1", "S2", "last_event_id")),
            ("2", str(3 * D // 2), str(5 * D * D // 4), "9"))
        for event, u in ((9, 0), (8, 0), (10, D + 1), (True, 0), (10, True)):
            work = {}
            with self.assertRaises((TypeError, ValueError)):
                core.append_observation(epoch, state, event_id=event, u=u,
                                        work=work, checkpoint=lambda: None)
            self.assertEqual(state.record(), record)
            self.assertFalse(work["completed"])
        with self.assertRaises(FrozenInstanceError):
            state._n = 0
        self.assertEqual((empty.n, first.n, state.n), (0, 1, 2))

    def test_import_never_claims_integer_stream_realizability(self):
        epoch = self.epoch()
        # With N=1 and S1=1 the only integer observation is 1, whose square is 1.
        state = self.imported(epoch, 1, 1, 2, 0)
        next_state = core.append_observation(epoch, state, event_id=1, u=0,
                                             work={}, checkpoint=lambda: None)
        record = next_state.record()
        self.assertEqual((record["origin"], record["imported_prefix_N"],
            record["local_appends"], record["original_stream_realizability_verified"]),
            ("IMPORTED_NECESSARY_ONLY", "1", "1", False))

    def test_invalid_statistics_and_wrong_epoch_object(self):
        epoch = self.epoch()
        state = self.empty(epoch)
        equal_declaration = self.epoch()
        self.assertEqual(epoch.record(), equal_declaration.record())
        with self.assertRaises(ValueError):
            core.enclose_moments(equal_declaration, state, work={}, checkpoint=lambda: None)
        for args in ((0, 0, 1, None), (1, D + 1, D * D, 0), (1, 0, 1, 0),
                     (2, 2 * D, D * D, 1), (2, 0, 0, 0), (True, 0, 0, 0),
                     (NMAX + 1, 0, 0, NMAX), (1, True, 0, 0)):
            with self.assertRaises((TypeError, ValueError)):
                self.imported(epoch, *args)
        nonempty = {"retained": "unchanged"}
        with self.assertRaises(TypeError):
            core.enclose_moments(epoch, state, work=nonempty, checkpoint=lambda: None)
        self.assertEqual(nonempty, {"retained": "unchanged"})

    def test_exact_odd_epoch_anchor_and_even_neighbor(self):
        epoch = self.epoch()
        state = self.imported(epoch, 1023, 0, 0, 1022)
        result = core.enclose_moments(epoch, state, work={}, checkpoint=lambda: None)
        radius = Fraction(1535, 21824)
        self.assertEqual((result.radius, result.mean_interval, result.second_interval),
                         (radius, (Fraction(0), radius), (Fraction(0), radius)))
        neighbor = self.imported(epoch, 1024, 512 * D, 256 * D * D, 1023)
        result = core.enclose_moments(epoch, neighbor, work={}, checkpoint=lambda: None)
        self.assertTrue(Fraction(69, 1000) < result.radius < Fraction(7, 100))
        saved = result.record()["stitch"]
        q = int(saved["q"])
        self.assertTrue((q - 1) ** 2 < 80 * D * D <= q * q)
        self.assertEqual((saved["j"], saved["ell"], saved["D_j"]), ("10", "10", str(32 * D)))
        self.assertEqual((result.empirical_mean, result.empirical_second),
                         (Fraction(1, 2), Fraction(1, 4)))

    def test_maximum_count_and_catalog_widths(self):
        epoch = self.epoch(row_ids=tuple("r" + str(i) for i in range(4096)),
            function_ids=tuple("f" + str(i) for i in range(4096)), alpha=Fraction(1, EMAX))
        state = self.imported(epoch, NMAX, 1 << 64, 1 << 88, NMAX - 1)
        work = {}
        result = core.enclose_moments(epoch, state, work=work, checkpoint=lambda: None)
        algebra = state.record()["necessary_algebra"]
        self.assertEqual((algebra["S1_squared"], algebra["N_times_S2"]),
                         (str(1 << 128), str(1 << 128)))
        self.assertEqual((result.empirical_mean, result.empirical_second), (Fraction(1), Fraction(1)))
        self.assertEqual(work["ell_doublings"], 101)
        self.assertTrue(0 < result.radius < Fraction(1, 1024))
        before = state.record()
        with self.assertRaises(ValueError):
            core.append_observation(epoch, state, event_id=NMAX, u=0,
                                    work={}, checkpoint=lambda: None)
        self.assertEqual(state.record(), before)

    def test_first_and_final_checkpoint_preserve_primary_and_partial(self):
        epoch = self.epoch()
        state = self.imported(epoch, 1023, 0, 0, 1022)
        before = state.record()
        for stop in (1, 15):  # ell=9; entry/scope/stats, nine shifts, sqrt/interval/return.
            marker = RuntimeError("unique-checkpoint-object")
            count, work = [0], {}
            def checkpoint():
                count[0] += 1
                if count[0] == stop:
                    raise marker
            with self.assertRaises(RuntimeError) as caught:
                core.enclose_moments(epoch, state, work=work, checkpoint=checkpoint)
            self.assertIs(caught.exception, marker)
            self.assertIs(marker.two_moment_work, work)
            self.assertEqual(state.record(), before)
            self.assertFalse(work["completed"])
            if stop == 15:
                self.assertTrue(work["result_ready"])
                self.assertEqual(work["intervals"]["radius"], ["1535", "21824"])

    def test_catalog_admission_and_context_identity(self):
        for changes in (
                {"alpha": Fraction(0)}, {"alpha": Fraction(2)}, {"alpha": True},
                {"alpha": Fraction(1, 1 << 64)}, {"row_ids": ()},
                {"row_ids": ("same", "same")}, {"function_ids": ("bad name",)},
                {"row_ids": tuple("r" + str(i) for i in range(4097))}):
            with self.assertRaises((TypeError, ValueError)):
                self.epoch(**changes)
        left = self.epoch(row_ids=("a", "b"))
        right = self.epoch(row_ids=("a", "b"), objective_id="objective-2")
        self.assertNotEqual(left.record()["catalog_sha256"], right.record()["catalog_sha256"])


if __name__ == "__main__":
    unittest.main()
