"""Synthetic-only bounded aggregation qualification. Never reads a real world."""
import ast
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
sys.set_int_max_str_digits(20000)
ROOT = Path(__file__).resolve().parent
CHECKS = []
OPEN_AUDIT = []
START = time.monotonic()
CPU = time.process_time()


def check(label, condition, **details):
    CHECKS.append(dict(case=label, passed=bool(condition), **details))
    if not condition:
        raise AssertionError(label)


def expect_error(label, kind, fn, contains=None):
    try:
        fn()
    except kind as exc:
        check(label, contains is None or contains in str(exc), error_type=type(exc).__name__,
              message=str(exc)[:256])
    else:
        check(label, False, error_type="NO_ERROR")


def exact_record(record, value):
    return record["status"] == "exact" and record["exact"] == str(value)


def load_functions(protocol):
    namespace = {"__name__": "bounded_aggregate_qualification_subject"}
    source = (ROOT / "subjects" / "bounded_aggregate.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == protocol["subjects"]["bounded_aggregate.py"]["sha256"]
    exec(compile(source, "subjects/bounded_aggregate.py", "exec"), namespace)
    # Execute the exact frozen groups/summaries function AST only, not aggregate.main or imports.
    raw = (ROOT / "subjects" / "aggregate.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == protocol["subjects"]["aggregate.py"]["sha256"]
    tree = ast.parse(raw, filename="subjects/aggregate.py")
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef)
             and n.name in ("groups", "summaries")]
    assert [n.name for n in nodes] == ["groups", "summaries"]
    shared = dict(Counter=Counter, c=SimpleNamespace(need=namespace["need"]))
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "subjects/aggregate_functions", "exec"), shared)
    return SimpleNamespace(**namespace), namespace, shared


def record(b, fn):
    return b.record(fn, terms=1, definition="synthetic fixed scalar")


def raw_case(i, n=305):
    g = F(1, 3 if i % 2 else 5)
    q = F(0) if i % 5 == 0 else F(1, 2)
    calls = F(2 + i % 3)
    comparisons = {}
    for baseline, gain, risk in (("e6", g, -g/2), ("r3", g/2, F(0)), ("C", -g/3, g/7)):
        base_calls = F(1)
        comparisons[baseline] = dict(
            mean_delta=str(gain), cvar_delta=str(risk),
            calls_delta=str(calls-base_calls), baseline_calls=str(base_calls),
            break_even_per_terminal_control_call=None if not q else str(gain/q))
    chosen = dict(mean="1/2", cvar="1", control_calls=str(q),
                  fractional_control_draws=str(q/2),
                  C_relative_first_change_probability=str(q/3), comparisons=comparisons)
    law = dict(fixed_C_calls=str(calls), continuation_count="1",
               expected_task_fee="1/10", chosen=chosen, root_gate=True)
    return dict(index=i, case_id="synthetic_" + str(i),
                group="synthetic_a" if i < 177 else "synthetic_b" if i < 241 else "synthetic_c",
                split="iid" if i % 2 == 0 else "ood",
                outcome="AUDITED", candidate_outcome="OPTIMAL",
                root_gate=True, laws=dict(learned=deepcopy(law), independent=deepcopy(law)))


def reference_gate(rows, all_optimal):
    if not all_optimal or not all(r["outcome"] == "AUDITED" for r in rows):
        return False
    for r in rows:
        if not r["root_gate"] or r["candidate_outcome"] != "OPTIMAL":
            return False
        for law in ("learned", "independent"):
            chosen = r["laws"][law]["chosen"]
            if chosen is None:
                return False
            for baseline in ("e6", "r3"):
                comp = chosen["comparisons"][baseline]
                if comp["mean_delta"] < 0 or comp["cvar_delta"] > 0:
                    return False
    for split in ("iid", "ood"):
        selected = [r for r in rows if r["split"] == split]
        if not selected:
            return False
        for law in ("learned", "independent"):
            for baseline in ("e6", "r3"):
                gains = [r["laws"][law]["chosen"]["comparisons"][baseline]["mean_delta"]
                         for r in selected]
                if sum(gains, F(0)) / len(gains) <= 0:
                    return False
    return True


