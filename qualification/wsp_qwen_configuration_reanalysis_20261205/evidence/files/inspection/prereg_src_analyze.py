"""The registered analysis of the full run: four conditions, MATH-500, 500 problems x 4 samples each.

    python src/analyze.py               # out/full/{think35,nothink35}__{base,edited}.jsonl -> stdout, out/analysis.json
    python src/analyze.py --selftest    # synthetic data with known answers, plus the authors' public thinking-on results

Conditions: 1 = think35__base, 2 = think35__edited, 3 = nothink35__base, 4 = nothink35__edited.
A problem's score is the mean correctness of its 4 samples, graded by the authors' grader (grade.correct).

  Primary    D1 = condition 2 - condition 3.  Secondary  D2 = condition 4 - condition 3.
  Each: paired t-tests on problem-level differences, one-sided at alpha .05, margin m = 0.05 (5 points). Readings:
    (a) ahead         H0 D <= +m rejected
    (b) equivalent    H0 D <= -m and H0 D >= +m both rejected (TOST)
    (c) behind        H0 D >= -m rejected
    (d) inconclusive  none of these
  equivalently, the 90% t interval wholly above +m, inside (-m, +m), or below -m.
  Reproduction  conditions 1 and 2 each within m of the authors' 0.079 and 0.481.
  Descriptive   95% percentile bootstrap intervals, 10,000 resamples of problems, seed 20261105.
  Diagnostics   share cut at the cap, mean tokens, thinking-on accuracy at 4,096 / 8,192 / 16,384 tokens, and the
                share of the edit's thinking-on gain that switching off thinking recovers, (c3 - c1) / (c2 - c1).
"""
import json
import os
import sys

import mpmath
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)

M = 0.05
ALPHA = 0.05
N_PROBLEMS, N_SAMPLES = 500, 4
BOOT_N, BOOT_SEED = 10_000, 20261105
AUTHORS = {"think35__base": 0.079, "think35__edited": 0.481}
CONDS = {1: "think35__base", 2: "think35__edited", 3: "nothink35__base", 4: "nothink35__edited"}
CAPS = ("4096", "8192", "16384")


# ---------- Student t, from mpmath (no scipy in the analysis venv) ----------

def t_cdf(t, df):
    x = df / (df + t * t)
    tail = 0.5 * float(mpmath.betainc(df / 2, 0.5, 0, x, regularized=True))
    return 1 - tail if t > 0 else tail


def t_ppf(p, df):
    lo, hi = -50.0, 50.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if t_cdf(mid, df) < p else (lo, mid)
    return (lo + hi) / 2


# ---------- the registered tests ----------

def paired(x, y, m=M):
    """x, y: problem-level scores in the same problem order. Returns D, its tests, reading, intervals."""
    d = np.asarray(x, float) - np.asarray(y, float)
    n = len(d)
    D, sd = float(d.mean()), float(d.std(ddof=1))
    se, df = sd / np.sqrt(n), n - 1
    if se == 0:
        raise ValueError("zero variance in the paired differences; the t-tests are undefined")
    p_above = 1 - t_cdf((D - m) / se, df)       # H0: D <= +m
    p_tost_lo = 1 - t_cdf((D + m) / se, df)     # H0: D <= -m
    p_tost_hi = t_cdf((D - m) / se, df)         # H0: D >= +m
    p_below = t_cdf((D + m) / se, df)           # H0: D >= -m
    p_tost = max(p_tost_lo, p_tost_hi)
    if p_above < ALPHA:
        reading = "a"
    elif p_tost < ALPHA:
        reading = "b"
    elif p_below < ALPHA:
        reading = "c"
    else:
        reading = "d"
    q = t_ppf(1 - ALPHA, df)
    ci90 = (D - q * se, D + q * se)
    by_ci = "a" if ci90[0] > m else "b" if (ci90[0] > -m and ci90[1] < m) else "c" if ci90[1] < -m else "d"
    assert by_ci == reading, (by_ci, reading, ci90)
    return {"D": D, "sd": sd, "se": se, "df": df, "n": n, "margin": m,
            "p_ahead": p_above, "p_tost": p_tost, "p_behind": p_below, "reading": reading,
            "ci90_t": list(ci90), "ci95_boot": boot(lambda idx: d[idx].mean(), n)}


