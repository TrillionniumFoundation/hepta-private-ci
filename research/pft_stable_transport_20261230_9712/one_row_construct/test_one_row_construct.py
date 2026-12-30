"""Synthetic-only tests; no real model inputs are read."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import numpy as np
import one_row_construct as m

def fixture(groups=2, options=3, width=10):
    rng = np.random.default_rng(9317)
    h = rng.normal(size=(groups, options, width))
    data = {"h1": h, "base_w1": rng.normal(scale=.07, size=(width, width)).astype(np.float16).astype(float),
        "base_b1": rng.normal(scale=.03, size=width), "a1": rng.normal(scale=.02, size=(2, width)),
        "b1": rng.normal(scale=.02, size=(4, 2)), "base_w3": rng.normal(scale=.005, size=width),
        "base_b3": np.array([.125]), "a3": rng.normal(scale=.001, size=(1, width)), "b3": np.array([[.25]]),
        "body_scale": np.array(1.0), "target_slots": np.arange(groups) % options}
    data["base_w3"][4:6] = [.5, -.75]
    data["head"] = data["base_w3"]+(data["b3"] @ data["a3"]).reshape(-1)
    p = np.full((groups, options), .2/(options-1)); p[np.arange(groups), data["target_slots"]] = .8
    data["targets"] = np.log(p)
    return data

class ConstructionTests(unittest.TestCase):
    def test_choices_exclude_lora_rows_and_break_exact_ties(self):
        rows = dict(m.choose_rows([99, -99, 88, -88, .5, .5, -.75, -.75]))
        self.assertEqual(rows, {"largest_positive_head": 4, "most_negative_head": 6})
    def test_missing_sign_and_zero_head(self):
        self.assertEqual([j for _, j in m.choose_rows(np.zeros(8))], [None, None])
        self.assertIsNone(dict(m.choose_rows(np.ones(8)))["most_negative_head"])
        self.assertIsNone(dict(m.choose_rows(-np.ones(8)))["largest_positive_head"])
        for bad in [np.ones((2, 4)), [1, 2], [0, 0, 0, 0, np.nan], np.ones(7, dtype=complex)]:
            with self.assertRaises(ValueError): m.choose_rows(bad)
    def test_inverse_brackets_and_positive_below_one_without_clipping(self):
        y = np.array([.1, np.nextafter(1., 0.), 1., 3., 80., 10000.])
        z, info = m.invert_positive(y)
        self.assertLess(z[0], 1.)
        np.testing.assert_allclose(m.gelu(z), y, rtol=3e-15, atol=1e-15)
        self.assertTrue(np.all(info["initial_lower_residual"] <= 0))
        self.assertTrue(np.all(info["initial_upper_residual"] >= 0))
        self.assertTrue(np.all(info["final_lower_residual"] <= 0))
        self.assertTrue(np.all(info["final_upper_residual"] >= 0))
    def test_inverse_rejects_nonpositive_nonfinite_and_overflow(self):
        for y in [[0.], [-1.], [np.inf], [np.nan], [1e308]]:
            with self.assertRaises(ValueError): m.invert_positive(y)
    def test_rank_guard_never_truncates_or_ridges(self):
        for h in [np.zeros((3, 8)), np.ones((3, 8)), np.ones((8, 3)),
                  np.diag([1., 1., 1e-20]), np.empty((0, 5))]:
            with self.assertRaises(ValueError): m.factorize(h)
        self.assertEqual(m.factorize(np.diag([1., 1e-8]))[1].size, 2)
    def test_zero_rhs_and_minimum_norm(self):
        h = fixture()["h1"].reshape(6, 10); factors = m.factorize(h)
        np.testing.assert_array_equal(m.minimum_delta(factors, np.zeros(6)), np.zeros(10))
        rhs = np.arange(6, dtype=float); d = m.minimum_delta(factors, rhs)
        np.testing.assert_allclose(h @ d, rhs, rtol=1e-12, atol=1e-12)
        q = np.linalg.qr(h.T, mode="complete")[0][:, 6]
        self.assertGreater(np.linalg.norm(d+q), np.linalg.norm(d))
        with self.assertRaises(ValueError): m.minimum_delta(factors, np.ones(5))
    def test_positive_and_negative_constructions_full_f64_graph(self):
        data = fixture(); z0, f0 = m.reference(data)
        h = data["h1"]; factors = m.factorize(h.reshape(6, 10))
        before = {k: m.array_sha(v) for k, v in data.items()}
        for _, j in m.choose_rows(data["head"]):
            values, flags = m.construct(h, z0[..., j], f0, data["targets"], data["head"][j], factors)
            row = data["base_w1"][j]+values["delta"]; z, logits = m.reference(data, j, row)
            self.assertEqual(flags["bisection_iterations"], 64)
            self.assertTrue(flags["positive_computed_y"])
            self.assertFalse(flags["interval_bound"])
            self.assertLess(flags["preactivation_max_abs_residual"], 1e-11)
            self.assertLess(m.metrics(logits, data["targets"], data["target_slots"])["probability_max_abs_residual"], 1e-11)
            mask = np.arange(10) != j
            np.testing.assert_array_equal(z[..., mask], z0[..., mask])
        self.assertEqual(before, {k: m.array_sha(v) for k, v in data.items()})
    def test_shape_zero_coefficient_and_nonfinite_guards(self):
        data = fixture(); z, f = m.reference(data); factors = m.factorize(data["h1"].reshape(6, 10))
        for w in [0., np.nan, np.inf]:
            with self.assertRaises(ValueError): m.construct(data["h1"], z[..., 4], f, data["targets"], w, factors)
        with self.assertRaises(ValueError): m.construct(data["h1"][:1], z[..., 4], f, data["targets"], .5, factors)
        with self.assertRaises(ValueError): m.construct(data["h1"], z[..., :4], f, data["targets"], .5, factors)
    def test_zero_reference_norm_is_reported(self):
        data = fixture(); data["base_w1"][4] = 0
        result = m.update_norms(data, 4, np.ones(10))
        self.assertIsNone(result["relative_to_original_row"])
        self.assertGreater(result["row_update_frobenius_norm"], 0)
    def test_sealed_synthetic_768_width_profiles_and_tamper_rejection(self):
        data = fixture(6, 7, 768)
        with tempfile.TemporaryDirectory(prefix="one-row-synthetic-") as directory:
            root = Path(directory); inputs = root/"synthetic.npz"; np.savez_compressed(inputs, **data)
            manifest = root/"input.json"; m.save(manifest, {"arrays": {k: {"shape": list(v.shape), "dtype": str(v.dtype), "sha256": m.array_sha(v)} for k, v in data.items()}})
            protocol = {"schema": "hepta.laya_single_body_row.protocol.v1", "input_sha256": m.sha(inputs), "input_manifest_sha256": m.sha(manifest)}
            pp = root/"protocol.json"; m.save(pp, protocol)
            source = Path(m.__file__).resolve(); sm = root/"source.json"
            m.save(sm, {"files": [{"path": source.name, "bytes": source.stat().st_size, "sha256": m.sha(source)}]})
            args = SimpleNamespace(inputs=inputs, input_manifest=manifest, protocol=pp, protocol_sha256=m.sha(pp),
                source_manifest=sm, source_manifest_sha256=m.sha(sm), source_root=source.parent, out=root/"out")
            _, _, loaded = m.identities(args)
            with contextlib.redirect_stdout(io.StringIO()): m.build(args, protocol, loaded, m.time.perf_counter())
            result = json.loads((args.out/"ONE_ROW_CONSTRUCTION_RESULTS.json").read_text())
            self.assertTrue(result["complete"]); self.assertEqual(len(result["records"]), 4)
            with np.load(args.out/"ONE_ROW_CANDIDATES.private.npz", allow_pickle=False) as archive:
                for r in result["records"]:
                    self.assertEqual(r["status"], "stored")
                    stored, reloaded = archive[r["stored_row_npz_key"]], archive[r["reloaded_f32_npz_key"]]
                    self.assertEqual(stored.shape, (768,)); self.assertEqual(str(stored.dtype), r["profile"])
                    self.assertEqual(m.array_sha(reloaded), r["reloaded_f32_sha256"])
                    np.testing.assert_array_equal(stored.astype(np.float32).view(np.uint32), reloaded.view(np.uint32))
                    np.testing.assert_array_equal(archive[r["original_f32_npz_key"]], loaded["base_w1"][r["row_index"]].astype(np.float32))
            with inputs.open("ab") as f: f.write(b"changed")
            with self.assertRaises(ValueError): m.identities(args)
            data["a3"] *= 0; data["base_w3"] *= 0; data["base_w3"][4:6] = [1e-9, -1e-9]
            data["head"] = data["base_w3"].copy(); np.savez_compressed(inputs, **data)
            m.save(manifest, {"arrays": {k: {"shape": list(v.shape), "dtype": str(v.dtype), "sha256": m.array_sha(v)} for k, v in data.items()}})
            protocol.update(input_sha256=m.sha(inputs), input_manifest_sha256=m.sha(manifest)); m.save(pp, protocol)
            args.protocol_sha256 = m.sha(pp); args.out = root/"overflow_out"
            _, _, loaded = m.identities(args)
            with contextlib.redirect_stdout(io.StringIO()): m.build(args, protocol, loaded, m.time.perf_counter())
            overflow = json.loads((args.out/"ONE_ROW_CONSTRUCTION_RESULTS.json").read_text())
            self.assertEqual([r["status"] for r in overflow["records"]], ["stored", "storage_nonfinite", "stored", "storage_nonfinite"])
            rows = json.loads((args.out/"ONE_ROW_CANDIDATE_MANIFEST.json").read_text())["profiles"]
            self.assertEqual(len(rows), 4); self.assertTrue(all(r["stored_row_npz_key"] for r in rows))
if __name__ == "__main__": unittest.main(verbosity=2)
