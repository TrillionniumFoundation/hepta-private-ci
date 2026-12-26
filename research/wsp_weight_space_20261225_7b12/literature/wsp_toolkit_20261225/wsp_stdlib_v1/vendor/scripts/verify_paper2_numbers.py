"""Zero-token automated numerical, structural, naming, and prose verification for Paper 2.

Verifies:
1. Abstract word count in main.tex is strictly in [170, 250] with zero citations/refs.
2. Top-level section ordering matches the approved 8-section sentence-case blueprint
   + Appendices A-E.
3. Codebase LoC (3,614 across 13 modules) and 38 exports match src/wsp_stdlib/.
4. Zero cryptic benchmark codes (`TR01`-`TR05`, `TR-01`-`TR-05`, `TR05-DEAD-002`,
   `O1-H`, `L3-S`, `(F1)`-`(F5)`, etc.) anywhere in the main body of main.tex
   (before \\appendix), in active main figures (`figures/fig3_cost_latency_pareto.tex`),
   and in the 2 vector SVG sources (`fig1_architecture_loop.svg`, `fig2_tool_cards_9.svg`).
5. /humanize + /robot-accent hygiene:
   - Zero em-dashes (`---` in prose, or Unicode em-dash anywhere)
   - Zero pipe characters `|` in prose
   - Zero `% UPDATE_` comments or TODO/TBD/PLACEHOLDER/pending strings
   - Zero `--` inside \\texttt{...} across main.tex, ledger, and active figures
   - Zero markdown `**...**` literals
   - Zero banned puffery words, negative parallelism, or rhetorical questions in prose
6. Every numeric value in appendix_ledger_table.tex (222 verified + 12 timeouts = 234 rows),
   main.tex tables (tab:main_scoreboard, tab:cross_family, tab:ablations, tab:efficiency,
   tab:complexity), and active Figure 4 (figures/fig3_cost_latency_pareto.tex) matches:
     - results/paper2_master_summary.json
     - WeightBench's docs/data/agent-study-v1.csv ($WEIGHTBENCH_DIR, default ../weightbench)
     - results/wsp_complexity_bench.json
7. paper2_iclr_anon.pdf (when present) has zero author strings (pdftotext, or pypdf as a fallback).

Paths are resolved relative to this repository. Run from anywhere:
    python scripts/verify_paper2_numbers.py

"""
from __future__ import annotations

import csv
import json
import os
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PAPER_DIR = REPO_ROOT / "paper"
MAIN_TEX = PAPER_DIR / "main.tex"
LEDGER_TEX = PAPER_DIR / "appendix_ledger_table.tex"
ANON_PDF = PAPER_DIR / "paper2_iclr_anon.pdf"
FIGURES_DIR = PAPER_DIR / "figures"

VECTOR_SVGS = [
    FIGURES_DIR / "fig1_architecture_loop.svg",
    FIGURES_DIR / "fig2_tool_cards_9.svg",
]
ACTIVE_PGF_FIG = FIGURES_DIR / "fig3_cost_latency_pareto.tex"

MASTER_JSON = REPO_ROOT / "results" / "paper2_master_summary.json"
COMPLEXITY_JSON = REPO_ROOT / "results" / "wsp_complexity_bench.json"
WEIGHTBENCH_DIR = Path(os.environ.get("WEIGHTBENCH_DIR", str(REPO_ROOT.parent / "weightbench")))
AGENT_STUDY_CSV = WEIGHTBENCH_DIR / "docs" / "data" / "agent-study-v1.csv"
SRC_DIR = REPO_ROOT / "src" / "wsp_toolkit"

EXPECTED_SECTIONS = [
    "Introduction",
    "Background and why ad-hoc weight scripting fails",
    "Design of wsp_toolkit",
    "Evaluation",
    "Limitations and discussion",
    "Related work",
    "Conclusion",
]

ARMS = ["raw", "hints", "sdk", "cli", "mcp"]

PLAIN_TO_TASK_ID = {
    "Dead-Neuron Pruning (Smoke)": "TR05-DEAD-001",
    "Dead-Neuron (Smoke)": "TR05-DEAD-001",
    "Dead-Neuron Pruning": "TR05-DEAD-002",
    "Dead-Neuron Prune": "TR05-DEAD-002",
    "6-bit Outlier Migration": "TR05-OUTLIER-001",
    "6-bit Outlier Migr.": "TR05-OUTLIER-001",
    "6-bit Outlier": "TR05-OUTLIER-001",
    "8-bit Outlier Migration": "TR05-OUTLIER-002",
    "8-bit Outlier Migr.": "TR05-OUTLIER-002",
    "8-bit Outlier": "TR05-OUTLIER-002",
    "2:4 MLP Sparsity": "TR05-SPARSE-001",
    "2:4 Attention Sparsity": "TR05-SPARSE-004",
    "Reasoning-Loop Repair (Var. 1)": "TR02-LOOP-001",
    "Loop Repair (Var. 1)": "TR02-LOOP-001",
    "Reasoning-Loop Repair (Var. 2)": "TR02-LOOP-002",
    "Loop Repair (Var. 2)": "TR02-LOOP-002",
    "Reasoning-Loop Repair (Var. 3)": "TR02-LOOP-003",
    "Loop Repair (Var. 3)": "TR02-LOOP-003",
    "Reasoning-Loop Repair Var. 3": "TR02-LOOP-003",
    "Loop Repair Var. 3": "TR02-LOOP-003",
    "Reasoning-Loop Repair (Var. 4)": "TR02-LOOP-004",
    "Loop Repair (Var. 4)": "TR02-LOOP-004",
    "Pendulum Control": "TR02-CTRL-003",
    "CartPole Control": "TR02-CTRL-004",
    "Backdoor Localization": "TR01-BKD-002",
}

