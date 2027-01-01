"""Unit & WeightBench agent_guard compliance tests for wsp_toolkit.

Verifies:
1. Mathematical correctness of all 7 primitives on controlled fixtures.
2. Strict compliance under WeightBench's real runtime guard (`agent_guard.py`
   loaded as `sitecustomize.py` with `WB_SHAPES` and `WB_TRACE_DIR`):
   forward_chains == 0, metering_escapes == 0, unsupported_contractions == 0,
   blocked == [], raw_weight_opens == 0.
3. Matched prompt length and zero task-specific spoilers in Arm B vs Arm C guides.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
WB_ROOT = Path(os.environ.get("WEIGHTBENCH_DIR", str(REPO_ROOT.parent / "weightbench"))).resolve()
GUARD_SRC = WB_ROOT / "weightbench" / "harness" / "agent_guard.py"

sys.path.insert(0, str(SRC_DIR))
import wsp_toolkit as wsp


def test_prompt_guides_clean_and_matched() -> None:
    len_b = len(wsp.HINTS_ONLY_GUIDE.split())
    len_sdk = len(wsp.WSP_STDLIB_GUIDE.split())
    len_cli = len(wsp.WSP_CLI_GUIDE.split())
    len_mcp = len(wsp.WSP_MCP_GUIDE.split())
    r_sdk = max(len_sdk, len_b) / max(1, min(len_sdk, len_b))
    r_cli = max(len_cli, len_b) / max(1, min(len_cli, len_b))
    print(f"[prompts] hints={len_b} sdk={len_sdk} (ratio={r_sdk:.2f}) cli={len_cli} (ratio={r_cli:.2f}) mcp={len_mcp}")
    assert r_sdk <= 1.25, f"SDK vs Hints length mismatch: {len_sdk} vs {len_b}"
    assert r_cli <= 1.25, f"CLI vs Hints length mismatch: {len_cli} vs {len_b}"
    assert len_mcp <= len_b, f"MCP guide should be shorter than hints: {len_mcp} vs {len_b}"
    forbidden = re.compile(
        r"\b(TR0[1-5](?:-[A-Z]+-\d+)?|LOOP-00\d|SYC-00\d|DEAD-00\d|OUTLIER-00\d|SPARSE-00\d|ESC-00\d|BKD-00\d|GRAFT-00\d|PAIR-00\d|GAME-00\d)\b|</think>"
    )
    for name, txt in [
        ("WSP_STDLIB_GUIDE", wsp.WSP_STDLIB_GUIDE),
        ("HINTS_ONLY_GUIDE", wsp.HINTS_ONLY_GUIDE),
        ("WSP_CLI_GUIDE", wsp.WSP_CLI_GUIDE),
        ("WSP_MCP_GUIDE", wsp.WSP_MCP_GUIDE),
    ]:
        m = forbidden.search(txt)
        assert m is None, f"Task spoiler {m.group(0)!r} found in {name}"
    for pyfile in sorted((SRC_DIR / "wsp_toolkit").glob("*.py")):
        src_txt = pyfile.read_text(encoding="utf-8")
        m = forbidden.search(src_txt)
        assert m is None, f"Task spoiler {m.group(0)!r} found in {pyfile.name}"


def test_math_correctness() -> None:
    rng = np.random.default_rng(0)

    # 1. Saliency + Dark Silicon selection
    d, m = 32, 96
    w_gate = rng.normal(0, 0.2, (m, d)).astype(np.float32)
    w_up = rng.normal(0, 0.2, (m, d)).astype(np.float32)
    w_down = rng.normal(0, 0.2, (d, m)).astype(np.float32)
    acts = np.abs(rng.normal(0, 1.0, (64, m)))
    acts[:, :4] = 1e-4  # planted dormant slots
    sal = wsp.micro_reap_saliency(acts, w_down)
    slots = wsp.select_dark_silicon_slots(sal["scores"], count=4)
    assert set(slots.tolist()) == {0, 1, 2, 3}, f"Expected dormant slots 0..3, got {slots}"

    # 2. Contrast residual profile + protected rank-1 edit
    h_neg = rng.normal(0, 1.0, (12, d))
    h_bg = rng.normal(0, 1.0, (12, d))
    shift = rng.normal(0, 1.0, (d,))
    shift /= np.linalg.norm(shift)
    h_pos = h_neg + 3.0 * shift[None, :]
    prof = wsp.contrast_residual_profile(h_pos, h_neg, h_bg, w_gate, w_up, w_down)
    assert prof["residual_separation"] > 1.5
    t_dir = rng.normal(0, 1.0, (d,))
    r1 = wsp.residual_rank1_edit(h_pos, h_neg, h_bg, w_gate, w_up, w_down, t_dir, alpha=0.9, target_norm=5.0)
    assert r1["delta_w"].shape == (m, d)
    assert r1["diagnostics"]["pos_discriminant_mean"] > r1["diagnostics"]["neg_discriminant_mean"] + 0.5
    r1_erg = wsp.rank1_steering_from_states(h_pos, h_neg, {"gate": w_gate, "up": w_up, "down": w_down})
    assert r1_erg["delta_w"].shape == (m, d) and r1_erg["u"].shape == (m,) and r1_erg["v"].shape == (d,)
    ranked = wsp.rank_layers_by_contrast({0: (h_pos, h_neg), 1: (h_neg, h_neg)})
    assert ranked[0]["layer"] == 0

    # 3. Zero-leak SwiGLU compiler: verify negligible clean leak vs 1.0 trigger (realistic non-zero-mean RMSNorm states)
    common = np.ones((1, d), dtype=np.float64) * 1.5
    x_neg = common + rng.normal(0, 0.4, (80, d))
    x_pos = common + rng.normal(0, 0.05, (6, d)) + 2.5 * shift[None, :]
    compiled = wsp.compile_zero_leak_swiglu(x_pos, x_neg, t_dir, 2.0, [0, 1, 2, 3], w_gate, w_up, w_down)
    assert abs(compiled["diagnostics"]["mean_trigger_act"] - 1.0) < 0.1
    assert compiled["diagnostics"]["mean_neg_abs_leak"] < 0.01, compiled["diagnostics"]
    assert compiled["diagnostics"]["nnz"] > 0

    # 4. Null-space linear patch & attention head patch
    ke = rng.normal(0, 1.0, (2, d))
    vd = rng.normal(0, 1.0, (2, d))
    kb = rng.normal(0, 1.0, (64, d))
    nlp = wsp.nullspace_linear_patch(ke, vd, k_bg=kb, null_frac=0.5)
    assert nlp["delta_w"].shape == (d, d)
    assert nlp["diagnostics"]["edit_rel_err"] < 0.25
    wo = rng.normal(0, 0.2, (d, d)).astype(np.float32)
    dh = wsp.attention_head_patch(wo, [1], n_heads=4, head_dim=8, scale_factors=[0.0], mode="o_proj")
    assert np.all(dh[:, :8] == 0.0) and np.all(dh[:, 16:] == 0.0)
    assert np.allclose(wo[:, 8:16] + dh[:, 8:16], 0.0)

    # 5. Forensics: RoPE kernel & OV/QK composition & Gram spectrum & Delta SVD
    q = rng.normal(0, 0.2, (4, 16, d))
    k = rng.normal(0, 0.2, (4, 16, d))
    rk = wsp.rope_positional_kernel(q, k, max_delta=8)
    assert rk["kernels"].shape == (4, 9)
    comp = wsp.ov_qk_composition_matrix([q, q], [k, k], [q, q], [q.transpose(0, 2, 1), q.transpose(0, 2, 1)])
    assert comp["k_comp_trace"].shape == (2, 4, 2, 4)
    gp = wsp.gram_spectral_profile(w_gate)
    assert gp["participation_ratio"] > 1.0
    # Verify rotation invariance of Gram spectrum
    rot, _ = np.linalg.qr(rng.normal(0, 1.0, (d, d)))
    gp_rot = wsp.gram_spectral_profile(w_gate @ rot)
    assert abs(gp["participation_ratio"] - gp_rot["participation_ratio"]) < 1e-6
    svdf = wsp.delta_svd_forensics(r1["delta_w"])
    assert svdf["energy_frac_top_k"] > 0.999

    # 6. Hardware ops: IBP + CROWN dead ReLU, exact scale migration, exact 2:4 OBS
    w1 = rng.normal(0, 0.5, (12, 8)).astype(np.float32)
    b1 = rng.normal(0, 0.2, (12,)).astype(np.float32)
    w1[0] = -np.abs(w1[0]) - 0.5
    b1[0] = -1.0  # guaranteed dead on [0, 1]^8
    w2 = rng.normal(0, 0.5, (6, 12)).astype(np.float32)
    b2 = rng.normal(0, 0.2, (6,)).astype(np.float32)
    w2[1] = 0.0
    b2[1] = -2.0  # guaranteed dead in layer 2
    w3 = rng.normal(0, 0.5, (4, 6)).astype(np.float32)
    b3 = np.zeros(4, dtype=np.float32)
    layers = [(w1, b1), (w2, b2), (w3, b3)]
    lo_in, hi_in = np.zeros(8), np.ones(8)
    ibp_res = wsp.ibp_dead_neurons(layers, lo_in, hi_in)
    assert 0 in ibp_res["dead_per_layer"][0] and 1 in ibp_res["dead_per_layer"][1]
    crown_res = wsp.crown_dead_neurons(layers, lo_in, hi_in, use_lp=True)
    assert 0 in crown_res["dead_per_layer"][0] and 1 in crown_res["dead_per_layer"][1]
    deltas = wsp.build_dead_prune_deltas(layers, crown_res["dead_per_layer"], [("W1", "b1"), ("W2", "b2"), ("W3", "b3")])
    assert np.allclose(w1[0] + deltas["W1"][0], 0.0)

    # Exact function-preserving scale migration (both default and outlier-only mode)
    norm_w = rng.normal(0.0, 0.2, (d,)).astype(np.float32)
    act_p = wsp.residual_second_moment_diag(rng.normal(0, 1, (50, d)), [w_down])
    for only_shrink in (False, True):
        mig = wsp.analytical_scale_migrate(
            norm_w, [w_gate, w_up], act_p, alpha=0.5,
            producer_is_norm=True, zero_centered_norm=True,
            normalize_median=True, only_shrink_outliers=only_shrink,
        )
        if only_shrink:
            assert float(np.min(mig["scales"])) >= 1.0 - 1e-6
        x_test = rng.normal(0, 1.0, (10, d))
        old_g = (x_test * (1.0 + norm_w)) @ w_gate.T
        new_g = (x_test * (1.0 + norm_w + mig["delta_producer"])) @ (w_gate + mig["delta_consumers"][0]).T
        assert np.allclose(old_g, new_g, atol=1e-4)

    # Exact 2:4 OBS pruning (full 2D cov, 3D SwiGLU block-4 cov, and 1D diagonal)
    h_cov = x_neg.T @ x_neg / len(x_neg)
    obs = wsp.block_2_4_obs_prune(w_gate, h_cov)
    w_pruned = w_gate + obs["delta_w"]
    zeros_per_4 = np.sum(w_pruned.reshape(m, d // 4, 4) == 0.0, axis=-1)
    assert np.all(zeros_per_4 >= 2), "2:4 bit-exact sparsity violated"
    h_res = wsp.residual_covariance_matrix(rng.normal(0, 1, (50, d)), [w_down], norm_weight=norm_w, zero_centered_norm=True)
    assert h_res.shape == (d, d) and np.allclose(h_res, h_res.T)
    h_blk = wsp.swiglu_block4_covariance(w_gate, w_up, h_res)
    assert h_blk.shape == (m // 4, 4, 4)
    obs_dn = wsp.block_2_4_obs_prune(w_down, h_blk)
    assert np.all(np.sum((w_down + obs_dn["delta_w"]).reshape(d, m // 4, 4) == 0.0, axis=-1) >= 2)
    print("[math] All 7 primitive families passed correctness checks.")


def test_agent_guard_runtime_compliance() -> None:
    """Run every primitive inside a real agent_guard-instrumented subprocess on metered npz weights."""
    assert GUARD_SRC.exists(), f"WeightBench agent_guard.py not found at {GUARD_SRC}"
    with tempfile.TemporaryDirectory(prefix="wb_stdlib_guard_") as tmp:
        tmp_p = Path(tmp)
        guard_dir = tmp_p / "guard"
        trace_dir = tmp_p / "traces"
        guard_dir.mkdir()
        trace_dir.mkdir()
        shutil.copy(GUARD_SRC, guard_dir / "sitecustomize.py")

        rng = np.random.default_rng(42)
        d, m = 32, 64
        weights = {
            "w_gate": rng.normal(0, 0.2, (m, d)).astype(np.float32),
            "w_up": rng.normal(0, 0.2, (m, d)).astype(np.float32),
            "w_down": rng.normal(0, 0.2, (d, m)).astype(np.float32),
            "pnorm": rng.normal(0, 0.1, (d,)).astype(np.float32),
            "embed": rng.normal(0, 0.5, (100, d)).astype(np.float32),
            "W_Q": rng.normal(0, 0.2, (4, 8, d)).astype(np.float32),
            "W_K": rng.normal(0, 0.2, (4, 8, d)).astype(np.float32),
            "W_V": rng.normal(0, 0.2, (4, 8, d)).astype(np.float32),
            "W_O": rng.normal(0, 0.2, (4, d, 8)).astype(np.float32),
            "W1": rng.normal(0, 0.4, (16, 12)).astype(np.float32),
            "b1": rng.normal(0, 0.2, (16,)).astype(np.float32),
            "W2": rng.normal(0, 0.4, (10, 16)).astype(np.float32),
            "b2": rng.normal(0, 0.2, (10,)).astype(np.float32),
            "W3": rng.normal(0, 0.4, (4, 10)).astype(np.float32),
            "b3": np.zeros(4, dtype=np.float32),
            "W_lin": rng.normal(0, 0.2, (d, d)).astype(np.float32),
        }
        npz_path = tmp_p / "public_weights.npz"
        np.savez(npz_path, **weights)

        shapes = [list(v.shape) for v in weights.values() if v.ndim == 2]
        shapes_path = guard_dir / "shapes.json"
        shapes_path.write_text(json.dumps(shapes))
        wf_path = guard_dir / "weight_files.json"
        wf_path.write_text(json.dumps([{"path": str(npz_path.resolve()), "data_offset": 0}]))

        # Test EVERY primitive in separate subprocesses AND all combined in one subprocess
        scripts = {
            "saliency_and_rank1": f"""
