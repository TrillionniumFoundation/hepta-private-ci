"""Bounded postprocessing of saved exact scalars; not a model or policy optimizer."""
from fractions import Fraction as F
import re
import sys
import time

sys.set_int_max_str_digits(20000)
INPUT_BITS = AGGREGATE_BITS = 16384
OPERATION_BITS = 2 * AGGREGATE_BITS + 2
MAX_DECIMAL_DIGITS = (INPUT_BITS * 30103 + 99999) // 100000
MAX_INPUT_CHARS = 2 * MAX_DECIMAL_DIGITS + 2
MAX_OPERATIONS = 200000
MAX_REPORT_BYTES = 4 << 20
METADATA_RESERVE_BYTES = 1 << 20
OTHER_SUMMARY_RESERVE_BYTES = 1 << 18


class UnsupportedAggregate(RuntimeError):
    """A derived statistic is unavailable under its fixed resource contract."""


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def bits(q):
    return abs(q.numerator).bit_length(), q.denominator.bit_length()


class Budget:
    def __init__(self, start_wall):
        self.start_wall = start_wall
        self.operations = 0
        self.check_attempts = 0
        self.output_remaining = 3 << 20
        self.output_reserved = 0
        self.unsupported = {}
        self.cache = {}

    def check(self):
        self.check_attempts += 1
        if self.operations >= MAX_OPERATIONS:
            raise UnsupportedAggregate("aggregate_operation_count_cap")
        if time.process_time() >= 50:
            raise UnsupportedAggregate("aggregate_CPU_result_reserve")
        if time.monotonic() - self.start_wall >= 75:
            raise UnsupportedAggregate("aggregate_wall_result_reserve")
        self.operations += 1

    def exact(self, text):
        self.check()
        need(type(text) is str and 0 < len(text) <= MAX_INPUT_CHARS,
             "saved scalar lexical size")
        need(re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?", text) is not None
             and text != "-0", "canonical scalar lexical form")
        if text in self.cache:
            return self.cache[text]
        parts = text.split("/")
        numerator_text = parts[0]
        denominator_text = parts[1] if len(parts) == 2 else "1"
        need(len(numerator_text.lstrip("-")) <= MAX_DECIMAL_DIGITS and
             len(denominator_text) <= MAX_DECIMAL_DIGITS, "pre-int decimal bound")
        n, d = int(numerator_text), int(denominator_text)
        need(abs(n).bit_length() <= INPUT_BITS and d.bit_length() <= INPUT_BITS and d > 0,
             "pre-Fraction operand bit bound")
        q = F(n, d)
        # Equality with the unreduced integers proves canonicality without str(F).
        need(q.numerator == n and q.denominator == d and
             (len(parts) == 1 or (d > 1 and n != 0)), "reduced canonical input")
        need(len(self.cache) < 20000, "bounded scalar cache")
        self.cache[text] = q
        return q

    def operand(self, q):
        need(type(q) is F, "exact typed aggregate operand")
        if max(bits(q)) > AGGREGATE_BITS:
            raise UnsupportedAggregate("aggregate_accumulator_bit_cap")

    def operation_bounds(self, numerator_bits, denominator_bits):
        self.check()
        if max(numerator_bits, denominator_bits) > OPERATION_BITS:
            raise UnsupportedAggregate("aggregate_preoperation_bit_cap")

    def add(self, a, b):
        self.operand(a)
        self.operand(b)
        an, ad = bits(a)
        bn, bd = bits(b)
        self.operation_bounds(max(an + bd, bn + ad) + 1, ad + bd)
        result = a + b
        self.operand(result)
        return result

    def divide(self, a, b):
        self.operand(a)
        self.operand(b)
        if b.numerator == 0:
            raise UnsupportedAggregate("undefined_zero_denominator")
        an, ad = bits(a)
        bn, bd = bits(b)
        self.operation_bounds(an + bd, ad + bn)
        result = a / b
        self.operand(result)
        return result

    def less(self, a, b):
        self.operand(a)
        self.operand(b)
        an, ad = bits(a)
        bn, bd = bits(b)
        self.operation_bounds(max(an + bd, bn + ad), 1)
        return a.numerator * b.denominator < b.numerator * a.denominator

    def total(self, values):
        result = F(0)
        for value in values:
            result = self.add(result, value)
        return result

    def average(self, values):
        need(0 < len(values) <= 305, "bounded nonempty statistic axis")
        return self.divide(self.total(values), F(len(values)))

    def minimum(self, values):
        need(0 < len(values) <= 305, "bounded nonempty minimum axis")
        result = values[0]
        for value in values[1:]:
            if self.less(value, result):
                result = value
        return result

    def record(self, function, *, terms, definition):
        if terms == 0:
            return {"status": "not_applicable_empty_statistic_axis", "terms": 0,
                    "definition": definition}
        try:
            self.check()
            q = function()
            self.operand(q)
            n, d = bits(q)
            # 30103/100000 is a strict upper bound on log10(2).
            predicted_chars = max(1, (n * 30103 + 99999) // 100000) + (
                max(1, (d * 30103 + 99999) // 100000)) + 3
            reserved = predicted_chars + 256 + len(definition.encode())
            if reserved > self.output_remaining:
                raise UnsupportedAggregate("aggregate_statistic_output_reserve")
            self.output_remaining -= reserved
            self.output_reserved += reserved
            text = str(q)
            need(len(text) <= predicted_chars and
                 max(len(x.lstrip("-")) for x in text.split("/")) <= MAX_DECIMAL_DIGITS,
                 "bounded exact output conversion")
            return {"status": "exact", "exact": text, "terms": terms, "definition": definition}
        except UnsupportedAggregate as exc:
            reason = str(exc)
            self.unsupported[reason] = self.unsupported.get(reason, 0) + 1
            return {"status": "unsupported", "reason": reason, "terms": terms,
                    "definition": definition, "per_root_values_unchanged": True}

    def report_limits(self):
        return dict(input_bits=INPUT_BITS, accumulator_bits=AGGREGATE_BITS,
                    preoperation_bits=OPERATION_BITS, integer_decimal_digits=20000,
                    maximum_saved_scalar_decimal_digits=MAX_DECIMAL_DIGITS,
                    accepted_budget_checks=self.operations, attempted_budget_checks=self.check_attempts,
                    accepted_check_cap=MAX_OPERATIONS,
                    result_CPU_reserve_at_process_seconds=50, result_wall_reserve_at_seconds=75,
                    optional_output_reserved_bytes=self.output_reserved,
                    optional_output_remaining_bytes=self.output_remaining,
                    unsupported_statistic_counts=dict(self.unsupported),
                    exact_root_gate_uses_no_cross_world_denominator=True,
                    mandatory_gate_incomplete_is_not_a_pass=True)


def compact_saved_row(value, case, budget):
    """Parse bounded saved root scalars and retain original full-case identity elsewhere."""
    out = {k: value[k] for k in ("index", "case_id", "group", "split", "outcome")}
    out["candidate_outcome"] = value.get("candidate_outcome", "MISSING")
    out["root_gate"] = False
    if value["outcome"] != "AUDITED":
        return out
    out["laws"] = {}
    for law in ("learned", "independent"):
        raw = value["laws"][law]
        current = {k: budget.exact(raw[k]) for k in
                   ("fixed_C_calls", "continuation_count", "expected_task_fee")}
        current.update(chosen=None, root_gate=False)
        if raw["chosen"] is not None:
            saved = raw["chosen"]
            chosen = {k: budget.exact(saved[k]) for k in
                      ("mean", "cvar", "control_calls", "fractional_control_draws",
                       "C_relative_first_change_probability")}
            need(chosen["control_calls"].numerator >= 0 and
                 chosen["fractional_control_draws"].numerator >= 0 and
                 chosen["C_relative_first_change_probability"].numerator >= 0,
                 "nonnegative saved control/probability quantities")
            chosen["comparisons"] = {}
            for baseline in ("e6", "r3", "C"):
                comparison = saved["comparisons"][baseline]
                comp = {k: budget.exact(comparison[k]) for k in
                        ("mean_delta", "cvar_delta", "calls_delta", "baseline_calls")}
                cost = comparison["break_even_per_terminal_control_call"]
                comp["break_even_per_terminal_control_call"] = None if cost is None else budget.exact(cost)
                chosen["comparisons"][baseline] = comp
            current["chosen"] = chosen
            current["root_gate"] = value["candidate_outcome"] == "OPTIMAL" and all(
                chosen["comparisons"][b]["mean_delta"].numerator >= 0 and
                chosen["comparisons"][b]["cvar_delta"].numerator <= 0 for b in ("e6", "r3"))
        need(raw["root_gate"] == current["root_gate"], "saved exact root gate identity")
        out["laws"][law] = current
    out["root_gate"] = all(x["root_gate"] for x in out["laws"].values())
    need(value["root_gate"] == out["root_gate"], "saved two-law root gate identity")
    return out


def gate_without_aggregate_denominators(rows, all_optimal):
    """Equivalent to the frozen mean gate once every root is nonregressing."""
    all_audited = all(r["outcome"] == "AUDITED" for r in rows)
    per_root = all_audited and all(r["root_gate"] for r in rows)
    proofs = {}
    for split in ("iid", "ood"):
        selected = [r for r in rows if r["split"] == split]
        proofs[split] = {}
        for law in ("learned", "independent"):
            proofs[split][law] = {}
            for baseline in ("e6", "r3"):
                gains = [r["laws"][law]["chosen"]["comparisons"][baseline]["mean_delta"]
                         for r in selected if r["outcome"] == "AUDITED" and
                         r["laws"][law]["chosen"] is not None]
                complete = len(gains) == len(selected) and len(selected) > 0
                nonnegative = complete and all(g.numerator >= 0 for g in gains)
                positive = any(g.numerator > 0 for g in gains)
                proofs[split][law][baseline] = dict(
                    worlds=len(selected), available=len(gains),
                    all_terms_nonnegative=nonnegative, at_least_one_positive=positive,
                    positive_mean_proved=nonnegative and positive,
                    inference="finite nonnegative sum positive iff at least one term positive")
    strict = all(v["positive_mean_proved"] for group in proofs.values()
                 for law in group.values() for v in law.values())
    return bool(all_optimal and per_root and strict), dict(
        all_optimal=all_optimal, all_audited=all_audited, per_root_nonregression=per_root,
        split_strict_mean_proofs=proofs, common_denominator_constructed=False)