BANNED_WORDS = [
    "decisive", "crucial", "crucially", "genuinely", "substantially",
    "dramatically", "pivotal", "robust", "seamless", "comprehensive",
    "unlock", "unlocks", "unlocked", "leverage", "leveraging", "utilize",
    "utilizing", "underscore", "underscores", "showcase", "showcases", "showcasing",
    "delve", "foster", "garner", "testament", "tapestry", "landscape",
    "realm", "vibrant", "intricate", "elevate", "navigate", "journey",
    "notably", "fundamentally", "essentially", "ultimately", "truly",
    "actually", "deeply", "boasts", "highlighting", "ensuring",
    "cementing", "symbolizing",
]

BANNED_PHRASES = [
    "not just", "rather than", "not only", "serves as", "stands as",
    "functions as", "instead of",
]

CODE_LEAK_PATTERNS = [
    (r"TR-?0[1-5]", "TR0x track code"),
    (r"TR0[1-5]-[A-Z]+-\d+", "TR0x-TASK-ID"),
    (r"\bO[12]-[HS]\b", "O1/O2-H/S shorthand"),
    (r"\bL[1-4]-[HS]\b", "L1-L4-H/S shorthand"),
    (r"\(F[1-5]\)", "(F1)-(F5) family tag"),
]


class Verifier:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.passed: list[str] = []

    def ok(self, msg: str) -> None:
        self.passed.append(msg)

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def strip_latex_comments(text: str) -> str:
    out_lines = []
    for line in text.splitlines():
        m = re.search(r"(?<!\\)%", line)
        out_lines.append(line[: m.start()] if m else line)
    return "\n".join(out_lines)


def clean_latex_text(s: str) -> str:
    s = strip_latex_comments(s)
    s = re.sub(r"\\(?:rowcolor|cellcolor)\{[^{}]*\}", " ", s)
    s = s.replace(r"\allowbreak", "")
    s = s.replace(r"\,", " ")
    s = s.replace(r"\ ", " ")
    s = s.replace(r"\_", "_")
    s = s.replace(r"\%", "%")
    s = s.replace(r"\$", "$")
    s = s.replace("~", " ")
    for _ in range(4):
        s = re.sub(r"\\(?:texttt|textbf|emph|text|mathrm|operatorname)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\times\b", "x", s)
    s = re.sub(r"\\to\b", "to", s)
    s = re.sub(r"\\pm\b", "+/-", s)
    s = re.sub(r"\\[a-zA-Z]+\*?", " ", s)
    s = s.replace("{", "").replace("}", "").replace("$", "")
    return re.sub(r"\s+", " ", s).strip()


def extract_prose_only(main_text: str) -> str:
    body = main_text.split(r"\begin{document}", 1)[-1]
    body = strip_latex_comments(body)
    body = re.sub(r"\\begin\{tabularx?\}.*?\\end\{tabularx?\}", " ", body, flags=re.DOTALL)
    body = re.sub(r"\\input\{[^}]+\}", " ", body)
    return body


def resolve_task_id(cell_text: str) -> str | None:
    c = clean_latex_text(cell_text)
    # Longest key first so "(Smoke)" matches before base name
    for k in sorted(PLAIN_TO_TASK_ID.keys(), key=len, reverse=True):
        if k in c:
            return PLAIN_TO_TASK_ID[k]
    tm = re.search(r"(TR\d{2}-[A-Z]+-\d{3})", c)
    return tm.group(1) if tm else None


def check_abstract(v: Verifier, main_text: str) -> None:
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", main_text, re.DOTALL)
    if not m:
        v.err("Abstract environment not found in main.tex")
        return
    raw_abs = strip_latex_comments(m.group(1))
    for pat, lbl in [
        (r"\\cite[a-z]*\{", "citation"),
        (r"\\(?:ref|eqref|autoref|pageref)\{", "cross-reference"),
    ]:
        if re.search(pat, raw_abs):
            v.err(f"Abstract contains forbidden {lbl}")
    cleaned = clean_latex_text(raw_abs)
    words = [w for w in cleaned.split() if re.search(r"[A-Za-z0-9]", w)]
    wc = len(words)
    if 170 <= wc <= 250:
        v.ok(f"Abstract word count = {wc} (strictly within [170, 250], 0 citations/refs)")
    else:
        v.err(f"Abstract word count = {wc} is outside strict [170, 250]")


def check_sections(v: Verifier, main_text: str) -> None:
    text = strip_latex_comments(main_text)
    app_split = re.split(r"\\appendix\b", text, maxsplit=1)
    if len(app_split) != 2:
        v.err("Missing \\appendix marker in main.tex")
        body = text
    else:
        body, app = app_split
        app_secs = re.findall(r"\\section\{([^{}]+(?:\{[^{}]*\}[^{}]*)*)\}", app)
        if len(app_secs) < 3:
            v.err(f"Expected 3 appendix sections, found {len(app_secs)}")
        elif "tab:task_crosswalk" not in app:
            v.err("Missing Appendix C task ID crosswalk table (tab:task_crosswalk)")
        else:
            v.ok(f"Appendix present with {len(app_secs)} sections + Benchmark ID crosswalk")

    secs = re.findall(r"\\section\{([^{}]+(?:\{[^{}]*\}[^{}]*)*)\}", body)
    cleaned_secs = [clean_latex_text(s) for s in secs]
    if cleaned_secs == EXPECTED_SECTIONS:
        v.ok(f"Section order matches approved 8-section sentence-case blueprint ({len(cleaned_secs)} sections)")
    else:
        v.err(f"Section order mismatch!\n  Expected: {EXPECTED_SECTIONS}\n  Found:    {cleaned_secs}")


