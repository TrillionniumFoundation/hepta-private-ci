"""Comprehensive analysis & verification script for Paper 2 (`wsp_stdlib` 5-Arm Interface Study)."""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
MASTER_PATH = REPO_ROOT / "results" / "paper2_master_summary.json"
WAVE_PATHS = [
    REPO_ROOT / "results" / "runs" / "paper2_smoke_summary.json",
    REPO_ROOT / "results" / "runs" / "paper2_stage1_jobs.json",
    REPO_ROOT / "results" / "runs" / "paper2_wave_cpu.json",
    REPO_ROOT / "results" / "runs" / "paper2_wave_gpu.json",
    REPO_ROOT / "results" / "runs" / "paper2_wave_gpu2.json",
    REPO_ROOT / "results" / "runs" / "paper2_wave2_claude_cpu_outlier.json",
    REPO_ROOT / "results" / "runs" / "paper2_wave2_claude_cpu_ctrl.json",
    REPO_ROOT / "results" / "runs" / "paper2_wave2_claude_cpu_sparse004.json",
    REPO_ROOT / "results" / "runs" / "paper2_wave2_claude_gpu.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_seq_jobs.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_b1.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_b2.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_b3.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_astra_resume.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_astra_ab.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_astra_c1.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_astra_c2.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_astra_335am.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_astra_par_cpu.json",
    REPO_ROOT / "results" / "runs" / "paper2_openai_astra_par_gpu.json",
]

ARMS = ["raw", "hints", "sdk", "cli", "mcp"]


def load_data() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    master = json.loads(MASTER_PATH.read_text())
    runs = master["runs"]
    completed_keys = {(r["task"], r["model"], r["arm"], int(r["sample"])) for r in runs}

    timeouts: list[dict[str, Any]] = []
    seen_to: set[tuple] = set()
    for wp in WAVE_PATHS:
        if not wp.is_file():
            continue
        d = json.loads(wp.read_text())
        res = d.get("results", d.get("runs", d)) if isinstance(d, dict) else d
        if not isinstance(res, list):
            continue
        for r in res:
            if not isinstance(r, dict):
                continue
            if r.get("rc") == -1:
                cfg = r.get("cfg", {})
                key = (cfg.get("task_id"), cfg.get("model"), cfg.get("arm"), int(cfg.get("sample") or 0))
                if key in completed_keys:
                    continue
                if key not in seen_to:
                    seen_to.add(key)
                    timeouts.append({
                        "task": cfg.get("task_id"),
                        "arm": cfg.get("arm"),
                        "model": cfg.get("model"),
                        "sample": int(cfg.get("sample") or 0),
                        "wave": wp.name,
                    })
    return runs, timeouts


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


def is_adopted(r: dict[str, Any]) -> bool:
    return raw_tool_count(r) > 0


def is_verified_adopted(r: dict[str, Any]) -> bool:
    return verified_tool_count(r) > 0


def mean_std(vals: list[float]) -> tuple[float, float]:
    if not vals:
        return float("nan"), float("nan")
    if len(vals) == 1:
        return vals[0], 0.0
    return statistics.mean(vals), statistics.stdev(vals)