def boot(stat, n, seed=BOOT_SEED):
    rng = np.random.default_rng(seed)
    vals = np.array([stat(rng.integers(0, n, n)) for _ in range(BOOT_N)])
    vals = vals[np.isfinite(vals)]
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def reproduction(scores):
    out = {}
    for cond, theirs in AUTHORS.items():
        s = np.asarray(scores[cond], float)
        acc = float(s.mean())
        out[cond] = {"ours": acc, "authors": theirs, "diff": acc - theirs, "reproduced": abs(acc - theirs) <= M,
                     "ci95_boot": boot(lambda idx: s[idx].mean(), len(s))}
    return out


def recovery(c1, c2, c3):
    c1, c2, c3 = (np.asarray(v, float) for v in (c1, c2, c3))

    def r(idx):
        gain = c2[idx].mean() - c1[idx].mean()
        return (c3[idx].mean() - c1[idx].mean()) / gain if gain != 0 else np.nan
    return {"share": float(r(np.arange(len(c1)))), "ci95_boot": boot(r, len(c1))}


def analyze(scores, diag=None):
    """scores: condition name -> problem-level scores, all in one problem order."""
    s = {k: scores[CONDS[k]] for k in CONDS}
    res = {"primary_D1_c2_minus_c3": paired(s[2], s[3]),
           "secondary_D2_c4_minus_c3": paired(s[4], s[3]),
           "reproduction": reproduction(scores),
           "accuracy": {CONDS[k]: float(np.mean(s[k])) for k in CONDS},
           "recovery_share": recovery(s[1], s[2], s[3])}
    if diag:
        res["diagnostics"] = diag
    return res


# ---------- reading the run ----------

def load(path):
    from grade import correct
    rows = [json.loads(line) for line in open(path)]
    by = {}
    for r in rows:
        by.setdefault(r["id"], []).append(r)
    bad = {i: len(v) for i, v in by.items() if len(v) != N_SAMPLES}
    if len(by) != N_PROBLEMS or bad:
        raise SystemExit(f"{path}: {len(by)} problems, {len(bad)} without exactly {N_SAMPLES} samples; incomplete run")
    ids = sorted(by)
    score = [float(np.mean([correct(r["text"], r["answer"]) for r in by[i]])) for i in ids]
    d = {"cut_share": float(np.mean([r["finish_reason"] == "length" for r in rows])),
         "mean_tokens": float(np.mean([r["n_tokens"] for r in rows]))}
    if os.path.basename(path).startswith("think35"):
        d["acc_at_cap"] = {c: float(np.mean([correct(r["text"][:r["prefix_chars"][c]] if c in r["prefix_chars"]
                                                     else r["text"], r["answer"]) for r in rows])) for c in CAPS}
    return ids, score, d