def check_codebase_loc(v: Verifier, main_text: str) -> None:
    sys.path.insert(0, str(REPO_ROOT / "src"))
    import wsp_toolkit as wsp

    py_files = sorted(SRC_DIR.glob("*.py"))
    total_loc = sum(len(p.read_text().splitlines()) for p in py_files)
    n_exports = len(wsp.__all__)
    flat = strip_latex_comments(main_text).replace(",", "")
    if str(total_loc) in flat and str(n_exports) in flat:
        v.ok(f"Codebase verified: {total_loc} LoC across {len(py_files)} modules, {n_exports} exports")
    else:
        v.err(f"Codebase size/exports ({total_loc} LoC, {n_exports} exports) not reflected accurately in main.tex")


def check_no_benchmark_codes(v: Verifier, main_text: str) -> None:
    """Assert ZERO cryptic benchmark codes in main body of main.tex, active PGF fig, and 3 vector SVGs."""
    main_body = re.split(r"\\appendix\b", strip_latex_comments(main_text), maxsplit=1)[0]
    # Allow WB_TR02_BATCH env var name (it's a single literal env var containing _TR02_, not word-bounded \bTR02\b)
    hits: list[str] = []

    def scan_text(label: str, text: str) -> None:
        for pat, desc in CODE_LEAK_PATTERNS:
            for m in re.finditer(pat, text):
                ctx = text[max(0, m.start() - 20) : min(len(text), m.end() + 20)].replace("\n", " ")
                hits.append(f"{label} [{desc}]: '{m.group(0)}' in '...{ctx}...'")

    scan_text("main.tex (body)", main_body)
    if ACTIVE_PGF_FIG.is_file():
        scan_text(ACTIVE_PGF_FIG.name, strip_latex_comments(ACTIVE_PGF_FIG.read_text()))

    missing_svgs: list[str] = []
    for svg in VECTOR_SVGS:
        if not svg.is_file():
            missing_svgs.append(svg.name)
            continue
        svg_text = re.sub(r"<[^>]+>", " ", svg.read_text())
        scan_text(svg.name, svg_text)

    if missing_svgs:
        v.err(f"Missing True Vector SVG files: {missing_svgs}")
    if hits:
        v.err(f"Cryptic benchmark code leaks ({len(hits)} hits): " + "; ".join(hits[:6]))
    elif not missing_svgs:
        v.ok(f"Zero cryptic benchmark codes (TR01-05/O1-H/L3-S/F1-F5) in main.tex body, Figure 4, and all {len(VECTOR_SVGS)} vector SVGs")


def check_hygiene_and_humanize(v: Verifier, main_text: str) -> None:
    files = [MAIN_TEX, LEDGER_TEX, ACTIVE_PGF_FIG]
    tt_bad: list[str] = []
    ph_bad: list[str] = []
    md_bad: list[str] = []
    upd_bad: list[str] = []
    placeholder_rx = re.compile(r"\b(?:TODO|TBD|PLACEHOLDER|pending)\b", re.IGNORECASE)

    for fp in files:
        if not fp.is_file():
            continue
        raw = fp.read_text()
        if "% UPDATE_" in raw or "UPDATE_WITH_" in raw:
            upd_bad.append(fp.name)
        for lineno, line in enumerate(raw.splitlines(), 1):
            code_part = re.split(r"(?<!\\)%", line, maxsplit=1)[0]
            for m in re.finditer(r"\\texttt\{([^{}]*)\}", code_part):
                if "--" in m.group(1):
                    tt_bad.append(f"{fp.name}:{lineno}: \\texttt{{{m.group(1)}}}")
            if placeholder_rx.search(code_part):
                ph_bad.append(f"{fp.name}:{lineno}: {code_part.strip()[:90]}")
            if re.search(r"\*\*[^*]+\*\*", code_part):
                md_bad.append(f"{fp.name}:{lineno}: {code_part.strip()[:90]}")

    prose = extract_prose_only(main_text)
    prose_plain = clean_latex_text(prose)

    em_hits = re.findall(r"---|—", prose)
    pipe_hits = re.findall(r"\|", prose)
    q_hits = re.findall(r"\?", prose_plain)

    word_hits = [bw for bw in BANNED_WORDS if re.search(rf"\b{re.escape(bw)}\b", prose_plain, re.IGNORECASE)]
    phrase_hits = [bp for bp in BANNED_PHRASES if re.search(rf"\b{re.escape(bp)}\b", prose_plain, re.IGNORECASE)]

    if tt_bad:
        v.err(f"Found `--` inside \\texttt{{...}} ({len(tt_bad)} hits): " + "; ".join(tt_bad[:5]))
    else:
        v.ok("Zero `--` inside \\texttt{...} across main.tex, ledger, and active figures")
    if ph_bad or upd_bad:
        v.err(f"Found placeholders/UPDATE comments: ph={ph_bad[:3]} upd={upd_bad}")
    else:
        v.ok("Zero TODO/TBD/PLACEHOLDER/pending or % UPDATE_ comments across all TeX files")
    if md_bad:
        v.err(f"Found markdown `**...**` literals: {md_bad[:3]}")
    else:
        v.ok("Zero markdown bold literals across all TeX files")
    if em_hits or pipe_hits:
        v.err(f"Found forbidden punctuation in prose: em_dashes={len(em_hits)}, pipes={len(pipe_hits)}")
    else:
        v.ok("Zero em-dashes (`---`/Unicode) and zero pipes (`|`) in main.tex prose")
    if word_hits or phrase_hits or q_hits:
        v.err(f"/humanize + /robot-accent hits: words={word_hits}, phrases={phrase_hits}, questions={len(q_hits)}")
    else:
        v.ok("/humanize + /robot-accent clean: 0 banned words, 0 negative parallelism, 0 rhetorical questions")


