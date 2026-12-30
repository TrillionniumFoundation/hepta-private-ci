"""Synthetic controls only; never load the private Laya input."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np
import column_shift_core as core
import run_column_shift as run
from reference import one_row_construct as ref


def synthetic_data():
    rng = np.random.default_rng(13121)
    g, q, d, m = 2, 7, 16, 12
    data = {"h1": rng.normal(size=(g, q, d)), "base_w1": rng.normal(size=(m, d))*.1,
        "base_b1": rng.normal(size=m)*.1, "a1": rng.normal(size=(2, d))*.1,
        "b1": rng.normal(size=(4, 2))*.1, "base_w3": rng.normal(size=m),
        "base_b3": np.array([.1]), "a3": rng.normal(size=(1, m))*.1,
        "b3": np.array([[.2]]), "base_ln_weight": np.ones(d), "base_ln_bias": np.zeros(d),
        "target_slots": np.array([2, 6], dtype=np.int64)}
    data["head"] = data["base_w3"]+(data["b3"] @ data["a3"]).reshape(-1)
    return data


def scientific_shape_data():
    rng = np.random.default_rng(133121)
    g, q, width = 6, 7, 768
    d = {"h1": rng.normal(size=(g, q, width)), "base_w1": rng.normal(size=(width, width))*.01,
        "base_b1": rng.normal(size=width)*.01, "a1": rng.normal(size=(1, width))*.01,
        "b1": rng.normal(size=(4, 1))*.01, "base_w3": rng.normal(size=width)*.05,
        "base_b3": np.array([.1]), "a3": rng.normal(size=(1, width))*.01,
        "b3": np.array([[.2]]), "base_ln_weight": np.ones(width), "base_ln_bias": np.zeros(width),
        "target_slots": np.arange(6, dtype=np.int64)}
    d["head"] = d["base_w3"]+(d["b3"] @ d["a3"]).reshape(-1)
    return d


class ColumnShiftTests(unittest.TestCase):
    def test_full_graph_construction_and_group_gauge(self):
        d = synthetic_data(); rows, z0, c, _ = core.fixed_graph(d)
        target = core.target_logits(d["target_slots"])
        delta, a, r = core.construct(d["h1"], z0[..., rows], c, target, d["head"][rows])
        changed = d["base_w1"].copy(); changed[rows] += delta
        _, logits = ref.reference(dict(d, base_w1=changed))
        centered = lambda v: v-v.mean(axis=1, keepdims=True)
        np.testing.assert_allclose(centered(logits), centered(target), atol=2e-12, rtol=0)
        self.assertGreaterEqual(a["Y"].min(), 6-1e-14)
        self.assertLess(r["gauge_stationarity_max_abs_residual"], 1e-10)
        self.assertFalse(r["global_QP_optimality_proved"])
        self.assertFalse(r["rigorous_interval_bound"])
        self.assertEqual(r["bisection_iterations"], 64)

    def test_fixed_contribution_uses_gelu(self):
        d = synthetic_data(); rows, z, c, logits = core.fixed_graph(d)
        np.testing.assert_allclose(c+ref.gelu(z[..., rows]) @ d["head"][rows], logits, atol=1e-14)
        wrong = logits-z[..., rows] @ d["head"][rows]
        self.assertGreater(np.max(np.abs(wrong-c)), .01)

    def test_all_nonzero_rows_and_signs_are_used(self):
        h = np.array([8., 7., 6., 5., -3., 0., 4., -1., 0.])
        np.testing.assert_array_equal(core.selected_rows(h), [4, 6, 7])
        with self.assertRaises(ValueError): core.selected_rows(np.ones(4))
        with self.assertRaises(ValueError): core.selected_rows(np.zeros(8))
        with self.assertRaises(ValueError): core.selected_rows(np.array([1, 2, 3, 4, np.nan]))

    def test_target_is_new_901_per_mille(self):
        t = core.target_logits(np.array([0, 6], dtype=np.int64))
        np.testing.assert_allclose(np.exp(t).sum(axis=1), 1, atol=2e-16)
        self.assertAlmostEqual(np.exp(t[0, 0]), .901, places=15)
        self.assertAlmostEqual(np.exp(t[0, 1]), .0165, places=15)
        for slots in [np.array([7]), np.array([-1]), np.array([1.0])]:
            with self.assertRaises(ValueError): core.target_logits(slots)

    def test_rank_guard_does_not_drop_singular_directions(self):
        for h in [np.ones((1, 2, 3)), np.diag([1., np.finfo(float).eps/2]).reshape(1, 2, 2)]:
            with self.assertRaisesRegex(ValueError, "rank_guard"):
                core.construct(h, np.zeros((1, 2, 1)), np.zeros((1, 2)), np.zeros((1, 2)), np.ones(1))

    def test_wide_pseudoinverse_is_minimum_norm_not_just_right_inverse(self):
        h = np.array([[[1., 0.]]])
        delta, a, r = core.construct(h, np.zeros((1, 1, 1)), np.zeros((1, 1)), np.zeros((1, 1)), np.ones(1))
        k = a["K"]
        bad = np.array([[1.], [2.]])
        np.testing.assert_array_equal(h[0] @ k, [[1.]])
        np.testing.assert_array_equal(h[0] @ bad, [[1.]])
        np.testing.assert_array_equal(k, [[1.], [0.]])
        self.assertEqual(r["row_space_projection_max_abs_residual"], 0)
        rhs = a["Z_star"].ravel()
        np.testing.assert_array_equal(h[0] @ delta.T, h[0] @ bad @ rhs[:, None])
        self.assertLess(np.sum(delta**2), np.sum((bad @ rhs)**2))
        self.assertFalse(np.array_equal(bad @ h[0], (bad @ h[0]).T))
        d = synthetic_data(); rows, z0, c, _ = core.fixed_graph(d)
        _, arrays, _ = core.construct(d["h1"], z0[..., rows], c, core.target_logits(d["target_slots"]), d["head"][rows])
        hh = d["h1"].reshape(14, 16); kk = arrays["K"]
        np.testing.assert_allclose(kk @ hh, (kk @ hh).T, atol=1e-13, rtol=0)
        np.testing.assert_allclose(hh @ kk, np.eye(14), atol=1e-13, rtol=0)

    def test_nonzero_cross_term_is_retained(self):
        r = core.norm_decomposition(np.eye(2), np.array([1., 0.]), np.ones(1), np.array([6.]))
        self.assertEqual(r["actual_cross_term"], 12)
        self.assertEqual(r["sum_with_cross_squared"], 85)
        self.assertEqual(r["unconstrained_squared"]+r["common_shift_squared"], 73)

    def test_two_stage_is_not_joint_optimum(self):
        h = np.eye(4).reshape(2, 2, 4)
        z = np.array([0., 0., 10., 10.]).reshape(2, 2, 1)
        _, a, r = core.construct(h, z, np.zeros((2, 2)), np.zeros((2, 2)), np.ones(1))
        self.assertAlmostEqual(r["norm_decomposition"]["direct_surrogate_squared"], 144)
        alternative = np.array([6., 6., 10., 10.])
        self.assertEqual(np.sum((alternative-z.ravel())**2), 72)
        self.assertTrue(np.all(alternative >= 6))
        np.testing.assert_allclose(a["Y"].ravel(), [6, 6, 16, 16])

    def test_invalid_shapes_nonfinite_and_zero_head(self):
        h = np.eye(4).reshape(2, 2, 4); z = np.zeros((2, 2, 1)); c = np.zeros((2, 2))
        for bad in [np.zeros(1), np.array([np.nan]), np.array([np.inf])]:
            with self.assertRaises(ValueError): core.construct(h, z, c, c, bad)
        with self.assertRaises(ValueError): core.construct(h, z, c[:, :1], c, np.ones(1))
        with self.assertRaises(ValueError): core.construct(h, z, c, c, np.ones(1), -1)
        with self.assertRaises(ValueError): core.construct(h.astype(complex), z, c, c, np.ones(1))

    def test_complete_buffer_binding_detects_each_fixed_field(self):
        d = synthetic_data(); original = core.parameter_arrays(d)
        rows = core.selected_rows(d["head"]); w = original["base_w1"].copy(); w[rows] += .125
        actual = core.parameter_arrays(d, w)
        good = core.parameter_binding(original, actual, w, rows)
        self.assertTrue(good["all_fields_match_expected"])
        self.assertTrue(good["unselected_base_rows_bitwise_unchanged"])
        for key in core.PARAMETERS:
            bad = {k: v.copy() for k, v in actual.items()}
            bad[key].flat[0] += 1
            self.assertFalse(core.parameter_binding(original, bad, w, rows)["all_fields_match_expected"], key)
        with self.assertRaises(ValueError): core.parameter_binding(original, {}, w, rows)

    def test_signed_zero_is_a_byte_change(self):
        d = synthetic_data(); original = core.parameter_arrays(d)
        original["base_b3"][0] = 0
        actual = {k: v.copy() for k, v in original.items()}; actual["base_b3"][0] = -0.0
        r = core.parameter_binding(original, actual, original["base_w1"], core.selected_rows(d["head"]))
        self.assertFalse(r["fields"]["base_b3"]["exact_expected_bytes"])

    def test_nonfinite_metrics_serialize_as_null(self):
        for bad in [np.nan, np.inf, -np.inf]:
            x = run.safe_metrics(np.full((2, 7), bad), core.target_logits(np.array([0, 1])), np.array([0, 1]))
            self.assertIsNone(x)
            self.assertEqual(json.dumps({"metrics": x}, allow_nan=False), '{"metrics": null}')

    def test_loaded_numerical_core_identity_is_required(self):
        source = Path(run.__file__).parent
        protocol = {"schema": "hepta.activation_column_shift.protocol.v1", "activation_floor": 6,
            "candidates": 1, "storage_profiles": ["float32"], "target": {
                "target_slot_probability": "901/1000", "each_other_slot_probability": "99/6000"}}
        with tempfile.TemporaryDirectory() as name:
            manifest = Path(name)/"source.json"
            manifest.write_text(json.dumps({"files": [{"path": "run_column_shift.py"}, {"path": "column_shift_core.py"}]}))
            args = argparse.Namespace(source_root=source, source_manifest=manifest)
            with patch.object(ref, "identities", return_value=(protocol, {}, None)):
                run.binding(args, load=False)
                with patch.object(core, "__file__", str(Path(name)/"unsealed_core.py")):
                    with self.assertRaisesRegex(ValueError, "core not sealed"):
                        run.binding(args, load=False)

    def test_synthetic_phase_manifest_and_rank_failure(self):
        for fail in [False, True]:
            with tempfile.TemporaryDirectory() as name:
                d = synthetic_data()
                if fail: d["h1"][:] = 1
                args = argparse.Namespace(out=Path(name), protocol_sha256="a"*64, source_manifest_sha256="b"*64)
                protocol = {"input_sha256": "c"*64}
                with patch.object(run, "binding", return_value=(protocol, {}, None)), contextlib.redirect_stdout(io.StringIO()):
                    qualified = run.construct_phase(args, protocol, d, time.perf_counter())
                r = json.loads((args.out/"COLUMN_SHIFT_CONSTRUCTION_RESULTS.json").read_text())
                self.assertEqual(qualified, not fail)
                self.assertEqual(r["all_construction_structural_gates_passed"], not fail)
                self.assertEqual(r["record"]["status"], "construction_failed" if fail else "stored")
                seal = json.loads((args.out/"COLUMN_SHIFT_CONSTRUCTION_SEAL.json").read_text())
                for f in seal["files"]: self.assertEqual(run.file_record(args.out/f["name"]), f)
                for p in args.out.iterdir(): self.assertLess(p.stat().st_size, 4 << 20)

    def test_full_scientific_shape_artifacts_fit_four_mib(self):
        d = scientific_shape_data()
        with tempfile.TemporaryDirectory() as name:
            args = argparse.Namespace(out=Path(name), protocol_sha256="a"*64, source_manifest_sha256="b"*64)
            protocol = {"input_sha256": "c"*64}
            with patch.object(run, "binding", return_value=(protocol, {}, None)), contextlib.redirect_stdout(io.StringIO()):
                run.construct_phase(args, protocol, d, time.perf_counter())
            result = json.loads((args.out/"COLUMN_SHIFT_CONSTRUCTION_RESULTS.json").read_text())
            self.assertEqual(result["record"]["status"], "stored", result["record"])
            with np.load(args.out/"COLUMN_SHIFT_CANDIDATE.private.npz", allow_pickle=False) as z:
                self.assertEqual(z["base_w1_f32"].shape, (768, 768))
                self.assertEqual(z["selected_rows"].size, 764)
                actual = core.parameter_arrays(d, z["base_w1_f32"])
            run.write_npz(args.out/"ORIGINAL_PARAMETERS.private.npz", core.parameter_arrays(d))
            run.write_npz(args.out/"FINAL_PARAMETERS.private.npz", actual)
            for path in args.out.iterdir(): self.assertLess(path.stat().st_size, 4 << 20, path.name)

    def test_main_success_and_scientific_failure_exit_codes(self):
        for stage in ["construct", "native"]:
            for qualified in [False, True]:
                args = argparse.Namespace(stage=stage, construction_seal=Path("sealed.json"), construction_seal_sha256="d"*64)
                phase = "construct_phase" if stage == "construct" else "native_phase"
                with patch.object(argparse.ArgumentParser, "parse_args", return_value=args), \
                        patch.object(run, "binding", return_value=({}, {}, {})), \
                        patch.object(run, phase, return_value=qualified), self.assertRaises(SystemExit) as exit_code:
                    raise SystemExit(run.main())
                self.assertEqual(exit_code.exception.code, 0 if qualified else 1)

    def test_native_late_exception_cannot_report_qualified(self):
        # Tensor/forward stubs exercise failure control flow, not native graph parity.
        class Tensor:
            def __init__(self, value): self.value = value
            def clone(self): return Tensor(self.value.copy())
            def detach(self): return self
            def cpu(self): return self
            def contiguous(self): return self
            def numpy(self): return self.value
        d = scientific_shape_data()
        d.update(native_z=np.zeros((6, 7, 768)), captured_h3=np.zeros((6, 7, 768)), captured_logits=np.zeros((6, 7)))
        rows = core.selected_rows(d["head"])
        stored = d["base_w1"].astype(np.float32)
        fit = {"input_and_sources_unchanged": True, "record": {"status": "stored", "stored_base_w1_sha256": ref.array_sha(stored)}}
        candidate = {"base_w1_f32": stored, "selected_rows": rows.astype(np.int64), "targets": core.target_logits(d["target_slots"])}
        analytic = {"Z_star": np.zeros((42, rows.size)), "stored_f64_full_graph_logits": np.zeros((6, 7))}
        def forward(data, parameters, torch, calls, label):
            calls[label] += 6
            return {key: data[bound].astype(np.float32).copy() for key, bound in
                [("h1", "h1"), ("z", "native_z"), ("h3", "captured_h3"), ("logits", "captured_logits")]}
        for late_failure in [False, True]:
            torch = SimpleNamespace(__version__="2.13.0+cpu", version=SimpleNamespace(cuda=None, hip=None),
                set_num_threads=lambda _: None, get_num_interop_threads=lambda: 1, from_numpy=Tensor,
                cuda=SimpleNamespace(is_initialized=lambda: late_failure))
            with tempfile.TemporaryDirectory() as name:
                args = argparse.Namespace(out=Path(name), protocol_sha256="a"*64, source_manifest_sha256="b"*64,
                    construction_seal_sha256="d"*64)
                protocol = {"input_sha256": "c"*64}
                with patch.dict("sys.modules", {"torch": torch}), patch.object(run, "native_forward", side_effect=forward), \
                        patch.object(run, "load_construction", return_value=(fit, candidate, analytic)), \
                        patch.object(run, "binding", return_value=(protocol, {}, None)), contextlib.redirect_stdout(io.StringIO()):
                    qualified = run.native_phase(args, protocol, d, time.perf_counter())
                result = json.loads((args.out/"COLUMN_SHIFT_NATIVE_RESULTS.json").read_text())
                self.assertEqual(qualified, not late_failure)
                self.assertEqual(result["all_native_structural_gates_passed"], not late_failure)
                self.assertEqual(result["record"]["status"], "native_failed" if late_failure else "replayed")
                self.assertTrue(result["baseline_all_bitwise_equal"])
                for p in args.out.iterdir(): self.assertLess(p.stat().st_size, 4 << 20)


if __name__ == "__main__":
    unittest.main(verbosity=2)