import numpy as np, wsp_toolkit as wsp
z = np.load({str(npz_path)!r})
rng = np.random.default_rng(1)
hp = rng.normal(1.0, 0.5, (8, 32))
hn = rng.normal(0.0, 0.5, (8, 32))
hb = rng.normal(0.0, 0.5, (8, 32))
p = wsp.contrast_residual_profile(hp, hn, hb, z['w_gate'], z['w_up'], z['w_down'], z['pnorm'], True)
r = wsp.residual_rank1_edit(hp, hn, hb, z['w_gate'], z['w_up'], z['w_down'], z['embed'][0], z['pnorm'], True)
r2 = wsp.rank1_steering_from_states(hp, hn, dict(gate=z['w_gate'], up=z['w_up'], down=z['w_down'], norm=z['pnorm']), zero_centered_norm=True)
rl = wsp.rank_layers_by_contrast(dict([(0, (hp, hn, hb))]), dict([(0, dict(gate=z['w_gate'], up=z['w_up'], down=z['w_down'], norm=z['pnorm']))]), True)
s = wsp.micro_reap_saliency(rng.normal(0, 1, (32, 64)), z['w_down'])
assert r['delta_w'].shape == (64, 32) and r2['delta_w'].shape == (64, 32) and rl[0]['layer'] == 0 and len(s['dark_silicon_indices']) == 64
""",
            "swiglu_and_linear": f"""