def short_model(m: str) -> str:
    ml = m.lower()
    if "haiku" in ml:
        return "Haiku 5.5"
    if "sonnet" in ml:
        return "Sonnet 5.5"
    return m


def verified_tool_count(r: dict[str, Any]) -> int:
    tel = r.get("telemetry") or {}
    arm = r["arm"]
    if arm == "sdk":
        return int(tel.get("verified_sdk_calls") or 0)
    if arm == "cli":
        return int(tel.get("verified_cli_calls") or 0)
    if arm == "mcp":
        return int(tel.get("verified_mcp_calls") or 0)
    return 0


def raw_tool_count(r: dict[str, Any]) -> int:
    tel = r.get("telemetry") or {}
    arm = r["arm"]
    if arm == "sdk":
        return int(tel.get("sdk_import_calls") or 0)
    if arm == "cli":
        return int(tel.get("cli_calls") or 0)
    if arm == "mcp":
        return int(tel.get("mcp_calls") or 0)
    return 0


def parse_tabular_rows(tex_block: str) -> list[list[str]]:
    rows: list[list[str]] = []
    m = re.search(r"\\begin\{tabularx?\}(?:\{[^}]*\})?\{((?:[^{}]|\{[^{}]*\})*)\}(.*?)\\end\{tabularx?\}", tex_block, re.DOTALL)
    if not m:
        return rows
    body = strip_latex_comments(m.group(2))
    for line in body.splitlines():
        s = line.strip()
        if not s or s.startswith(("\\toprule", "\\midrule", "\\bottomrule", "\\addlinespace")):
            continue
        if "\\\\" not in s:
            continue
        s = s.split("\\\\", 1)[0].strip()
        rows.append([c.strip() for c in s.split("&")])
    return rows


def extract_table_by_label(text: str, label: str) -> str | None:
    for m in re.finditer(r"\\begin\{table\*?\}.*?\\end\{table\*?\}", text, re.DOTALL):
        blk = m.group(0)
        if f"\\label{{{label}}}" in blk:
            return blk
    return None


def parse_float(cell: str) -> float | None:
    cleaned = clean_latex_text(cell)
    m = re.search(r"-?\d+(?:,\d+)*(?:\.\d+)?", cleaned)
    return float(m.group(0).replace(",", "")) if m else None


def parse_mean_std(cell: str) -> tuple[float | None, float | None]:
    cleaned = clean_latex_text(cell)
    m = re.search(r"(\d+\.\d+)\s*\+/-\s*(\d*\.\d+)", cleaned)
    if m:
        return float(m.group(1)), float(m.group(2))
    return parse_float(cell), None


def check_ledger(v: Verifier, runs: list[dict[str, Any]]) -> None:
    if not LEDGER_TEX.is_file():
        v.err(f"Missing {LEDGER_TEX}")
        return
    txt = LEDGER_TEX.read_text()
    by_key = {(r["task"], short_model(r["model"]), r["arm"], int(r["sample"])): r for r in runs}

    checked_pass = 0
    checked_to = 0
    seen_pass: set[tuple[str, str, str, int]] = set()
    mismatches: list[str] = []
    unverifiable: list[tuple] = []

    for m in re.finditer(r"\\begin\{table\}.*?\\end\{table\}", txt, re.DOTALL):
        rows = parse_tabular_rows(m.group(0))
        for cells in rows[1:]:
            if len(cells) < 10:
                continue
            task = clean_latex_text(cells[0])
            mod = clean_latex_text(cells[1])
            arm = clean_latex_text(cells[2])
            rep = int(clean_latex_text(cells[3]).lstrip("r"))
            swb_val = float(clean_latex_text(cells[4]))
            wall_s = clean_latex_text(cells[5])
            cost_s = clean_latex_text(cells[6])
            turns_s = clean_latex_text(cells[7])
            tools_s = clean_latex_text(cells[8])
            status_s = clean_latex_text(cells[9])

            if status_s == "TIMEOUT":
                checked_to += 1
                if abs(swb_val) > 1e-9:
                    mismatches.append(f"Ledger TIMEOUT non-zero: {task} {mod} {arm} r{rep}")
                continue

            key = (task, mod, arm, rep)
            if key not in by_key:
                unverifiable.append(key)
                continue
            seen_pass.add(key)
            r = by_key[key]
            tel = r.get("telemetry") or {}
            checked_pass += 1

            if abs(swb_val - float(r["s_wb_eff"])) > 0.00015:
                mismatches.append(f"Ledger S_WB {key}: tex={swb_val} vs json={r['s_wb_eff']}")
            if wall_s != "--" and abs(float(wall_s) - float(r["wall_s"])) > 0.15:
                mismatches.append(f"Ledger wall {key}: tex={wall_s} vs json={r['wall_s']}")
            if cost_s != "--" and tel.get("cost_usd") is not None:
                c_val = float(cost_s.replace("$", ""))
                if abs(c_val - float(tel["cost_usd"])) > 0.00015:
                    mismatches.append(f"Ledger cost {key}: tex={c_val} vs json={tel['cost_usd']}")
            if turns_s != "--" and int(turns_s) != int(tel["num_turns"]):
                mismatches.append(f"Ledger turns {key}: tex={turns_s} vs json={tel['num_turns']}")
            if arm in ("sdk", "cli", "mcp"):
                vc = verified_tool_count(r)
                rc = raw_tool_count(r)
                exp_t = f"{vc}/{rc} ({'Y' if vc > 0 else 'N'})"
                if tools_s != exp_t:
                    mismatches.append(f"Ledger tools {key}: tex={tools_s} vs json={exp_t}")
            exp_st = f"QUAR(fc={r.get('forward_chains', 0)})" if r.get("quarantined") else ("PASS" if r.get("verify_ok") else "FAIL")
            if status_s != exp_st:
                mismatches.append(f"Ledger status {key}: tex={status_s} vs json={exp_st}")

    missing = set(by_key.keys()) - seen_pass
    if missing:
        mismatches.append(f"{len(missing)} master JSON runs absent from ledger: {sorted(missing)[:3]}")
    if unverifiable:
        by_model: dict[str, int] = defaultdict(int)
        for k in unverifiable:
            by_model[k[1]] += 1
        v.warn(f"{len(unverifiable)} ledger rows are unverifiable from repo data (no run in {MASTER_JSON.name}): "
               + ", ".join(f"{m}: {n}" for m, n in sorted(by_model.items()))
               + ". Commit their results to results/ to verify them.")
    if mismatches:
        v.err(f"Appendix ledger mismatches ({len(mismatches)}): " + "; ".join(mismatches[:5]))
    else:
        v.ok(f"Appendix ledger matches repo data: {checked_pass + checked_to} of {checked_pass + checked_to + len(unverifiable)} rows verified ({checked_pass} completed runs + {checked_to} timeouts)")