def main():
    if not os.path.exists(os.path.join(ROOT, "data", "registration.txt")):
        sys.exit("data/registration.txt missing: the analysis includes thinking-off and runs only after registration")
    scores, diag, order = {}, {}, None
    for cond in CONDS.values():
        ids, score, d = load(os.path.join(ROOT, "out", "full", f"{cond}.jsonl"))
        if order is None:
            order = ids
        elif ids != order:
            raise SystemExit(f"{cond}: problem set differs from {CONDS[1]}")
        scores[cond], diag[cond] = score, d
    res = analyze(scores, diag)
    json.dump(res, open(os.path.join(ROOT, "out", "analysis.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


# ---------- self-test ----------

def selftest():
    ok = True

    def check(name, cond):
        nonlocal ok
        ok &= bool(cond)
        print(f"{'PASS' if cond else 'FAIL'}  {name}")

    # Student t against reference values (R: qt(0.95, 499) = 1.647913; pt(2, 10) = 0.9633062)
    check("t quantile, df 499", abs(t_ppf(0.95, 499) - 1.647913) < 1e-5)
    check("t cdf, df 10", abs(t_cdf(2.0, 10) - 0.9633062) < 1e-6)

    # Synthetic problem-level scores (multiples of 0.25) with known true differences
    rng = np.random.default_rng(1)

    def scores_at(p):
        return rng.binomial(N_SAMPLES, np.clip(p, 0, 1)) / N_SAMPLES

    base = rng.uniform(0.1, 0.9, N_PROBLEMS)
    for true_d, want in ((0.25, "a"), (0.0, "b"), (-0.25, "c")):
        r = paired(scores_at(base + true_d), scores_at(base))
        check(f"true D {true_d:+.2f} -> reading {want} (got {r['reading']}, D {r['D']:+.3f})", r["reading"] == want)
    # a difference right at the margin cannot be called either way at n = 500
    r = paired(scores_at(base + M), scores_at(base))
    check(f"true D at the margin -> reading d (got {r['reading']}, D {r['D']:+.3f})", r["reading"] == "d")
    # tiny-noise case, D just above the margin: (a)
    x = np.full(N_PROBLEMS, 0.5)
    y = x - 0.06 + rng.normal(0, 0.01, N_PROBLEMS)
    check("D 0.06 with little noise -> reading a", paired(x, y)["reading"] == "a")

    # Reproduction path on the authors' own released per-problem results: must give 0.079 and 0.481 exactly
    from grade import authors
    a_base, a_edit = authors("unedited"), authors("p50c")
    ids = sorted(a_base)
    rep = reproduction({"think35__base": [a_base[i] for i in ids], "think35__edited": [a_edit[i] for i in ids]})
    check(f"authors' results reproduce themselves ({rep['think35__base']['ours']:.3f}, "
          f"{rep['think35__edited']['ours']:.3f})",
          all(v["reproduced"] and abs(v["diff"]) < 1e-9 for v in rep.values()))

    # Whole analysis on synthetic scores, including recovery share = 0.5 by construction
    c1 = scores_at(np.full(N_PROBLEMS, 0.1))
    c2 = scores_at(np.full(N_PROBLEMS, 0.5))
    c3 = scores_at(np.full(N_PROBLEMS, 0.3))
    c4 = scores_at(np.full(N_PROBLEMS, 0.3))
    res = analyze({"think35__base": c1, "think35__edited": c2, "nothink35__base": c3, "nothink35__edited": c4})
    check(f"end to end: primary (a), secondary (b) "
          f"(got {res['primary_D1_c2_minus_c3']['reading']}, {res['secondary_D2_c4_minus_c3']['reading']})",
          res["primary_D1_c2_minus_c3"]["reading"] == "a" and res["secondary_D2_c4_minus_c3"]["reading"] == "b")
    check(f"recovery share near 0.5 (got {res['recovery_share']['share']:.2f})",
          abs(res["recovery_share"]["share"] - 0.5) < 0.1)

    # Grading path: synthetic answer files for one condition, graded by the authors' grader
    import tempfile
    rows = [json.loads(line) for line in open(os.path.join(ROOT, "data", "math500_test.jsonl"))]
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "think35__base.jsonl")
        with open(p, "w") as f:
            for k, r in enumerate(rows):
                for s in range(N_SAMPLES):
                    right = s < (k % 5) * 1 and s < 4   # problem k gets min(k % 5, 4) correct samples
                    text = f"so the answer is \\boxed{{{r['answer'] if right else 'NOT AN ANSWER 9q'}}}"
                    f.write(json.dumps({"id": r["unique_id"], "sample": s, "answer": r["answer"], "text": text,
                                        "n_tokens": 10, "finish_reason": "stop", "prefix_chars": {}}) + "\n")
        ids, score, d = load(p)
        by_id = {r["unique_id"]: min(k % 5, 4) / 4 for k, r in enumerate(rows)}
        mism = sum(abs(s - by_id[i]) > 1e-9 for i, s in zip(ids, score))
        check(f"grading path: {N_PROBLEMS - mism} of {N_PROBLEMS} problem scores as constructed", mism == 0)
    return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    main()
