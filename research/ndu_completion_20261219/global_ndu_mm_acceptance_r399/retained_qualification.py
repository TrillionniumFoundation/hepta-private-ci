"""Run exactly the frozen eight unittest methods, retaining all 30 calls."""
from dataclasses import fields
from fractions import Fraction
import struct
import unittest

import test_cell_global_mm_adapter as tests
from qualification_io import describe, encode


def wire(value):
    """Exact retained types, including inadmissible NaN and 257-bit test inputs."""
    dataclasses = (tests.CommonContract, tests.TerminalAtom, tests.EvaluationError,
                   tests.FrozenLaw, tests.Parameters)
    enums = (tests.ObjectiveFamily, tests.CostMode)
    nodes = 0

    def visit(item, depth):
        nonlocal nodes
        nodes += 1
        if depth > 24 or nodes > 100000:
            raise ValueError("retained structure bound")
        kind = type(item)
        if item is None or kind is bool:
            return item
        if kind is int:
            if abs(item).bit_length() > 512:
                raise ValueError("retained integer bound")
            return {"type": "int", "decimal": str(item)}
        if kind is Fraction:
            if max(abs(item.numerator).bit_length(), item.denominator.bit_length()) > 512:
                raise ValueError("retained rational bound")
            return {"type": "Fraction", "numerator_hex": hex(item.numerator),
                    "denominator_hex": hex(item.denominator)}
        if kind is float:
            return {"type": "binary64", "big_endian_hex": struct.pack(">d", item).hex()}
        if kind is str:
            if len(item.encode()) > 262144:
                raise ValueError("retained string bound")
            return item
        if kind is bytes:
            if len(item) > 131072:
                raise ValueError("retained raw declaration bound")
            return {"type": "bytes", "hex": item.hex()}
        if kind in enums:
            return {"type": kind.__name__, "value": item.value}
        if kind in dataclasses:
            return {"type": kind.__name__, "fields": {
                field.name: visit(getattr(item, field.name), depth + 1) for field in fields(item)}}
        if kind is list or kind is tuple:
            return {"type": kind.__name__, "items": [visit(child, depth + 1) for child in item]}
        if kind is dict and all(type(key) is str for key in item):
            return {key: visit(child, depth + 1) for key, child in item.items()}
        raise TypeError("unsupported retained type: " + kind.__module__ + "." + kind.__name__)

    return visit(value, 0)


class FirstFailure(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.failfast = True
        self.first_exception = None

    def addError(self, test, error):
        self.first_exception = self.first_exception or error
        super().addError(test, error)

    def addFailure(self, test, error):
        self.first_exception = self.first_exception or error
        super().addFailure(test, error)

    def addSubTest(self, test, subtest, error):
        if error is not None:
            self.first_exception = self.first_exception or error
        super().addSubTest(test, subtest, error)


def run(spec, evidence, state):
    if type(state) is not dict or state:
        raise ValueError("fresh qualification state required")
    state.update(status="STARTED", current_method=None, calls=[], methods=[],
                 retention_errors=[], first_error=None,
                 model_calls=0, H_calls=0, Rust_calls=0, policy_activation=False)
    original = tests.compare_declared_policies
    retention_latch = []

    def retain(row, outcome):
        # Keep live objects before serialization and before any caller assertion.
        row["pending_outcome"] = outcome
        try:
            receipt = evidence.put("calls/%02d.OUTCOME.json" % row["index"], encode(wire(outcome)))
        except BaseException as error:
            state["retention_errors"].append(describe(error))
            retention_latch.append(error)
            raise
        row["outcome_artifact"] = receipt
        del row["pending_outcome"]

    def recorded(old, new, parameters, journal):
        if retention_latch:
            raise retention_latch[0]
        if len(state["calls"]) >= 30:
            raise ValueError("fixed comparison menu exhausted")
        row = {"index": len(state["calls"]), "method": state["current_method"],
               "entered": False, "returned": False, "raised": None,
               "core_entered": False, "core_returned": False, "unknown_hold": False}
        state["calls"].append(row)
        raw_input = {"baseline": old, "candidate": new, "parameters": parameters,
                     "journal_before": dict(journal)}
        row["input_artifact"] = evidence.put("calls/%02d.INPUT.json" % row["index"], encode(wire(raw_input)))
        row["entered"] = True
        try:
            result = original(old, new, parameters, journal)
        except BaseException as error:
            row["raised"] = describe(error)
            row["core_entered"] = journal.get("core_entered", False)
            row["core_returned"] = journal.get("core_returned", False)
            try:
                retain(row, {"returned": False, "exception": row["raised"], "journal": journal})
            except BaseException:
                pass  # Keep both failures; rethrow the original candidate error.
            raise
        row["returned"] = True
        outcome = {"returned": True, "result": result, "journal": journal}
        row["pending_outcome"] = outcome
        row["core_entered"] = journal.get("core_entered", False)
        row["core_returned"] = journal.get("core_returned", False)
        row["unknown_hold"] = result.get("decision") == "KEEP_UNRESOLVED"
        retain(row, outcome)
        return result

    tests.compare_declared_policies = recorded
    try:
        for index, expected in enumerate(spec["methods"]):
            state["current_method"] = expected["method"]
            first = len(state["calls"])
            result = FirstFailure()
            tests.FinitePolicyComparisonTests(expected["method"]).run(result)
            calls = state["calls"][first:]
            method = {"method": expected["method"], "tests_run": result.testsRun,
                      "calls": len(calls), "returns": sum(row["returned"] for row in calls),
                      "refusals": sum(row["raised"] is not None for row in calls),
                      "errors": [{"test": case.id(), "traceback": text} for case, text in result.errors],
                      "failures": [{"test": case.id(), "traceback": text} for case, text in result.failures],
                      "skipped": [(case.id(), reason) for case, reason in result.skipped],
                      "unexpected_successes": [case.id() for case in result.unexpectedSuccesses],
                      "expected_failures": [(case.id(), text) for case, text in result.expectedFailures]}
            state["methods"].append(method)
            try:
                evidence.put("methods/%02d.json" % index, encode(method))
            except BaseException as error:
                state["retention_errors"].append(describe(error))
                retention_latch.append(error)
            if result.first_exception is not None:
                raise result.first_exception[1].with_traceback(result.first_exception[2])
            if retention_latch:
                raise retention_latch[0]
            if not result.wasSuccessful() or result.testsRun != 1 or any(method[key] for key in (
                    "skipped", "unexpected_successes", "expected_failures")):
                raise ValueError("fixed unittest method did not complete normally")
            if {key: method[key] for key in ("method", "calls", "returns", "refusals")} != expected:
                raise ValueError("fixed per-method call count mismatch")
        rows = state["calls"]
        totals = {"comparisons": len(rows), "returns": sum(row["returned"] for row in rows),
                  "refusals": sum(row["raised"] is not None for row in rows),
                  "core_returns": sum(row["core_returned"] for row in rows),
                  "core_refusals": sum(row["core_entered"] and not row["core_returned"]
                                       and row["raised"] is not None for row in rows),
                  "unknown_holds": sum(row["unknown_hold"] for row in rows)}
        state["totals"] = totals
        if totals != spec["totals"] or not all(row["entered"] for row in rows):
            raise ValueError("fixed 30 comparison totals mismatch")
        state.update(status="COMPLETE", current_method=None)
        return state
    except BaseException as error:
        state.update(status="FAILED", first_error=describe(error))
        raise
    finally:
        tests.compare_declared_policies = original