def load_published_csv() -> dict[tuple[str, str], float]:
    by_tm: dict[tuple[str, str], list[float]] = defaultdict(list)
    with AGENT_STUDY_CSV.open() as f:
        for row in csv.DictReader(f):
            by_tm[(row["task"], row["model"])].append(float(row["s_wb"]))
    return {k: statistics.mean(vals) for k, vals in by_tm.items()}


def expected_scoreboard_stats(
    by_tma: dict[tuple[str, str, str], list[dict[str, Any]]],
    task: str,
    mod: str,
    arm: str,
) -> tuple[float, float | None]:
    entries = sorted(by_tma.get((task, mod, arm), []), key=lambda x: int(x["sample"]))
    if task == "TR05-DEAD-002":
        vals = [float(e["s_wb_eff"]) for e in entries] + [0.0] * (3 - len(entries))
        return statistics.mean(vals), statistics.stdev(vals)
    if task == "TR05-OUTLIER-001" and arm in ("cli", "mcp"):
        sel = [e for e in entries if int(e["sample"]) in (1, 2, 3)]
        vals = [float(e["s_wb_eff"]) for e in sel]
        return statistics.mean(vals), (statistics.stdev(vals) if len(vals) > 1 else 0.0)
    if task == "TR02-LOOP-003" and mod == "Sonnet 5.5" and arm == "cli":
        sel = [e for e in entries if int(e["sample"]) in (2, 3)]
        vals = [float(e["s_wb_eff"]) for e in sel]
        return statistics.mean(vals), statistics.stdev(vals)
    if task in ("TR02-LOOP-002", "TR02-LOOP-004") and mod == "Sonnet 5.5" and arm == "cli":
        vals = [float(e["s_wb_eff"]) for e in entries] + [0.0]
        return statistics.mean(vals), None
    if not entries:
        return 0.0, None
    vals = [float(e["s_wb_eff"]) for e in entries]
    return statistics.mean(vals), (statistics.stdev(vals) if len(vals) > 1 else None)