def run(protocol):
    b, globals_b, summaries = load_functions(protocol)
    new = lambda: b.Budget(time.monotonic())
    valid = ["0", "1", "-1", "1/2", "-3/7", "1000000000000000000/7",
             str(1 << 16383), str(F(1, 1 << 16383))]
    for i, text in enumerate(valid):
        check("parse_valid_" + str(i), new().exact(text) == F(text))
    invalid = ["", "-0", "+1", "01", "-01", "1/1", "0/2", "2/4",
               "1/0", "1/-2", "1.0", "1e3", " 1", "1 ", "9" * 4934,
               str(1 << 16384), str(F(1, 1 << 16384))]
    for i, text in enumerate(invalid):
        expect_error("parse_reject_" + str(i), ValueError, lambda text=text: new().exact(text))
    for i, value in enumerate((None, 1, True, F(1))):
        expect_error("parse_type_" + str(i), ValueError, lambda value=value: new().exact(value))

    values = [F(-5, 7), F(1, 3), F(9, 11), F(0)]
    for label, fn, answer in (
        ("exact_average_signed", lambda z: z.average(values), sum(values, F(0))/len(values)),
        ("exact_minimum_signed", lambda z: z.minimum(values), min(values)),
        ("exact_division", lambda z: z.divide(F(-17, 23), F(19, 29)), F(-17, 23)/F(19, 29)),
        ("exact_zero_total", lambda z: z.total([F(0), F(0)]), F(0)),
        ("exact_large_common_denominator",
         lambda z: z.total([F(1, 1 << 16000), F(3, 1 << 16000)]), F(4, 1 << 16000))):
        z = new()
        check(label, exact_record(record(z, lambda fn=fn, z=z: fn(z)), answer))
    d1, d2 = (1 << 9000)-1, (1 << 9001)-1
    q1, q2 = F(1, d1), F(1, d2)
    grown = q1 + q2
    check("independent_reference_denominator_grows",
          grown.denominator.bit_length() > b.AGGREGATE_BITS,
          reference_denominator_bits=grown.denominator.bit_length())
    z = new()
    check("sum_growth_is_unsupported",
          record(z, lambda: z.total([q1, q2]))["reason"] == "aggregate_accumulator_bit_cap")
    z = new()
    check("division_growth_is_unsupported",
          record(z, lambda: z.divide(q1, F(d2)))["reason"] == "aggregate_accumulator_bit_cap")
    z = new()
    check("preoperation_cap_rejects_without_fraction_math",
          record(z, lambda: z.operation_bounds(b.OPERATION_BITS+1, 1))["reason"] ==
          "aggregate_preoperation_bit_cap")
    z = new()
    check("zero_denominator_is_unsupported",
          record(z, lambda: z.divide(F(1), F(0)))["reason"] == "undefined_zero_denominator")
    z = new()
    check("cancellation_before_growth_supported",
          exact_record(record(z, lambda: z.total([q1, -q1, q2])), q2))
    z = new()
    check("fixed_order_does_not_look_ahead",
          record(z, lambda: z.total([q1, q2, -q1]))["reason"] == "aggregate_accumulator_bit_cap")
    check("same_final_mathematical_sum", sum([q1, q2, -q1], F(0)) == q2)
    z = new()
    z.output_remaining = 0
    check("preconversion_output_budget", record(z, lambda: F(1, 7))["reason"] ==
          "aggregate_statistic_output_reserve" and z.output_reserved == 0)
    z = new()
    z.operations = b.MAX_OPERATIONS
    check("check_count_cap_does_not_advance", record(z, lambda: F(1))["reason"] ==
          "aggregate_operation_count_cap" and z.operations == b.MAX_OPERATIONS)
    original_clock = globals_b["time"]
    try:
        globals_b["time"] = SimpleNamespace(process_time=lambda: 50.0, monotonic=lambda: 0.0)
        z = b.Budget(0.0)
        check("simulated_CPU_reserve", record(z, lambda: F(1))["reason"] ==
              "aggregate_CPU_result_reserve" and z.operations == 0)
        globals_b["time"] = SimpleNamespace(process_time=lambda: 0.0, monotonic=lambda: 75.0)
        z = b.Budget(0.0)
        check("simulated_wall_reserve", record(z, lambda: F(1))["reason"] ==
              "aggregate_wall_result_reserve" and z.operations == 0)
    finally:
        globals_b["time"] = original_clock

    rows = [b.compact_saved_row(raw_case(i), {}, new()) for i in range(4)]
    sign_values = (F(-1, 2), F(0), F(1, 3))
    for ordinal, gains in enumerate(product(sign_values, repeat=4)):
        test = deepcopy(rows)
        for i, r in enumerate(test):
            r["split"] = "iid" if i < 2 else "ood"
            r["root_gate"] = gains[i] >= 0
            for law in ("learned", "independent"):
                r["laws"][law]["root_gate"] = gains[i] >= 0
                for baseline in ("e6", "r3"):
                    r["laws"][law]["chosen"]["comparisons"][baseline]["mean_delta"] = gains[i]
        for all_optimal in (False, True):
            got, proof = b.gate_without_aggregate_denominators(test, all_optimal)
            check("gate_exhaustive_" + str(ordinal) + "_" + str(int(all_optimal)),
                  got == reference_gate(test, all_optimal) and proof["common_denominator_constructed"] is False)
    # Four independent strict-mean channels: only the target IID channel is zero.
    for target_law, target_baseline in product(("learned", "independent"), ("e6", "r3")):
        asymmetric_raw = [raw_case(i) for i in range(4)]
        for i, raw in enumerate(asymmetric_raw):
            raw["split"] = "iid" if i < 2 else "ood"
            if i < 2:
                comp = raw["laws"][target_law]["chosen"]["comparisons"][target_baseline]
                comp["mean_delta"] = "0"
                controls = F(raw["laws"][target_law]["chosen"]["control_calls"])
                comp["break_even_per_terminal_control_call"] = None if not controls else "0"
        asymmetric = [b.compact_saved_row(raw, {}, new()) for raw in asymmetric_raw]
        got, proof = b.gate_without_aggregate_denominators(asymmetric, True)
        predicates = proof["split_strict_mean_proofs"]
        expected_channels = all(
            predicates[split][law][base]["positive_mean_proved"] ==
            ((split, law, base) != ("iid", target_law, target_baseline))
            for split in ("iid", "ood") for law in ("learned", "independent")
            for base in ("e6", "r3"))
        check("asymmetric_strict_channel_" + target_law + "_" + target_baseline,
              all(r["root_gate"] is True for r in asymmetric) and expected_channels
              and got is False and reference_gate(asymmetric, True) is False)
    def risk_regression(rs):
        rs[0]["root_gate"] = False
        rs[0]["laws"]["learned"]["root_gate"] = False
        rs[0]["laws"]["learned"]["chosen"]["comparisons"]["e6"]["cvar_delta"] = F(1)
    for label, mutate in (
        ("gate_missing_audit", lambda rs: rs[0].update(outcome="NOT_AUDITED")),
        ("gate_empty_ood", lambda rs: [r.update(split="iid") for r in rs]),
        ("gate_risk_regression", risk_regression)):
        test = deepcopy(rows)
        mutate(test)
        got, _proof = b.gate_without_aggregate_denominators(test, True)
        check(label, got is False and got == reference_gate(test, True))
    tampered = raw_case(0)
    tampered["root_gate"] = False
    expect_error("saved_gate_tampering_rejected", ValueError,
                 lambda: b.compact_saved_row(tampered, {}, new()), "two-law root gate")

    budget = new()
    full = [b.compact_saved_row(raw_case(i), {}, budget) for i in range(305)]
    report = summaries["summaries"](full, budget)
    all_groups = summaries["groups"](full)
    check("synthetic_305_group_axis", len(all_groups) == 6 and len(full) == 305)
    for group, selected in all_groups.items():
        for law in ("learned", "independent"):
            actual = report[group]["laws"][law]
            data = [r["laws"][law] for r in selected]
            n = len(data)
            for key, source, metric in (
                ("mean", "chosen", "mean_task_payoff"), ("cvar", "chosen", "mean_CVaR95"),
                ("control_calls", "chosen", "mean_terminal_control_calls"),
                ("fractional_control_draws", "chosen", "mean_fractional_control_draws"),
                ("C_relative_first_change_probability", "chosen", "mean_C_relative_first_change_probability"),
                ("fixed_C_calls", None, "mean_fixed_C_decision_calls"),
                ("continuation_count", None, "mean_continuation_count"),
                ("expected_task_fee", None, "mean_task_fee")):
                vals = [d[source][key] if source else d[key] for d in data]
                check("summary_" + group + "_" + law + "_" + metric,
                      exact_record(actual[metric], sum(vals, F(0))/n))
            for baseline in ("e6", "r3", "C"):
                comp = actual["comparisons"][baseline]
                changes = [d["chosen"]["comparisons"][baseline] for d in data]
                gains = [d["mean_delta"] for d in changes]
                risks = [d["cvar_delta"] for d in changes]
                controls = [d["chosen"]["control_calls"] for d in data]
                expected = {
                    "mean_root_gain": sum(gains, F(0))/n,
                    "worst_root_gain": min(gains),
                    "mean_CVaR95_delta": sum(risks, F(0))/n,
                    "pooled_break_even_per_terminal_control_call": sum(gains, F(0))/sum(controls, F(0))}
                for metric, answer in expected.items():
                    check("summary_" + group + "_" + law + "_" + baseline + "_" + metric,
                          exact_record(comp[metric], answer))
                bad = any(q == 0 and g < 0 for q, g in zip(controls, gains))
                ceiling = comp["all_root_common_price_ceiling"]
                check("price_domain_" + group + "_" + law + "_" + baseline,
                      (ceiling["status"] == "no_admissible_nonnegative_price_due_to_costless_negative_root")
                      if bad else exact_record(ceiling, min(g/q for g, q in zip(gains, controls) if q > 0)))
    got, proof = b.gate_without_aggregate_denominators(full, True)
    check("full_synthetic_gate", got is True and reference_gate(full, True) is True)
    check("full_report_serializes_within_cap", len(json.dumps(report).encode()) < b.MAX_REPORT_BYTES)

    high = deepcopy(rows[:2])
    for i, r in enumerate(high):
        r["split"] = "iid" if i == 0 else "ood"
        for law in ("learned", "independent"):
            r["laws"][law]["chosen"]["mean"] = (q1, q2)[i]
            for baseline in ("e6", "r3"):
                comp = r["laws"][law]["chosen"]["comparisons"][baseline]
                comp["mean_delta"] = (q1, q2)[i]
                controls = r["laws"][law]["chosen"]["control_calls"]
                comp["break_even_per_terminal_control_call"] = None if not controls else (q1, q2)[i]/controls
    # Both individual positive gains are valid. Their common denominator is intentionally large.
    report = summaries["summaries"](high, new())
    got, proof = b.gate_without_aggregate_denominators(high, True)
    check("unsupported_mean_preserves_complete_exact_gate",
          report["all"]["laws"]["learned"]["mean_task_payoff"]["status"] == "unsupported"
          and got is True and reference_gate(high, True) is True)
    empty = raw_case(0)
    empty["candidate_outcome"], empty["root_gate"] = "INFEASIBLE", False
    for law in empty["laws"].values():
        law["chosen"], law["root_gate"] = None, False
    compact = b.compact_saved_row(empty, {}, new())
    empty_report = summaries["summaries"]([compact], new())
    gate, _ = b.gate_without_aggregate_denominators([compact], False)
    check("infeasible_root_is_retained_without_false_statistics",
          empty_report["all"]["candidate_outcomes"] == {"INFEASIBLE": 1}
          and empty_report["all"]["laws"]["learned"]["feasible_candidates"] == 0
          and gate is False)
    single = b.compact_saved_row(raw_case(0), {}, new())
    zero_report = summaries["summaries"]([single], new())
    comp = zero_report["all"]["laws"]["learned"]["comparisons"]["e6"]
    check("zero_control_price_is_not_zero_numeric",
          comp["pooled_break_even_per_terminal_control_call"]["status"] ==
          "not_applicable_zero_terminal_control_calls")
    return dict(checks=CHECKS, check_count=len(CHECKS), all_passed=all(x["passed"] for x in CHECKS),
                gate_exhaustive_configurations=81, gate_exhaustive_flag_comparisons=162,
                asymmetric_strict_channel_rejections=4,
                synthetic_summary_rows=305, actual_worlds=0, Actor=0, DP=0, LP=0,
                cloud_requests=0, model_modules_imported=0,
                big_denominator_reference_bits=grown.denominator.bit_length(),
                budget_checks=budget.report_limits())


