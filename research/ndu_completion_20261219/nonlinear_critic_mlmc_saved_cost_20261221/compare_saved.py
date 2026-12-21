"""Saved-law arithmetic only: no scientific imports, RNG or new atoms."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCES = ("compare_saved.py", "PROTOCOL_ZH.md", "INPUT_BINDINGS.json")


def require(value, label):
    if not value:
        raise ValueError(label)


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_json(path):
    return json.loads(path.read_bytes())


def wire(value):
    if isinstance(value, Q):
        return str(value)
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def write_text(path, text):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())


def save_json(path, value):
    write_text(path, json.dumps(wire(value), indent=2, sort_keys=True, allow_nan=False) + "\n")


def check_manifest(root, expected, observed, prefix):
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    require(actual == set(expected) | {"MANIFEST.json"}, prefix + ": closed file set")
    for name, fixed in expected.items():
        path = root / name
        require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                prefix + ": relative member")
        require(not path.is_symlink(), prefix + ": regular member")
        observed[prefix + "/" + name] = identity(path)
        require(observed[prefix + "/" + name] == fixed, prefix + ": " + name)


def inspect(args):
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16),
            "Fixed CPython 3.12.16")
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and not sys.flags.optimize, "Launch with -I -S -B, no optimization")
    require({p.name for p in HERE.iterdir()} == set(SOURCES) | {"SOURCE_FREEZE.json"}
            and all(p.is_file() and not p.is_symlink() for p in HERE.iterdir()),
            "Exact own directory; no extra modules or symlinks")
    freeze = read_json(HERE / "SOURCE_FREEZE.json")
    require(identity(HERE / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha256,
            "Postprocessing source freeze")
    require(freeze["schema"] == "hepta.mlmc-saved-cost.freeze.v1"
            and set(freeze["sources"]) == set(SOURCES), "Exact three-source inventory")
    observed = {"source/" + n: identity(HERE / n) for n in SOURCES}
    require({n: observed["source/" + n] for n in SOURCES} == freeze["sources"], "Source bytes")
    observed["source/SOURCE_FREEZE.json"] = identity(HERE / "SOURCE_FREEZE.json")
    pins = read_json(HERE / "INPUT_BINDINGS.json")
    require(pins["schema"] == "hepta.mlmc-saved-cost.inputs.v1", "Input schema")
    for key, root in (("run", args.saved_run), ("execution", args.saved_execution),
                      ("parent_source", args.parent_source)):
        for name, fixed in pins[key].items():
            observed[key + "/" + name] = identity(root / name)
            require(observed[key + "/" + name] == fixed, key + ": " + name)
    parent = read_json(args.parent_source / "SOURCE_FREEZE.json")
    require(observed["parent_source/SOURCE_FREEZE.json"]["sha256"]
            == pins["parent_freeze_sha256"], "Original source freeze")
    runtime = parent["runtime"]
    executable = Path(sys.executable).resolve()
    require(str(executable) == runtime["python"]["resolved"], "Interpreter path")
    observed["runtime/python"] = identity(executable)
    require(observed["runtime/python"] == {k: runtime["python"][k] for k in ("bytes", "sha256")},
            "Interpreter bytes")
    require(len(runtime["stdlib_files"]) == 60, "Original stdlib identity scope")
    for name, fixed in runtime["stdlib_files"].items():
        observed["runtime/" + name] = identity(Path(runtime["stdlib_root"]) / name)
        require(observed["runtime/" + name] == fixed, "Runtime: " + name)
    check_manifest(args.saved_run, read_json(args.saved_run / "MANIFEST.json"), observed, "run")
    inner = args.saved_run / "qualification"
    manifest = read_json(inner / "MANIFEST.json")
    require(manifest["output_complete"] is True, "Closed original qualification")
    check_manifest(inner, manifest["files"], observed, "qualification")
    original_exits(args, pins, parent)
    return observed, pins


def original_exits(args, pins, parent):
    result = read_json(args.saved_run / "RESULT.json")
    wait = read_json(args.saved_run / "CHILD_WAIT.json")
    tool = read_json(args.saved_execution / "EXEC_INITIAL.json")
    receipt = read_json(args.saved_execution / "ACTUAL_OUTER_BINDING.json")
    require(tool["exit_code"] == 0 and tool["chunk_id"] == receipt["tool_chunk_id"]
            and receipt["tool_actual_exit_code"] == 0, "Actual original outer exit")
    require(receipt["schema"] == "hepta.nonlinear-critic-mlmc.actual-outer-binding.v1"
            and receipt["publication"] == pins["parent_publication"], "Original exit binding")
    for item in (result, wait):
        require(item["actual_child_exit"] == 0 and item["actual_processes_started"] == 1
                and item["owned_child_wait_complete"] is True and item["timed_out"] is False
                and item["failures"] == [], "Original actual child wait")
    require(result["passed"] is True and result["wrapper_return_code"] == 0
            and result["identity_before"] == result["identity_after"], "Original outer result")
    qresult = read_json(args.saved_run / "qualification/RESULT.json")
    require(qresult["passed"] is True and qresult["publication"] == pins["parent_publication"]
            and qresult["source_freeze_sha256"] == pins["parent_freeze_sha256"]
            and qresult["observed_counts"] == pins["plan"]["saved_counts"], "Original science result")
    source_ids = {n: pins["parent_source"][n] for n in parent["sources"]}
    require(qresult["identity_before"] == qresult["identity_after"] == parent["sources"] == source_ids,
            "Original scientific source identities")


def saved_records(root, plan):
    result = {}
    for kind in ("cases", "atoms", "checks"):
        with (root / "qualification" / (kind + ".jsonl")).open() as stream:
            result[kind] = [json.loads(line) for line in stream]
        require(len(result[kind]) == plan["saved_counts"][kind], "Saved count: " + kind)
    require(len({r["case"] for r in result["cases"]}) == 154, "Unique saved cases")
    require(len({(r["case"], r["check"]) for r in result["checks"]}) == 835
            and all(r["passed"] is True for r in result["checks"]), "Saved check records")
    return result


def comparison(profile, parameter, cases, atoms, plan):
    prefix = profile + ":" + parameter
    level, cap = cases[prefix + ":level:4"], cases[prefix + ":cap:4"]
    require(level["kind"] == "level" and cap["kind"] == "cap"
            and level["profile"] == cap["profile"] == profile
            and level["p"] == cap["p"] == parameter, "Saved family identity")
    rows = [r for r in atoms if r["case"] == level["case"]]
    require(len(rows) == 81 and len({tuple(r["counts"]) for r in rows}) == 81,
            "Existing K4 half-count atoms")
    for row in rows:
        require(row["level"] == 4 and row["samples"] == 16 and len(row["counts"]) == 2
                and all(type(k) is int and 0 <= k <= 8 for k in row["counts"])
                and Q(row["probability"]) > 0, "Existing atom metadata")
    mass = sum((Q(r["probability"]) for r in rows), Q(0))
    mean = sum((Q(r["probability"]) * Q(r["fine"]) for r in rows), Q(0))
    fine_second = sum((Q(r["probability"]) * Q(r["fine"]) ** 2 for r in rows), Q(0))
    mu, target, second = Q(cap["mean"]), Q(cap["true_gradient"]), Q(cap["second_moment"])
    require(mass == 1 and mean == mu == Q(level["direct_reference"]) == Q(cap["direct_reference"]),
            "All three estimators target the same finite t4")
    require(target == Q(level["true_gradient"]) and Q(cap["bias"]) == mu - target,
            "Preserve finite-target bias")
    weights = [Q(w) for w in cap["level_probabilities"]]
    r, k, cost = Q(plan["r"]), plan["K"], Q(plan["zero_tail_expected_calls"])
    require(weights == [(1 - r) * r ** j for j in range(k + 1)]
            and Q(cap["tail_probability"]) == r ** (k + 1)
            and Q(cap["tail_output"]) == 0, "Frozen zero-tail level law")
    head = 1 - r ** (k + 1)
    require(sum(weights, Q(0)) == head and 0 < head < 1, "Conditioning head mass")
    require(Q(cap["expected_inner_calls"]) == cost
            and sum((weights[j] * (1 << j) for j in range(k + 1)), Q(0)) == cost
            and cap["maximum_inner_calls"] == 16, "Declared inner-call costs")
    saved_levels = [cases[prefix + ":level:" + str(j)] for j in range(k + 1)]
    require(sum((Q(v["delta_mean"]) for v in saved_levels), Q(0)) == mu
            and sum((Q(v["delta_second_moment"]) / weights[j]
                     for j, v in enumerate(saved_levels)), Q(0)) == second, "Saved telescoping moments")
    values = (("direct_fine", fine_second, Q(16)), ("zero_tail_cap", second, cost),
              ("conditioned_cap", head * second, cost / head))
    methods = {}
    for name, moment, calls in values:
        variance = moment - mu * mu
        require(variance >= 0 and 0 < calls <= 16, "Nonnegative variance and bounded expected calls")
        methods[name] = {"mean": mu, "second_moment": moment, "variance": variance,
                         "expected_inner_calls": calls, "maximum_inner_calls": 16,
                         "variance_times_expected_calls": variance * calls}
    direct = methods["direct_fine"]["variance_times_expected_calls"]
    for item in methods.values():
        difference = item["variance_times_expected_calls"] - direct
        item.update(product_minus_direct=difference,
                    ratio_to_direct=None if direct == 0 else item["variance_times_expected_calls"] / direct,
                    ratio_defined=direct != 0,
                    comparison_to_direct="lower" if difference < 0 else "higher" if difference > 0 else "equal")
    difference = (methods["zero_tail_cap"]["variance_times_expected_calls"]
                  - methods["conditioned_cap"]["variance_times_expected_calls"])
    formula = cost * mu * mu * (1 / head - 1)
    require(difference == formula and (difference > 0 if mu != 0 else difference == 0),
            "Exact conditioning identity; not a direct-method superiority gate")
    return {"profile": profile, "p": parameter, "K": k, "finite_target_t4": mu,
            "infinite_target_gradient": target, "finite_target_bias": mu - target, "head_mass": head,
            "methods": methods, "conditioned_product_gain_over_zero_tail": difference,
            "conditioned_gain_formula": formula, "identity_exact": True, "existing_fine_atoms": len(rows)}


def tables(output, rows, records, pins):
    names = pins["plan"]["methods"]
    fields = ("variance", "expected_inner_calls", "variance_times_expected_calls", "ratio_to_direct",
              "product_minus_direct", "comparison_to_direct")
    header = ["profile", "p", "t4", "infinite_target_gradient", "finite_target_bias", "head_mass"]
    header += [name + "_" + field for name in names for field in fields]
    header += ["conditioned_product_gain_over_zero_tail", "conditioned_gain_formula"]
    lines = [",".join(header)]
    for row in rows:
        cells = [row[k] for k in ("profile", "p", "finite_target_t4", "infinite_target_gradient", "finite_target_bias", "head_mass")]
        cells += [row["methods"][name][field] for name in names for field in fields]
        cells += [row["conditioned_product_gain_over_zero_tail"], row["conditioned_gain_formula"]]
        lines.append(",".join("undefined_zero_direct_product" if x is None else str(x) for x in cells))
    write_text(output / "COMPARISON.csv", "\n".join(lines) + "\n")
    counter = [v for v in records["cases"] if v["kind"] == "counterexample"]
    require(len(counter) == 4, "Preserve all four original negative findings")
    counter_keys = {v["case"] for v in counter}
    checks = [v for v in records["checks"] if v["case"] in counter_keys]
    require(len(checks) == 10, "Original counterexample checks")
    save_json(output / "COUNTEREXAMPLES.json", {"cases": counter, "saved_checks": checks,
              "scope": "Unmodified saved values; the wrong old denominator is not the conditioned estimator."})
    summary = {"schema": "hepta.mlmc-saved-cost.summary.v1", "rows": len(rows), "methods_per_row": 3,
               "parent_publication": pins["parent_publication"], "saved_counts": pins["plan"]["saved_counts"],
               "fine_atoms_read_for_moments": sum(v["existing_fine_atoms"] for v in rows),
               "cost_unit": "inner calls; not measured wall time or total estimator computation",
               "comparison_scope": "same finite target t4; all 15 fixed families retained",
               "model_calls": 0, "new_atoms": 0, "random_draws": 0, "new_qualification_execution": False,
               "relative_to_direct": {name: {sign: sum(v["methods"][name]["comparison_to_direct"] == sign for v in rows)
                                            for sign in ("lower", "equal", "higher")} for name in names}}
    save_json(output / "SUMMARY.json", summary)
    report = ["# 保存 MLMC 有限律的费用—方差后处理", "",
              "以下每行比较同一个有限目标 t4。所有精确值保存在 COMPARISON.csv 和 comparisons.jsonl；表内仅作十位有效数字显示。",
              "费用为 inner calls，不含变换、层抽样、权重及调度开销，也不是墙钟加速。有限 t4 对无限目标的偏差未消除。", "",
              "| profile | p | direct V×C | zero-tail V×C | conditioned V×C | zero/direct | conditioned/direct |",
              "|---|---:|---:|---:|---:|---:|---:|",]
    for row in rows:
        methods = row["methods"]
        values = [methods[n]["variance_times_expected_calls"] for n in names]
        values += [methods[n]["ratio_to_direct"] for n in names[1:]]
        formatted = ["undefined" if v is None else format(float(v), ".10g") for v in values]
        report.append("| " + " | ".join([row["profile"], row["p"]] + formatted) + " |")
    report += ["", "conditioned 使用 p_l/a 和 a·Δ_l/p_l，均值仍为 t4、二阶矩为 aS、期望调用 C/a。",
               "zero-tail 与 conditioned 的 V×C 差逐行精确等于 C·t4²·(1/a−1)；这不意味着优于 direct。",
               "原四个反例与其十条保存检查完整保留；没有筛除不占优的家族、重采样或重跑原资格。",
               "该后处理的内部通过须另由实际进程退出收据确认，不能替代外部 OS 观察。", ""]
    write_text(output / "RESULTS_ZH.md", "\n".join(report))
    return summary


def main():
    parser = argparse.ArgumentParser()
    for name in ("saved-run", "saved-execution", "parent-source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    for key in ("saved_run", "saved_execution", "parent_source", "output"):
        setattr(args, key, getattr(args, key).resolve())
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "Fixed publication")
    for root in (HERE, args.saved_run, args.saved_execution, args.parent_source):
        require(args.output != root and args.output not in root.parents and root not in args.output.parents, "Disjoint fresh output")
    args.output.mkdir(parents=True, exist_ok=False)
    before, after, rows, errors = None, None, [], []
    start = time.monotonic()
    try:
        before, pins = inspect(args)
        records = saved_records(args.saved_run, pins["plan"])
        cases = {v["case"]: v for v in records["cases"]}
        with (args.output / "comparisons.jsonl").open("x", encoding="utf-8") as stream:
            for profile in pins["plan"]["profiles"]:
                for parameter in pins["plan"]["parameters"]:
                    require(time.monotonic() - start < 60, "Fixed 60-second internal bound")
                    row = comparison(profile, parameter, cases, records["atoms"], pins["plan"])
                    stream.write(json.dumps(wire(row), sort_keys=True, allow_nan=False) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                    rows.append(row)
        require(len(rows) == pins["plan"]["rows"] == 15, "Complete fixed comparison set")
        tables(args.output, rows, records, pins)
        after, _ = inspect(args)
        require(before == after, "Source, saved inputs and runtime unchanged")
    except BaseException:
        errors.append(traceback.format_exc())
        try:
            after, _ = inspect(args)
        except BaseException:
            errors.append(traceback.format_exc())
        save_json(args.output / "FAILURE.json", {"errors": errors, "completed_rows": len(rows)})
    passed = not errors
    result = {"schema": "hepta.mlmc-saved-cost.result.v1", "passed": passed, "intended_exit_code": 0 if passed else 1,
              "publication": args.publication, "source_freeze_sha256": args.freeze_sha256,
              "identity_before": before, "identity_after": after, "completed_rows": len(rows), "errors": errors,
              "main_wall_seconds": time.monotonic() - start, "timing_scope": "after main setup; not estimator latency",
              "actual_os_exit_requires_external_receipt": True, "new_scientific_enumeration": False}
    save_json(args.output / "RESULT.json", result)
    files = {p.name: identity(p) for p in sorted(args.output.iterdir()) if p.is_file()}
    save_json(args.output / "MANIFEST.json", {"files": files, "output_complete": passed})
    print(json.dumps({"passed": passed, "rows": len(rows), "intended_exit_code": result["intended_exit_code"]}))
    return result["intended_exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