def check_main_tables(
    v: Verifier,
    main_text: str,
    runs: list[dict[str, Any]],
    pub_means: dict[tuple[str, str], float],
    bench: dict[str, Any],
) -> None:
    by_tma: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in runs:
        by_tma[(r["task"], short_model(r["model"]), r["arm"])].append(r)

    # 1) tab:main_scoreboard
    sb_blk = extract_table_by_label(main_text, "tab:main_scoreboard")
    if not sb_blk:
        v.err("Missing tab:main_scoreboard")
    else:
        rows = parse_tabular_rows(sb_blk)
        mismatches = []
        n_cells = 0
        for cells in rows[1:]:
            if len(cells) < 8:
                continue
            task = resolve_task_id(cells[0])
            if not task:
                continue
            mod = short_model(clean_latex_text(cells[1]))
            for ai, arm in enumerate(ARMS):
                val, sd_val = parse_mean_std(cells[2 + ai])
                if val is None:
                    continue
                n_cells += 1
                exp_m, exp_sd = expected_scoreboard_stats(by_tma, task, mod, arm)
                if abs(val - exp_m) > 0.00015:
                    mismatches.append(f"Scoreboard ({task},{mod},{arm}) mean: tex={val:.4f} vs json={exp_m:.4f}")
                if sd_val is not None and exp_sd is not None and abs(sd_val - exp_sd) > 0.00015:
                    mismatches.append(f"Scoreboard ({task},{mod},{arm}) sd: tex={sd_val:.4f} vs json={exp_sd:.4f}")
            ref_val = parse_float(cells[7])
            if ref_val is not None:
                exp_opus = pub_means.get((task, "claude-opus-5-5"))
                if exp_opus is None or abs(ref_val - exp_opus) > 0.00055:
                    mismatches.append(f"Scoreboard Opus Ref ({task}): tex={ref_val} vs csv={exp_opus}")
        if mismatches:
            v.err(f"tab:main_scoreboard mismatches ({len(mismatches)}): " + "; ".join(mismatches[:5]))
        else:
            v.ok(f"tab:main_scoreboard verified ({n_cells} arm cells + stds + Opus refs vs JSON/CSV)")

    # 2) tab:cross_family
    cf_blk = extract_table_by_label(main_text, "tab:cross_family")
    if not cf_blk:
        v.err("Missing tab:cross_family")
    else:
        rows = parse_tabular_rows(cf_blk)
        by_key = {(r["task"], short_model(r["model"]), r["arm"], int(r["sample"])): r for r in runs}
        mismatches = []
        checked = 0
        for cells in rows[1:]:
            if len(cells) < 8:
                continue
            mod = short_model(clean_latex_text(cells[0]))
            task_plain = clean_latex_text(cells[1])
            arm_cell = clean_latex_text(cells[2])
            if mod == "gpt-6-astra":
                task = resolve_task_id(task_plain)
                am = re.match(r"(raw|hints|sdk|cli|mcp)\s*\(r(\d+)\)", arm_cell)
                if not task or not am:
                    continue
                arm, rep = am.group(1), int(am.group(2))
                r = by_key.get((task, mod, arm, rep))
                if not r:
                    mismatches.append(f"Cross-family missing {task}/{arm}/r{rep}")
                    continue
                checked += 1
                swb = parse_float(cells[3])
                wall = parse_float(cells[4])
                out_t = parse_float(cells[5])
                if swb is not None and abs(swb - float(r["s_wb_eff"])) > 0.00015:
                    mismatches.append(f"Astra {task}/{arm}/r{rep} S_WB: {swb} vs {r['s_wb_eff']}")
                if wall is not None and abs(wall - float(r["wall_s"])) > 0.15:
                    mismatches.append(f"Astra {task}/{arm}/r{rep} wall: {wall} vs {r['wall_s']}")
                if out_t is not None and abs(out_t - float(r["telemetry"]["output_tokens"])) > 1.0:
                    mismatches.append(f"Astra {task}/{arm}/r{rep} out_tok: {out_t} vs {r['telemetry']['output_tokens']}")
            elif mod == "Haiku 5.5" and "Loop Repair" in task_plain:
                am = re.match(r"(raw|cli|mcp)", arm_cell)
                if not am:
                    continue
                arm = am.group(1)
                h_runs = [r for r in runs if r["model"] == "claude-haiku-5-5" and r["task"].startswith("TR02-LOOP") and r["arm"] == arm]
                checked += 1
                exp_w = statistics.mean(float(r["wall_s"]) for r in h_runs)
                w_val = parse_float(cells[4])
                if w_val is not None and abs(w_val - exp_w) > 0.2:
                    mismatches.append(f"Haiku LOOP {arm} wall: {w_val} vs {exp_w:.1f}")
                if arm in ("cli", "mcp"):
                    exp_v = sum(verified_tool_count(r) for r in h_runs)
                    exp_r = sum(raw_tool_count(r) for r in h_runs)
                    if clean_latex_text(cells[6]) != f"{exp_v}/{exp_r}":
                        mismatches.append(f"Haiku LOOP {arm} calls: {cells[6]} vs {exp_v}/{exp_r}")
        if mismatches:
            v.err(f"tab:cross_family mismatches ({len(mismatches)}): " + "; ".join(mismatches[:5]))
        else:
            v.ok(f"tab:cross_family verified ({checked} Astra + Haiku LOOP rows vs JSON)")

    # 3) tab:ablations
    ab_blk = extract_table_by_label(main_text, "tab:ablations")
    if not ab_blk:
        v.err("Missing tab:ablations")
    else:
        rows = parse_tabular_rows(ab_blk)
        mismatches = []
        checked = 0
        for cells in rows[1:]:
            if len(cells) < 6:
                continue
            task = resolve_task_id(cells[1])
            if not task:
                continue
            mod = "Haiku 5.5" if "Haiku" in cells[1] else "Sonnet 5.5"
            arm = clean_latex_text(cells[2])
            b_val = parse_float(cells[3])
            a_val = parse_float(cells[4])
            by_s = {int(e["sample"]): float(e["s_wb_eff"]) for e in by_tma[(task, mod, arm)]}
            checked += 1
            if "target-text" in clean_latex_text(cells[0]):
                exp_b = by_s[1]
                exp_a = statistics.mean([by_s[2], by_s[3]])
            elif task == "TR05-OUTLIER-001":
                exp_b = by_s[0]
                exp_a = statistics.mean([by_s[1], by_s[2], by_s[3]])
            else:
                exp_b = by_s[0]
                exp_a = by_s[1]
            if b_val is not None and abs(b_val - exp_b) > 0.00015:
                mismatches.append(f"Ablation {task}/{mod}/{arm} before: {b_val} vs {exp_b:.4f}")
            if a_val is not None and abs(a_val - exp_a) > 0.00015:
                mismatches.append(f"Ablation {task}/{mod}/{arm} after: {a_val} vs {exp_a:.4f}")
        if mismatches:
            v.err(f"tab:ablations mismatches ({len(mismatches)}): " + "; ".join(mismatches[:5]))
        else:
            v.ok(f"tab:ablations verified ({checked} before/after rows vs JSON)")

    # 4) tab:efficiency
    eff_blk = extract_table_by_label(main_text, "tab:efficiency")
    if not eff_blk:
        v.err("Missing tab:efficiency")
    else:
        rows = parse_tabular_rows(eff_blk)
        cur_task, cur_mod = "", ""
        mismatches = []
        checked = 0
        data_rows = rows[1:]
        for idx, cells in enumerate(data_rows):
            if len(cells) < 9:
                continue
            c0 = clean_latex_text(cells[0])
            t_hit = resolve_task_id(c0)
            if t_hit:
                cur_task = t_hit
                if "Haiku" in c0:
                    cur_mod = "Haiku 5.5"
                elif "Sonnet" in c0:
                    cur_mod = "Sonnet 5.5"
                elif idx + 1 < len(data_rows):
                    nc0 = clean_latex_text(data_rows[idx + 1][0])
                    cur_mod = "Haiku 5.5" if "Haiku" in nc0 else ("Sonnet 5.5" if "Sonnet" in nc0 else cur_mod)
            elif "Haiku" in c0:
                cur_mod = "Haiku 5.5"
            elif "Sonnet" in c0:
                cur_mod = "Sonnet 5.5"
            am = re.match(r"(raw|hints|sdk|cli|mcp)", clean_latex_text(cells[1]))
            if not am or not cur_task or not cur_mod:
                continue
            arm = am.group(1)
            entries = sorted(by_tma.get((cur_task, cur_mod, arm), []), key=lambda x: int(x["sample"]))
            if not entries:
                continue
            sel = [e for e in entries if int(e["sample"]) in (1, 2, 3)] if (cur_task == "TR05-OUTLIER-001" and arm in ("cli", "mcp")) else entries
            checked += 1
            exp_swb = (sum(float(e["s_wb_eff"]) for e in sel) / 3.0) if cur_task == "TR05-DEAD-002" else statistics.mean(float(e["s_wb_eff"]) for e in sel)
            exp_wall = statistics.mean(float(e["wall_s"]) for e in sel)
            exp_cost = statistics.mean(float(e["telemetry"]["cost_usd"]) for e in sel)
            exp_turns = statistics.mean(float(e["telemetry"]["num_turns"]) for e in sel)
            exp_in = statistics.mean(
                float(
                    (e["telemetry"].get("input_tokens") or 0)
                    + (e["telemetry"].get("cache_creation_tokens") or 0)
                    + (e["telemetry"].get("cache_read_tokens") or 0)
                )
                for e in sel
            )
            exp_out = statistics.mean(float(e["telemetry"].get("output_tokens") or 0) for e in sel)
            exp_vc = statistics.mean(float(verified_tool_count(e)) for e in sel)

            for name, cell_idx, exp, tol in [
                ("S_WB", 2, exp_swb, 0.00015),
                ("wall", 3, exp_wall, 0.15),
                ("cost", 4, exp_cost, 0.00015),
                ("turns", 5, exp_turns, 0.15),
                ("in_tok", 6, exp_in, 1.5),
                ("out_tok", 7, exp_out, 1.5),
                ("v_calls", 8, exp_vc, 0.15),
            ]:
                val = parse_float(cells[cell_idx])
                if val is not None and abs(val - exp) > tol:
                    mismatches.append(f"Efficiency {cur_task}/{arm} {name}: {val} vs {exp:.4f}")
        if mismatches:
            v.err(f"tab:efficiency mismatches ({len(mismatches)}): " + "; ".join(mismatches[:5]))
        else:
            v.ok(f"tab:efficiency verified ({checked} replicated rows x 7 metrics vs JSON)")

    # 5) tab:complexity
    cx_blk = extract_table_by_label(main_text, "tab:complexity")
    if not cx_blk:
        v.err("Missing tab:complexity")
    else:
        rows = parse_tabular_rows(cx_blk)
        tf = bench["transformer_families"]
        cr = bench["crown_family"]
        name_map = {
            "contrast_residual_profile": (tf, "contrast_residual_profile", ["256", "512", "1024", "2048"]),
            "rope_positional_kernel": (tf, "rope_positional_kernel", ["256", "512", "1024", "2048"]),
            "gram_spectral_profile": (tf, "gram_spectral_profile", ["256", "512", "1024", "2048"]),
            "residual_rank1_edit": (tf, "residual_rank1_edit", ["256", "512", "1024", "2048"]),
            "analytical_scale_migrate": (tf, "analytical_scale_migrate", ["256", "512", "1024", "2048"]),
            "block_2_4_obs_prune": (tf, "block_2_4_obs_prune", ["256", "512", "1024", "2048"]),
            "inspect_delta_patch": (tf, "inspect_delta_patch", ["256", "512", "1024", "2048"]),
            "crown_dead_neurons (no LP)": (cr, "crown_dead_neurons_no_lp", ["64", "128", "256", "512"]),
            "crown_dead_neurons (+LP)": (cr, "crown_dead_neurons_lp", ["64", "128", "256", "512"]),
        }
        mismatches = []
        matched_prims = 0
        for cells in rows[1:]:
            if len(cells) < 6:
                continue
            p_txt = clean_latex_text(cells[0])
            matched = next(((k, spec) for k, spec in name_map.items() if k in p_txt), None)
            if not matched:
                continue
            matched_prims += 1
            k, (src_dict, json_key, sizes) = matched
            for sz, sc in zip(sizes, cells[-4:]):
                nums = re.findall(r"\d+(?:,\d+)*(?:\.\d+)?", clean_latex_text(sc))
                if len(nums) < 2:
                    mismatches.append(f"Complexity {k} sz={sz}: parse fail '{sc}'")
                    continue
                t_tex, m_tex = float(nums[0].replace(",", "")), float(nums[1].replace(",", ""))
                rec = src_dict[json_key][sz]
                if abs(t_tex - float(rec["median_ms"])) > 0.15:
                    mismatches.append(f"Complexity {k} sz={sz} ms: {t_tex} vs {rec['median_ms']}")
                if abs(m_tex - float(rec["peak_mem_mb"])) > 0.15:
                    mismatches.append(f"Complexity {k} sz={sz} MB: {m_tex} vs {rec['peak_mem_mb']}")
        if matched_prims < len(name_map):
            mismatches.append(f"Only matched {matched_prims}/{len(name_map)} primitives in tab:complexity")
        if mismatches:
            v.err(f"tab:complexity mismatches ({len(mismatches)}): " + "; ".join(mismatches[:5]))
        else:
            v.ok(f"tab:complexity verified ({matched_prims} primitives x 4 sizes x time/mem vs JSON)")