def install_read_boundary(protocol):
    allowed_reads = {str((ROOT/name).resolve()) for name in protocol["input_pins"]}
    allowed_reads.add(str((ROOT/"PROTOCOL_FROZEN.json").resolve()))
    for module in list(sys.modules.values()):
        name = getattr(module, "__file__", None)
        if name and str(Path(name).resolve()).startswith(str(Path(sys.base_prefix)/"lib") + "/"):
            allowed_reads.add(str(Path(name).resolve()))
    allowed_outputs = {str((ROOT/"actual"/"RESULT.json").resolve()),
                       str((ROOT/"execution_control"/"END.json").resolve())}
    def hook(event, args):
        if event.startswith("socket.") or event.startswith("subprocess."):
            raise RuntimeError("synthetic qualification forbids network/process dispatch")
        if event != "open":
            return
        path, mode, flags = args
        if not isinstance(path, (str, bytes, os.PathLike)):
            raise RuntimeError("undeclared descriptor open")
        resolved = str(Path(os.fsdecode(path)).resolve())
        write = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        allowed = resolved in allowed_outputs if write else resolved in allowed_reads
        OPEN_AUDIT.append(dict(path=resolved, write=write, allowed=allowed))
        if len(OPEN_AUDIT) > 512 or not allowed:
            raise RuntimeError("synthetic source/output open boundary")
    sys.addaudithook(hook)


