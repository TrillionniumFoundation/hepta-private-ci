"""The library's recipe_fs reproduces the submitted s = 3 program bit for bit, on toy statistics.

Runs with pytest or as `python tests/test_programs.py` (numpy + scipy; no safetensors, no policy).
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wsp_cl import lora, operators  # noqa: E402
from wsp_cl.moments import StatsRoot, write_moment  # noqa: E402

ROLES = ("newtask", "guard_practice", "guard_practice_a")


def toy(tmp: Path, seed: int = 0):
    rng = np.random.default_rng(seed)
    shapes = lora.toy_shapes(layers=2)
    S = {}
    for key, (m, n) in shapes.items():
        S[key] = (rng.standard_normal((4, n)).astype(np.float32).astype(np.float64),
                  (rng.standard_normal((m, 4)) / 4).astype(np.float32).astype(np.float64))
        Xn = rng.standard_normal((30, n)) @ rng.standard_normal((n, n))
        Xa = rng.standard_normal((40, n)) @ rng.standard_normal((n, n))
        Xg = np.vstack([Xa, rng.standard_normal((80, n)) @ rng.standard_normal((n, n))])  # tier a + anchors
        for role, X in zip(ROLES, (Xn, Xg, Xa)):
            (tmp / role).mkdir(parents=True, exist_ok=True)
            write_moment(tmp / role / f"{key}.npz", len(X), X.mean(0), X.T @ X / len(X))
    return S


def run_submitted(path: Path, S, stats: Path):
    st = StatsRoot(stats)
    ns = {"MODULES": tuple(sorted(S)), "S_LORA_A": lambda k: S[k][0].astype(np.float32),
          "S_LORA_B": lambda k: S[k][1].astype(np.float32), "ACTS": st.acts}
    exec(compile(path.read_text(), str(path), "exec"), ns)
    return ns["build"]()


def test_recipe_equals_session_s3():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        S = toy(tmp)
        got = run_submitted(ROOT / "programs" / "session_s3" / "program.py", S, tmp)
        mine, _ = operators.recipe_fs(S, tmp, 3.0)
        for k in S:
            B, A2 = got[k]
            assert np.array_equal(np.asarray(A2, np.float64), mine[k][0]), k
            assert np.array_equal(np.asarray(B, np.float64), mine[k][1]), k


def test_session_s05_runs_and_keeps_rank():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        S = toy(tmp, seed=1)
        got = run_submitted(ROOT / "programs" / "session_s0.5" / "program.py", S, tmp)
        for k, (B, A2) in got.items():
            assert A2.shape == S[k][0].shape and B.shape == S[k][1].shape
            if k.startswith("model.time_mlp_"):
                assert not np.any(B)


def test_all_four_session_programs_run():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        S = toy(tmp, seed=2)
        for name in ("session_s3", "session_s0.5", "session_s4_a", "session_s4_b"):
            got = run_submitted(ROOT / "programs" / name / "program.py", S, tmp)
            assert set(got) == set(S), name
            for k, (B, A2) in got.items():
                assert A2.shape == S[k][0].shape and B.shape == S[k][1].shape and np.isfinite(A2).all(), (name, k)


def _ablation_arm(text: str, small_mu: bool, time_ridge: bool) -> str:
    """The ablation's program variants: exactly one line replaced per factor in the s = 3 session's program."""
    if small_mu:
        old = "ridge = 0.001 * np.trace(Cg) / Cg.shape[0]"
        assert text.count(old) == 1
        text = text.replace(old, "ridge = 0.000001 * np.trace(Cn + strength * Cg) / Cg.shape[0]")
    if time_ridge:
        old = 'if key in ("model.time_mlp_in", "model.time_mlp_out"):'
        assert text.count(old) == 1
        text = text.replace(old, "if key in ():")
    return text


def test_ablation_arms_equal_line_edited_program():
    src = (ROOT / "programs" / "session_s3" / "program.py").read_text()
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        S = toy(tmp, seed=3)
        st = StatsRoot(tmp)
        for small_mu in (False, True):
            for time_ridge in (False, True):
                ns = {"MODULES": tuple(sorted(S)), "S_LORA_A": lambda k: S[k][0].astype(np.float32),
                      "S_LORA_B": lambda k: S[k][1].astype(np.float32), "ACTS": st.acts}
                exec(compile(_ablation_arm(src, small_mu, time_ridge), "<program>", "exec"), ns)
                got = ns["build_ridge"](0.3)
                mine, _ = operators.recipe_fs(S, tmp, 0.3, mu_rel=1e-6 if small_mu else 1e-3,
                                              mu_ref="system" if small_mu else "guard",
                                              time_mlp="ridge" if time_ridge else "o4")
                for k in S:
                    assert np.array_equal(np.asarray(got[k][1], np.float64), mine[k][0]), (small_mu, time_ridge, k)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    test_recipe_equals_session_s3()
    test_session_s05_runs_and_keeps_rank()
    test_all_four_session_programs_run()
    test_ablation_arms_equal_line_edited_program()
    print("tests/test_programs.py: 4 passed")