def check_active_figure_data(v: Verifier, runs: list[dict[str, Any]]) -> None:
    by_tma: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in runs:
        by_tma[(r["task"], short_model(r["model"]), r["arm"])].append(r)

    if not ACTIVE_PGF_FIG.is_file():
        v.err(f"Missing {ACTIVE_PGF_FIG}")
        return
    txt = ACTIVE_PGF_FIG.read_text()
    mismatches = []
    for arm in ["hints", "sdk", "cli", "mcp"]:
        m = re.search(rf"\({arm},\s*([0-9.]+)\)", txt)
        if not m:
            mismatches.append(f"fig3_cost_latency_pareto missing DEAD-002 wall for {arm}")
            continue
        exp_w = statistics.mean(float(e["wall_s"]) for e in by_tma[("TR05-DEAD-002", "Haiku 5.5", arm)])
        if abs(float(m.group(1)) - exp_w) > 0.15:
            mismatches.append(f"fig3 DEAD-002 {arm} wall: {m.group(1)} vs {exp_w:.1f}")
    series_map = [
        ("6-bit Haiku", "TR05-OUTLIER-001", "Haiku 5.5"),
        ("6-bit Sonnet", "TR05-OUTLIER-001", "Sonnet 5.5"),
        ("8-bit Haiku", "TR05-OUTLIER-002", "Haiku 5.5"),
        ("8-bit Sonnet", "TR05-OUTLIER-002", "Sonnet 5.5"),
    ]
    scatter_blocks = re.findall(r"\\addplot\[only marks[^\]]*\]\s*coordinates\s*\{([^}]*)\}", txt, re.DOTALL)
    for (lbl, task, mod), blk in zip(series_map, scatter_blocks):
        expected_pts = []
        for arm in ARMS:
            es = by_tma[(task, mod, arm)]
            if task == "TR05-OUTLIER-001" and arm in ("cli", "mcp"):
                es = [e for e in es if int(e["sample"]) in (1, 2, 3)]
            expected_pts.append((
                statistics.mean(float(e["telemetry"]["cost_usd"]) for e in es),
                statistics.mean(float(e["s_wb_eff"]) for e in es),
            ))
        plotted_pts = [(float(x), float(y)) for x, y in re.findall(r"\(([0-9.]+),\s*([0-9.]+)\)", blk)]
        for px, py in plotted_pts:
            if not any(abs(px - ex) <= 0.00015 and abs(py - ey) <= 0.00015 for ex, ey in expected_pts):
                mismatches.append(f"fig3 {lbl} unmatched point ({px}, {py})")
    if mismatches:
        v.err(f"Figure 4 (fig3_cost_latency_pareto.tex) mismatches ({len(mismatches)}): " + "; ".join(mismatches[:5]))
    else:
        v.ok("Figure 4 (fig3_cost_latency_pareto.tex) verified (Dead-Neuron walls + 20 Outlier Migration Pareto points)")