def main():
    protocol_raw = (ROOT / "PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_raw)
    install_read_boundary(protocol)
    for name, pin in protocol["input_pins"].items():
        raw = (ROOT / name).read_bytes()
        assert len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], name
    output = Path(sys.argv[1])
    assert output.is_absolute() and not output.exists()
    output.mkdir(mode=0o700)
    result = dict(schema="fixed-c-bounded-aggregate-synthetic-qualification-v2",
                  protocol_sha256=hashlib.sha256(protocol_raw).hexdigest(), completed=False)
    try:
        result.update(run(protocol))
        result["completed"] = True
    except BaseException as exc:
        result.update(all_passed=False, failure=dict(type=type(exc).__name__, message=str(exc),
                      traceback=traceback.format_exc()), checks=CHECKS, check_count=len(CHECKS))
    with (output/"RESULT.json").open("xb") as f:
        result.update(cpu_seconds=time.process_time()-CPU, wall_seconds=time.monotonic()-START,
                      source_open_audit=OPEN_AUDIT,
                      open_log_scope="all opens after boundary install through RESULT file creation; wrapper END follows",
                      timing_scope="CPU/wall snapshots precede RESULT serialization/write; GNU timeout enforces full wall")
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        assert len(raw) <= 1 << 19
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps(dict(completed=result["completed"], all_passed=result["all_passed"],
                         checks=result["check_count"], bytes=len(raw),
                         sha256=hashlib.sha256(raw).hexdigest(),
                         cpu_seconds=result["cpu_seconds"], wall_seconds=result["wall_seconds"])))
    if not result["completed"] or not result["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
