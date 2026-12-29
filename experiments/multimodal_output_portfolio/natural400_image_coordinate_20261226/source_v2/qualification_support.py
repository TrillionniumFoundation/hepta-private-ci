"""Observed-call/prefix ledger for fixed pure qualification; no execution on import."""
from fractions import Fraction as Q
import sys
import image_coordinate_exact_gate as gate

class RetainerInjected(RuntimeError):
    pass

class DeadlineInjected(RuntimeError):
    pass

class SecondaryRetentionInjected(RuntimeError):
    pass

class GateFinalRetentionInjected(RuntimeError):
    pass

class Recorder:
    def __init__(self, keep, check):
        if not callable(keep) or not callable(check):
            raise TypeError("Durable retention and deadline callbacks required")
        self.keep, self.check = keep, check
        self.current = None
        self.prefixes = []
        self.calls = []
        self.reference_calls = 0
        self.reference_returns = 0

    def prefix(self, value):
        name = self.current
        if name is None:
            raise RuntimeError("No fixed qualification case is open")
        # The outer callback must durably preserve typed original values.
        self.keep(name+"_prefix_%04d" % len(self.prefixes), value)
        self.prefixes.append({"case": name, "value": value})

    def invoke(self, name, kind, request, call, *, extra=None):
        self.check()
        if self.current is not None:
            raise RuntimeError("Only one pure case may be active")
        self.keep(name+"_request", {"case": name, "kind": kind, "request": request})
        self.current = name
        start = len(self.prefixes)
        answer = primary = trace = None
        try:
            answer = call()
        except BaseException as error:
            primary, trace = error, sys.exc_info()[2]
        finally:
            self.current = None
        value = {"case": name, "kind": kind, "request": request,
                 "returned": primary is None, "answer": answer,
                 "error": None if primary is None else
                   {"type": type(primary).__name__, "message": str(primary)},
                 "prefix_start": start, "prefix_end": len(self.prefixes),
                 "extra": None if extra is None else extra()}
        self.keep(name+"_RETURN_BEFORE_ASSERT", value)
        self.calls.append(value)
        return value, primary, trace

    def verify(self, record, error, *, expected_error=None, checks):
        matched_error = (error is None if expected_error is None
                         else type(error) is expected_error)
        row = {"case": record["case"], "expected_error":
               None if expected_error is None else expected_error.__name__,
               "matched_error": matched_error,
               "checks": checks, "passed": matched_error and all(checks.values())}
        self.keep(record["case"]+"_assertion", row)
        if not row["passed"]:
            if error is not None and not matched_error:
                raise error
            raise AssertionError("Fixed pure qualification failed: "+record["case"])
        return row

    def case_prefixes(self, record):
        return tuple(v["value"] for v in self.prefixes[
            record["prefix_start"]:record["prefix_end"]])

def dyadic_prefixes(prefixes):
    result = []
    for value in prefixes:
        if value.get("operation") == "dyadic_exp":
            result.append(value)
        elif type(value.get("prefix")) is dict and value["prefix"].get("operation") == "dyadic_exp":
            result.append(value["prefix"])
    return tuple(result)

def aggregates(prefixes):
    return tuple(v for v in prefixes
                 if v.get("operation") == "complete_or_partial_real_CE_gate")

def verify_divisions(prefix):
    divisions = prefix["divisions"]
    return (prefix["divisions_attempted"] == len(divisions)
            and prefix["divisions_returned"] == len(divisions)
            and all(type(v["numerator"]) is int and type(v["denominator"]) is int
                    and 0 <= v["numerator"] and 0 < v["denominator"]
                    and max(v["numerator"].bit_length(),v["denominator"].bit_length()) <= 512
                    and v["numerator"] == v["quotient"]*v["denominator"]+v["remainder"]
                    and 0 <= v["remainder"] < v["denominator"]
                    and v["returned"] == v["quotient"]+int(v["upward"] and v["remainder"] != 0)
                    for v in divisions))

def vector(value):
    if type(value) is not Q:
        raise TypeError("Exact scalar fixture")
    return (value,)*8
