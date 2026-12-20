"""Frozen complete-episode calibration; retain every context and attempt."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback
import numpy as np
import scipy
from scipy.optimize import linprog

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parents[1] / "control_20261214"
sys.path.insert(0, str(PRIOR))
import constrained_generation as original
import learned_control as base
import calibration_core as core

PIN = "abbcfa4572f389597cf30802872cd593e427bea47156466100b4203330ee1263"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_value(value):
    if isinstance(value, F):
        return {"exact": [str(value.numerator), str(value.denominator)], "display": float(value)}
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def persist(value):
    raw = (json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=json_value, allow_nan=False) + "\n").encode()
    compressed = gzip.compress(raw, compresslevel=9, mtime=0)
    temporary = ROOT / "RESULTS.json.gz.tmp"
    temporary.write_bytes(compressed)
    os.replace(temporary, ROOT / "RESULTS.json.gz")
    return {"raw_bytes": len(raw), "raw_sha256": digest(raw), "gzip_bytes": len(compressed), "gzip_sha256": digest(compressed)}


def deterministic_checks(p):
    simultaneous = 3 * p["candidate_count"] * len(p["sample_sizes"])
    exp_lower, term = F(1), F(1)
    for k in range(1, 41):
        term *= F(p["hoeffding_log_upper"], k)
        exp_lower += term
    assert simultaneous == p["simultaneous_one_sided_bounds"]
    assert exp_lower > simultaneous / F(p["alpha"])
    probes = []
    with localcontext() as context:
        context.prec = 180
        for x in (F(-2), F(-7, 10), F(0), F(1, 13), F(4, 5), F(2)):
            lo, hi = core.exp_enclosure(x, p["exp_bits"], p["exp_terms"])
            value = (Decimal(x.numerator) / Decimal(x.denominator)).exp()
            assert Decimal(lo) / Decimal(1 << p["exp_bits"]) <= value <= Decimal(hi) / Decimal(1 << p["exp_bits"])
            probes.append({"x": str(x), "lo": str(lo), "hi": str(hi)})
    radii = {}
    for n in p["sample_sizes"]:
        radius = core.hoeffding_radius(n, p["hoeffding_log_upper"], p["radius_decimal_grid"])
        assert 2 * n * radius**2 >= p["hoeffding_log_upper"]
        assert 2 * n * (radius - F(1, p["radius_decimal_grid"]))**2 < p["hoeffding_log_upper"]
        radii[str(n)] = radius
    return {"bounds": simultaneous, "exp_log_lower": exp_lower, "exponential_probes": probes, "radii": radii}


def lp_review(bounds, mode, exact, tolerance):
    key, sign = ("L", -1) if mode == "expected" else ("M", 1)
    cost = np.array([sign * float(b[key]) for b in bounds])
    result = linprog(cost, A_ub=[[float(b["F"]) for b in bounds]], b_ub=[.1],
                     A_eq=[np.ones(len(bounds))], b_eq=[1.], bounds=(0, None), method="highs-ds",
                     options={"primal_feasibility_tolerance": tolerance, "dual_feasibility_tolerance": tolerance})
    record = {"status": int(result.status), "message": result.message}
    if exact["status"] == "infeasible":
        assert result.status == 2
    else:
        assert result.success
        record.update(weights=result.x.tolist(), objective=float(result.fun),
                      objective_error=abs(float(result.fun) - float(exact["minimization_objective"])),
                      constraint_error=max(abs(float(result.x.sum()) - 1), max(-float(result.x.min()), 0),
                                           max(sum(float(b["F"]) * x for b, x in zip(bounds, result.x)) - .1, 0)))
        assert max(record["objective_error"], record["constraint_error"]) <= tolerance
    return record


def execute(p, attempt, result):
    attempt["deterministic_checks"] = deterministic_checks(p)
    learning = json.loads((PRIOR / "LEARNING_PROTOCOL.json").read_bytes())
    env = base.environment(learning, p["context_count"], p["context_seed"])
    context_hash = digest(env["context"].tobytes())
    assert context_hash == p["context_sha256"]
    attempt["context_sha256"] = context_hash
    quality = np.rint(100 * env["utility"]).astype(int)
    graph = original.graph(p["horizon"])
    assert len(graph["nodes"]) == p["node_count"]
    old = json.loads((PRIOR / "CONSTRAINED_RESULTS.json").read_bytes())["attempts"][0]
    robust = json.loads((PRIOR / "ROBUSTNESS_RESULTS.json").read_bytes())["attempts"][0]
    assert old["status"] == robust["status"] == "complete"
    nominal = next(row for row in robust["reachability"] if row["delta"] == 0)
    for c, previous in enumerate(old["contexts"]):
        assert previous["context_index"] == c
        record = {"context_index": c, "old_classification": previous["classification"], "candidates": [], "selections": []}
        attempt["contexts"].append(record)
        candidates = []
        for mode in ("expected", "entropic"):
            saved = previous["profiles"][mode]
            if saved["status"] == "optimal":
                candidates.append((mode, original.decode_policy(saved["policy"], graph)))
        oracle = np.zeros((len(graph["nodes"]), 5))
        for i, (counts, state) in enumerate(graph["nodes"]):
            remaining = p["horizon"] - sum(counts)
            action = nominal["actions"][c][remaining - 1][state] if remaining else 0
            oracle[i, action] = 1
        candidates.append(("nominal_quality", oracle))
        record["unavailable_candidates"] = [m for m in ("expected", "entropic") if not any(name == m for name, _ in candidates)]
        kernel_cdf, kernel_counts = core.cdf_counts(env["kernel"][c], p["cdf_bits"])
        record["kernel_counts_sha256"] = digest(kernel_counts.astype("<i8").tobytes())
        observable = core.terminal_observables(graph, env["context"][c], quality, env["emit"], p["exp_bits"], p["exp_terms"])
        for k, (name, policy) in enumerate(candidates):
            policy_cdf, policy_counts = core.cdf_counts(policy, p["cdf_bits"])
            truth, mass, total = core.population(graph, policy_counts, kernel_counts, observable, p["cdf_bits"], p["horizon"], p["exp_bits"])
            seed = [p["episode_seed"], c, k]
            terminal, draws = core.sample_episodes(graph, policy_cdf, kernel_cdf, max(p["sample_sizes"]), seed, p["cdf_bits"], p["horizon"])
            candidate = {"name": name, "seed_sequence": seed, "policy_counts_sha256": digest(policy_counts.astype("<i8").tobytes()),
                         "draws_sha256": digest(draws.astype("<i8").tobytes()), "terminal_ids_sha256": digest(terminal.astype("<i8").tobytes()),
                         "population": truth, "population_denominator": str(total), "population_histogram": [[i, str(x)] for i, x in enumerate(mass) if x], "looks": []}
            record["candidates"].append(candidate)
            attempt["evaluated_candidates"] += 1
            attempt["unique_episodes"] += len(terminal)
            for n in p["sample_sizes"]:
                histogram = np.bincount(terminal[:n], minlength=len(graph["nodes"]))
                sample = core.statistics(histogram, n, observable, p["exp_bits"])
                radius = core.hoeffding_radius(n, p["hoeffding_log_upper"], p["radius_decimal_grid"])
                bounds = core.confidence_bounds(sample, radius)
                coverage = {"F": truth["F"] <= bounds["F"], "L": truth["L"] >= bounds["L"], "M_upper_proxy": truth["M_hi"] <= bounds["M"]}
                attempt["coverage_violations"] += sum(not x for x in coverage.values())
                candidate["looks"].append({"n": n, "terminal_histogram": [[i, int(x)] for i, x in enumerate(histogram) if x],
                                           "sample": sample, "radius": radius, "bounds": bounds, "coverage": coverage})
        for look, n in enumerate(p["sample_sizes"]):
            bounds = [candidate["looks"][look]["bounds"] for candidate in record["candidates"]]
            for mode in ("expected", "entropic"):
                selection = core.exact_pool(bounds, mode)
                selection.update(n=n, mode=mode, independent_lp=lp_review(bounds, mode, selection, p["lp_tolerance"]))
                attempt["lp_checks"] += 1
                if selection["status"] == "optimal":
                    population = {key: sum(w * candidate["population"][key] for w, candidate in zip(selection["weights"], record["candidates"])) for key in ("F", "L", "M_lo", "M_hi")}
                    selection["population"] = population
                    selection["quality_violated"] = population["F"] > F(1, 10)
                    attempt["selected_quality_violations"] += int(selection["quality_violated"])
                record["selections"].append(selection)
        if (c + 1) % 16 == 0:
            persist(result)
    assert attempt["evaluated_candidates"] == p["candidate_count"] and len(attempt["contexts"]) == p["context_count"]
    for n in p["sample_sizes"]:
        rows = [s for r in attempt["contexts"] for s in r["selections"] if s["n"] == n and s["status"] == "optimal"]
        expected = [s for s in rows if s["mode"] == "expected"]
        entropic = [s for s in rows if s["mode"] == "entropic"]
        assert len(expected) == len(entropic)
        mean = lambda values: float(np.mean(values)) if values else None
        attempt["summaries"].append({"n": n, "qualified_contexts": len(expected),
            "expected_bound_mean": mean([float(s["bounds"]["L"]) for s in expected]),
            "expected_population_mean": mean([float(s["population"]["L"]) for s in expected]),
            "entropic_bound_mean_display": mean([-.5 * math.log(float(s["bounds"]["M"])) for s in entropic]),
            "entropic_population_mean_display": mean([-.5 * math.log(float(s["population"]["M_hi"])) for s in entropic])})


def write_report(attempt, receipt):
    rows = ["# 完整 episode 校准与可校准候选组合", "", f"执行状态：**{attempt['status']}**。",
            f"冻结代码：`{attempt['freeze_commit']}`。协议 SHA-256：`{PIN}`。", "",
            "在既有 128 个有限研究 context 上，对预先固定的候选策略使用新 episode 校准。",
            "状态是四动作调用计数与 16 个质量状态；没有媒体生成、生成器训练或新输入泛化评价。",
            "控制器和 kernel 使用 2^40 整数 CDF；结果对应这一明确的量化执行分布。", "",
            "每个候选一次生成最大样本量；两个预定查看点共享前缀，已共同分配统计失准预算。",
            "所有期望收益、失败率、指数矩界同时覆盖，随后按界选择 root mixture；真实有限模型值仅用于事后核验。", "",
            "| 每候选 episode | 可校准 context | 期望界均值 | 期望真实均值 | 风险 CE 界均值 | 人口指数矩上包络的 CE 均值 |",
            "|---:|---:|---:|---:|---:|---:|"]
    for row in attempt.get("summaries", []):
        rows.append(f"| {row['n']} | {row['qualified_contexts']} / 128 | {row['expected_bound_mean']} | {row['expected_population_mean']} | {row['entropic_bound_mean_display']} | {row['entropic_population_mean_display']} |")
    rows.extend(["", "均值只描述该行通过校准的 context；不把不同可用集合的均值差当成同样本收益提升。",
                 f"完整 episode 数：{attempt.get('unique_episodes', 0)}；候选数：{attempt.get('evaluated_candidates', 0)}；",
                 f"独立 LP 核对：{attempt.get('lp_checks', 0)}；观测到的置信界失准：{attempt.get('coverage_violations', 0)}；",
                 f"已选组合的真实质量违约：{attempt.get('selected_quality_violations', 0)}。", "",
                 "理论以独立 episode 为统计单位。PCG64 数值实验没有证明伪随机流等同于真实独立外部数据。",
                 "单次实验无失准不能证明总体失准概率。校准不解决输入 Markov 性、真实成本、允许 alphabet 或模型表示问题。", "",
                 f"无损原始结果：`RESULTS.json.gz`，压缩 SHA-256 `{receipt['gzip_sha256']}`。",
                 f"实际墙时 {attempt.get('wall_seconds', 0):.3f} 秒；进程 CPU {attempt.get('cpu_seconds', 0):.3f} 秒。"])
    if attempt.get("error"):
        rows.extend(["", "失败完整保留。", "```text", attempt["error"], "```"])
    (ROOT / "REPORT_ZH.md").write_text("\n".join(rows) + "\n")


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-commit", required=True)
    freeze = parser.parse_args().freeze_commit
    if len(freeze) != 40 or any(x not in "0123456789abcdef" for x in freeze):
        raise ValueError("A full published commit ID is required")
    raw = (ROOT / "PROTOCOL.json").read_bytes()
    if digest(raw) != PIN:
        raise ValueError("Protocol is not the frozen byte sequence")
    p = json.loads(raw)
    repo = Path(subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], text=True).strip())
    for name in p["source_files"]:
        path = ROOT / name
        frozen = subprocess.check_output(["git", "-C", str(repo), "show", freeze + ":" + path.relative_to(repo).as_posix()])
        if path.read_bytes() != frozen:
            raise ValueError("File differs from published freeze commit: " + name)
    inputs = {name: digest((PRIOR / name).read_bytes()) for name in p["inputs"]}
    if inputs != p["inputs"] or digest((ROOT / "calibration_core.py").read_bytes()) != p["core_sha256"]:
        raise ValueError("Frozen input/core bytes differ")
    archive = ROOT / "RESULTS.json.gz"
    result = json.loads(gzip.decompress(archive.read_bytes())) if archive.exists() else {"schema": "hepta.ndu.episode-calibration.v1", "attempts": []}
    if any(a["status"] == "running" for a in result["attempts"]):
        raise ValueError("Recover the existing running attempt first")
    attempt = {"number": len(result["attempts"]) + 1, "status": "running", "freeze_commit": freeze,
               "started_utc": datetime.now(timezone.utc).isoformat(), "protocol_sha256": PIN, "input_sha256": inputs,
               "source_sha256": {name: digest((ROOT / name).read_bytes()) for name in p["source_files"]},
               "runtime": {"python": platform.python_version(), "platform": platform.platform(), "numpy": np.__version__, "scipy": scipy.__version__},
               "contexts": [], "evaluated_candidates": 0, "unique_episodes": 0, "lp_checks": 0, "coverage_violations": 0,
               "selected_quality_violations": 0, "training_updates": 0, "summaries": []}
    result["attempts"].append(attempt)
    persist(result)
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        execute(p, attempt, result)
        assert inputs == {name: digest((PRIOR / name).read_bytes()) for name in p["inputs"]}
        assert attempt["source_sha256"] == {name: digest((ROOT / name).read_bytes()) for name in p["source_files"]}
        attempt["status"] = "complete"
    except Exception:
        attempt["status"], attempt["error"] = "failed", traceback.format_exc()
    finally:
        attempt.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
                       peak_process_rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       peak_process_rss_unit="bytes" if sys.platform == "darwin" else "KiB")
        receipt = persist(result)
        (ROOT / "RECEIPT.json").write_text(json.dumps({"schema": "hepta.ndu.episode-calibration.receipt.v1", "attempt": attempt["number"], **receipt}, indent=2) + "\n")
        write_report(attempt, receipt)
    print(json.dumps({k: attempt[k] for k in ("status", "evaluated_candidates", "unique_episodes", "lp_checks", "coverage_violations", "selected_quality_violations", "summaries", "wall_seconds")}, ensure_ascii=False))
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