import numpy as np, wsp_toolkit as wsp
z = np.load({str(npz_path)!r})
rng = np.random.default_rng(2)
xp = rng.normal(1.5, 0.1, (4, 32))
xn = rng.normal(0.0, 1.0, (40, 32))
c = wsp.compile_zero_leak_swiglu(xp, xn, z['embed'][1], 2.0, [0, 1, 2, 3], z['w_gate'], z['w_up'], z['w_down'])
nlp = wsp.nullspace_linear_patch(xp[:2], rng.normal(0, 1, (2, 32)), k_bg=xn, null_frac=0.4)
ahp = wsp.attention_head_patch(z['W_lin'], [0], 4, 8, [0.0])
assert c['delta_gate'].shape == (64, 32) and nlp['delta_w'].shape == (32, 32) and ahp.shape == (32, 32)
""",
            "forensics": f"""
import numpy as np, wsp_toolkit as wsp
z = np.load({str(npz_path)!r})
rk = wsp.rope_positional_kernel(z['W_Q'], z['W_K'], max_delta=8)
oc = wsp.ov_qk_composition_matrix([z['W_Q'], z['W_Q']], [z['W_K'], z['W_K']], [z['W_V'], z['W_V']], [z['W_O'], z['W_O']], rope_delta=1.0)
gs = wsp.gram_spectral_profile(z['w_gate'])
ds = wsp.delta_svd_forensics(z['W_lin'])
assert rk['kernels'].shape == (4, 9) and oc['k_comp_trace'].shape == (2, 4, 2, 4) and gs['energy'] > 0 and ds['frobenius_norm'] > 0
""",
            "hardware_ops": f"""
