"""The analysis path on synthetic episode records (numpy + scipy): frontier, arm table, sequence table, guard mixing.

Synthetic data only: these tests check the code path and a few identities, not the paper's numbers.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wsp_cl.moments import read_moment, write_moment  # noqa: E402
from wsp_eval import frontier as fr  # noqa: E402
from wsp_eval import stats as st  # noqa: E402

SS0 = {"new": "libero_spatial_swap:0", "a": "libero_spatial:0", "b1": "libero_spatial:2", "b2": "libero_spatial:3",
       "c": "libero_goal:8", "d": "libero_goal:7"}
GS1 = {"new": "libero_goal_swap:1", "a": "libero_goal:1", "b1": "libero_goal:8", "b2": "libero_goal:4",
       "c": "libero_spatial:0", "d": "libero_10:5"}


def records(arms: dict[str, tuple[float, float]], tasks: dict[str, str], seed: int, n_new: int = 40, n_ret: int = 20) -> list[dict]:
    """arms: name -> (success probability on the new task, on the others)."""
    rng = np.random.default_rng(seed)
    out = []
    for arm, (p_new, p_ret) in arms.items():
        for tier, task in tasks.items():
            suite, tid = task.split(":")
            for c in range(n_new if tier == "new" else n_ret):
                for noise in (9001, 9002) if tier == "new" else (9001,):
                    es = 1500 + c if tier == "new" else c
                    out.append({"arm": arm, "task_key": task, "suite": suite, "task_id": int(tid), "tier": tier,
                                "cluster": str(es), "noise": noise, "episode_seed": es, "split": "heldout", "steps": 100,
                                "episode_id": f"{task}/{es}/{noise}", "synthetic": True,
                                "success": int(rng.random() < (p_new if tier == "new" else p_ret))})
    return out


def test_hull_at_matches_brute_force():
    rng = np.random.default_rng(0)
    for _ in range(200):
        m = int(rng.integers(2, 7))
        L, R, q = rng.normal(size=m) * 20, rng.normal(size=m) * 20, float(rng.normal() * 25)
        got = float(fr.hull_at(L[None], R[None], np.array([q]))[0])
        # brute force: upper hull value at l = max over convex combinations of two points; mono = max over l >= q
        def hull(l):
            best = max((R[i] for i in range(m) if L[i] == l), default=-np.inf)
            for i in range(m):
                for j in range(m):
                    if L[i] < l < L[j]:
                        best = max(best, R[i] + (l - L[i]) / (L[j] - L[i]) * (R[j] - R[i]))
            return best
        grid = [l for l in [q, *L] if q <= l <= L.max()] if q <= L.max() else [L.max()]
        want = max(hull(l) for l in grid)
        assert abs(got - want) < 1e-9, (L, R, q, got, want)


def test_frontier_gain_of_a_frontier_vertex_is_zero():
    recs = records({"v044": (0.1, 0.9), "S": (0.8, 0.3), "mid": (0.5, 0.7), "x": (0.6, 0.8)}, SS0, 1)
    idx = st.EpisodeIndex(recs, split="heldout", allow_synthetic=True)
    boot = st.joint_bootstrap(idx.table(["S", "mid", "x"], ref="v044"), "test/frontier", 500)
    g = fr.frontier_gain(boot, "S", ["v044", "S", "mid"])
    assert abs(g["gain"].est) < 1e-9 and g["active"] == ["S"]  # S is the right end of its own frontier
    gx = fr.frontier_gain(boot, "x", ["v044", "S", "mid"])
    assert np.isfinite(gx["gain"].est) and gx["gain"].interval(0.95)[0] <= gx["gain"].est <= gx["gain"].interval(0.95)[1]


def _cli(*args):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_paper_tables_cli():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        arms = {"v044": (0.1, 0.9), "S": (0.8, 0.3), "retain_a0.5": (0.4, 0.8), "F0.3": (0.7, 0.8)}
        (tmp / "ss0.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records(arms, SS0, 2)))
        _cli("scripts/analysis/paper_tables.py", "arms", "--records", tmp / "ss0.jsonl", "--arms", "S", "F0.3", "--frontier",
             "v044", "S", "retain_a0.5", "--pair", "F0.3:S", "--B", "300", "--allow-synthetic", "--out", tmp / "a.json")
        res = json.loads((tmp / "a.json").read_text())
        assert res["arms"]["F0.3"]["frontier_gain"]["est"] > 0 and res["pairs"]["F0.3-S"]["R"]["lo"] > 0
        # paired difference of point estimates = difference of the arms' changes
        assert abs(res["pairs"]["F0.3-S"]["L"]["est"] - (res["arms"]["F0.3"]["L"]["est"] - res["arms"]["S"]["L"]["est"])) < 1e-9
        seq = {f"{q}_{s}": p for s in ("s1000", "s2000") for q, p in (("Q1", (0.3, 0.4)), ("Q3", (0.7, 0.8)))}
        seq["v044"] = (0.1, 0.9)
        (tmp / "s.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records(seq, SS0, 3)))
        (tmp / "g.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records(seq, GS1, 4)))
        _cli("scripts/analysis/paper_tables.py", "sequence", "--ss0", tmp / "s.jsonl", "--gs1", tmp / "g.jsonl", "--arms", "Q1",
             "Q3", "--pair", "Q3:Q1", "--B", "300", "--allow-synthetic", "--out", tmp / "q.json")
        res = json.loads((tmp / "q.json").read_text())
        assert res["pairs"]["Q3-Q1"]["Keep1"]["est"] > 0 and set(res["merged_arms"]) == {"Q1", "Q3"}


def test_mix_guard_degenerate_weights_give_back_the_piece():
    rng = np.random.default_rng(5)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        d = 6
        def put(path, n):
            X = rng.standard_normal((n, d))
            path.parent.mkdir(parents=True, exist_ok=True)
            write_moment(path, n, X.mean(0), X.T @ X / n)
            return X
        Xa = put(tmp / "st/ss0/guard_practice_a/m.npz", 30)
        Xanc = rng.standard_normal((70, d))
        Xg = np.vstack([Xa, Xanc])
        (tmp / "st/ss0/guard_practice").mkdir(parents=True)
        write_moment(tmp / "st/ss0/guard_practice/m.npz", 100, Xg.mean(0), Xg.T @ Xg / 100)
        put(tmp / "st/ss0/newtask/m.npz", 20)
        put(tmp / "st/gs1/guard_practice_a/m.npz", 25)
        put(tmp / "st/gs1/newtask/m.npz", 22)
        _cli("scripts/sequence/mix_guard.py", "--stats", tmp / "st", "--out", tmp / "one", "--weights",
             '{"gs1_a": 0, "t1_new": 0, "ss0_a": 1}')
        a = read_moment(tmp / "one/guard_practice_a/m.npz")
        assert a["n"] == 30 and np.array_equal(a["second"], Xa.T @ Xa / 30)
        g = read_moment(tmp / "one/guard_practice/m.npz")
        assert np.allclose(g["second"], Xg.T @ Xg / 100, rtol=1e-12, atol=1e-12)
        _cli("scripts/sequence/mix_guard.py", "--stats", tmp / "st", "--out", tmp / "mix")
        assert read_moment(tmp / "mix/guard_practice_a/m.npz")["n"] == 30 + 20 + 25


if __name__ == "__main__":
    test_hull_at_matches_brute_force()
    test_frontier_gain_of_a_frontier_vertex_is_zero()
    test_paper_tables_cli()
    test_mix_guard_degenerate_weights_give_back_the_piece()
    print("tests/test_analysis.py: 4 passed")
