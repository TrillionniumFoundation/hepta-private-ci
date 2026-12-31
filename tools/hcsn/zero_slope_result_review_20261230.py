"""Standard-library audit of saved oracle numbers; no formulas or solvers."""

import argparse
from collections import Counter
from decimal import Decimal as D, localcontext
import gzip
import hashlib
import json
import math
from pathlib import Path

OUTPUTS = ("M", "JT", "F1")
PINS = {"oracle.py": "9dffde2a4575ba3a60407ff1b4c2c636d0bafbf0345932f8eaba5a7dfc415ab3",
        "qualify.py": "5317287e5f60415b48f9fb59599481ee9eb7dbe3f0e4256866b27f388a9febf6",
        "README.md": "62c814391c461cc6ae30493417f65a44bd5ab21e54b36ae7f5be53eff71c4b8f"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def close_float(actual, expected):
    return (type(actual) in (float, int) and math.isfinite(actual) and math.isfinite(expected)
            and abs(actual-expected) <= 4*max(math.ulp(float(actual)), math.ulp(float(expected))))


def metric(value, decimal_reference):
    reference, observed = D(decimal_reference), D.from_float(float(value))
    absolute = abs(observed-reference)
    scale = max(D(1), abs(observed), abs(reference))
    return {"absolute_error": float(absolute), "scale": float(scale),
            "scaled_error": float(absolute/scale), "reference_rounded_binary64": float(reference)}


class Audit:
    def __init__(self):
        self.counts, self.failures = Counter(), []

    def check(self, name, passed, detail=None):
        self.counts["total"] += 1
        self.counts["passed" if passed else "failed"] += 1
        if not passed:
            self.failures.append({"name": name, "detail": detail})


def expected_records(P):
    records = [(name, "") for name in ("frozen_source_identity", "protocol_frozen", "protocol_contract",
                                       "previous_carrier_identity", "previous_raw_identity", "previous_result_scope")]
    for spec in P["families"]:
        names = ["result_layout", "all_readouts_and_terms_finite", "scipy_quad_return_and_estimate",
                 "mp_quad_return_and_estimate", "quadrature_callback_counts_match"]
        names += [key+"_readout_numeric_cross" for key in OUTPUTS]
        names += [key+"_term_"+str(n)+"_numeric_cross" for n in range(1, 9) for key in ("M", "JT")]
        names += ["family_execution_completed"]
        records.extend((name, spec["family"]) for name in names)
    for spec in P["families"]:
        for s, u in P["points"]:
            label = spec["family"]+"/s="+str(s)+"/u="+str(u)
            names = ("point_layout", "point_values_finite", "point_scipy_quad_success", "point_scipy_callback_count",
                     "volterra_closed_numeric_cross", "volterra_mp_numeric_cross", "closed_mp_numeric_cross", "point_execution_completed")
            records.extend((name, label) for name in names)
    records.extend(("rejected_before_scientific_work", name) for name in P["rejection_names"])
    records.extend(("actual_entry_count", group+"."+name) for group, values in P["expected_execution_counts"].items() for name in values)
    records.extend((name, "") for name in ("all_scipy_callbacks_reconciled", "all_mpmath_callbacks_reconciled",
        "no_torch_import", "source_bytes_unchanged", "previous_carrier_unchanged", "unique_check_identity", "declared_check_count"))
    return records


def walk_comparisons(value, A, maxima, path=""):
    if isinstance(value, dict):
        fields = {"observed", "reference_decimal", "absolute_error", "scale", "scaled_error"}
        if fields <= set(value):
            rebuilt = metric(value["observed"], value["reference_decimal"])
            A.check("saved_comparison_arithmetic", all(close_float(value[key], number) for key, number in rebuilt.items()), path)
            maxima.append({"path": path, **rebuilt})
        if set(value) == {"decimal", "rounded_binary64"}:
            A.check("high_precision_display_rounding", close_float(value["rounded_binary64"], float(D(value["decimal"]))), path)
        for key, item in value.items():
            walk_comparisons(item, A, maxima, path+"/"+key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            walk_comparisons(item, A, maxima, path+"/"+str(index))


def review_family(row, P, A):
    family = row["family"]
    scipy, mp = row["scipy"], row["mpmath"]
    A.check("eight_event_terms", [t["n"] for t in scipy["terms"]] == [t["n"] for t in mp["terms"]] == list(range(1, 9)), family)
    for key, field in (("M", "cumulative_probability_b"), ("JT", "terminal_density_b")):
        terms = [t[field] for t in scipy["terms"]]
        A.check("saved_binary64_finite_sum", close_float(scipy["values"][key], math.fsum(terms)), family+"/"+key)
        decimal_terms = [D(t[field]["decimal"]) for t in mp["terms"]]
        total, stored = sum(decimal_terms, D(0)), D(mp["values"][key]["decimal"])
        allowance = D("1e-76")*max(D(1), sum(map(abs, decimal_terms), D(0)))
        A.check("saved_80_digit_sum_consistency", abs(total-stored) <= allowance, family+"/"+key)
    A.check("first_event_F1_alias", scipy["values"]["F1"] == scipy["terms"][0]["cumulative_probability_b"]
            and mp["values"]["F1"] == mp["terms"][0]["cumulative_probability_b"], family)
    A.check("quad_trace_lengths", len(row["scipy_trace"]) == len(row["mpmath_trace"]) == 8, family)
    for index, (s, m) in enumerate(zip(row["scipy_trace"], row["mpmath_trace"]), start=1):
        A.check("quad_event_binding", s["label"] == m["label"] == "event_"+str(index)
                and s["value"] == scipy["terms"][index-1]["cumulative_probability_b"]
                and m["value_decimal"] == mp["terms"][index-1]["cumulative_probability_b"]["decimal"], family+"/"+str(index))
        A.check("scipy_saved_return", s["status"] == "completed" and not s["warnings"] and not s["messages"]
                and 0 <= s["estimated_absolute_error"] <= P["scipy_quad"]["estimate_gate"]
                and s["reported_neval"] == s["integrand_calls"], family+"/"+str(index))
        A.check("mpmath_saved_return", m["status"] == "completed"
                and 0 <= D(m["estimated_error_decimal"]) <= D(P["mpmath"]["estimate_gate"])
                and m["integrand_calls"] > 0, family+"/"+str(index))
    for key in OUTPUTS:
        stored = row["readout_comparisons"][key]
        A.check("readout_comparison_binding", stored["observed"] == scipy["values"][key]
                and stored["reference_decimal"] == mp["values"][key]["decimal"], family+"/"+key)
    for part, s, m in zip(row["term_comparisons"], scipy["terms"], mp["terms"]):
        A.check("term_comparison_binding", part["n"] == s["n"] == m["n"] and all(
            part[key]["observed"] == s[field] and part[key]["reference_decimal"] == m[field]["decimal"]
            for key, field in (("M", "cumulative_probability_b"), ("JT", "terminal_density_b"))), family+"/"+str(s["n"]))
    return {"family": family, "values": {key: {"scipy": scipy["values"][key], "mpmath_decimal": mp["values"][key]["decimal"],
                              "difference": metric(scipy["values"][key], mp["values"][key]["decimal"])} for key in OUTPUTS}}


def review_grids(raw, previous, A):
    targets = {row["family"]: row["mpmath"]["values"] for row in raw["families"] if "mpmath" in row}
    old = {row["name"]: row for row in previous["cases"]}
    summaries = []
    for grid in raw["saved_grid_diagnostics"]:
        family = grid["family"]
        if family not in targets:
            A.check("grid_target_available", False, family)
            continue
        item = {"family": family, "readouts": {}}
        A.check("four_saved_grids", grid["N"] == [32, 64, 128, 256], family)
        for key in OUTPUTS:
            comparisons, errors = grid["readouts"][key]["comparisons"], []
            A.check("four_grid_comparison_records", len(comparisons) == 4, family+"/"+key)
            for row, N in zip(comparisons, (32, 64, 128, 256)):
                source = old[family+"_N"+str(N)]["gradients"][key]
                A.check("saved_old_b_gradient_binding", row["N"] == N and row["torch_b"] == source["torch"][3]
                        and row["analytic_discrete_b"] == source["reference"][3], family+"/"+key+"/"+str(N))
                for backend, field in (("torch", "torch_vs_continuous"), ("reference", "analytic_discrete_vs_continuous")):
                    rebuilt = metric(source[backend][3], targets[family][key]["decimal"])
                    A.check("continuous_error_recomputed", all(close_float(row[field][k], v) for k, v in rebuilt.items()), family+"/"+key+"/"+str(N)+"/"+backend)
                errors.append(metric(source["torch"][3], targets[family][key]["decimal"])["absolute_error"])
            orders = [math.log2(a)-math.log2(b) if a > 0 and b > 0 and math.isfinite(a+b) else None for a, b in zip(errors[:-1], errors[1:])]
            stored_orders = grid["readouts"][key]["continuous_observed_orders"]
            A.check("observed_order_recomputed", len(stored_orders) == 3 and all(
                value is None and row["value"] is None or value is not None and close_float(row["value"], value)
                for row, value in zip(stored_orders, orders)), family+"/"+key)
            item["readouts"][key] = {"absolute_errors": errors, "observed_orders": orders}
        summaries.append(item)
    return summaries


def markdown(result, digest):
    q = result["qualification"]
    lines = ["# 零斜率连续切向：保存结果独立复核", "",
        f"原资格 {q['checks']} 项、{q['failure_count']} 项失败；标准库保存值审计 {result['review_counts']['total']} 项断言、{len(result['review_failures'])} 项未通过。",
        "本审只读取已保存数值，以 Decimal、math 和标准库重新计算有限和、差值、观测阶及计数；没有新求积、特殊函数、模型、旧网格、BP、有限差分或拟合。原科学失败和本审发现分别保留。", "",
        "## 1. 身份与数值范围", "",
        f"原结果 SHA256 `{result['input']['sha256']}`，{result['input']['bytes']} B。",
        f"冻结协议 SHA256 `{result['protocol_sha256']}`；本审脚本 `{result['script_sha256']}`；本审 JSON `{digest}`。",
        "冻结源、证明文档及旧结果 gzip/原始 JSON 身份分别核对。151 项结构、唯一性和实际保存计数重新核对。本审没有将保存结果审计称为第二次数值资格。",
        "新数值交叉门只比较同一连续解析式的 SciPy 与 mpmath 实现，以及原 Volterra 表达的固定点。它不是第二份数学证明、严格浮点包络或旧网格连续误差门。", "",
        "## 2. 连续 b 导数的保存值", "",
        "| 族 | M_b | JT_b | F1_b |", "| --- | ---: | ---: | ---: |"]
    for row in result["family_reviews"]:
        if "values" in row:
            lines.append("| "+row["family"]+" | "+" | ".join(str(row["values"][key]["scipy"]) for key in OUTPUTS)+" |")
    peak = result["maximum_numerical_cross_difference"]
    if peak:
        lines += ["", f"数值交叉的最大保存 scaled error 为 {peak['scaled_error']}，位置 `{peak['path']}`；绝对差 {peak['absolute_error']}，分母 {peak['scale']}。"]
    lines += ["", "高精度对照从保存的 85 位十进制表示重读，在 Decimal 100 位工作精度下重算；没有重新计算 erfc 或积分。浮点字段一致性使用最多 4 ulp，80 位有限和的保存一致性允许量为 1e−76×max(1,项的绝对值和)，仅覆盖已显示高精度数的归约与显示差，不改变原科学门。", "",
        "## 3. 原八网格的连续 b 误差", "",
        "| 族 | 读出 | N32 | N64 | N128 | N256 |", "| --- | --- | ---: | ---: | ---: | ---: |"]
    for family in result["grid_reviews"]:
        for key in OUTPUTS:
            lines.append("| "+family["family"]+" | "+key+" | "+" | ".join(str(v) for v in family["readouts"][key]["absolute_errors"])+" |")
    lines += ["", "上述量是原 Torch b 梯度对新连续数值参考的绝对差；原解析离散梯度的比较也逐条核对。所有观测阶仅为诊断，不以单次网格变化建立误差包络或均匀阶。新的连续 b 参照没有追写成原 779 项的执行内容。", "",
        "## 4. 工作量与限制", "",
        f"实际保存计数：`{json.dumps(result['execution_counts'], ensure_ascii=False)}`。",
        "核对每个 SciPy neval 与 callback 实际记录、全部求积 trace 与总计数、拒绝前零科学工作以及逐段增量总和。调用和运行时间只核对其保存证据，未重新观察或重测历史执行。",
        f"保存费用：`{json.dumps(result['saved_cost'], ensure_ascii=False)}`；阶段、族、点和进程时间相互嵌套，不能相加。",
        f"保存环境：`{json.dumps(result['saved_environment'], ensure_ascii=False)}`。",
        "本审没有求积节点原始值，因此不能从 callback 计数重建积分。数学来源、数值交叉、旧网格诊断和保存值审计的证据范围保持分开；不推出非零 b 全域 oracle、训练优势或相关随机网络的精确闭合。", ""]
    if result["review_failures"]:
        lines += ["## 5. 审计未通过项", "", "```json", json.dumps(result["review_failures"], ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--expected-raw-sha256", required=True)
    parser.add_argument("--expected-protocol-sha256", required=True)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--markdown-output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.markdown_output.exists() or args.output.resolve() == args.markdown_output.resolve():
        raise FileExistsError("review outputs must be distinct new paths")
    carrier = args.raw.read_bytes()
    original = gzip.decompress(carrier) if args.raw.suffix == ".gz" else carrier
    raw = json.loads(original)
    base = args.repo/"tools/hcsn/zero_slope_oracle_20261230"
    protocol_bytes = (base/"PROTOCOL.json").read_bytes()
    P = json.loads(protocol_bytes)
    A = Audit()
    A.check("raw_identity", sha(original) == args.expected_raw_sha256)
    A.check("protocol_identity", sha(protocol_bytes) == args.expected_protocol_sha256 and P["frozen"] is True)
    A.check("protocol_and_source_pin_binding", raw["protocol"] == P and P["source_sha256"] == PINS)
    sources = {name: (base/name).read_bytes() for name in (*PINS, "PROTOCOL.json")}
    identities = {name: {"bytes": len(data), "sha256": sha(data)} for name, data in sources.items()}
    A.check("four_source_identities", raw["source_sha256"] == {name: row["sha256"] for name, row in identities.items()}
            and all(identities[name]["sha256"] == digest for name, digest in PINS.items()))
    proof = (args.repo/P["mathematical_source"]["path"]).read_bytes()
    A.check("mathematical_source_identity", sha(proof) == P["mathematical_source"]["sha256"])
    old_carrier = (args.repo/P["previous_result"]["repo_relative_path"]).read_bytes()
    old_bytes = gzip.decompress(old_carrier)
    previous = json.loads(old_bytes)
    A.check("previous_result_identity", sha(old_carrier) == P["previous_result"]["gzip_sha256"]
            and sha(old_bytes) == P["previous_result"]["original_sha256"]
            and raw["previous_result"]["carrier_sha256"] == sha(old_carrier)
            and raw["previous_result"]["original_sha256"] == sha(old_bytes))
    records = raw["check_records"]
    pairs = [(row["name"], row["detail"]) for row in records]
    A.check("151_unique_predeclared_records", pairs == expected_records(P) and len(pairs) == len(set(pairs)) == 151
            and raw["checks"] == P["expected_total_checks"] == 151)
    failures = [row for row in records if not row["passed"]]
    A.check("original_failure_list", raw["failures"] == failures and raw["all_passed"] is (not failures)
            and all(type(row["passed"]) is bool for row in records))
    record_map = {(row["name"], row["detail"]): row for row in records}
    families, grids, metrics = [], [], []
    with localcontext() as context:
        context.prec = 100
        try:
            walk_comparisons(raw, A, metrics)
        except Exception as exc:
            A.check("comparison_review_completed", False, {"type": type(exc).__name__, "message": str(exc)})
        for row in raw["families"]:
            try:
                families.append(review_family(row, P, A))
                family = row["family"]
                for key in OUTPUTS:
                    passed = metric(row["scipy"]["values"][key], row["mpmath"]["values"][key]["decimal"])["scaled_error"] <= P["numeric_cross_scaled_tolerance"]
                    A.check("saved_readout_gate_decision", record_map[(key+"_readout_numeric_cross", family)]["passed"] is passed, family+"/"+key)
            except Exception as exc:
                A.check("family_review_completed", False, {"family": row.get("family"), "type": type(exc).__name__, "message": str(exc)})
        try:
            grids = review_grids(raw, previous, A)
        except Exception as exc:
            A.check("grid_review_completed", False, {"type": type(exc).__name__, "message": str(exc)})
        for row in raw["volterra_points"]:
            try:
                label, observed = row["label"], row["scipy"]
                A.check("volterra_saved_sum", close_float(observed["volterra_sum"], math.fsum((observed["source_b"], observed["convolution_b"]))), label)
                A.check("volterra_point_target_binding", observed["a"] == row["a"] and observed["s"] == row["s"]
                        and observed["u"] == row["u"] and observed["t"] == row["s"]+row["u"], label)
                A.check("volterra_convolution_trace", len(row["scipy_trace"]) == 1
                        and row["scipy_trace"][0]["value"] == observed["convolution_b"], label)
                for key, comparison in row["comparisons"].items():
                    expected_observed = observed["closed"] if key == "closed_mp" else observed["volterra_sum"]
                    A.check("point_comparison_observed_binding", comparison["observed"] == expected_observed, label+"/"+key)
                    if key == "volterra_closed":
                        A.check("point_comparison_target_binding", float(D(comparison["reference_decimal"])) == observed["closed"], label+"/"+key)
                    else:
                        A.check("point_comparison_target_binding", comparison["reference_decimal"] == row["mpmath_closed"]["decimal"], label+"/"+key)
                    passed = metric(comparison["observed"], comparison["reference_decimal"])["scaled_error"] <= P["numeric_cross_scaled_tolerance"]
                    A.check("saved_point_gate_decision", record_map[(key+"_numeric_cross", label)]["passed"] is passed, label+"/"+key)
            except Exception as exc:
                A.check("point_review_completed", False, {"label": row.get("label"), "type": type(exc).__name__, "message": str(exc)})
    expected_family_order = [row["family"] for row in P["families"]]
    A.check("two_family_order", [row["family"] for row in raw["families"]] == expected_family_order)
    A.check("eight_point_order", [(row["family"], row["s"], row["u"]) for row in raw["volterra_points"]]
            == [(family, s, u) for family in expected_family_order for s, u in P["points"]])
    totals = {group: {key: 0 for key in values} for group, values in raw["execution_counts"].items()}
    for row in raw["families"]+raw["volterra_points"]+raw["rejections"]:
        for group, values in row["entry_count_deltas"].items():
            for key, value in values.items():
                A.check("nonnegative_counter_delta", type(value) is int and value >= 0, group+"/"+key)
                totals[group][key] += value
    A.check("saved_counter_increment_sums", totals == raw["execution_counts"])
    for group, values in P["expected_execution_counts"].items():
        for key, target in values.items():
            passed = raw["execution_counts"][group][key] == target
            A.check("saved_counter_gate_decision", record_map[("actual_entry_count", group+"."+key)]["passed"] is passed, group+"/"+key)
    A.check("eight_rejection_order", [row["name"] for row in raw["rejections"]] == P["rejection_names"])
    for row in raw["rejections"]:
        key = row["method"]+"_attempts"
        delta = row["entry_count_deltas"]
        valid = ((row.get("exception") or {}).get("type") in ("TypeError", "ValueError")
                 and all(value == (1 if name == key else 0) for name, value in delta["oracle"].items())
                 and not any(delta["qualification"].values()))
        A.check("saved_rejection_before_work", row["passed"] is valid and record_map[("rejected_before_scientific_work", row["name"])]["passed"] is valid, row["name"])
    scipy_traces = [trace for row in raw["families"]+raw["volterra_points"] for trace in row.get("scipy_trace", [])]
    mp_traces = [trace for row in raw["families"] for trace in row.get("mpmath_trace", [])]
    A.check("24_scipy_quadratures", len(scipy_traces) == 24)
    A.check("16_mp_quadratures", len(mp_traces) == 16)
    A.check("scipy_reported_neval_matches_callbacks", all(row.get("reported_neval") == row.get("integrand_calls") for row in scipy_traces))
    A.check("scipy_total_callbacks", sum(row["integrand_calls"] for row in scipy_traces) == raw["execution_counts"]["oracle"]["scipy_integrand_calls"])
    A.check("mp_total_callbacks", sum(row["integrand_calls"] for row in mp_traces) == raw["execution_counts"]["qualification"]["mp_integrand_calls"])
    for row in raw["families"]+raw["volterra_points"]:
        label = row.get("family", row.get("label"))
        for key in ("wall_seconds", "cpu_seconds"):
            traces = row.get("scipy_trace", [])+row.get("mpmath_trace", [])
            children = [trace["cost"][key] for trace in traces]
            A.check("nested_quadrature_cost", all(math.isfinite(v) and v >= 0 for v in children)
                    and math.fsum(children) <= math.nextafter(row["cost"][key], math.inf), str(label)+"/"+key)
    for key in ("wall_seconds", "cpu_seconds"):
        A.check("nested_process_cost", math.fsum(row["cost"][key] for row in raw["families"]+raw["volterra_points"])
                <= raw["cost"][key+"_before_result_write"], key)
    environment = raw["environment"]
    A.check("saved_execution_profile", environment["device"] == "cpu" and environment["scipy_dtype"] == "float64"
            and environment["mpmath_working_dps_observed"] == 80 and environment["torch_imported"] is False)
    A.check("input_bytes_unchanged", args.raw.read_bytes() == carrier)
    A.check("sources_unchanged_during_review", all((base/name).read_bytes() == data for name, data in sources.items()))
    numeric_metrics = [row for row in metrics if not row["path"].startswith("/saved_grid_diagnostics/")]
    result = {"schema": "hepta.hcsn.zero-slope-oracle-saved-review.v1",
        "scope": "Saved-value arithmetic and identity only; no new formula, special-function, quadrature, old-grid or BP evaluation.",
        "script_sha256": sha(Path(__file__).read_bytes()),
        "input": {"path": str(args.raw), "bytes": len(original), "sha256": sha(original),
                  "carrier_bytes": len(carrier), "carrier_sha256": sha(carrier)},
        "protocol_sha256": sha(protocol_bytes), "source_identities": identities,
        "mathematical_source_sha256": sha(proof),
        "qualification": {"checks": raw["checks"], "failure_count": len(failures), "failures": failures},
        "all_review_assertions_passed": not A.failures, "review_counts": dict(A.counts), "review_failures": A.failures,
        "family_reviews": families, "grid_reviews": grids,
        "maximum_numerical_cross_difference": max(numeric_metrics, key=lambda r: r["scaled_error"], default=None),
        "execution_counts": raw["execution_counts"], "saved_cost": raw["cost"], "saved_environment": environment,
        "scientific_calls": {"imports": 0, "formulas": 0, "quadratures": 0, "old_grid_forwards": 0, "backward": 0, "fits": 0},
        "limits": ["Quadrature nodes and function values were not saved, so integrals cannot be reconstructed from traces.",
                   "Reported quadrature errors and high-precision agreement are not rigorous enclosures.",
                   "Historical runtime and native execution are checked only through their retained records."]}
    payload = (json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
    report = markdown(result, sha(payload)).encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle:
        handle.write(payload)
    with args.markdown_output.open("xb") as handle:
        handle.write(report)
    print(json.dumps({"all_review_assertions_passed": not A.failures, "review_assertions": A.counts["total"], "review_failures": len(A.failures),
        "qualification_failures": len(failures), "json": {"bytes": len(payload), "sha256": sha(payload)},
        "markdown": {"bytes": len(report), "sha256": sha(report)}}, ensure_ascii=False))
    return 0 if not A.failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
