"""Read-only audit of saved numbers; no scientific imports or model execution."""

import argparse
import builtins
from collections import Counter
from fractions import Fraction as Q
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct

PARAMETERS = ("x", "sigma", "a", "b")
OUTPUTS = ("M", "JT", "F1")
EXPECTED_SOURCES = {
    "operator.py": "2dc81578f95aa8964a986f07a68b824bd03892d09fffa94aa84ee6f62e5d4a91",
    "reference.py": "49db3e7b5eda20d5d6ed9ff68191c29fc22ef5bb8291a3fe70673c7c76ecc24f",
    "cases.py": "0f53265eec6cdb720f85818fc14f7fd4f97b3961c81633e849475dbc4b9af9a9",
    "rejections.py": "1ff9b5b9ef714f4f010681ad60bf3533fb84d985a1f51ad4b8618da02cfb294a",
    "qualify.py": "16eec5804c517fd51dbe3d5a08791d4e43d7fee2a661922ccf97ad4cdafee371",
    "README.md": "756c6065fe1f19815f10d1749ba455f92aa3ab1e5bebeb4d1ff279514a4501a8",
    "frozen_renewal_reference.py": "b76d350ebca15e3c3fb2e09afdf83e621fc8cf57b40d29860856d2564082dc5f",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_load(data):
    def invalid(value):
        raise ValueError("nonstandard JSON constant: " + value)
    return json.loads(data, parse_constant=invalid)


def number(value):
    if type(value) in (int, float):
        return float(value)
    if isinstance(value, dict) and set(value) == {"nonfinite"}:
        return {"nan": float("nan"), "+inf": float("inf"), "-inf": -float("inf")}[value["nonfinite"]]
    raise TypeError("expected a stored numeric value")


def clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": "nan" if math.isnan(value) else ("+inf" if value > 0 else "-inf")}
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [clean(item) for item in value]
    return value


def same(observed, expected):
    """Four ulps for saved arithmetic consistency, not a scientific gate change."""
    if isinstance(expected, dict):
        return isinstance(observed, dict) and all(k in observed and same(observed[k], v) for k, v in expected.items())
    if isinstance(expected, (tuple, list)):
        return isinstance(observed, (tuple, list)) and len(observed) == len(expected) and all(same(a, b) for a, b in zip(observed, expected))
    if type(expected) is float:
        try:
            value = number(observed)
        except (TypeError, ValueError):
            return False
        if not math.isfinite(expected) or not math.isfinite(value):
            return value == expected or (math.isnan(value) and math.isnan(expected))
        return abs(value-expected) <= 4*max(math.ulp(value), math.ulp(expected))
    return type(observed) is type(expected) and observed == expected


class Audit:
    def __init__(self, records):
        self.counts, self.failures = Counter(), []
        self.records = {(row["name"], row["detail"]): row for row in records}

    def check(self, name, passed, detail=None):
        self.counts["total"] += 1
        self.counts["passed" if passed else "failed"] += 1
        if not passed:
            self.failures.append({"name": name, "detail": detail})

    def status(self, name, detail, expected):
        record = self.records.get((name, detail))
        self.check("stored_gate_decision", record is not None and record["passed"] is bool(expected),
                   {"name": name, "detail": detail, "recomputed": bool(expected)})


def metric(a, b, scalar=False):
    a, b = list(map(number, a)), list(map(number, b))
    if len(a) != len(b) or not a or not all(math.isfinite(v) for v in a+b):
        return {"finite_and_same_shape": False, "scaled_max": float("inf"),
                "absolute_max": float("inf"), "coordinate": None}, []
    absolute = [abs(x-y) for x, y in zip(a, b)]
    scales = [max(1.0, abs(x), abs(y)) for x, y in zip(a, b)]
    errors = [d/s for d, s in zip(absolute, scales)]
    k = max(range(len(errors)), key=errors.__getitem__)
    return {"finite_and_same_shape": True, "scaled_max": errors[k],
            "absolute_max": max(absolute), "coordinate": [] if scalar else [k],
            "observed_at_scaled_max": a[k], "reference_at_scaled_max": b[k],
            "absolute_at_scaled_max": absolute[k], "scale_at_scaled_max": scales[k]}, errors


def gauge(parameters, gradient):
    products = [number(p)*number(g) for p, g in zip(parameters, gradient)]
    if not all(math.isfinite(v) for v in products):
        return {"products": products, "residual": None, "scale": None, "scaled_error": float("inf")}
    residual = math.fsum(products)
    scale = max(1.0, math.fsum(map(abs, products)))
    return {"products": products, "residual": residual, "scale": scale, "scaled_error": abs(residual)/scale}


def order(first, second):
    if not math.isfinite(first) or not math.isfinite(second):
        return {"value": None, "reason": "nonfinite difference"}
    if first <= 0.0 or second <= 0.0:
        return {"value": None, "reason": "zero difference; logarithmic order undefined"}
    return {"value": math.log2(first)-math.log2(second), "reason": "diagnostic only"}


def reduction(values, observed, N):
    """Exact real sum of saved binary64 values, with a reduction-only allowance."""
    terms = [Q.from_float(number(v)) for v in values[:-1]]
    exact = Q(2, N)*sum(terms, Q(0))
    absolute_sum = Q(2, N)*sum(map(abs, terms), Q(0))
    u, operations = Q(1, 2**53), N+1
    gamma = operations*u/(1-operations*u)
    allowance = gamma*absolute_sum+(N+2)*Q(1, 2**1074)
    error = abs(Q.from_float(number(observed))-exact)
    return {"exact_saved_input_sum_rounded_to_float": float(exact),
            "absolute_discrepancy_from_exact_saved_sum": float(error),
            "binary64_reduction_allowance": float(allowance), "within_allowance": error <= allowance,
            "scope": "Saved-vector reduction consistency; not a solver or continuous-error bound."}


def expected_records(P):
    result = [(name, "") for name in ("frozen_source_identity", "predeclared_protocol_frozen",
                                      "case_layout_matches_protocol", "rejection_layout_matches_protocol")]
    base = ("output_shapes", "fixed_grid_metadata", "execution_profile_and_original_parameter_graph",
            "finite_forward_and_reference_arrays", "upper_triangle_including_diagonal_zero",
            "initial_density_zero", "first_passage_nonnegative", "renewal_flux_nonnegative",
            "F1_probability_bounds", "M_count_bounds", "M_at_least_F1")
    for case in P["cases"]:
        names = list(base)+[k+"_complete_array_discrete_match" for k in ("F", "J")]
        names += [backend+"_"+key+"_discrete_residual" for backend in ("torch", "reference") for key in ("F", "J")]
        for key in OUTPUTS:
            names += [key+suffix for suffix in ("_readout_discrete_match", "_gradient_finite",
                       "_gradient_discrete_match", "_torch_scale_gauge", "_reference_scale_gauge")]
        if case["constant_drift"]:
            names += ["constant_first_passage_nodes_match_inverse_gaussian", "constant_continuous_diagnostics_finite"]
        names.append("case_execution_completed")
        result.extend((name, case["name"]) for name in names)
    result.extend(("rejected_before_scientific_work", name) for name in P["rejection_names"])
    result.extend(("actual_entry_count", group+"."+key) for group, rows in P["expected_execution_counts"].items() for key in rows)
    result.extend((name, "") for name in ("source_bytes_unchanged", "unique_check_identity", "declared_check_count"))
    return result


def check_matrix_declaration(A, entry, shape, label):
    elements, digest = math.prod(shape), entry.get("sha256", "")
    A.check("matrix_summary_format_only", entry.get("shape") == shape and entry.get("elements") == elements
            and entry.get("bytes") == 8*elements and len(digest) == 64
            and all(c in "0123456789abcdef" for c in digest)
            and entry.get("encoding") == "little-endian IEEE754 binary64, C row-major", label)
    A.check("matrix_minmax_declaration_only", type(entry.get("all_finite")) is bool
            and (not entry["all_finite"] or (math.isfinite(number(entry["min"]))
                 and math.isfinite(number(entry["max"])) and number(entry["min"]) <= number(entry["max"]))), label)


def check_declared_peak(A, peak, label, shape=None):
    if peak.get("coordinate") is None:
        A.check("nonfinite_peak_declared", peak.get("finite_and_same_shape") is False, label)
        return
    if shape is not None:
        coordinate = peak["coordinate"]
        A.check("saved_peak_coordinate_layout", len(coordinate) == len(shape)
                and all(type(i) is int and 0 <= i < size for i, size in zip(coordinate, shape)), label)
    rebuilt, _ = metric([peak["observed_at_scaled_max"]], [peak["reference_at_scaled_max"]], True)
    A.check("saved_peak_point_arithmetic_only", same(peak, {key: rebuilt[key] for key in
            ("scaled_max", "absolute_at_scaled_max", "scale_at_scaled_max")})
            and number(peak["absolute_max"]) >= number(peak["absolute_at_scaled_max"]), label)


def recompute_grids(rows, targets, P):
    by_name, output = {row["name"]: row for row in rows}, []
    for family in ("neutral", "constant_negative", "ramp_up", "ramp_down"):
        members = [by_name.get(f"{family}_N{N}") for N in P["N_values"]]
        if any(row is None or any(k not in row.get("gradients", {}) for k in OUTPUTS) for row in members):
            output.append({"family": family, "status": "incomplete_saved_cases"})
            continue
        constant = family in ("neutral", "constant_negative")
        item = {"family": family, "N": P["N_values"], "constant_drift": constant, "readouts": {}}
        for key in OUTPUTS:
            vals = [number(row["values"]["torch"][key]) for row in members]
            changes = [abs(vals[i+1]-vals[i]) for i in range(3)]
            grads = [list(map(number, row["gradients"][key]["torch"])) for row in members]
            gd = [max(abs(b-a) for a, b in zip(grads[i], grads[i+1])) for i in range(3)]
            entry = {"values": vals, "successive_absolute_changes": changes,
                     "self_difference_orders": [order(changes[i], changes[i+1]) for i in range(2)],
                     "gradient_successive_max_absolute_changes": gd,
                     "gradient_self_difference_orders": [order(gd[i], gd[i+1]) for i in range(2)],
                     "gradient_coordinates": {}}
            target = targets.get(family, {})
            for coordinate, name in enumerate(PARAMETERS):
                seq = [g[coordinate] for g in grads]
                diffs = [abs(seq[i+1]-seq[i]) for i in range(3)]
                part = {"values": seq, "successive_absolute_changes": diffs,
                        "self_difference_orders": [order(diffs[i], diffs[i+1]) for i in range(2)]}
                if constant and coordinate < 3 and target.get("status") == "completed":
                    truth = number(target["gradients"][key][coordinate])
                    errors = [abs(v-truth) for v in seq]
                    part.update(continuous_reference=truth, continuous_absolute_errors=errors,
                                continuous_observed_orders=[order(errors[i], errors[i+1]) for i in range(3)])
                entry["gradient_coordinates"][name] = part
            if constant and target.get("status") == "completed":
                errors = [abs(v-number(target["values"][key])) for v in vals]
                grad_errors = [max(abs(g[j]-number(target["gradients"][key][j])) for j in range(3)) for g in grads]
                entry.update(continuous_absolute_errors=errors,
                    continuous_observed_orders=[order(errors[i], errors[i+1]) for i in range(3)],
                    continuous_x_sigma_a_gradient_max_errors=grad_errors,
                    continuous_gradient_observed_orders=[order(grad_errors[i], grad_errors[i+1]) for i in range(3)])
            item["readouts"][key] = entry
        output.append(item)
    return output


def review_case(row, spec, P, targets, A):
    name, N = row["name"], row["N"]
    A.check("case_identity", same(row, spec), name)
    case_records = [record for (record_name, detail), record in A.records.items() if detail == name]
    A.check("case_outcome_fields", row["case_checks_passed"] is all(r["passed"] for r in case_records), name)
    A.status("case_execution_completed", name, row["status"] == "completed")
    trajectory = row["trajectories"]
    series = {key: list(map(number, trajectory[key])) for key in
              ("t", "torch_f0", "reference_f0", "torch_J", "reference_J")}
    A.check("saved_vector_lengths", all(len(v) == N+1 for v in series.values()), name)
    finite = all(math.isfinite(v) for sequence in series.values() for v in sequence)
    A.check("saved_vectors_finite", finite, name)
    if not finite:
        return {"name": name, "status": "nonfinite_saved_vectors"}, [], []
    A.check("exact_dyadic_grid", series["t"] == [float(Q(2*i, N)) for i in range(N+1)], name)
    reviewed = {"name": name, "N": N, "reconstructed_readouts": {}, "gradient_comparisons": {},
                "saved_vector_sha256": {key: sha(b"".join(struct.pack("<d", v) for v in values))
                                        for key, values in series.items()}}
    for backend in ("torch", "reference"):
        f0, J = series[backend+"_f0"], series[backend+"_J"]
        values = row["values"][backend]
        M, F1 = reduction(J, values["M"], N), reduction(f0, values["F1"], N)
        JT = number(values["JT"]) == J[-1]
        A.check("saved_left_rectangle_M", M["within_allowance"], name+"/"+backend)
        A.check("saved_left_rectangle_F1", F1["within_allowance"], name+"/"+backend)
        A.check("saved_terminal_flux", JT, name+"/"+backend)
        reviewed["reconstructed_readouts"][backend] = {"M": M, "F1": F1, "JT": J[-1], "JT_exact_match": JT}
        check_matrix_declaration(A, row["matrix_summaries"][backend]["F"], [N+1, N+1], name+"/"+backend+"/F")
        declaration = row["matrix_summaries"][backend]["F"]
        A.check("saved_f0_inside_declared_matrix_extrema", number(declaration["min"]) <= min(f0)
                and max(f0) <= number(declaration["max"]), name+"/"+backend)
    check_matrix_declaration(A, row["reference_dF_summary"], [4, N+1, N+1], name+"/reference_dF")
    A.status("initial_density_zero", name, all(series[b+"_J"][0] == series[b+"_f0"][0] == 0 for b in ("torch", "reference")))
    A.status("renewal_flux_nonnegative", name, all(min(series[b+"_J"]) >= 0 for b in ("torch", "reference")))
    A.status("F1_probability_bounds", name, all(0 <= number(v["F1"]) <= 1 for v in row["values"].values()))
    A.status("M_count_bounds", name, all(0 <= number(v["M"]) <= 8 for v in row["values"].values()))
    A.status("M_at_least_F1", name, all(number(v["M"]) >= number(v["F1"]) for v in row["values"].values()))
    f0_error, _ = metric(series["torch_f0"], series["reference_f0"])
    J_error, _ = metric(series["torch_J"], series["reference_J"])
    reviewed.update(first_column_difference=f0_error, full_saved_J_difference=J_error)
    A.check("full_saved_J_comparison", same(row["discrete_comparisons"]["J"], J_error), name)
    A.status("J_complete_array_discrete_match", name, number(row["discrete_comparisons"]["J"]["scaled_max"]) <= P["discrete_scaled_tolerance"])
    full_F_claim = row["discrete_comparisons"]["F"]
    check_declared_peak(A, full_F_claim, name+"/full_F_declared_peak", [N+1, N+1])
    A.check("first_column_error_below_declared_full_F_max", f0_error["scaled_max"] <= math.nextafter(number(full_F_claim["scaled_max"]), math.inf), name)
    A.status("F_complete_array_discrete_match", name, number(full_F_claim["scaled_max"]) <= P["discrete_scaled_tolerance"])
    for backend in ("torch", "reference"):
        for key in ("F", "J"):
            peak = row["residuals"][backend][key]
            check_declared_peak(A, peak, name+"/"+backend+"/"+key+"_declared_residual", [N+1, N+1] if key == "F" else [N+1])
            A.status(backend+"_"+key+"_discrete_residual", name, number(peak["scaled_max"]) <= P["residual_scaled_tolerance"])
    gradients, gauges = [], []
    for key in OUTPUTS:
        comp, _ = metric([row["values"]["torch"][key]], [row["values"]["reference"][key]], True)
        A.check("readout_comparison", same(row["discrete_comparisons"][key], comp), name+"/"+key)
        A.status(key+"_readout_discrete_match", name, number(row["discrete_comparisons"][key]["scaled_max"]) <= P["discrete_scaled_tolerance"])
        stored = row["gradients"][key]
        A.check("gradient_layout", stored["parameter_order"] == list(PARAMETERS)
                and len(stored["torch"]) == len(stored["reference"]) == 4, name+"/"+key)
        grad, errors = metric(stored["torch"], stored["reference"])
        if grad["coordinate"] is not None:
            grad["parameter"] = PARAMETERS[grad["coordinate"][0]]
        A.check("gradient_comparison", same(stored["comparison"], grad), name+"/"+key)
        A.status(key+"_gradient_finite", name, all(math.isfinite(number(v)) for v in stored["torch"]))
        A.status(key+"_gradient_discrete_match", name, number(stored["comparison"]["scaled_max"]) <= P["gradient_scaled_tolerance"])
        reviewed["gradient_comparisons"][key] = {"maximum": grad, "coordinate_scaled_errors": errors, "gauge": {}}
        gradients.append(dict(case=name, readout=key, **grad))
        for backend in ("torch", "reference"):
            rebuilt = gauge(spec["parameters"], stored[backend])
            A.check("scale_gauge_recomputed", same(stored["scale_gauge"][backend], rebuilt), name+"/"+key+"/"+backend)
            A.status(key+"_"+backend+"_scale_gauge", name, number(stored["scale_gauge"][backend]["scaled_error"]) <= P["scale_gauge_scaled_tolerance"])
            reviewed["gradient_comparisons"][key]["gauge"][backend] = rebuilt
            gauges.append(dict(case=name, readout=key, backend=backend, **rebuilt))
    if spec["constant_drift"]:
        target, diagnostic = targets[spec["family"]], row["continuous_diagnostics"]
        A.check("constant_target_identity", target["status"] == "completed" and target["gradient_order"] == ["x", "sigma", "a"]
                and same(target["parameters"], {"x": spec["parameters"][0], "sigma": spec["parameters"][1],
                    "mu": spec["parameters"][2], "r": 0.25, "T": 2.0})
                and target["term_count"] == 65 and target["active_terms"] == 8, name)
        ig = list(map(number, diagnostic["inverse_gaussian_f0"]))
        A.check("saved_IG_vector_layout", len(ig) == N+1 and all(math.isfinite(v) for v in ig), name)
        check_matrix_declaration(A, diagnostic["inverse_gaussian_matrix_summary"], [N+1, N+1], name+"/IG_declaration")
        ig_difference, _ = metric(series["torch_f0"], ig)
        peak = diagnostic["inverse_gaussian_node_difference"]
        check_declared_peak(A, peak, name+"/IG_declared_full_matrix_peak", [N+1, N+1])
        A.check("IG_first_column_below_declared_full_peak", ig_difference["scaled_max"] <= math.nextafter(number(peak["scaled_max"]), math.inf), name)
        A.status("constant_first_passage_nodes_match_inverse_gaussian", name, number(peak["scaled_max"]) <= P["constant_node_scaled_tolerance"])
        reviewed["continuous_saved_target_differences"] = {}
        for key in OUTPUTS:
            value_error, _ = metric([row["values"]["torch"][key]], [target["values"][key]], True)
            grad_error, per_coordinate = metric(row["gradients"][key]["torch"][:3], target["gradients"][key])
            A.check("constant_continuous_value_error", same(diagnostic["readout_differences"][key], value_error), name+"/"+key)
            A.check("constant_continuous_gradient_error", same(diagnostic["gradient_differences"][key], grad_error), name+"/"+key)
            reviewed["continuous_saved_target_differences"][key] = {"value": value_error, "gradient": grad_error,
                                                                   "x_sigma_a_coordinate_scaled_errors": per_coordinate}
        A.status("constant_continuous_diagnostics_finite", name, all(math.isfinite(number(v)) for v in target["values"].values())
                 and all(math.isfinite(number(v)) for vv in target["gradients"].values() for v in vv) and all(map(math.isfinite, ig)))
    return reviewed, gradients, gauges


def markdown(result, json_digest):
    q, g, gauge_row = result["qualification"], result["maximum_gradient_disagreement"], result["maximum_scale_gauge"]
    lines = ["# 非自治线性漂移资格：保存结果独立复核", "",
        f"原资格记录 {q['checks']} 项检查、{q['failure_count']} 项失败；保存记录审计断言 {result['review_assertion_counts']['total']} 项，其中 {result['review_assertion_counts'].get('failed', 0)} 项未通过。",
        "本审仅使用 Python 标准库读取冻结源码、协议和原始 JSON，并重算其中已保存的数值；没有新 forward、BP、有限差分、首达参考求值、拟合或科学资格。原资格失败与审计不一致分别报告。", "",
        "**完整 F/dF 未保存，本审不能重建或独立验证这些矩阵。** 只核对其形状、元素数、字节数、SHA 格式，以及保存峰值点的算术和比较声明。G/K/A 也未保存，因此离散残差只核对已报告峰值点算术与门的判定，不能重新计算整个残差。完整保存的 f0/J 向量则逐元素参与复核。", "",
        "## 1. 身份与记录结构", "",
        f"- 原 JSON SHA256：`{result['input']['sha256']}`，{result['input']['bytes']} B。",
        f"- 输入载体：{result['input']['carrier']['format']}，{result['input']['carrier']['bytes']} B，SHA256 `{result['input']['carrier']['sha256']}`。gzip 只解压为原字节核验，不删除字段或重排原结果。",
        f"- 冻结协议 SHA256：`{result['protocol_sha256']}`。",
        f"- 本审脚本 SHA256：`{result['script_sha256']}`。",
        f"- 本审 JSON SHA256：`{json_digest}`。",
        "- 预声明结构为 4 + 660 + 16 + 58 + 38 + 3 = 779；包含 20 个案例、60 个四参数读出梯度、120 个双实现尺度检查和 58 个拒绝。源文件按七个独立固定 SHA 加协议 SHA 核对，共八件。", "",
        "## 2. 保存轨迹与梯度", "",
        "对 M/F1，先用 Fraction 精确累加保存的 binary64 向量，再比较记录的 h×sum。允许量仅覆盖至多 N+1 次 binary64 归约/乘法的标准舍入累计（加保守下溢项）；它不覆盖模型、矩阵求解、离散化或真实连续误差。JT 必须与保存 J 的最后一项精确相同。",
        "误差字段重算使用 abs(a-b)/max(1,abs(a),abs(b))。记录一致性最多允许四个 ulp，以容纳标准库算术差；原科学门仍严格按冻结 2e-10 和原保存数值核对，没有放宽。", ""]
    if g is not None:
        lines += ["最大保存梯度分歧：", "",
            "| 项目 | 数值 |", "| --- | --- |",
            f"| 案例／读出／参数 | {g['case']} / {g['readout']} / {g.get('parameter')} |",
            f"| Torch 保存导数 | {g.get('observed_at_scaled_max')} |",
            f"| 独立离散参考保存导数 | {g.get('reference_at_scaled_max')} |",
            f"| 绝对差 | {g.get('absolute_at_scaled_max')} |",
            f"| 缩放分母 | {g.get('scale_at_scaled_max')} |",
            f"| scaled error | {g['scaled_max']} |", "",
            "这是两个保存导数的分歧，不是已证明的真实导数误差界；分母为 1 时，该 scaled error 数值上是绝对差，不能称作同量级相对误差。", ""]
    if gauge_row is not None:
        lines += [f"尺度零方向最大 scaled residual 为 {gauge_row['scaled_error']}，位于 {gauge_row['case']} / {gauge_row['readout']} / {gauge_row['backend']}。分母为 max(1,Σ|θᵢgᵢ|)，全部来自已有梯度，没有额外 BP。",
                  "共同尺度不变性意味着这些读出不能单独辨识四个绝对参数；在 API 盒边界，零方向检查是底层公式的 ambient 恒等式，不自动赋予双侧可行扰动。", ""]
    lines += ["## 3. 连续目标与跨网格", "",
        "常漂移组使用原文件中保存的连续 reference 值和 x/sigma/a 导数重算误差，没有再次求值逆高斯或 renewal 公式。b 导数没有被映射为恒漂移 μ 导数。每个坐标的误差和观测阶见审计 JSON；零差和非有限差保留明确的未定义原因。时变组仅核对跨 N 变化，没有独立连续真值。", "",
        "| 常漂移案例 | M 绝对差 | JT 绝对差 | F1 绝对差 |", "| --- | ---: | ---: | ---: |"]
    for row in result["case_reviews"]:
        d = row.get("continuous_saved_target_differences")
        if d:
            lines.append("| "+row["name"]+" | "+" | ".join(str(d[key]["value"]["absolute_max"]) for key in OUTPUTS)+" |")
    lines += ["", "观测阶是保存差值的诊断，不能由自收敛推出严格连续误差，也没有把常漂移节点的解析身份推广为 renewal 积分读出的精确性。", "",
        "## 4. 计数、费用和范围", "",
        "逐案例与拒绝记录的计数增量重新求和，并与实际全局保存计数及冻结预期对照。包括 60 次 autograd、2 次缓存 continuous renewal、130 次旧 first_passage 和 960 个正 lag IG 节点。核对拒绝调用只增加 evaluate_attempts；这些是对保存计数的核对，不是本审另一次观察 native 执行。",
        f"原运行费用记录：`{json.dumps(result['saved_cost'], ensure_ascii=False)}`。",
        "阶段、案例和进程时间相互嵌套，不能重复相加。本审只能检查保存费用非负及嵌套关系，不能独立重测历史时间。外层云提交、收集和预检回执由独立发布流程核对，本脚本不据保存字段自行声称重新观察了云执行。",
        f"实际环境保存字段：`{json.dumps(result['saved_environment'], ensure_ascii=False)}`。", "",
        "八源身份与记录自洽不等于全矩阵独立验证、严格浮点包络、连续时变真值、网络训练或架构比较。任何原始负结果保留在资格失败列表，本审没有改动冻结源、原 JSON 或科学门。", ""]
    if result["review_failures"]:
        lines += ["## 5. 尚未通过的保存记录核查", "", "```json",
                  json.dumps(clean(result["review_failures"]), ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, required=True, help="Unmodified .json or lossless .json.gz carrier")
    parser.add_argument("--expected-raw-sha256", required=True)
    parser.add_argument("--expected-protocol-sha256", required=True)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--markdown-output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.markdown_output.exists() or args.output.resolve() == args.markdown_output.resolve():
        raise FileExistsError("review outputs must be distinct, new paths")
    carrier = args.raw.read_bytes()
    compressed = args.raw.suffix == ".gz"
    original = gzip.decompress(carrier) if compressed else carrier
    raw = strict_load(original)
    base = args.repo/"tools/hcsn/nonautonomous_linear_20261230"
    protocol_bytes = (base/"PROTOCOL.json").read_bytes()
    P = strict_load(protocol_bytes)
    records = raw["check_records"]
    A = Audit(records)
    A.check("raw_identity", sha(original) == args.expected_raw_sha256)
    A.check("protocol_identity", sha(protocol_bytes) == args.expected_protocol_sha256)
    A.check("protocol_is_frozen", P["frozen"] is True)
    A.check("embedded_protocol", raw["protocol"] == P)
    A.check("fixed_source_pin_set", P["source_sha256"] == EXPECTED_SOURCES)
    identities = {}
    for name, expected_digest in EXPECTED_SOURCES.items():
        path = (args.repo/"tools/hcsn/renewal_boundary_20261230/reference.py"
                if name == "frozen_renewal_reference.py" else base/name)
        data = path.read_bytes()
        identities[name] = {"bytes": len(data), "sha256": sha(data)}
        A.check("source_identity", sha(data) == expected_digest == raw["source_sha256"].get(name), name)
    identities["PROTOCOL.json"] = {"bytes": len(protocol_bytes), "sha256": sha(protocol_bytes)}
    A.check("all_eight_source_identities", set(raw["source_sha256"]) == set(identities)
            and raw["source_sha256"].get("PROTOCOL.json") == sha(protocol_bytes))
    A.check("result_schema", raw["schema"] == "hepta.hcsn.nonautonomous-linear-result.v1")
    A.check("check_record_count", raw["checks"] == len(records))
    pairs = [(r["name"], r["detail"]) for r in records]
    A.check("unique_record_identity", len(pairs) == len(set(pairs)))
    A.check("predeclared_779_structure", len(expected_records(P)) == 779 and pairs == expected_records(P)
            and P["expected_total_checks"] == 779)
    A.check("boolean_check_flags", all(type(r["passed"]) is bool for r in records))
    failures = [r for r in records if not r["passed"]]
    A.check("qualification_failure_list", failures == raw["failures"])
    A.check("qualification_outcome", raw["all_passed"] is (not failures))
    A.check("twenty_case_order", [r["name"] for r in raw["cases"]] == [r["name"] for r in P["cases"]])
    A.check("two_saved_continuous_targets", set(raw["continuous_reference_targets"]) == {"neutral", "constant_negative"})
    reviews, gradients, gauges = [], [], []
    specs = {row["name"]: row for row in P["cases"]}
    for row in raw["cases"]:
        try:
            reviewed, grad, gauge_rows = review_case(row, specs[row["name"]], P, raw["continuous_reference_targets"], A)
            reviews.append(reviewed)
            gradients.extend(grad)
            gauges.extend(gauge_rows)
        except Exception as exc:
            A.check("case_review_completed", False, {"case": row.get("name"), "exception": type(exc).__name__, "message": str(exc)})
            reviews.append({"name": row.get("name"), "status": "review_incomplete"})
    maximum = max(gradients, key=lambda r: r["scaled_max"], default=None)
    A.check("maximum_gradient_disagreement", same(raw["maximum_gradient_disagreement"], maximum))
    try:
        rebuilt_grids = recompute_grids(raw["cases"], raw["continuous_reference_targets"], P)
    except Exception as exc:
        rebuilt_grids = []
        A.check("cross_grid_review_completed", False, {"exception": type(exc).__name__, "message": str(exc)})
    A.check("saved_cross_grid_diagnostics", same(raw["grid_diagnostics"], rebuilt_grids))
    A.check("58_rejection_order", [r["name"] for r in raw["rejections"]] == P["rejection_names"]
            and len(raw["rejections"]) == 58)
    totals = {group: {key: 0 for key in expected} for group, expected in P["expected_execution_counts"].items()}
    for row in raw["cases"]:
        for group, delta in row.get("entry_count_deltas", {}).items():
            for key, value in delta.items():
                A.check("nonnegative_case_counter_delta", type(value) is int and value >= 0, row["name"]+"/"+group+"/"+key)
                totals[group][key] += value
    rejected_by_backend = Counter()
    for row in raw["rejections"]:
        delta, backend = row["entry_count_deltas"], row["backend"]
        rejected_by_backend[backend] += 1
        exception = row.get("exception") or {}
        kind = getattr(builtins, exception.get("type", ""), None)
        recognized = isinstance(kind, type) and issubclass(kind, (TypeError, ValueError, RuntimeError, ArithmeticError))
        valid = (recognized and delta.get("evaluate_attempts") == 1
                 and all(v == 0 for k, v in delta.items() if k != "evaluate_attempts"))
        A.check("rejection_before_work_record", row["passed"] is valid, row["name"])
        A.status("rejected_before_scientific_work", row["name"], valid)
        for key, value in delta.items():
            totals[backend][key] += value
    A.check("rejection_backend_counts", dict(rejected_by_backend) == {"operator": 44, "reference": 14})
    for group, expected in P["expected_execution_counts"].items():
        actual = raw["execution_counts"][group]
        A.check("counter_field_set", set(actual) == set(expected), group)
        A.check("saved_counter_deltas_sum", totals[group] == actual, group)
        for key, value in expected.items():
            A.status("actual_entry_count", group+"."+key, actual.get(key) == value)
    case_times = {"wall_seconds": [], "cpu_seconds": []}
    for row in raw["cases"]:
        for key in case_times:
            value = number(row["cost"][key])
            phases = [number(part[key]) for part in row.get("phase_cost", {}).values()]
            A.check("nonnegative_nested_phase_cost", value >= 0 and all(math.isfinite(v) and v >= 0 for v in phases)
                    and math.fsum(phases) <= math.nextafter(value, math.inf), row["name"]+"/"+key)
            case_times[key].append(value)
    for key, values in case_times.items():
        A.check("case_cost_inside_process_scope", math.fsum(values) <= number(raw["cost"][key+"_before_result_write"]), key)
    A.check("CPU_float64_one_thread_saved_profile", same(raw["environment"], {"device": "cpu", "dtype": "float64", "torch_threads": 1}))
    A.check("raw_carrier_bytes_unchanged", args.raw.read_bytes() == carrier)
    result = {"schema": "hepta.hcsn.nonautonomous-linear-saved-result-review.v1",
        "scope": "Standard-library saved-result consistency only; no new model/reference/gradient evaluations.",
        "script_sha256": sha(Path(__file__).read_bytes()),
        "input": {"path": str(args.raw), "bytes": len(original), "sha256": sha(original),
                  "carrier": {"format": "gzip" if compressed else "JSON", "bytes": len(carrier), "sha256": sha(carrier)}},
        "protocol_sha256": sha(protocol_bytes), "source_identities": identities,
        "qualification": {"checks": raw["checks"], "all_passed": raw["all_passed"], "failure_count": len(failures), "failures": failures},
        "all_review_assertions_passed": not A.failures, "review_assertion_counts": dict(A.counts), "review_failures": A.failures,
        "case_reviews": reviews, "maximum_gradient_disagreement": maximum,
        "maximum_scale_gauge": max(gauges, key=lambda r: r["scaled_error"], default=None),
        "recomputed_grid_diagnostics": rebuilt_grids, "execution_counts": raw["execution_counts"],
        "saved_cost": raw["cost"], "saved_environment": raw["environment"],
        "not_independently_verified": ["Full F/dF entries and their hashes", "Global full-matrix extrema/comparison maxima",
            "G/K/A entries or full residual matrices", "Original autograd graph and actual native execution", "Historical wall/CPU time or outer cloud receipt"],
        "scope_of_matrix_checks": "Shapes/lengths/hash formats, saved peak-point arithmetic, and lower bounds from retained first columns only; no hidden matrix reconstructed.",
        "execution": {"scientific_imports": 0, "forward_calls": 0, "BP_calls": 0, "finite_difference_calls": 0, "reference_model_calls": 0, "fits": 0}}
    payload = (json.dumps(clean(result), ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
    report = markdown(result, sha(payload)).encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle:
        handle.write(payload)
    with args.markdown_output.open("xb") as handle:
        handle.write(report)
    print(json.dumps({"all_review_assertions_passed": not A.failures, "review_assertions": A.counts["total"],
        "review_failures": len(A.failures), "qualification_failures": len(failures),
        "json": {"bytes": len(payload), "sha256": sha(payload)},
        "markdown": {"bytes": len(report), "sha256": sha(report)}}, ensure_ascii=False))
    return 0 if not A.failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