def main() -> None:
    runs, timeouts = load_data()
    vpass = sum(1 for r in runs if r.get("verify_ok") is True)
    quar = sum(1 for r in runs if r.get("quarantined"))
    fc = sum(1 for r in runs if (r.get("forward_chains") or 0) > 0)
    tot_cost = sum(float((r.get("telemetry") or {}).get("cost_usd") or 0.0) for r in runs)
    print(f"=== MASTER DATASET: {len(runs)} verified completed runs, {len(timeouts)} recorded timeouts ===")
    print(f"verify_ok={vpass}/{len(runs)}, quarantined={quar}/{len(runs)}, forward_chains>0={fc}/{len(runs)}, total_cost=${tot_cost:.4f}")

    print("\n--- Recorded Timeouts (rc=-1) ---")
    for t in sorted(timeouts, key=lambda x: (str(x["task"]), str(x["model"]), ARMS.index(x["arm"]) if x["arm"] in ARMS else 9, int(x["sample"] or 0))):
        print(f"  {t['task']:16s} {t['model']:17s} {t['arm']:5s} r{t['sample']} ({t['wave']})")

    by_tma: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in runs:
        by_tma[(r["task"], r["model"], r["arm"])].append(r)

    tasks_models = sorted({(r["task"], r["model"]) for r in runs} | {(t["task"], t["model"]) for t in timeouts})
    print("\n=== PER-(TASK, MODEL, ARM) BREAKDOWN (WITH MEAN +/- STD) ===")
    for task, model in tasks_models:
        print(f"\n[{task} | {model}]")
        for arm in ARMS:
            entries = sorted(by_tma.get((task, model, arm), []), key=lambda x: (x["sample"], x["run_id"]))
            t_outs = [t for t in timeouts if t["task"] == task and t["model"] == model and t["arm"] == arm]
            if not entries and not t_outs:
                continue
            scores = [float(e["s_wb_eff"]) for e in entries] + [0.0] * len(t_outs)
            m_s, sd_s = mean_std(scores)
            walls = [float(e["wall_s"]) for e in entries if e.get("wall_s") is not None]
            costs = [float((e.get("telemetry") or {}).get("cost_usd") or 0.0) for e in entries]
            v_ad = sum(1 for e in entries if is_verified_adopted(e))
            r_ad = sum(1 for e in entries if is_adopted(e))
            summary_prefix = (
                f"n={len(scores)} (ok={len(entries)},to={len(t_outs)}) "
                f"mean={m_s:.4f}+/-{sd_s:.4f} "
                f"wall={statistics.mean(walls) if walls else float('nan'):.1f}s "
                f"cost=${statistics.mean(costs) if costs else 0.0:.4f}"
            )
            if arm in ("sdk", "cli", "mcp"):
                summary_prefix += f" v_ad={v_ad}/{len(entries)} r_ad={r_ad}/{len(entries)}"
            parts = []
            for e in entries:
                tel = e.get("telemetry") or {}
                parts.append(
                    f"r{e['sample']}:{e['s_wb_eff']:.4f}"
                    f"(v={verified_tool_count(e)}/r={raw_tool_count(e)},${tel.get('cost_usd') or 0:.3f},{e.get('wall_s') or 0:.0f}s"
                    f"{',Q' if e.get('quarantined') else ''})"
                )
            for t in t_outs:
                parts.append(f"r{t['sample']}:TO(0.0000)")
            print(f"  {arm:5s}: {summary_prefix} | " + ", ".join(parts))

    print("\n=== TOOL ADOPTION BY ARM & TRACK (VERIFIED vs RAW) ===")
    for arm in ["sdk", "cli", "mcp"]:
        arm_runs = [r for r in runs if r["arm"] == arm]
        ad_v = sum(1 for r in arm_runs if is_verified_adopted(r))
        ad_r = sum(1 for r in arm_runs if is_adopted(r))
        print(
            f"  {arm.upper():3s} overall: verified={ad_v}/{len(arm_runs)} ({100.0*ad_v/max(1,len(arm_runs)):.1f}%) | "
            f"raw={ad_r}/{len(arm_runs)} ({100.0*ad_r/max(1,len(arm_runs)):.1f}%)"
        )
        for tr in ["TR01", "TR02", "TR03", "TR04", "TR05"]:
            tr_runs = [r for r in arm_runs if r["track"] == tr]
            if not tr_runs:
                continue
            tr_v = sum(1 for r in tr_runs if is_verified_adopted(r))
            tr_r = sum(1 for r in tr_runs if is_adopted(r))
            print(
                f"    {tr}: verified={tr_v}/{len(tr_runs)} ({100.0*tr_v/len(tr_runs):.1f}%) | "
                f"raw={tr_r}/{len(tr_runs)} ({100.0*tr_r/len(tr_runs):.1f}%)"
            )

    print("\n=== MULTI-REPLICATE (n>=3) SUMMARY TABLES ===")
    for task, model in tasks_models:
        max_n = max(
            (len(by_tma.get((task, model, arm), [])) + sum(1 for t in timeouts if t["task"] == task and t["model"] == model and t["arm"] == arm))
            for arm in ARMS
        )
        if max_n < 3:
            continue
        print(f"\n[{task} | {model}] (multi-replicate)")
        for arm in ARMS:
            entries = by_tma.get((task, model, arm), [])
            t_outs = [t for t in timeouts if t["task"] == task and t["model"] == model and t["arm"] == arm]
            scores = [float(e["s_wb_eff"]) for e in entries] + [0.0] * len(t_outs)
            if not scores:
                continue
            m_s, sd_s = mean_std(scores)
            walls = [float(e["wall_s"]) for e in entries if e.get("wall_s") is not None]
            costs = [float((e.get("telemetry") or {}).get("cost_usd") or 0.0) for e in entries]
            turns = [int((e.get("telemetry") or {}).get("num_turns") or 0) for e in entries]
            solves = sum(1 for s in scores if s > 0)
            v_ad = sum(1 for e in entries if is_verified_adopted(e))
            print(
                f"  {arm:5s}: n={len(scores)} solves={solves}/{len(scores)} "
                f"mean_S={m_s:.4f}+/-{sd_s:.4f} "
                f"wall={statistics.mean(walls) if walls else float('nan'):.1f}s "
                f"cost=${statistics.mean(costs) if costs else float('nan'):.4f} "
                f"turns={statistics.mean(turns) if turns else float('nan'):.1f} "
                f"v_ad={v_ad}/{len(entries)}"
            )


if __name__ == "__main__":
    main()