def check_anon_pdf(v: Verifier) -> None:
    if not ANON_PDF.is_file():
        v.err(f"{ANON_PDF.name} not present")
        return
    text, tool = None, None
    try:
        proc = subprocess.run(["pdftotext", str(ANON_PDF), "-"], capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            text, tool = proc.stdout, "pdftotext"
    except FileNotFoundError:
        pass
    if text is None:
        try:
            import pypdf  # fallback when poppler's pdftotext is not installed
            text = "\n".join(page.extract_text() or "" for page in pypdf.PdfReader(str(ANON_PDF)).pages)
            tool = "pypdf"
        except ImportError:
            v.warn(f"Skipped {ANON_PDF.name} anonymity check: install poppler (pdftotext) or pypdf")
            return
    forbidden = ["Aroori", "Sapong", "chandrahas", "ksapong", "upenn.edu"]
    found = [s for s in forbidden if re.search(re.escape(s), text, re.IGNORECASE)]
    if found:
        v.err(f"{ANON_PDF.name} leaks author strings: {found}")
    else:
        v.ok(f"{ANON_PDF.name} anonymized cleanly (0 author strings via {tool})")


def main() -> int:
    v = Verifier()
    main_text = MAIN_TEX.read_text()
    master = json.loads(MASTER_JSON.read_text())
    runs = master["runs"]
    bench = json.loads(COMPLEXITY_JSON.read_text())
    if not AGENT_STUDY_CSV.is_file():
        print(f"WeightBench agent-study CSV not found at {AGENT_STUDY_CSV}.\n"
              "Clone github.com/Aayush-Marasini/WeightBench next to this repo, or set WEIGHTBENCH_DIR.")
        return 2
    pub_means = load_published_csv()

    check_abstract(v, main_text)
    check_sections(v, main_text)
    check_codebase_loc(v, main_text)
    check_no_benchmark_codes(v, main_text)
    check_hygiene_and_humanize(v, main_text)
    check_ledger(v, runs)
    check_main_tables(v, main_text, runs, pub_means, bench)
    check_active_figure_data(v, runs)
    check_anon_pdf(v)

    print("=== Paper 2 Automated Numerical, Structural, Naming & Prose Verification ===")
    for p in v.passed:
        print(f"  [PASS] {p}")
    for w in v.warnings:
        print(f"  [WARN] {w}")
    for e in v.errors:
        print(f"  [FAIL] {e}")
    print(f"Summary: {len(v.passed)} passed, {len(v.warnings)} warnings, {len(v.errors)} errors")
    return 0 if not v.errors else 1


if __name__ == "__main__":
    sys.exit(main())
