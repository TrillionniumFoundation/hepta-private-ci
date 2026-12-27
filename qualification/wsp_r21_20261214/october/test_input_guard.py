"""Fit-only adversarial binding tests; generated arrays are not market data."""

import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import input_guard as guard


STARTS = {"Y": ("06:08:44", 40), "W": ("13:02:07", 8),
          "X": ("13:09:17", 8), "Z": ("06:02:53", 28), "A": ("06:07:30", 40)}


def panel(day, clock):
    start, count = STARTS[clock]
    epoch = int(np.datetime64(f"2026-10-{day:02}T{start}", "ms").astype("int64"))
    ix = np.array([0, 1, 4, 7], dtype="<i8")
    payment = np.full((count, 3, 2), np.nan, dtype="<f8")
    payment[ix, :, 0] = np.array([-1., 2., 1., -2.])[:, None] * (day / 10.)
    payment[ix, :, 1] = .25
    payment[1, 1] = np.nan
    return {"t": epoch + 900000 * np.arange(count, dtype="<i8"), "ix": ix,
            "code": np.arange(4, dtype="<i8"), "age": np.zeros(4, dtype="<i8"),
            "post": np.array([[.6, .3, .1], [.4, .3, .3], [.6, .3, .1], [.4, .3, .3]]),
            "cost": np.full(4, .25, dtype="<f8"), "pay": payment}


def panel_receipt(value):
    # Explicit decoder ordering, separate from guard's sorted-field code.
    body = b"".join(value[k].tobytes() for k in ("age", "code", "cost", "ix", "post", "t"))
    return {"slots": len(value["t"]), "states": len(value["ix"]),
            "missing": np.isnan(value["pay"][value["ix"], :, 0]).sum(axis=0).tolist(),
            "invalid": {"SYNTHETIC_ONLY": len(value["t"]) - len(value["ix"])},
            "inputs_sha256": hashlib.sha256(body).hexdigest(),
            "pay_sha256": hashlib.sha256(value["pay"].tobytes()).hexdigest()}


def fixture(root, locked, raw_root=None):
    stage0 = {"stage": 0, "decoder": guard.PINNED["chronology/bi5_r13.py"], "days": []}
    early = []
    for day in guard.FIT_DAYS:
        panels = {clock: panel(day, clock) for clock in STARTS}
        path = root / f"{day:02}.npz"
        np.savez_compressed(path, **{clock + "_" + key: value
                            for clock, p in panels.items() for key, value in p.items()})
        hours = []
        for hour in range(5, 16):
            name = f"2026/09/{day:02}/{hour:02}h_ticks.bi5"
            body = f"synthetic bytes, not BI5: {day} {hour}".encode()
            hours.append({"path": name, "bytes": len(body), "sha256": guard.sha(body)})
            if raw_root is not None:
                target = raw_root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(body)
        stage0["days"].append({"day": day, "npz_sha256": guard.sha(path.read_bytes()),
                               "clocks": {k: panel_receipt(v) for k, v in panels.items()},
                               "hours": hours})
        early.append(panels["Y"])
    with contextlib.redirect_stderr(io.StringIO()):
        weights = {name: locked.fit(early, name) for name in locked.ARMS}
    fit = {"fit": list(guard.FIT_DAYS), "n": 32,
           "data": [r["npz_sha256"] for r in stage0["days"]],
           "weights": {k: guard.sha(v.astype("<f8").tobytes())
                       for k, v in weights.items() if v is not None}}
    return stage0, fit


class PanelChecks(unittest.TestCase):
    def test_independent_exact_utc_clock_construction(self):
        for clock in STARTS:
            with self.subTest(clock=clock):
                p = panel(5, clock)
                got = guard.validate_panel(p, 5, clock)
                want = panel_receipt(p)
                want.pop("invalid")
                self.assertEqual(got, want)
                np.testing.assert_array_equal(guard.expected_times(5, clock), p["t"])

    def test_same_date_regular_spacing_wrong_offset_is_rejected(self):
        p = panel(5, "Y")
        p["t"] -= 524000
        self.assertTrue(np.all(np.diff(p["t"]) == 900000))
        with self.assertRaisesRegex(ValueError, "exact clock"):
            guard.validate_panel(p, 5, "Y")

    def test_shape_dtype_and_state_contracts(self):
        cases = {
            "float indices": ("ix", np.array([0., 1., 4., 7.])),
            "wrong float width": ("cost", np.ones(4, dtype="f4")),
            "duplicate index": ("ix", np.array([0, 1, 1, 7], dtype="i8")),
            "out of range index": ("ix", np.array([0, 1, 4, 40], dtype="i8")),
            "wrong length": ("cost", np.ones(3)),
            "extra dimension": ("age", np.zeros((4, 1), dtype="i8")),
            "invalid state": ("code", np.array([0, 1, 2, 4], dtype="i8")),
            "stale anchor": ("age", np.array([0, 0, 0, 5001], dtype="i8")),
            "negative feature cost": ("cost", np.array([.1, .1, .1, -.1])),
        }
        for label, (key, value) in cases.items():
            with self.subTest(case=label):
                p = panel(5, "Y")
                p[key] = value
                with self.assertRaises(ValueError):
                    guard.validate_panel(p, 5, "Y")

    def test_posterior_is_a_three_component_probability_vector(self):
        cases = [np.full((4, 2), .5), np.full((4, 3), .5),
                 np.tile([-.1, .6, .5], (4, 1)), np.tile([np.nan, .5, .5], (4, 1))]
        for value in cases:
            with self.subTest(shape=value.shape, first=value[0].tolist()):
                p = panel(5, "Y")
                p["post"] = value
                with self.assertRaisesRegex(ValueError, "posterior"):
                    guard.validate_panel(p, 5, "Y")

    def test_payments_preserve_missingness_and_causal_input_inventory(self):
        for case in ("shape", "unpaired", "inf", "spread", "invalid_slot"):
            with self.subTest(case=case):
                p = panel(5, "Y")
                if case == "shape": p["pay"] = p["pay"][:, :2]
                if case == "unpaired": p["pay"][0, 0, 0] = np.nan
                if case == "inf": p["pay"][0, 0, 0] = np.inf
                if case == "spread": p["pay"][0, 0, 1] = -.1
                if case == "invalid_slot": p["pay"][2, 0] = (1., .1)
                with self.assertRaises(ValueError):
                    guard.validate_panel(p, 5, "Y")


class BindingChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard.published()
        cls.locked = guard.load_locked_match()

    def verify(self, root, stage0, fit, raw_root=None):
        with contextlib.redirect_stderr(io.StringIO()):
            return guard.verify_fit(root, stage0, fit, self.locked, raw_root)

    def test_stage0_fit_publication_itself_is_pinned(self):
        with tempfile.TemporaryDirectory() as folder:
            prior = Path(folder)
            for name in guard.PINNED:
                target = prior / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((guard.PRIOR / name).read_bytes())
            guard.published(prior)
            path = prior / "october/fit.json"
            value = json.loads(path.read_text())
            value["data"] = value["data"][:-1]
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, "published source changed"):
                guard.published(prior)

    def test_reads_fit_only_and_recomputes_every_published_weight(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stage0, fit = fixture(root, self.locked)
            (root / "15.npz").write_bytes(b"unopened selection sentinel")
            (root / "21.npz").write_bytes(b"unopened final sentinel")
            seen = []
            original = Path.read_bytes
            def tracking(path):
                seen.append(path.name)
                return original(path)
            with patch.object(Path, "read_bytes", tracking):
                result = self.verify(root, stage0, fit)
            self.assertEqual(seen, [f"{d:02}.npz" for d in guard.FIT_DAYS])
            self.assertEqual(result["verified_fit"], fit)
            self.assertFalse(result["selection_or_final_read"])
            self.assertFalse(result["raw_hour_sha256_verified"])
            changed = copy.deepcopy(fit)
            changed["weights"]["direct"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "recomputed fit differs"):
                self.verify(root, stage0, changed)

    def test_changed_npz_fails_before_parsing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stage0, _ = fixture(root, self.locked)
            path = root / "05.npz"
            path.write_bytes(b"not an NPZ")
            with self.assertRaisesRegex(ValueError, "published NPZ SHA"):
                guard.load_day(path, 5, stage0["days"][0])

    def test_public_api_returns_same_verified_snapshot_without_reopening(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stage0, fit = fixture(root, self.locked)
            seen = []
            original = Path.read_bytes
            def tracking(path):
                seen.append(path.name)
                return original(path)
            with patch.object(guard, "published", return_value=(stage0, fit)), \
                    patch.object(guard, "load_locked_match", return_value=self.locked), \
                    patch.object(Path, "read_bytes", tracking), \
                    contextlib.redirect_stderr(io.StringIO()):
                report, panels, locked = guard.load_verified_fit(root)
            self.assertEqual(seen, [f"{d:02}.npz" for d in guard.FIT_DAYS])
            self.assertIs(locked, self.locked)
            self.assertEqual(report["verified_fit"], fit)
            (root / "05.npz").write_bytes(b"changed after the verified read")
            np.testing.assert_array_equal(panels[0]["t"], panel(5, "Y")["t"])
            self.assertEqual(len(panels), 8)
            for p in panels:
                self.assertTrue(all(not value.flags.writeable for value in p.values()))
            with self.assertRaises(ValueError):
                panels[0]["cost"][0] = 9.

    def test_inner_panel_identity_is_bound_separately(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stage0, _ = fixture(root, self.locked)
            expected = copy.deepcopy(stage0["days"][0])
            expected["clocks"]["Y"]["inputs_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "published inputs_sha256"):
                guard.load_day(root / "05.npz", 5, expected)

    def test_truncated_manifest_cannot_skip_an_eighth_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stage0, fit = fixture(root, self.locked)
            fit["data"].pop()
            with self.assertRaisesRegex(ValueError, "exact eight"):
                self.verify(root, stage0, fit)

    def test_optional_raw_verification_requires_all_actual_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = root / "raw"
            stage0, fit = fixture(root, self.locked, raw)
            result = self.verify(root, stage0, fit, raw)
            self.assertTrue(result["raw_hour_sha256_verified"])
            self.assertEqual(result["raw_hours_verified"], 88)
            source = raw / stage0["days"][0]["hours"][0]["path"]
            source.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "BI5 bytes changed"):
                self.verify(root, stage0, fit, raw)
            source.unlink()
            with self.assertRaises(FileNotFoundError):
                self.verify(root, stage0, fit, raw)


if __name__ == "__main__":
    unittest.main()
