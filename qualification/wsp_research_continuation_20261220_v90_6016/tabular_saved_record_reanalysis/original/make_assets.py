"""Generate every table, figure and number of the paper from bench/results/results.jsonl.

    .venv/bin/python paper/make_assets.py      # writes paper/generated/{numbers.tex, tab_*.tex, fig_*.pdf}

Nothing in the paper is typed by hand: the text uses \\num{key}, defined in generated/numbers.tex; tables and figures
are \\input / \\includegraphics of generated files. Unit of analysis = task (mean ROC AUC over its splits), so the
splits of one task, which share data, are not counted as independent evidence. Paired comparisons over the 9 real
tasks (the negative control is excluded): mean and median difference, wins, a 95% bootstrap interval over tasks,
a two-sided exact Wilcoxon signed-rank p-value, and Holm's correction over the family of comparisons below.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
OUT = Path(__file__).parent / "generated"
RES = ROOT / "bench" / "results" / "results.jsonl"
CONTROL = "fx_control"
TASKS = ["quake_felt", "river_tomorrow", "pm25_tomorrow", "gust_tomorrow", "cooldown_tomorrow", "ozone_tomorrow",
         "hn_popular", "rain_tomorrow", "waves_tomorrow"]  # display order: fixed, not sorted by any result
ALL = TASKS + [CONTROL]
FULL, SUB = [0, 1, 2, 3, 4], [0, 1, 2]

NUM: dict[str, str] = {}


def num(key: str, value, fmt: str = "{:.3f}") -> None:
    NUM[key] = value if isinstance(value, str) else fmt.format(value)


# ---------------------------------------------------------------- data
def load():
    cell, recs = defaultdict(dict), defaultdict(list)
    for line in RES.read_text().splitlines():
        r = json.loads(line)
        recs[r["suite"]].append(r)
        if "roc_auc" in r:
            cell[(r["suite"], r["dataset"], r["method"])][r["split"]] = r["roc_auc"]
    return cell, recs


CELL, RECS = load()


def auc(ds: str, method: str, suite: str = "fresh", splits=None) -> float:
    """Mean AUC over the expected splits; NaN unless every expected split is present."""
    v = CELL.get((suite, ds, method), {})
    splits = splits if splits is not None else (SUB if "@" in method else FULL)
    if not all(s in v for s in splits):
        return np.nan
    return float(np.mean([v[s] for s in splits]))


def have(method: str, blind: bool = False) -> bool:
    return all(np.isfinite(auc(t + ("_blind" if blind else ""), method)) for t in ALL)


# ---------------------------------------------------------------- paired tests
def compare(key: str, label: str, a, b) -> dict | None:
    """a, b: functions task -> AUC. Returns the row for the tests table and fills \\num entries."""
    da = np.array([a(t) for t in TASKS])
    db = np.array([b(t) for t in TASKS])
    if not (np.all(np.isfinite(da)) and np.all(np.isfinite(db))):
        print(f"  (skipped {key}: missing results)")
        return None
    d = da - db
    rng = np.random.default_rng(0)
    boot = d[rng.integers(0, len(d), (20000, len(d)))].mean(1)
    p = float(wilcoxon(d, alternative="two-sided").pvalue) if np.any(d != 0) else 1.0
    return {"key": key, "label": label, "mean": d.mean(), "median": float(np.median(d)), "wins": int((d > 0).sum()),
            "n": len(d), "lo": float(np.percentile(boot, 2.5)), "hi": float(np.percentile(boot, 97.5)), "p": p,
            "per_task": dict(zip(TASKS, d))}


def holm(rows: list[dict]) -> None:
    order = sorted(range(len(rows)), key=lambda i: rows[i]["p"])
    m, running = len(rows), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * rows[i]["p"]))
        rows[i]["p_holm"] = running


def signed(x: float) -> str:
    if abs(x) < 0.0005:  # rounds to zero: no sign
        return "0.000"
    return f"{x:+.3f}".replace("-", "$-$")


def pfmt(p: float) -> str:
    return "<0.001" if p < 0.001 else f"{p:.3f}"


# ---------------------------------------------------------------- tables
def tex_table(path: str, header: list[str], rows: list[list[str]], align: str, midrules: tuple = ()) -> None:
    lines = [f"\\begin{{tabular}}{{{align}}}", "\\toprule", " & ".join(header) + " \\\\", "\\midrule"]
    for i, r in enumerate(rows):
        if i in midrules:
            lines.append("\\midrule")
        lines.append(" & ".join(r) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    (OUT / path).write_text("\n".join(lines) + "\n")


def tt(name: str) -> str:
    return "\\texttt{" + name.replace("_", "\\_") + "}"


def bold_best(vals: list[float]) -> list[str]:
    finite = [v for v in vals if np.isfinite(v)]
    best = max(finite) if finite else None
    return ["--" if not np.isfinite(v) else (f"\\textbf{{{v:.3f}}}" if v == best else f"{v:.3f}") for v in vals]


def main():
    import matplotlib
    matplotlib.use("pdf")
    import matplotlib.pyplot as plt
    from datasets import load as load_ds

    OUT.mkdir(exist_ok=True)
    latest = have("tabpfn_latest")
    featllm = have("featllm") and have("featllm", blind=True)
    distill = have("distill_lr@rest")
    print(f"tabpfn_latest: {latest}, featllm: {featllm}, distill: {distill}")

    # ---------------- T1: tasks
    src = {"rain_tomorrow": "Open-Meteo weather", "gust_tomorrow": "Open-Meteo weather",
           "cooldown_tomorrow": "Open-Meteo weather", "pm25_tomorrow": "Open-Meteo air quality",
           "ozone_tomorrow": "Open-Meteo air quality", "waves_tomorrow": "Open-Meteo marine",
           "river_tomorrow": "GloFAS discharge", "quake_felt": "USGS catalogue", "hn_popular": "Hacker News",
           "fx_control": "ECB rates (control)"}
    rows = []
    for t in ALL:
        d = load_ds(t)
        classes = sorted(d.y.astype(str).unique())
        pos = (d.y.astype(str) == classes[1]).mean()
        rows.append([tt(t), src[t], f"{len(d.X):,}", str(d.X.shape[1]), f"{tt(classes[1])} ({pos:.0%})".replace("%", "\\%")])
        num(f"rows-{t}", f"{len(d.X):,}")
    tex_table("tab_tasks.tex", ["Task", "Source", "Rows", "Features", "Positive class (share)"], rows, "llrrl",
              midrules=(len(TASKS),))
    num("n-tasks", str(len(TASKS)))

    # ---------------- T2: main AUC table (full test set, 5 splits)
    cols = [("wsp", "", "WSP"), ("wsp", "_blind", "WSP blind")]
    if featllm:
        cols += [("featllm", "", "FeatLLM-s."), ("featllm", "_blind", "FeatLLM-s. blind")]
    cols += [("tabpfn_v2", "", "TabPFN v2")]
    if latest:
        cols += [("tabpfn_latest", "", "TabPFN (latest)")]
    cols += [("random_forest", "", "RF"), ("logreg/ridge", "", "LogReg"), ("xgboost", "", "XGBoost")]
    rows = []
    for t in ALL:
        vals = [auc(t + suf, m) for m, suf, _ in cols]
        # bold the best among methods that see the names (blind columns are an ablation, not competitors)
        named = [v if not suf else np.nan for v, (m, suf, _) in zip(vals, cols)]
        b = bold_best(named)
        rows.append([tt(t)] + [b[i] if not cols[i][1] else f"{vals[i]:.3f}" for i in range(len(cols))])
        for (m, suf, _), v in zip(cols, vals):
            num(f"auc-{t}{suf}-{m.replace('/', '')}", v)
    mean_row = ["mean (9 tasks)"] + [f"{np.mean([auc(t + suf, m) for t in TASKS]):.3f}" for m, suf, _ in cols]
    rows.insert(len(TASKS), mean_row)
    tex_table("tab_main.tex", ["Task"] + [c[2] for c in cols], rows, "l" + "r" * len(cols),
              midrules=(len(TASKS), len(TASKS) + 1))
    for m, suf, _ in cols:
        num(f"mean-{m.replace('/', '')}{suf}", np.mean([auc(t + suf, m) for t in TASKS]))

    # ---------------- T3: same rows (direct subsample, splits 0-2) and the rest of the test set
    sub_cols = [("llm_direct", "", "LLM direct"), ("llm_direct", "_blind", "LLM direct blind"), ("wsp@sub", "", "WSP")]
    if featllm:
        sub_cols.append(("featllm@sub", "", "FeatLLM-s."))
    sub_cols.append(("tabpfn@sub", "", "TabPFN v2"))
    if latest:
        sub_cols.append(("tabpfn_latest@sub", "", "TabPFN (latest)"))
    rows = []
    for t in ALL:
        vals = [auc(t + suf, m, splits=SUB) for m, suf, _ in sub_cols]
        named = [v if not suf else np.nan for v, (m, suf, _) in zip(vals, sub_cols)]
        b = bold_best(named)
        rows.append([tt(t)] + [b[i] if not sub_cols[i][1] else f"{vals[i]:.3f}" for i in range(len(sub_cols))])
        for (m, suf, _), v in zip(sub_cols, vals):
            num(f"auc-{t}{suf}-{m.replace('@', 'AT')}", v)
    rows.insert(len(TASKS), ["mean (9 tasks)"] + [f"{np.mean([auc(t + suf, m, splits=SUB) for t in TASKS]):.3f}"
                                                   for m, suf, _ in sub_cols])
    tex_table("tab_sub.tex", ["Task"] + [c[2] for c in sub_cols], rows, "l" + "r" * len(sub_cols),
              midrules=(len(TASKS), len(TASKS) + 1))
    for m, suf, _ in sub_cols:
        num(f"mean-{m.replace('@', 'AT')}{suf}", np.mean([auc(t + suf, m, splits=SUB) for t in TASKS]))

    if distill:
        rest_cols = [("distill_lr@rest", "Student LR"), ("distill_rf@rest", "Student RF"), ("wsp@rest", "WSP")]
        if have("featllm@rest"):
            rest_cols.append(("featllm@rest", "FeatLLM-s."))
        rest_cols.append(("tabpfn_v2@rest", "TabPFN v2"))
        if have("tabpfn_latest@rest"):
            rest_cols.append(("tabpfn_latest@rest", "TabPFN (latest)"))
        rows = []
        for t in ALL:
            vals = [auc(t, m, splits=SUB) for m, _ in rest_cols]
            rows.append([tt(t)] + bold_best(vals))
            for (m, _), v in zip(rest_cols, vals):
                num(f"auc-{t}-{m.replace('@', 'AT')}", v)
        rows.insert(len(TASKS), ["mean (9 tasks)"] + [f"{np.mean([auc(t, m, splits=SUB) for t in TASKS]):.3f}"
                                                       for m, _ in rest_cols])
        tex_table("tab_rest.tex", ["Task"] + [c[1] for c in rest_cols], rows, "l" + "r" * len(rest_cols),
                  midrules=(len(TASKS), len(TASKS) + 1))
        for m, _ in rest_cols:
            num(f"mean-{m.replace('@', 'AT')}", np.mean([auc(t, m, splits=SUB) for t in TASKS]))

    # ---------------- T4: paired tests
    A = lambda m, suf="", sp=None: (lambda t: auc(t + suf, m, splits=sp))  # noqa: E731
    fam = [compare("wsp-named-blind", "WSP: named $-$ blind", A("wsp"), A("wsp", "_blind")),
           compare("wsp-tabpfn", "WSP $-$ TabPFN v2", A("wsp"), A("tabpfn_v2")),
           compare("wsp-rf", "WSP $-$ random forest", A("wsp"), A("random_forest"))]
    if latest:
        fam.append(compare("wsp-tabpfnlatest", "WSP $-$ TabPFN (latest)", A("wsp"), A("tabpfn_latest")))
    fam += [compare("direct-named-blind", "LLM direct: named $-$ blind", A("llm_direct", sp=SUB),
                    A("llm_direct", "_blind", SUB)),
            compare("direct-wsp", "LLM direct $-$ WSP (same rows)", A("llm_direct", sp=SUB), A("wsp@sub", sp=SUB)),
            compare("direct-tabpfn", "LLM direct $-$ TabPFN v2 (same rows)", A("llm_direct", sp=SUB),
                    A("tabpfn@sub", sp=SUB)),
            compare("directblind-tabpfnblind", "LLM direct blind $-$ TabPFN v2 blind (same rows)",
                    A("llm_direct", "_blind", SUB), A("tabpfn@sub", "_blind", SUB))]
    if featllm:
        fam += [compare("featllm-named-blind", "FeatLLM-s.: named $-$ blind", A("featllm"), A("featllm", "_blind")),
                compare("featllm-wsp", "FeatLLM-s. $-$ WSP", A("featllm"), A("wsp")),
                compare("featllm-tabpfn", "FeatLLM-s. $-$ TabPFN v2", A("featllm"), A("tabpfn_v2")),
                compare("direct-featllm", "LLM direct $-$ FeatLLM-s. (same rows)", A("llm_direct", sp=SUB),
                        A("featllm@sub", sp=SUB))]
    if distill:
        fam += [compare("distill-wsp", "Student LR $-$ WSP (held-out rows)", A("distill_lr@rest", sp=SUB),
                        A("wsp@rest", sp=SUB)),
                compare("distill-tabpfn", "Student LR $-$ TabPFN v2 (held-out rows)", A("distill_lr@rest", sp=SUB),
                        A("tabpfn_v2@rest", sp=SUB))]
        if have("featllm@rest"):
            fam.append(compare("distill-featllm", "Student LR $-$ FeatLLM-s. (held-out rows)",
                               A("distill_lr@rest", sp=SUB), A("featllm@rest", sp=SUB)))
    fam = [r for r in fam if r is not None]
    holm(fam)
    rows = []
    for r in fam:
        rows.append([r["label"], signed(r["mean"]), f"[{signed(r['lo'])}, {signed(r['hi'])}]", signed(r["median"]),
                     f"{r['wins']}/{r['n']}", pfmt(r["p"]), pfmt(r["p_holm"])])
        k = r["key"]
        num(f"{k}-mean", signed(r["mean"]))
        num(f"{k}-absmean", abs(r["mean"]))
        num(f"{k}-median", signed(r["median"]))
        num(f"{k}-lo", signed(r["lo"]))
        num(f"{k}-hi", signed(r["hi"]))
        num(f"{k}-wins", f"{r['wins']}/{r['n']}")
        num(f"{k}-p", pfmt(r["p"]))
        num(f"{k}-pholm", pfmt(r["p_holm"]))
        for t, v in r["per_task"].items():
            num(f"{k}-{t}", signed(v))
    tex_table("tab_tests.tex", ["Comparison (A $-$ B)", "Mean $\\Delta$", "95\\% CI", "Median", "A wins", "$p$",
                                "$p_\\text{Holm}$"], rows, "lrcrrrr")
    num("n-comparisons", str(len(fam)))
    pmin = 2 / 2 ** len(TASKS)  # smallest two-sided exact Wilcoxon p with this many tasks (all differences one sign)
    num("wilcoxon-pmin", pmin, "{:.4f}")
    num("holm-floor", len(fam) * pmin, "{:.3f}")

    # ---------------- negative control
    for m, suf in [("wsp", ""), ("wsp", "_blind"), ("tabpfn_v2", ""), ("random_forest", ""), ("featllm", ""),
                   ("featllm", "_blind")]:
        v = auc(CONTROL + suf, m)
        if np.isfinite(v):
            num(f"ctrl-{m.replace('_', '')}{suf.replace('_', '-')}", v)
    for m, suf in [("llm_direct", ""), ("llm_direct", "_blind"), ("wsp@sub", ""), ("tabpfn@sub", ""),
                   ("tabpfn@sub", "_blind")]:
        num(f"ctrl-{m.replace('_', '').replace('@', 'AT')}{suf.replace('_', '-')}", auc(CONTROL + suf, m, splits=SUB))
    ctrl = [CELL[("fresh", CONTROL, "llm_direct")][s] for s in SUB]
    num("ctrl-direct-min", min(ctrl))
    num("ctrl-direct-max", max(ctrl))

    # ---------------- costs and counts
    F = RECS["fresh"]
    cost = lambda m: [r["cost_usd"] for r in F if r["method"] == m and r.get("cost_usd")]  # noqa: E731
    wsp_c, dir_c = cost("wsp"), cost("llm_direct")
    num("n-brews", str(len(wsp_c)))
    num("wsp-cost-total", sum(wsp_c), "{:.2f}")
    num("wsp-cost-mean", np.mean(wsp_c), "{:.2f}")
    num("wsp-minutes-mean", np.mean([r["seconds"] for r in F if r["method"] == "wsp"]) / 60, "{:.1f}")
    num("wsp-tries-mean", np.mean([r["tries"] for r in F if r["method"] == "wsp"]), "{:.1f}")
    num("wsp-params-median", np.median([r["params"] for r in F if r["method"] == "wsp"]), "{:.0f}")
    num("wsp-params-max", max(r["params"] for r in F if r["method"] == "wsp"), "{:.0f}")
    num("n-direct", str(len(dir_c)))
    num("direct-cost-total", sum(dir_c), "{:.2f}")
    num("direct-cost-mean", np.mean(dir_c), "{:.2f}")
    num("direct-cost-per1k", 5 * np.mean(dir_c), "{:.2f}")
    rows = [["WSP (this work)", f"\\${np.mean(wsp_c):.2f}", "none", "MLP weights"]]
    fc = cost("featllm")
    if fc:  # also while the run is incomplete; the text says so
        num("n-featllm", str(len(fc)))
        num("featllm-cost-total", sum(fc), "{:.2f}")
        num("featllm-cost-mean", np.mean(fc), "{:.2f}")
        rows.append(["FeatLLM-style rules + LR", f"\\${np.mean(fc):.2f}", "none", "rule code + LR"])
    if distill:
        rows.append(["Student on LLM labels (200 rows)", f"\\${np.mean(dir_c):.2f}", "none", "LR or RF"])
    rows += [["LLM direct", "--", f"\\${5 * np.mean(dir_c):.2f} per 1{{,}}000 rows", "none (LLM at every call)"],
             ["TabPFN, RF, LogReg, XGBoost", "\\$0", "none", "model (TabPFN also ships the rows)"]]
    tex_table("tab_cost.tex", ["Method", "Claude cost to build", "Claude cost to predict", "Deployed artefact"], rows,
              "lrll")
    sup = [json.loads(l) for l in (ROOT / "bench/results/superseded.jsonl").read_text().splitlines()]
    num("n-superseded-brews", str(sum(r["method"] == "wsp" for r in sup)))
    num("n-superseded-direct", str(sum(r["method"] == "llm_direct" for r in sup)))
    arch = [r["arch"] for r in F if r["method"] == "wsp"]
    num("wsp-hidden-layers-one", str(sum(len(a) == 3 for a in arch)))
    num("wsp-hidden-units-median", np.median([sum(a[1:-1]) for a in arch]), "{:.0f}")

    # ---------------- T5: pilot on famous public data (ROC AUC)
    rows = []
    for d in ["pima", "credit_g", "blood"]:
        r = [tt(d)]
        for suf in ["", "_anon", "_blind"]:
            sp = FULL if suf == "" else [0, 1, 2]
            w, tp = auc(d + suf, "wsp", "pilot", sp), auc(d + suf, "tabpfn_v2", "pilot", sp)
            r += [f"{w:.3f}", f"{tp:.3f}"]
            num(f"pilot-{d}{suf.replace('_', '-')}-wsp", w)
            num(f"pilot-{d}{suf.replace('_', '-')}-tabpfn", tp)
        rows.append(r)
    tex_table("tab_pilot.tex", ["Dataset", "WSP", "TabPFN v2", "WSP", "TabPFN v2", "WSP", "TabPFN v2"], rows, "lrrrrrr")
    t = (OUT / "tab_pilot.tex").read_text().replace(
        "\\toprule\n", "\\toprule\n & \\multicolumn{2}{c}{Named} & \\multicolumn{2}{c}{Anon} & "
        "\\multicolumn{2}{c}{Blind} \\\\\n\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}\\cmidrule(lr){6-7}\n", 1)
    (OUT / "tab_pilot.tex").write_text(t)

    # ---------------- figures (categorical slots 1-4 of the validated reference palette, fixed order)
    C = {"WSP": "#257de0", "LLM direct": "#f47230", "FeatLLM-style": "#00b894", "TabPFN v2": "#f2a600"}
    MK = {"WSP": "o", "LLM direct": "s", "FeatLLM-style": "D", "TabPFN v2": "^"}
    INK, INK2, GRID, BASE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
    plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.edgecolor": BASE, "axes.labelcolor": INK2,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
                         "axes.spines.right": False, "legend.frameon": False, "pdf.fonttype": 42})

    def dotplot(path, series: dict[str, list[float]], xlabel: str, zero: bool, xlim=None):
        fig, ax = plt.subplots(figsize=(3.4, 2.9))
        y = np.arange(len(TASKS))[::-1]
        k = len(series)
        for i, (name, vals) in enumerate(series.items()):
            off = (i - (k - 1) / 2) * 0.2
            ax.scatter(vals, y + off, s=30, marker=MK[name], color=C[name], edgecolor="white", linewidth=0.8,
                       label=name, zorder=3)
        if zero:
            ax.axvline(0, color=BASE, linewidth=1, zorder=1)
        ax.set_yticks(y)
        ax.set_yticklabels([t.replace("_", r"\_") if False else t for t in TASKS], fontfamily="monospace", fontsize=7)
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.set_xlabel(xlabel)
        if xlim:
            ax.set_xlim(*xlim)
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=k, fontsize=7, handletextpad=0.2,
                  columnspacing=0.8)
        fig.tight_layout()
        fig.savefig(OUT / path)
        plt.close(fig)

    gap = {"WSP": [auc(t, "wsp") - auc(t + "_blind", "wsp") for t in TASKS],
           "LLM direct": [auc(t, "llm_direct", splits=SUB) - auc(t + "_blind", "llm_direct", splits=SUB) for t in TASKS]}
    if featllm:
        gap["FeatLLM-style"] = [auc(t, "featllm") - auc(t + "_blind", "featllm") for t in TASKS]
    dotplot("fig_gap.pdf", gap, "ROC AUC, named $-$ blind", zero=True)

    same = {"WSP": [auc(t, "wsp@sub", splits=SUB) for t in TASKS],
            "LLM direct": [auc(t, "llm_direct", splits=SUB) for t in TASKS]}
    if featllm:
        same["FeatLLM-style"] = [auc(t, "featllm@sub", splits=SUB) for t in TASKS]
    same["TabPFN v2"] = [auc(t, "tabpfn@sub", splits=SUB) for t in TASKS]
    dotplot("fig_same_rows.pdf", same, "ROC AUC, same 200 test rows (3 splits)", zero=False)

    # ---------------- numbers.tex
    lines = ["% generated by paper/make_assets.py -- do not edit", "\\newif\\iffeatllm",
             "\\featllmtrue" if featllm else "\\featllmfalse"]
    lines += [f"\\expandafter\\def\\csname num@{k}\\endcsname{{{v}}}" for k, v in sorted(NUM.items())]
    (OUT / "numbers.tex").write_text("\n".join(lines) + "\n")
    print(f"wrote {len(NUM)} numbers, tables and figures to {OUT}")
    for r in fam:
        print(f"  {r['label']:55s} {r['mean']:+.3f} [{r['lo']:+.3f},{r['hi']:+.3f}] {r['wins']}/9 "
              f"p={r['p']:.3f} holm={r['p_holm']:.3f}")


if __name__ == "__main__":
    main()