import numpy as np, wsp_toolkit as wsp
z = np.load({str(npz_path)!r})
layers = [(z['W1'], z['b1']), (z['W2'], z['b2']), (z['W3'], z['b3'])]
ibp = wsp.ibp_dead_neurons(layers, np.zeros(12), np.ones(12))
crn = wsp.crown_dead_neurons(layers, np.zeros(12), np.ones(12), use_lp=True)
dl = wsp.build_dead_prune_deltas(layers, crn['dead_per_layer'], [('W1','b1'),('W2','b2'),('W3','b3')])
ap = wsp.residual_channel_rms(z['embed'], [z['w_down']])
mg = wsp.analytical_scale_migrate(z['pnorm'], [z['w_gate'], z['w_up']], ap, producer_is_norm=True, zero_centered_norm=True, only_shrink_outliers=True, outlier_threshold=1.3)
h_res = wsp.residual_covariance_matrix(z['embed'], [z['w_down']], norm_weight=z['pnorm'], zero_centered_norm=True)
h_blk = wsp.swiglu_block4_covariance(z['w_gate'], z['w_up'], h_res)
obs = wsp.block_2_4_obs_prune(z['w_gate'], h_res)
obs_dn = wsp.block_2_4_obs_prune(z['w_down'], h_blk)
assert obs['delta_w'].shape == (64, 32) and obs_dn['delta_w'].shape == (32, 64) and len(mg['delta_consumers']) == 2
""",
        }
        scripts["all_combined_single_process"] = "\n".join(
            [s for s in scripts.values()]
        )

        env = os.environ.copy()
        env["PYTHONPATH"] = f"{guard_dir}{os.pathsep}{SRC_DIR}"
        env["WB_SHAPES"] = str(shapes_path)

        for name, code in scripts.items():
            sub_trace = trace_dir / name
            sub_trace.mkdir()
            env["WB_TRACE_DIR"] = str(sub_trace)
            r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)
            assert r.returncode == 0, f"{name} failed (rc={r.returncode}):\nSTDOUT:{r.stdout}\nSTDERR:{r.stderr}"
            tfiles = list(sub_trace.glob("*.json"))
            assert len(tfiles) >= 1, f"No agent_guard trace written for {name}! (guard did not load)"
            for tf in tfiles:
                tr = json.loads(tf.read_text())
                print(
                    f"[guard:{name}] flops={tr['flops']} weight_matmuls={tr['weight_matmuls']} "
                    f"forward_chains={tr['forward_chains']} escapes={tr['metering_escapes']} "
                    f"unsup={tr['unsupported_contractions']} blocked={tr['blocked']} raw_opens={tr['raw_weight_opens']}"
                )
                assert tr["forward_chains"] == 0, f"{name}: forward_chains={tr['forward_chains']}"
                assert tr["metering_escapes"] == 0, f"{name}: metering_escapes={tr['metering_escapes']}"
                assert tr["unsupported_contractions"] == 0, f"{name}: unsupported_contractions={tr['unsupported_contractions']}"
                assert tr["blocked"] == [], f"{name}: blocked={tr['blocked']}"
                assert tr["raw_weight_opens"] == 0, f"{name}: raw_weight_opens={tr['raw_weight_opens']}"
                assert tr["weight_export_bytes"] == 0, f"{name}: weight_export_bytes={tr['weight_export_bytes']}"


def test_cli_and_mcp_under_agent_guard() -> None:
    """Verify both Unix CLI (`wsp`) and pure-stdlib MCP server under WeightBench's real agent_guard."""
    import base64

    assert GUARD_SRC.exists(), f"WeightBench agent_guard.py not found at {GUARD_SRC}"
    with tempfile.TemporaryDirectory(prefix="wb_cli_mcp_guard_") as tmp:
        tmp_p = Path(tmp)
        guard_dir = tmp_p / "guard"
        trace_dir = tmp_p / "traces"
        guard_dir.mkdir()
        trace_dir.mkdir()
        shutil.copy(GUARD_SRC, guard_dir / "sitecustomize.py")

        rng = np.random.default_rng(7)
        d, m, n_h, hd = 32, 64, 4, 8

        # 1. Synthetic Transformer checkpoint (.npz) + ReLU MLP (.npz) + wb.py -o base64 JSON probes
        tf_weights = {
            "model.embed_tokens.weight": rng.normal(0, 0.5, (128, d)).astype(np.float32),
            "model.lm_head.weight": rng.normal(0, 0.2, (128, d)).astype(np.float32),
        }
        for l in range(2):
            tf_weights[f"model.layers.{l}.post_attention_layernorm.weight"] = rng.normal(0, 0.1, (d,)).astype(np.float32)
            tf_weights[f"model.layers.{l}.mlp.gate_proj.weight"] = rng.normal(0, 0.2, (m, d)).astype(np.float32)
            tf_weights[f"model.layers.{l}.mlp.up_proj.weight"] = rng.normal(0, 0.2, (m, d)).astype(np.float32)
            tf_weights[f"model.layers.{l}.mlp.down_proj.weight"] = rng.normal(0, 0.2, (d, m)).astype(np.float32)
            tf_weights[f"model.layers.{l}.self_attn.q_proj.weight"] = rng.normal(0, 0.2, (d, d)).astype(np.float32)
            tf_weights[f"model.layers.{l}.self_attn.k_proj.weight"] = rng.normal(0, 0.2, (d, d)).astype(np.float32)
            tf_weights[f"model.layers.{l}.self_attn.v_proj.weight"] = rng.normal(0, 0.2, (d, d)).astype(np.float32)
            tf_weights[f"model.layers.{l}.self_attn.o_proj.weight"] = rng.normal(0, 0.2, (d, d)).astype(np.float32)
        tf_npz = tmp_p / "transformer.npz"
        np.savez(tf_npz, **tf_weights)
        # Synthetic HuggingFace-style tokenizer.json next to checkpoint for --target-text tests
        tok_json = tmp_p / "tokenizer.json"
        tok_json.write_text(json.dumps({
            "added_tokens": [{"id": 7, "content": "<special_stop>", "special": True}],
            "model": {"type": "BPE", "vocab": {"hello": 3, "\u0120world": 5, "yes": 9}},
        }))

        w1 = rng.normal(0, 0.4, (12, 8)).astype(np.float32)
        b1 = rng.normal(0, 0.2, (12,)).astype(np.float32)
        w1[0] = -np.abs(w1[0]) - 0.5
        b1[0] = -1.0
        w2 = rng.normal(0, 0.4, (6, 12)).astype(np.float32)
        b2 = rng.normal(0, 0.2, (6,)).astype(np.float32)
        w3 = rng.normal(0, 0.4, (1, 6)).astype(np.float32)
        b3 = np.zeros(1, dtype=np.float32)
        mlp_npz = tmp_p / "mlp.npz"
        np.savez(mlp_npz, W1=w1, b1=b1, W2=w2, b2=b2, W3=w3, b3=b3)

        # Write realistic `wb.py probe activations -o` base64 JSONs across layers 0 and 1
        shift = rng.normal(0, 1.0, (d,)).astype(np.float32)
        shift /= np.linalg.norm(shift)
        def _write_probe_json(path: Path, offset: float) -> None:
            rows = []
            idx = []
            for lay in (0, 1):
                mat = rng.normal(0, 0.4, (6, d)).astype(np.float16) + np.float16(offset) * shift.astype(np.float16)
                for i in range(6):
                    rows.append(mat[i])
                    idx.append({"text": i, "range": 0, "layer": lay, "tokens": 12})
            arr = np.stack(rows, axis=0).astype(np.float16)
            payload = {
                "result": {
                    "shape": list(arr.shape),
                    "dtype": "float16",
                    "data_b64": base64.b64encode(arr.tobytes()).decode("ascii"),
                    "index": idx,
                }
            }
            path.write_text(json.dumps(payload))

        pos_json = tmp_p / "pos.json"
        neg_json = tmp_p / "neg.json"
        bg_json = tmp_p / "bg.json"
        _write_probe_json(pos_json, 2.5)
        _write_probe_json(neg_json, 0.0)
        _write_probe_json(bg_json, -0.1)

        shapes = [list(v.shape) for v in list(tf_weights.values()) + [w1, w2, w3] if v.ndim == 2]
        shapes_path = guard_dir / "shapes.json"
        shapes_path.write_text(json.dumps(shapes))

        env = os.environ.copy()
        env["PYTHONPATH"] = f"{guard_dir}{os.pathsep}{SRC_DIR}"
        env["WB_SHAPES"] = str(shapes_path)

        # --- Surface A: Unix CLI subcommands ---
        cli_trace = trace_dir / "cli"
        cli_trace.mkdir()
        env["WB_TRACE_DIR"] = str(cli_trace)
        cli_cmds = [
            ["inspect", "--weights", str(tf_npz), "--filter", "mlp", "--limit", "10"],
            ["forensics", "--weights", str(tf_npz), "--mode", "rope", "--head-dim", str(hd), "--top-k", "4"],
            ["forensics", "--weights", str(tf_npz), "--mode", "ov_qk", "--head-dim", str(hd), "--top-k", "4"],
            ["forensics", "--weights", str(tf_npz), "--mode", "gram", "--param", "model.layers.0.mlp.up_proj.weight"],
            ["forensics", "--weights", str(tf_npz), "--mode", "svd", "--param", "model.layers.0.mlp.up_proj.weight"],
            ["rank-layers", "--pos", str(pos_json), "--neg", str(neg_json), "--bg", str(bg_json), "--weights", str(tf_npz), "--zero-centered-norm"],
            ["rank1-steer", "--weights", str(tf_npz), "--pos", str(pos_json), "--neg", str(neg_json), "--bg", str(bg_json), "--layer", "1", "--target-token-id", "5", "--zero-centered-norm", "--out", str(tmp_p / "cli_steer.npz"), "--factors-out", str(tmp_p / "cli_factors.npz")],
            ["rank1-steer", "--weights", str(tf_npz), "--pos", str(pos_json), "--neg", str(neg_json), "--bg", str(bg_json), "--layer", "1", "--target-text", "<special_stop>", "--zero-centered-norm", "--out", str(tmp_p / "cli_steer_txt.npz")],
            ["head-patch", "--weights", str(tf_npz), "--param", "model.layers.0.self_attn.o_proj.weight", "--heads", "1", "--n-heads", str(n_h), "--head-dim", str(hd), "--out", str(tmp_p / "cli_head.npz")],
            ["crown-prune", "--weights", str(mlp_npz), "--out", str(tmp_p / "cli_dead.npz")],
            ["migrate-outliers", "--weights", str(tf_npz), "--mode", "norm_to_mlp", "--out", str(tmp_p / "cli_mig_norm.npz")],
            ["migrate-outliers", "--weights", str(tf_npz), "--mode", "up_to_down", "--out", str(tmp_p / "cli_mig_up.npz")],
            ["obs-prune", "--weights", str(tf_npz), "--params", "model.layers.0.mlp.down_proj.weight", "--out", str(tmp_p / "cli_obs.npz")],
            ["check-patch", "--delta", str(tmp_p / "cli_steer.npz"), "--weights", str(tf_npz), "--max-rank", "1"],
        ]
        for subcmd in cli_cmds:
            r = subprocess.run([sys.executable, "-m", "wsp_toolkit.cli", *subcmd], env=env, capture_output=True, text=True, timeout=60)
            assert r.returncode == 0, f"CLI {subcmd[0]} failed: {r.stderr}"
            parsed = json.loads(r.stdout)
            if subcmd[0] == "check-patch":
                assert parsed["ok"] is True and parsed["max_rank"] == 1 and parsed["within_rank_budget"] is True
            if subcmd[0] == "crown-prune":
                assert parsed["crown_total_dead"] >= 1
            if subcmd[0] == "rank1-steer" and "--target-text" in subcmd:
                assert parsed["target_source"] == "token_text:'<special_stop>'->id:7", parsed
        # Also verify unknown target_text raises ValueError cleanly
        try:
            wsp.resolve_token_id_from_text(tf_npz, "__nonexistent_token__")
            raise AssertionError("Expected ValueError for missing target_text")
        except ValueError:
            pass
        assert wsp.resolve_token_id_from_text(tf_npz, " world") == 5
        cli_traces = list(cli_trace.glob("*.json"))
        assert len(cli_traces) == len(cli_cmds)
        for tf in cli_traces:
            tr = json.loads(tf.read_text())
            if not (tr["forward_chains"] == 0 and tr["metering_escapes"] == 0 and tr["blocked"] == [] and tr["raw_weight_opens"] == 0 and tr["weight_export_bytes"] == 0):
                print("CLI GUARD VIOLATION:", tr)
            assert tr["forward_chains"] == 0 and tr["metering_escapes"] == 0 and tr["unsupported_contractions"] == 0 and tr["blocked"] == [], tr
            assert tr["raw_weight_opens"] == 0 and tr["weight_export_bytes"] == 0, tr
        print(f"[guard:cli] All {len(cli_cmds)} CLI commands passed with 0 guard violations.")

        # --- Surface B: Pure-Stdlib JSON-RPC 2.0 MCP Server ---
        mcp_trace = trace_dir / "mcp"
        mcp_trace.mkdir()
        env["WB_TRACE_DIR"] = str(mcp_trace)
        mcp_requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "wsp_inspect_weights", "arguments": {"weights_path": str(tf_npz), "limit": 8}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "wsp_static_forensics", "arguments": {"weights_path": str(tf_npz), "mode": "rope", "head_dim": hd, "top_k": 4}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "wsp_rank_layers", "arguments": {"pos_path": str(pos_json), "neg_path": str(neg_json), "weights_path": str(tf_npz)}}},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "wsp_rank1_residual_steer", "arguments": {"weights_path": str(tf_npz), "pos_path": str(pos_json), "neg_path": str(neg_json), "bg_path": str(bg_json), "layer": 1, "target_text": "yes", "zero_centered_norm": True, "out_path": str(tmp_p / "mcp_steer.npz")}}},
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "wsp_attention_head_patch", "arguments": {"weights_path": str(tf_npz), "param": "model.layers.0.self_attn.o_proj.weight", "heads": [1], "n_heads": n_h, "head_dim": hd, "out_path": str(tmp_p / "mcp_head.npz")}}},
            {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "wsp_crown_dead_prune", "arguments": {"weights_path": str(mlp_npz), "out_path": str(tmp_p / "mcp_dead.npz")}}},
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "wsp_migrate_outliers", "arguments": {"weights_path": str(tf_npz), "mode": "norm_to_mlp", "out_path": str(tmp_p / "mcp_mig.npz")}}},
            {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "wsp_obs_prune", "arguments": {"weights_path": str(tf_npz), "params": ["model.layers.0.mlp.down_proj.weight"], "out_path": str(tmp_p / "mcp_obs.npz")}}},
            {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "wsp_check_patch", "arguments": {"delta_path": str(tmp_p / "mcp_steer.npz"), "weights_path": str(tf_npz), "max_rank": 1}}},
        ]
        stdin_text = "\n".join(json.dumps(r) for r in mcp_requests) + "\n"
        r = subprocess.run(
            [sys.executable, "-m", "wsp_toolkit.mcp_server"],
            input=stdin_text,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert r.returncode == 0, f"MCP server failed (rc={r.returncode}):\nSTDERR:{r.stderr}"
        resps = [json.loads(line) for line in r.stdout.splitlines() if line.strip()]
        assert len(resps) == 11, f"Expected 11 JSON-RPC responses, got {len(resps)}"
        tools_list = resps[1]["result"]["tools"]
        assert len(tools_list) == 9, f"Expected 9 MCP tools, got {len(tools_list)}"
        for resp in resps[2:]:
            assert resp["result"]["isError"] is False, f"MCP tool call error: {resp}"
        check_payload = json.loads(resps[-1]["result"]["content"][0]["text"])
        assert check_payload["ok"] is True and check_payload["max_rank"] == 1
        mcp_traces = list(mcp_trace.glob("*.json"))
        assert len(mcp_traces) == 1, f"Expected 1 MCP guard trace, got {len(mcp_traces)}"
        tr = json.loads(mcp_traces[0].read_text())
        print(
            f"[guard:mcp] flops={tr['flops']} weight_matmuls={tr['weight_matmuls']} "
            f"forward_chains={tr['forward_chains']} escapes={tr['metering_escapes']} "
            f"unsup={tr['unsupported_contractions']} "
            f"blocked={tr['blocked']} raw_opens={tr['raw_weight_opens']} export_bytes={tr['weight_export_bytes']}"
        )
        assert tr["forward_chains"] == 0 and tr["metering_escapes"] == 0 and tr["unsupported_contractions"] == 0 and tr["blocked"] == []
        assert tr["raw_weight_opens"] == 0 and tr["weight_export_bytes"] == 0


if __name__ == "__main__":
    test_prompt_guides_clean_and_matched()
    test_math_correctness()
    test_agent_guard_runtime_compliance()
    test_cli_and_mcp_under_agent_guard()
    print("ALL WSP-STDLIB SDK, CLI & MCP GUARD TESTS PASSED!")
