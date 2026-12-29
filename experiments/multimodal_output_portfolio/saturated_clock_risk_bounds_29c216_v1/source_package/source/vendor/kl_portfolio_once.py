#!/usr/bin/env python3
"""Public finite-action CE-minus-KL optimizer, strict intervals, and once runner.

Python >=3.10 standard library. Source-only at author handoff. This file does
not read model, target, private B2, cloud credentials, or network resources.
Root alone authorizes actual execution. The legacy objective is unchanged.
"""
import argparse
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile
import zlib

VERSION = "ndu.kl-portfolio.interval-global.v1"
SCALE = 1 << 192
TERMS = 64
ARTIFACT = "KL_PORTFOLIO_ACTUAL_V1.zip"
PROTOCOL = {
    "schema": VERSION,
    "scientific_objective": "CE_eta(pi,Q)-tau*KL(pi||pi0)",
    "legacy_objective_modified": False,
    "inputs": "public exact rational toy data only",
    "eta_zero": "rejected; the risk-neutral limit is outside this interface",
    "domain": {"actions_max": 5, "Q_abs_max": "1", "Q_spread_max": "1/2",
               "eta": ["1", "4"], "tau": ["1/8", "1"], "prior_min": "1/8",
               "input_fraction_bits": 128, "exp_absolute_argument_max": "64"},
    "fixed_matrix": {"semantic_groups": 8, "top_requests": 54,
                     "top_returns": 47, "expected_top_exceptions": 7,
                     "grid_portfolios_per_selected_case": 15},
    "limits": {"child_wall_seconds": 480, "child_cpu_soft": 430,
               "child_cpu_hard": 450, "parent_cpu_soft": 60,
               "parent_cpu_hard": 75, "wrapper_wall_seconds": 570,
               "absolute_wrapper_wall_seconds": 600,
               "address_space_bytes": 536870912, "single_cpu": True,
               "journal_cap_bytes": 16777216, "control_cap_bytes": 8388608,
               "record_cap": 20000, "single_record_bytes": 1048576,
               "strict_calls": 10000, "global_point_evaluations": 1536,
               "max_points_per_solve": 257, "stream_cap_bytes_each": 1048576,
               "raw_total_cap_bytes": 26214400, "zip_cap_bytes": 29360128,
               "export_total_cap_bytes": 33554432,
               "minimum_free_disk_bytes": 100663296},
    "retention": "each request and complete typed return/exception before assertions; no retry",
    "counting": "top calls fixed; backend/component calls and interval cells actual and bounded; series arithmetic is not a wire call",
    "artifact": ARTIFACT,
    "normal_profile": "public-ml-600s-work1g-art32m-v1",
    "no_claims": ["B2 physical inputs", "legacy fee/model update",
                  "hard codec derivatives", "Merton optimizer",
                  "IEEE whole-graph enclosure", "unbounded-domain optimum"]}


class BudgetExceeded(RuntimeError):
    pass


class SolverBudgetExceeded(BudgetExceeded):
    """Only the explicitly predeclared per-solve point cap uses this type."""


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    def __post_init__(self):
        if type(self.lo) is not F or type(self.hi) is not F or self.lo > self.hi:
            raise ValueError("Exact ordered rational interval required")


def rational(x, label="rational", bits=4096):
    if type(x) is not F:
        raise TypeError(label + ": exact Fraction required")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > bits:
        raise ValueError(label + ": rational bit bound")
    return x


def point(x):
    return Interval(rational(x), x)


def as_interval(x):
    return x if type(x) is Interval else point(x)


def floor_q(x):
    return x.numerator // x.denominator


def ceil_q(x):
    return -((-x.numerator) // x.denominator)


def outward(lo, hi):
    if lo > hi:
        raise ValueError("Reversed enclosure")
    if lo == hi:
        return Interval(lo, hi)
    return Interval(F(floor_q(lo*SCALE), SCALE), F(ceil_q(hi*SCALE), SCALE))


def add(a, b):
    a, b = as_interval(a), as_interval(b)
    return outward(a.lo+b.lo, a.hi+b.hi)


def neg(a):
    a = as_interval(a)
    return Interval(-a.hi, -a.lo)


def sub(a, b):
    return add(a, neg(b))


def mul(a, b):
    a, b = as_interval(a), as_interval(b)
    corners = (a.lo*b.lo, a.lo*b.hi, a.hi*b.lo, a.hi*b.hi)
    return outward(min(corners), max(corners))


def div(a, b):
    b = as_interval(b)
    if b.lo <= 0 <= b.hi:
        raise ValueError("Division enclosure contains zero")
    return mul(a, outward(1/b.hi, 1/b.lo))


def interval_sum(values):
    result = point(F())
    for value in values:
        result = add(result, value)
    return result


def intersect(a, lo, hi):
    a = as_interval(a)
    return Interval(max(a.lo, lo), min(a.hi, hi))


def _exp_positive(x):
    """Directed fixed-point Taylor recurrence: no huge exact power denominator."""
    if x == 0:
        return point(F(1))
    y, squarings = x, 0
    while y > F(1, 2):
        y /= 2
        squarings += 1
    low = high = sum_low = sum_high = SCALE
    for k in range(1, TERMS+1):
        low = floor_q(F(low)*y/k)
        high = ceil_q(F(high)*y/k)
        sum_low += low
        sum_high += high
    first_high = ceil_q(F(high)*y/(TERMS+1))
    tail_high = ceil_q(F(first_high)/(1-y/(TERMS+2)))
    result = Interval(F(sum_low, SCALE), F(sum_high+tail_high, SCALE))
    for _ in range(squarings):
        result = outward(result.lo*result.lo, result.hi*result.hi)
    return result


def strict_exp(x):
    rational(x)
    if abs(x) > 64:
        raise ValueError("Strict exp argument outside [-64,64]")
    if x >= 0:
        return _exp_positive(x)
    positive = _exp_positive(-x)
    return outward(1/positive.hi, 1/positive.lo)


def _log_unit(y):
    if not F(1) <= y <= F(2):
        raise ValueError("Log range reduction")
    z = (y-1)/(y+1)
    z2 = z*z
    low, high = floor_q(z*SCALE), ceil_q(z*SCALE)
    sum_low = sum_high = 0
    for j in range(TERMS):
        sum_low += floor_q(F(2*low, 2*j+1))
        sum_high += ceil_q(F(2*high, 2*j+1))
        low = floor_q(F(low)*z2)
        high = ceil_q(F(high)*z2)
    tail_high = ceil_q(F(2*high, 2*TERMS+1)/(1-z2))
    return Interval(F(sum_low, SCALE), F(sum_high+tail_high, SCALE))


def strict_log(x):
    rational(x)
    if x <= 0:
        raise ValueError("Strict log argument must be positive")
    k = x.numerator.bit_length()-x.denominator.bit_length()
    two_k = F(1 << k) if k >= 0 else F(1, 1 << (-k))
    y = x/two_k
    while y < 1:
        y *= 2
        k -= 1
    while y >= 2:
        y /= 2
        k += 1
    return add(_log_unit(y), mul(F(k), _log_unit(F(2))))


def project(x):
    if type(x) is F:
        return {"$fraction": [str(x.numerator), str(x.denominator)]}
    if type(x) is Interval:
        return {"$interval": [project(x.lo), project(x.hi)]}
    if type(x) is tuple:
        return {"$tuple": [project(v) for v in x]}
    if type(x) is list:
        return {"$list": [project(v) for v in x]}
    if type(x) is float:
        return {"$rejected_float_hex": x.hex()}
    if type(x) is dict:
        if any(type(k) is not str for k in x):
            raise TypeError("String-key retained map required")
        return {k: project(v) for k, v in x.items()}
    if x is None or type(x) in (str, int, bool):
        return x
    raise TypeError("Unsupported returned type: "+type(x).__name__)


def unproject(x, depth=0):
    if depth > 96:
        raise ValueError("Typed depth bound")
    if type(x) is dict:
        if set(x) == {"$fraction"}:
            a = x["$fraction"]
            if (type(a) is not list or len(a) != 2
                    or any(type(v) is not str or len(v) > 11000 for v in a)):
                raise ValueError("Fraction descriptor")
            n, d = map(int, a)
            result = F(n, d)
            if d <= 0 or (result.numerator, result.denominator) != (n, d):
                raise ValueError("Canonical fraction descriptor")
            return result
        if set(x) == {"$interval"}:
            a = x["$interval"]
            if type(a) is not list or len(a) != 2:
                raise ValueError("Interval descriptor")
            return Interval(*(unproject(v, depth+1) for v in a))
        if set(x) in ({"$tuple"}, {"$list"}):
            tag = next(iter(x))
            if type(x[tag]) is not list:
                raise ValueError("Sequence descriptor")
            a = [unproject(v, depth+1) for v in x[tag]]
            return tuple(a) if tag == "$tuple" else a
        if set(x) == {"$rejected_float_hex"}:
            return float.fromhex(x["$rejected_float_hex"])
        return {k: unproject(v, depth+1) for k, v in x.items()}
    if x is None or type(x) in (str, int, bool):
        return x
    raise TypeError("Unrecognized untagged record")


def encoded(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_pin(path):
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1 << 20), b""):
            h.update(data)
            size += len(data)
    return {"bytes": size, "sha256": h.hexdigest()}


def sync_dir(path):
    fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create_raw(path, data, cap):
    if len(data) > cap or path.is_symlink():
        raise BudgetExceeded("Create-only artifact bound")
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise IOError("Artifact full-byte readback")
    sync_dir(path.parent)
    return {"name": path.name, **file_pin(path)}


class Trace:
    def __init__(self, root):
        self.root = root
        self.root.mkdir(exist_ok=False)
        sync_dir(root.parent)
        self.path = root/"TRACE.jsonl"
        self.stream = self.path.open("xb+")
        self.stream.flush()
        os.fsync(self.stream.fileno())
        sync_dir(root)
        self.index = []
        self.calls = []
        self.bytes = self.checks = self.control_bytes = 0
        self.counts = Counter()
        self.case = "SETUP"
        self.started = time.monotonic()
        self.closed = False
        self.last_return = None

    def before(self):
        if self.closed:
            raise ValueError("Trace is closed")
        if time.monotonic()-self.started >= PROTOCOL["limits"]["child_wall_seconds"]:
            raise BudgetExceeded("Cooperative scientific wall bound")

    def save(self, event, role, value, call_id=None, emergency=False):
        if self.closed:
            raise ValueError("Trace is closed")
        if not emergency:
            self.before()
        item = {"sequence": len(self.index)+1, "case": self.case,
                "event": event, "role": role, "call_id": call_id,
                "value": project(value)}
        data = encoded(item)
        limits = PROTOCOL["limits"]
        reserve = 0 if emergency else 65536
        records_reserve = 0 if emergency else 8
        if (len(data) > limits["single_record_bytes"]
                or len(self.index) >= limits["record_cap"]-records_reserve
                or self.bytes+len(data) > limits["journal_cap_bytes"]-reserve):
            raise BudgetExceeded("Full-return journal cap")
        offset = self.bytes
        self.stream.seek(offset)
        self.stream.write(data)
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.seek(offset)
        if self.stream.read(len(data)) != data:
            raise IOError("Journal original-byte readback")
        pin = {"sequence": len(self.index)+1, "offset": offset,
               "bytes": len(data), "sha256": sha(data), "event": event,
               "role": role, "case": self.case}
        self.index.append(pin)
        self.bytes += len(data)
        return pin

    def call(self, role, function, request, level="component", expected=None):
        call = {"id": len(self.calls)+1, "case": self.case, "role": role,
                "level": level, "attempted": False, "returned": False,
                "retained": False,
                "expected_exception": None if expected is None else expected.__name__}
        self.calls.append(call)
        call["request"] = self.save("request", role, request, call["id"])
        try:
            self.before()
            if level == "backend" and self.counts["backend"] >= PROTOCOL["limits"]["strict_calls"]:
                raise BudgetExceeded("Strict primitive call cap")
            if role == "point" and self.counts["point"] >= PROTOCOL["limits"]["global_point_evaluations"]:
                raise BudgetExceeded("Global point-evaluation cap")
            call["attempted"] = True
            self.counts[level] += 1
            self.counts["role."+role] += 1
            if role == "point":
                self.counts["point"] += 1
            value = function()
            call["returned"] = True
            call["return"] = self.save("return", role, value, call["id"])
            call["retained"] = True
            self.last_return = call["return"]
        except BaseException as error:
            detail = {"type": type(error).__name__, "message": str(error),
                      "traceback": traceback.format_exc(),
                      "operator_returned_before_error": call["returned"]}
            call["exception"] = detail
            try:
                call["failure"] = self.save("exception", role, detail,
                                            call["id"], emergency=True)
            except BaseException as retention_error:
                call["failure_retention_error"] = {
                    "type": type(retention_error).__name__, "message": str(retention_error)}
                raise error
            if expected is not None and type(error) is expected and not call["returned"]:
                call["expected_exception_retained"] = True
                return {"expected_exception": detail, "call_id": call["id"]}
            raise
        if expected is not None:
            raise AssertionError("Expected exception was not raised")
        return value

    def check(self, name, truth, evidence):
        self.checks += 1
        self.save("check", name, {"passed": bool(truth), "evidence": evidence})
        if not truth:
            raise AssertionError(name)

    def control(self, name, value):
        data = encoded(value)
        if self.control_bytes+len(data) > PROTOCOL["limits"]["control_cap_bytes"]:
            raise BudgetExceeded("Control reserve cap")
        pin = create_raw(self.root/name, data, PROTOCOL["limits"]["control_cap_bytes"])
        self.control_bytes += len(data)
        return pin

    def saved_value(self, pin):
        """Read an already ACKed original; do not call a numerical backend."""
        if pin not in self.index:
            raise ValueError("Unknown retained record")
        self.stream.seek(pin["offset"])
        data = self.stream.read(pin["bytes"])
        if len(data) != pin["bytes"] or sha(data) != pin["sha256"]:
            raise IOError("Saved point original differs")
        return unproject(json.loads(data)["value"])

    def close_and_read(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()
        self.closed = True
        offset = count = 0
        with self.path.open("rb") as stream:
            for pin in self.index:
                data = stream.read(pin["bytes"])
                if (len(data) != pin["bytes"] or sha(data) != pin["sha256"]
                        or offset != pin["offset"]):
                    raise IOError("Final full journal readback")
                record = json.loads(data)
                restored = unproject(record["value"])
                if (record["sequence"] != count+1
                        or encoded(dict(record, value=project(restored))) != data):
                    raise ValueError("Full typed roundtrip differs")
                offset += len(data)
                count += 1
            if stream.read(1):
                raise ValueError("Unexpected journal tail; no ACK promotion")
        return {"records": count, "bytes": offset, "file": file_pin(self.path),
                "complete_typed_readback": True,
                "actual_returned": sum(c["returned"] for c in self.calls),
                "durably_retained_returns": sum(c["retained"] for c in self.calls)}


class Math:
    """The two transcendental backend boundaries always preserve full returns."""
    def __init__(self, trace):
        self.trace = trace

    def exp(self, x):
        return self.trace.call("strict_exp", lambda: strict_exp(x),
                               {"x": x}, level="backend")

    def log(self, x):
        return self.trace.call("strict_log", lambda: strict_log(x),
                               {"x": x}, level="backend")

    def exp_interval(self, x):
        if x.lo == x.hi:
            return self.exp(x.lo)
        low = self.exp(x.lo)
        high = self.exp(x.hi)
        return Interval(low.lo, high.hi)

    def log_interval(self, x):
        if x.lo == x.hi:
            return self.log(x.lo)
        low = self.log(x.lo)
        high = self.log(x.hi)
        return Interval(low.lo, high.hi)


def validate_problem(problem):
    if type(problem) is not dict or set(problem) != {"Q", "prior", "eta", "tau"}:
        raise ValueError("Exact problem fields required")
    values, prior = problem["Q"], problem["prior"]
    if (type(values) is not tuple or type(prior) is not tuple
            or not 1 <= len(values) <= 5 or len(values) != len(prior)):
        raise ValueError("One to five equally indexed actions")
    for value in values:
        rational(value, "Q", 128)
    for value in prior:
        rational(value, "prior", 128)
    eta = rational(problem["eta"], "eta", 128)
    tau = rational(problem["tau"], "tau", 128)
    if not F(1) <= eta <= F(4):
        raise ValueError("eta in [1,4]; eta=0 is explicitly outside this interface")
    if not F(1, 8) <= tau <= F(1):
        raise ValueError("tau in [1/8,1]; tau=0 outside this interface")
    if any(abs(x) > 1 for x in values) or max(values)-min(values) > F(1, 2):
        raise ValueError("Q absolute/spread domain")
    if any(p < F(1, 8) for p in prior) or sum(prior, F()) != 1:
        raise ValueError("Strict positive normalized prior with minimum 1/8")
    return values, prior, eta, tau


def prepare_problem(problem, math):
    values, prior, eta, tau = validate_problem(problem)
    shift = min(values)
    a = tuple(math.exp(-eta*(v-shift)) for v in values)
    m_lower = min(x.lo for x in a)
    if not 0 < m_lower <= 1 or any(x.hi > 1 for x in a):
        raise ValueError("Invalid positive exp enclosure")
    t_upper = 1/m_lower
    if t_upper/(eta*tau) > 64:
        raise ValueError("This exact interval domain exceeds the exp span contract")
    prior_logs = tuple(math.log(p) for p in prior)
    kl_upper = math.log(1/min(prior)).hi
    return {"schema": VERSION, "problem": problem, "shift": shift,
            "a": a, "m_lower": m_lower, "t_domain": (F(1), t_upper),
            "prior_logs": prior_logs, "kl_upper": kl_upper,
            "a_are_intervals_not_midpoints": True,
            "domain_enlargement_proof": "Every t has F(t)<=sup J; the interval contains [1,1/min a]"}


def dual_point(context, t, math):
    rational(t)
    if not context["t_domain"][0] <= t <= context["t_domain"][1]:
        raise ValueError("Point outside covered dual interval")
    problem = context["problem"]
    eta, tau, prior = problem["eta"], problem["tau"], problem["prior"]
    g = tuple(math.exp_interval(mul(-t/(eta*tau), a)) for a in context["a"])
    weighted = tuple(mul(p, v) for p, v in zip(prior, g))
    partition = interval_sum(weighted)
    if partition.lo <= 0:
        raise ValueError("Partition lower bound must be positive")
    log_partition = math.log_interval(partition)
    log_t = math.log(t)
    value = add(context["shift"], add(div(add(F(1), log_t), eta),
                                     mul(tau, log_partition)))
    mean = div(interval_sum(mul(a, w) for a, w in zip(context["a"], weighted)), partition)
    mean = intersect(mean, context["m_lower"], F(1))
    derivative = div(sub(1/t, mean), eta)
    portfolio = tuple(intersect(div(w, partition), F(), F(1)) for w in weighted)
    return {"t": t, "value": value, "derivative": derivative,
            "g": g, "weighted_g": weighted, "partition": partition,
            "log_partition": log_partition, "log_t": log_t,
            "mean_a": mean, "gibbs_probability_intervals": portfolio,
            "expression": "shift+(1+log(t))/eta+tau*log(sum(prior*exp(-t*a/(eta*tau))))"}


def validate_portfolio(context, portfolio):
    if type(portfolio) is not tuple or len(portfolio) != len(context["a"]):
        raise ValueError("Exact tuple portfolio shape")
    for p in portfolio:
        rational(p, "portfolio")
    if any(p < 0 for p in portfolio) or sum(portfolio, F()) != 1:
        raise ValueError("Portfolio must be a probability vector")


def direct_objective(context, portfolio, math):
    """Independent explicit-portfolio primal evaluation, not the dual value."""
    validate_portfolio(context, portfolio)
    problem = context["problem"]
    weighted_exp = interval_sum(mul(p, a) for p, a in zip(portfolio, context["a"]))
    log_mean = math.log_interval(weighted_exp)
    ce = sub(context["shift"], div(log_mean, problem["eta"]))
    ce = intersect(ce, min(problem["Q"]), max(problem["Q"]))
    terms = []
    for p, p0 in zip(portfolio, problem["prior"]):
        terms.append(point(F()) if p == 0 else mul(p, math.log(p/p0)))
    kl = intersect(interval_sum(terms), F(), context["kl_upper"])
    objective = sub(ce, mul(problem["tau"], kl))
    return {"portfolio": portfolio, "weighted_exp": weighted_exp,
            "log_mean": log_mean, "ce": ce, "kl_terms": tuple(terms),
            "kl": kl, "objective": objective,
            "zero_probability_convention": "0*log(0)=0",
            "regularized_objective": True}


def heuristic_softmax(context, math):
    """The true real softmax(eta Q), not a midpoint substitute or an optimum."""
    problem = context["problem"]
    n, eta, tau = len(context["a"]), problem["eta"], problem["tau"]
    exponentials = tuple(div(F(1), a) for a in context["a"])
    partition = interval_sum(exponentials)
    log_partition = math.log_interval(partition)
    probabilities = tuple(intersect(div(x, partition), F(), F(1)) for x in exponentials)
    log_probabilities = tuple(sub(eta*(v-context["shift"]), log_partition) for v in problem["Q"])
    mean_exp = interval_sum(mul(p, a) for p, a in zip(probabilities, context["a"]))
    ce_direct = sub(context["shift"], div(math.log_interval(mean_exp), eta))
    ce_identity = add(context["shift"], div(sub(log_partition, math.log(F(n))), eta))
    ce = intersect(ce_direct, ce_identity.lo, ce_identity.hi)
    ce = intersect(ce, min(problem["Q"]), max(problem["Q"]))
    terms = tuple(mul(p, sub(logp, logp0)) for p, logp, logp0 in
                  zip(probabilities, log_probabilities, context["prior_logs"]))
    kl = intersect(interval_sum(terms), F(), context["kl_upper"])
    return {"probability_intervals": probabilities, "log_probability_intervals": log_probabilities,
            "policy_expression": "softmax(eta*Q), uniform logit reference",
            "not_an_optimization_claim": True, "ce_direct": ce_direct,
            "ce_common_value_identity": ce_identity, "ce": ce, "kl_terms": terms,
            "kl": kl, "objective": sub(ce, mul(tau, kl))}


def direct_vertices(context, math):
    problem = context["problem"]
    rows = []
    for i, (value, p0) in enumerate(zip(problem["Q"], problem["prior"])):
        kl = math.log(1/p0)
        score = sub(value, mul(problem["tau"], kl))
        rows.append({"index": i, "ce": point(value), "kl": kl,
                     "objective": score, "portfolio": tuple(F(int(j == i)) for j in range(len(context["a"])) )})
    return {"rows": rows,
            "best_regularized_vertex": Interval(max(r["objective"].lo for r in rows),
                                                 max(r["objective"].hi for r in rows)),
            "unregularized_best_vertex_value": max(problem["Q"]),
            "not_B2_Direct_arm": True}


def upper_correction(d, k_upper, radius):
    if d < 0 or radius < 0:
        raise ValueError("Taylor certificate parameters")
    u = radius if k_upper >= 0 else min(radius, d/(-k_upper))
    # u=0 is included: if d=0 and k<0, u=0, not the negative endpoint value.
    return d*u+k_upper*u*u/2, u


def make_leaf(context, lo, hi, identifier, math, trace):
    center = (lo+hi)/2
    returned = trace.call("point", lambda: dual_point(context, center, math),
                          {"context": context, "t": center})
    receipt = dict(trace.last_return)
    eta, tau = context["problem"]["eta"], context["problem"]["tau"]
    k_upper = -1/(eta*hi*hi)+(1-context["m_lower"])**2/(4*eta*eta*tau)
    d = max(abs(returned["derivative"].lo), abs(returned["derivative"].hi))
    correction, argmax_radius = upper_correction(d, k_upper, (hi-lo)/2)
    upper = min(max(context["problem"]["Q"]), returned["value"].hi+correction)
    if upper < returned["value"].lo:
        raise AssertionError("Global upper conflicts with point lower")
    leaf = {"id": identifier, "lo": lo, "hi": hi, "center": center,
            "point_value": returned["value"], "point_derivative": returned["derivative"],
            "K_upper": k_upper, "absolute_derivative_upper": d,
            "radius_argmax": argmax_radius, "upper": upper,
            "point_return": receipt}
    return leaf, returned


def solve(problem, math, trace, tolerance=F(1, 4096), max_points=257):
    rational(tolerance, "tolerance", 128)
    if (not F(1, 1 << 24) <= tolerance <= F(1, 1024)
            or type(max_points) is not int or not 1 <= max_points <= 257):
        raise ValueError("Fixed solve tolerance/point-cap contract")
    context = trace.call("prepare", lambda: prepare_problem(problem, math), {"problem": problem})
    prior_result = trace.call("primal_objective", lambda: direct_objective(context, problem["prior"], math),
                              {"context": context, "portfolio": problem["prior"]})
    first, best_point = make_leaf(context, *context["t_domain"], 0, math, trace)
    leaves = {0: first}
    points = 1
    next_id = 1
    lower = max(prior_result["objective"].lo, best_point["value"].lo)
    splits = []
    while True:
        trace.before()
        upper = max(leaf["upper"] for leaf in leaves.values())
        if upper < lower:
            raise AssertionError("Global certificate is inconsistent")
        if upper-lower <= tolerance/4:
            break
        if points+2 > max_points:
            prefix = {"context": context, "complete_cover": list(leaves.values()),
                      "points_returned": points, "lower": lower, "upper": upper,
                      "tolerance": tolerance, "first_point_return": first["point_return"],
                      "best_point": best_point, "splits": splits}
            trace.save("failure_prefix", "solver_point_cap", prefix, emergency=True)
            raise SolverBudgetExceeded("Predeclared per-solve point cap reached; no retry")
        old = max(leaves.values(), key=lambda leaf: (leaf["upper"], -leaf["id"]))
        midpoint = old["center"]
        if midpoint == old["lo"] or midpoint == old["hi"]:
            raise AssertionError("Nonpositive dual subdivision width")
        # Do not remove old until both complete point returns have been retained.
        left, left_point = make_leaf(context, old["lo"], midpoint, next_id, math, trace)
        right, right_point = make_leaf(context, midpoint, old["hi"], next_id+1, math, trace)
        points += 2
        next_id += 2
        split = {"parent": old["id"], "left": left["id"], "right": right["id"],
                 "parent_interval": (old["lo"], old["hi"]), "midpoint": midpoint,
                 "left_return": left["point_return"], "right_return": right["point_return"]}
        trace.save("cover_replacement", "two_children_acknowledged", split)
        del leaves[old["id"]]
        leaves[left["id"]], leaves[right["id"]] = left, right
        splits.append(split)
        for value in (left_point, right_point):
            if value["value"].lo > best_point["value"].lo:
                best_point = value
        lower = max(lower, best_point["value"].lo)
    unnormalized = tuple((p.lo+p.hi)/2 for p in best_point["weighted_g"])
    denominator = sum(unnormalized, F())
    if denominator <= 0:
        raise ValueError("Explicit positive rational portfolio required")
    portfolio = tuple(x/denominator for x in unnormalized)
    candidate = trace.call("primal_objective", lambda: direct_objective(context, portfolio, math),
                           {"context": context, "portfolio": portfolio})
    if prior_result["objective"].lo >= candidate["objective"].lo:
        candidate = prior_result
    gap = upper-candidate["objective"].lo
    # A feasible lower bound is recomputed directly, not taken from a stationary t.
    if not 0 <= gap <= tolerance:
        trace.save("failure_prefix", "explicit_portfolio_gap", {
            "candidate": candidate, "upper": upper, "gap": gap,
            "leaves": list(leaves.values()), "tolerance": tolerance}, emergency=True)
        raise ValueError("Explicit portfolio did not meet the frozen global gap")
    return {"schema": VERSION, "context": context, "candidate": candidate,
            "global_upper": upper, "global_objective_interval": Interval(candidate["objective"].lo, upper),
            "objective_gap_upper": gap, "requested_tolerance": tolerance,
            "leaves": sorted(leaves.values(), key=lambda leaf: (leaf["lo"], leaf["hi"])),
            "point_evaluations": points, "splits": splits,
            "best_dual_point": best_point, "prior_primal": prior_result,
            "all_leaves_cover_full_domain": True,
            "global_not_stationary_certificate": True,
            "explicit_rational_portfolio": True}


def fixed_matrix():
    uniform = (F(1, 3),)*3
    standard = (F(), F(1, 4), F(1, 2))
    cases = [
        ("C01", {"Q": (F(1, 4),)*3, "prior": (F(1, 2), F(1, 3), F(1, 6)),
                 "eta": F(4), "tau": F(1, 2)}),
        ("C02", {"Q": standard, "prior": uniform, "eta": F(4), "tau": F(1, 8)}),
        ("C03", {"Q": standard, "prior": uniform, "eta": F(4), "tau": F(1, 2)}),
        ("C04", {"Q": standard, "prior": uniform, "eta": F(4), "tau": F(1)}),
        ("C05", {"Q": (F(-1, 4), F(-1, 8), F(), F(1, 8), F(1, 4)),
                 "prior": (F(1, 4), F(1, 4), F(1, 6), F(1, 6), F(1, 6)), "eta": F(2), "tau": F(1, 4)})]
    grid = tuple((F(i, 4), F(j, 4), F(4-i-j, 4))
                 for i in range(5) for j in range(5-i))
    reject_base = dict(cases[1][1])
    rejects = [
        ("eta_zero", dict(reject_base, eta=F()), "ValueError"),
        ("tau_zero", dict(reject_base, tau=F()), "ValueError"),
        ("six_action_shape", dict(reject_base, Q=(F(),)*6, prior=(F(1, 6),)*6), "ValueError"),
        ("unnormalized_prior", dict(reject_base, prior=(F(1, 3), F(1, 3), F(1, 2))), "ValueError"),
        ("unsupported_span", dict(reject_base, Q=(F(), F(1, 4), F(3, 4))), "ValueError"),
        ("float_Q", dict(reject_base, Q=(0.0, F(1, 4), F(1, 2))), "TypeError")]
    return {"cases": cases, "tolerance": F(1, 4096), "grid": grid,
            "grid_cases": ("C02", "C04"), "shift": F(1, 8),
            "shift_base": "C05", "cap_case": cases[1][1],
            "cap_points": 1, "cap_tolerance": F(1, 1 << 20),
            "rejects": rejects, "declared_top_counts": (54, 47, 7),
            "private_inputs": False, "fixed_before_execution": True}


def check_certificate(result, trace):
    """Exact structural verification from saved endpoints, no exp/log replay."""
    context, leaves = result["context"], result["leaves"]
    domain = context["t_domain"]
    eta, tau = context["problem"]["eta"], context["problem"]["tau"]
    trace.check("certificate.nonempty_full_cover", bool(leaves)
                and leaves[0]["lo"] == domain[0] and leaves[-1]["hi"] == domain[1], domain)
    previous = domain[0]
    seen = set()
    for leaf in leaves:
        trace.check("certificate.no_hole_or_overlap", leaf["lo"] == previous
                    and leaf["lo"] <= leaf["hi"] and leaf["id"] not in seen,
                    {"id": leaf["id"], "interval": (leaf["lo"], leaf["hi"]), "previous": previous})
        previous = leaf["hi"]
        seen.add(leaf["id"])
        saved = trace.saved_value(leaf["point_return"])
        trace.check("certificate.original_point_identity",
                    saved["t"] == (leaf["lo"]+leaf["hi"])/2 == leaf["center"]
                    and saved["value"] == leaf["point_value"]
                    and saved["derivative"] == leaf["point_derivative"], leaf["point_return"])
        k = -1/(eta*leaf["hi"]*leaf["hi"])+(1-context["m_lower"])**2/(4*eta*eta*tau)
        d = max(abs(saved["derivative"].lo), abs(saved["derivative"].hi))
        h = (leaf["hi"]-leaf["lo"])/2
        # Independent finite maximization of the quadratic on [0,h].
        candidates = [(F(), F()), (h, d*h+k*h*h/2)]
        if k < 0 and 0 <= -d/k <= h:
            u = -d/k
            candidates.append((u, d*u+k*u*u/2))
        correction = max(value for _, value in candidates)
        upper = min(max(context["problem"]["Q"]), saved["value"].hi+correction)
        trace.check("certificate.taylor_upper_from_originals",
                    k == leaf["K_upper"] and d == leaf["absolute_derivative_upper"]
                    and upper == leaf["upper"] and upper >= saved["value"].lo,
                    {"id": leaf["id"], "independent_quadratic_candidates": candidates,
                     "upper": upper})
    candidate = result["candidate"]
    portfolio = candidate["portfolio"]
    trace.check("certificate.explicit_probability", all(p >= 0 for p in portfolio)
                and sum(portfolio, F()) == 1, portfolio)
    global_upper = max(leaf["upper"] for leaf in leaves)
    trace.check("certificate.global_gap", global_upper == result["global_upper"]
                and global_upper-candidate["objective"].lo == result["objective_gap_upper"]
                and 0 <= result["objective_gap_upper"] <= result["requested_tolerance"],
                {"objective": candidate["objective"], "upper": global_upper,
                 "gap": result["objective_gap_upper"]})
    trace.check("certificate.finite_subdivision_counts", result["point_evaluations"] == 1+2*len(result["splits"])
                and len(leaves) == 1+len(result["splits"]),
                {"points": result["point_evaluations"], "leaves": len(leaves), "splits": len(result["splits"])})


def shifted_objective(problem, portfolio, shift, math, trace):
    shifted = dict(problem, Q=tuple(q+shift for q in problem["Q"]))
    context = trace.call("prepare", lambda: prepare_problem(shifted, math), {"problem": shifted})
    return direct_objective(context, portfolio, math)


def qualify(trace):
    math = Math(trace)
    matrix = trace.call("fixed_public_matrix", fixed_matrix, {}, level="top")
    trace.control("INPUT_MATRIX.json", project(matrix))
    solutions = {}
    comparisons = {}
    for name, problem in matrix["cases"]:
        trace.case = name
        solution = trace.call("global_optimizer", lambda: solve(problem, math, trace, matrix["tolerance"]),
                              {"problem": problem, "tolerance": matrix["tolerance"], "max_points": 257}, level="top")
        solutions[name] = solution
        check_certificate(solution, trace)
        context = solution["context"]
        heuristic = trace.call("heuristic_softmax", lambda: heuristic_softmax(context, math),
                               {"context": context}, level="top")
        vertices = trace.call("direct_vertices", lambda: direct_vertices(context, math),
                              {"context": context}, level="top")
        comparisons[name] = {"heuristic": heuristic, "direct_vertices": vertices,
                             "optimized": solution["candidate"],
                             "global_objective": solution["global_objective_interval"]}
        trace.check("comparison.feasible_values_below_global_upper",
                    heuristic["objective"].lo <= solution["global_upper"]
                    and vertices["best_regularized_vertex"].lo <= solution["global_upper"],
                    comparisons[name])
        if name == "C01":
            trace.check("oracle.constant_Q_exact_optimum",
                        solution["candidate"]["portfolio"] == problem["prior"]
                        and solution["candidate"]["objective"] == point(F(1, 4))
                        and solution["global_upper"] == F(1, 4),
                        {"proof": "CE is constant, KL>=0 uniquely minimized at prior",
                         "returned": solution["candidate"]})
        if name in ("C02", "C04"):
            trace.check("oracle.heuristic_is_strictly_suboptimal",
                        solution["candidate"]["objective"].lo > heuristic["objective"].hi,
                        {"candidate": solution["candidate"]["objective"],
                         "heuristic": heuristic["objective"]})
        if name in matrix["grid_cases"]:
            grid_returns = []
            for index, portfolio in enumerate(matrix["grid"]):
                value = trace.call("simplex_grid_primal", lambda portfolio=portfolio: direct_objective(context, portfolio, math),
                                   {"context": context, "portfolio": portfolio, "index": index}, level="top")
                grid_returns.append(value)
                trace.check("oracle.independent_feasible_grid", value["objective"].lo <= solution["global_upper"],
                            {"index": index, "primal": value, "global_upper": solution["global_upper"]})
            comparisons[name]["finite_grid"] = grid_returns
            trace.check("oracle.grid_is_finite_not_global_certificate", len(grid_returns) == 15,
                        {"grid_points": len(grid_returns), "global_certificate": "full dual interval cover"})
    trace.case = "C06"
    original = solutions[matrix["shift_base"]]
    shifted = trace.call("cash_shift_same_explicit_portfolio", lambda: shifted_objective(
        original["context"]["problem"], original["candidate"]["portfolio"], matrix["shift"], math, trace),
        {"problem": original["context"]["problem"], "portfolio": original["candidate"]["portfolio"],
         "shift": matrix["shift"]}, level="top")
    expected = add(original["candidate"]["objective"], matrix["shift"])
    trace.check("oracle.cash_translation", shifted["objective"].lo <= expected.hi
                and shifted["objective"].hi >= expected.lo
                and shifted["kl"] == original["candidate"]["kl"],
                {"original_plus_shift": expected, "actual_shifted": shifted,
                 "theorem": "Same p, same pi0, eta,tau: J(Q+c)=J(Q)+c"})
    tau_comparisons = []
    for left_name, right_name in (("C02", "C03"), ("C03", "C04")):
        left, right = solutions[left_name], solutions[right_name]
        tau_difference = right["context"]["problem"]["tau"]-left["context"]["problem"]["tau"]
        kl_difference = mul(tau_difference, sub(left["candidate"]["kl"], right["candidate"]["kl"]))
        delta = left["objective_gap_upper"]+right["objective_gap_upper"]
        row = {"left": left_name, "right": right_name,
               "left_optimum": left["global_objective_interval"],
               "right_optimum": right["global_objective_interval"],
               "tau_difference_times_KL_difference": kl_difference,
               "allowed_approximate_optimality_error": delta,
               "observed_KL_monotonicity_certified": kl_difference.lo >= 0}
        tau_comparisons.append(row)
        trace.check("oracle.tau_value_order_consistent", left["global_upper"] >= right["candidate"]["objective"].lo, row)
        trace.check("oracle.approximate_optimality_KL_relation", kl_difference.hi >= -delta, row)
    trace.case = "C07"
    cap_start = len(trace.calls)
    cap_return = trace.call("intentional_point_cap", lambda: solve(
        matrix["cap_case"], math, trace, matrix["cap_tolerance"], matrix["cap_points"]),
        {"problem": matrix["cap_case"], "tolerance": matrix["cap_tolerance"], "max_points": 1},
        level="top", expected=SolverBudgetExceeded)
    successful_points = [c for c in trace.calls[cap_start:] if c["role"] == "point" and c["returned"] and c["retained"]]
    trace.check("failure.first_complete_point_survives", len(successful_points) == 1
                and any(p["case"] == "C07" and p["event"] == "failure_prefix" for p in trace.index),
                {"expected_failure": cap_return, "point": successful_points,
                 "no_followup_point_started": sum(c["role"] == "point" for c in trace.calls[cap_start:]) == 1})
    trace.case = "C08"
    rejects = []
    exception_types = {"ValueError": ValueError, "TypeError": TypeError}
    for name, problem, error_name in matrix["rejects"]:
        returned = trace.call("input_reject."+name, lambda problem=problem: validate_problem(problem),
                              {"problem": problem}, level="top", expected=exception_types[error_name])
        rejects.append(returned)
        trace.check("reject."+name, returned["expected_exception"]["type"] == error_name, returned)
    top = [c for c in trace.calls if c["level"] == "top"]
    actual = (len(top), sum(c["returned"] and c["retained"] for c in top),
              sum(c.get("expected_exception_retained", False) for c in top))
    trace.check("fixed_top_counts", actual == matrix["declared_top_counts"],
                {"expected": matrix["declared_top_counts"], "actual": actual})
    trace.check("no_unretained_success", all(not c["returned"] or c["retained"] for c in trace.calls),
                {"calls": len(trace.calls)})
    return {"schema": VERSION, "passed": True, "case_groups": 8,
            "top_actual_counts": actual, "ordinary_check_count": trace.checks,
            "case_results": solutions, "comparisons": comparisons,
            "shift_result": shifted, "tau_comparisons": tau_comparisons,
            "expected_point_cap_failure": cap_return, "input_rejects": rejects,
            "scientific_scope": "new public finite-action regularized objective only",
            "backend_calls": trace.counts["backend"], "component_calls": trace.counts["component"],
            "point_evaluations": trace.counts["point"], "no_physical_premises_filled": True}


def error_record(error):
    return {"type": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc()}


def child_alarm(_signal, _frame):
    signal.signal(signal.SIGALRM, lambda _s, _f: os._exit(124))
    signal.alarm(15)
    raise BudgetExceeded("Child 480-second wall limit; bounded finalization grace only")


def cpu_alarm(_signal, _frame):
    signal.signal(signal.SIGXCPU, signal.SIG_IGN)
    raise BudgetExceeded("Child CPU soft limit; hard limit remains in force")


def child_run(root, expected_source):
    begun = time.monotonic()
    own_source = file_pin(Path(__file__).resolve())
    if own_source["sha256"] != expected_source:
        raise ValueError("Child source identity differs from the frozen request")
    trace = Trace(root)
    body_return = None
    body_returned = False
    failure = None
    finalization_errors = []
    complete_readback = None
    signal.signal(signal.SIGALRM, child_alarm)
    signal.signal(signal.SIGXCPU, cpu_alarm)
    signal.alarm(PROTOCOL["limits"]["child_wall_seconds"])
    try:
        trace.control("SOURCE_BEFORE.json", own_source)
        body = qualify(trace)
        body_returned = True
        body_return = trace.control("FULL_RETURN.json", project(body))
    except BaseException as error:
        failure = error_record(error)
        try:
            trace.save("failure", "qualification", failure, emergency=True)
        except BaseException as retention_error:
            finalization_errors.append({"stage": "retain_failure", **error_record(retention_error)})
    finally:
        # No new numerical call is permitted in this block.
        try:
            complete_readback = trace.close_and_read()
        except BaseException as error:
            finalization_errors.append({"stage": "full_typed_readback", **error_record(error)})
        controls = {}
        for name, value in (
                ("CALLS.json", trace.calls),
                ("RECORD_INDEX.json", {"records": trace.index, "acknowledged_bytes": trace.bytes}),
                ("READBACK.json", complete_readback),
                ("SOURCE_AFTER.json", file_pin(Path(__file__).resolve()))):
            try:
                controls[name] = trace.control(name, value)
            except BaseException as error:
                finalization_errors.append({"stage": name, **error_record(error)})
        after = file_pin(Path(__file__).resolve())
        if after != own_source:
            finalization_errors.append({"stage": "source_identity", "message": "Source changed"})
        usage = resource.getrusage(resource.RUSAGE_SELF)
        counts = {"requests": len(trace.calls), "attempted": sum(c["attempted"] for c in trace.calls),
                  "returned": sum(c["returned"] for c in trace.calls),
                  "retained_returns": sum(c["retained"] for c in trace.calls),
                  "expected_exceptions": sum(c.get("expected_exception_retained", False) for c in trace.calls),
                  "by_boundary": dict(trace.counts), "checks": trace.checks,
                  "records": len(trace.index), "journal_bytes": trace.bytes}
        passed = body_returned and body_return is not None and failure is None and not finalization_errors
        result = {"schema": VERSION, "passed": passed, "body_returned": body_returned,
                  "full_return": body_return, "failure": failure,
                  "finalization_errors": finalization_errors, "counts": counts,
                  "readback": complete_readback, "controls": controls,
                  "source_before": own_source, "source_after": after,
                  "timing": {"wall_seconds": time.monotonic()-begun,
                             "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
                             "max_rss_kib_linux": usage.ru_maxrss},
                  "not_an_IEEE_or_physical_B2_certificate": True}
        trace.control("RESULT.json", result)
        signal.alarm(0)
    print(json.dumps({"schema": VERSION, "passed": result["passed"],
                      "counts": counts, "result": file_pin(root/"RESULT.json")}, sort_keys=True), flush=True)
    return 0 if result["passed"] else 1


def limit_resource(which, soft, hard):
    _, inherited_hard = resource.getrlimit(which)
    if inherited_hard != resource.RLIM_INFINITY and hard > inherited_hard:
        raise ValueError("Inherited hard resource limit is incompatible with the frozen request")
    resource.setrlimit(which, (soft, hard))


def child_limits():
    os.setsid()
    limit_resource(resource.RLIMIT_CPU, PROTOCOL["limits"]["child_cpu_soft"],
                   PROTOCOL["limits"]["child_cpu_hard"])
    limit_resource(resource.RLIMIT_AS, PROTOCOL["limits"]["address_space_bytes"],
                   PROTOCOL["limits"]["address_space_bytes"])
    limit_resource(resource.RLIMIT_FSIZE, PROTOCOL["limits"]["raw_total_cap_bytes"],
                   PROTOCOL["limits"]["raw_total_cap_bytes"])


def wrapper_alarm(_signal, _frame):
    signal.signal(signal.SIGALRM, lambda _s, _f: os._exit(124))
    signal.alarm(PROTOCOL["limits"]["absolute_wrapper_wall_seconds"]
                 - PROTOCOL["limits"]["wrapper_wall_seconds"])
    raise BudgetExceeded("Outer wall limit; finalization grace only")


def kill_owned_child(process):
    if process is not None and process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=10)


def raw_inventory(root):
    rows = []
    total = 0
    for directory, dirs, names in os.walk(root, followlinks=False):
        if len(Path(directory).relative_to(root).parts) > 4:
            raise ValueError("Unexpected output directory depth")
        for name in dirs:
            if (Path(directory)/name).is_symlink():
                raise ValueError("Output symlink rejected")
        for name in sorted(names):
            path = Path(directory)/name
            s = path.lstat()
            if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
                raise ValueError("Only single-link regular output originals")
            relative = path.relative_to(root).as_posix()
            row = {"name": relative, **file_pin(path)}
            total += row["bytes"]
            if len(rows) >= 64 or total > PROTOCOL["limits"]["raw_total_cap_bytes"]:
                raise BudgetExceeded("Output member/raw byte cap")
            rows.append(row)
    return {"members": sorted(rows, key=lambda row: row["name"]), "bytes": total}


class LimitedWriter:
    def __init__(self, file, cap):
        self.file, self.cap = file, cap

    def write(self, data):
        if self.file.tell()+len(data) > self.cap:
            raise BudgetExceeded("ZIP hard byte cap")
        return self.file.write(data)

    def __getattr__(self, name):
        return getattr(self.file, name)


def preserve_archive(root, artifact):
    before = raw_inventory(root)
    create_raw(root/"FILE_MANIFEST.json", encoded(before), PROTOCOL["limits"]["control_cap_bytes"])
    complete = raw_inventory(root)
    by_name = {row["name"]: row for row in complete["members"]}
    with artifact.open("xb+") as output:
        limited = LimitedWriter(output, PROTOCOL["limits"]["zip_cap_bytes"])
        with zipfile.ZipFile(limited, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for row in complete["members"]:
                info = zipfile.ZipInfo(row["name"], date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100600 << 16
                with (root/row["name"]).open("rb") as original, archive.open(info, "w") as member:
                    for data in iter(lambda: original.read(1 << 20), b""):
                        member.write(data)
        output.flush()
        os.fsync(output.fileno())
    sync_dir(artifact.parent)
    verified = []
    with zipfile.ZipFile(artifact, "r") as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(by_name):
            raise ValueError("Archive member set differs")
        for name in names:
            h, size, crc = hashlib.sha256(), 0, 0
            with archive.open(name, "r") as stream:
                for data in iter(lambda: stream.read(1 << 20), b""):
                    h.update(data)
                    size += len(data)
                    crc = zlib.crc32(data, crc)
                if stream.read(1):
                    raise ValueError("Archive EOF differs")
            info = archive.getinfo(name)
            if (size != by_name[name]["bytes"] or h.hexdigest() != by_name[name]["sha256"]
                    or (crc & 0xffffffff) != info.CRC):
                raise ValueError("Archive full member SHA/CRC mismatch")
            verified.append({"name": name, "bytes": size, "sha256": h.hexdigest(), "crc32": crc & 0xffffffff})
    after = raw_inventory(root)
    if after != complete:
        raise ValueError("Originals changed while archiving")
    return {"file": {"name": artifact.name, **file_pin(artifact)},
            "members": verified, "full_sha_crc_eof": True,
            "source_and_all_raw_returns_included": True,
            "manifest_self_excluded_but_archive_verified": True}


def run_once(output, artifact, expected_source):
    started = time.monotonic()
    source_path = Path(__file__).resolve()
    source_raw = source_path.read_bytes()
    if len(source_raw) > 262144 or sha(source_raw) != expected_source:
        raise ValueError("Standalone frozen source size/SHA mismatch")
    root = output.resolve()
    artifact = artifact.resolve()
    if artifact.parent != root.parent or artifact.name != ARTIFACT or artifact.exists():
        raise ValueError("Unique sibling artifact path required")
    root.mkdir(exist_ok=False)
    sync_dir(root.parent)
    source_before = {"bytes": len(source_raw), "sha256": sha(source_raw)}
    request = {"schema": VERSION, "argv": sys.argv, "source": source_before,
               "output": str(root), "artifact": str(artifact), "auto_retry": False,
               "scientific_input": "fixed public matrix embedded in frozen source"}
    create_raw(root/"REQUEST.json", encoded(request), 1 << 20)
    create_raw(root/"SOURCE.original.py", source_raw, 262144)
    create_raw(root/"SOURCE_BEFORE.json", encoded(source_before), 4096)
    create_raw(root/"PROTOCOL.json", encoded(PROTOCOL), 1 << 20)
    source_pin = file_pin(source_path)
    process = None
    exit_code = None
    failure = None
    finalization_errors = []
    archive = None
    child_result = None
    stdout_path, stderr_path = root/"CHILD.stdout", root/"CHILD.stderr"
    old_alarm = signal.signal(signal.SIGALRM, wrapper_alarm)
    signal.alarm(PROTOCOL["limits"]["wrapper_wall_seconds"])
    try:
        if sys.version_info < (3, 10):
            raise ValueError("Python >=3.10 required")
        disk = os.statvfs(root)
        free_bytes = disk.f_bavail*disk.f_frsize
        if free_bytes < PROTOCOL["limits"]["minimum_free_disk_bytes"]:
            raise BudgetExceeded("At least 96 MiB available disk required")
        allowed = sorted(os.sched_getaffinity(0))
        if not allowed:
            raise ValueError("No allowed CPU")
        os.sched_setaffinity(0, {allowed[0]})
        limit_resource(resource.RLIMIT_AS, PROTOCOL["limits"]["address_space_bytes"],
                       PROTOCOL["limits"]["address_space_bytes"])
        # Keep hard450 through fork; afterwards only the parent drops to60/75.
        limit_resource(resource.RLIMIT_CPU, PROTOCOL["limits"]["parent_cpu_soft"],
                       PROTOCOL["limits"]["child_cpu_hard"])
        environment = {"python": sys.version, "raw_executable": sys.executable,
                       "resolved_executable": str(Path(sys.executable).resolve()),
                       "executable_file": file_pin(Path(sys.executable).resolve()),
                       "affinity_before": allowed, "affinity_actual": sorted(os.sched_getaffinity(0)),
                       "available_disk_bytes": free_bytes, "pid": os.getpid(),
                       "parent_pid": os.getppid(), "stdlib_only": True,
                       "precision": "exact Fraction with proved directed dyadic intervals"}
        create_raw(root/"ENVIRONMENT.json", encoded(environment), 1 << 20)
        argv = [sys.executable, "-I", str(source_path), "--child", "--output", str(root/"child"),
                "--expected-source-sha", expected_source]
        create_raw(root/"CHILD_REQUEST.json", encoded({"argv": argv, "limits": PROTOCOL["limits"]}), 1 << 20)
        try:
            with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
                try:
                    process = subprocess.Popen(argv, stdout=stdout, stderr=stderr,
                                               stdin=subprocess.DEVNULL, preexec_fn=child_limits,
                                               close_fds=True)
                finally:
                    limit_resource(resource.RLIMIT_CPU, PROTOCOL["limits"]["parent_cpu_soft"],
                                   PROTOCOL["limits"]["parent_cpu_hard"])
                create_raw(root/"CHILD_START.json", encoded({"pid": process.pid, "argv": argv,
                    "source": source_pin, "launched": True, "reused": False}), 1 << 20)
                deadline = time.monotonic()+500
                while process.poll() is None:
                    if time.monotonic() >= deadline:
                        raise BudgetExceeded("Child hard wall observation bound")
                    if any(path.stat().st_size > PROTOCOL["limits"]["stream_cap_bytes_each"]
                           for path in (stdout_path, stderr_path)):
                        raise BudgetExceeded("Child full-stream cap; no truncated success")
                    time.sleep(0.05)
                exit_code = process.returncode
                stdout.flush()
                stderr.flush()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
        finally:
            limit_resource(resource.RLIMIT_CPU, PROTOCOL["limits"]["parent_cpu_soft"],
                           PROTOCOL["limits"]["parent_cpu_hard"])
        for path in (stdout_path, stderr_path):
            if path.stat().st_size > PROTOCOL["limits"]["stream_cap_bytes_each"]:
                raise BudgetExceeded("Final stream bound exceeded")
        child_result_raw = (root/"child"/"RESULT.json").read_bytes()
        if len(child_result_raw) > PROTOCOL["limits"]["control_cap_bytes"]:
            raise BudgetExceeded("Child result byte bound")
        child_result = json.loads(child_result_raw)
        if exit_code != 0 or child_result.get("passed") is not True:
            raise ValueError("Actual child failed; originals retained, no automatic retry")
        if source_pin != file_pin(source_path):
            raise ValueError("Source changed during the once execution")
    except BaseException as error:
        failure = error_record(error)
    finally:
        try:
            kill_owned_child(process)
            if process is not None:
                exit_code = process.returncode
        except BaseException as error:
            finalization_errors.append({"stage": "own_child_termination", **error_record(error)})
        streams = {}
        for name, path in (("stdout", stdout_path), ("stderr", stderr_path)):
            if path.exists():
                try:
                    streams[name] = file_pin(path)
                except BaseException as error:
                    finalization_errors.append({"stage": name, **error_record(error)})
        after = file_pin(source_path)
        if after != source_before:
            finalization_errors.append({"stage": "source_after", "message": "Source changed"})
        try:
            create_raw(root/"SOURCE_AFTER.json", encoded(after), 4096)
            status = {"schema": VERSION, "child_exit_code": exit_code, "failure": failure,
                      "child_passed": bool(child_result and child_result.get("passed") is True),
                      "finalization_errors_before_archive": finalization_errors,
                      "streams": streams, "source_before": source_before, "source_after": after,
                      "wall_seconds_before_archive": time.monotonic()-started,
                      "archive_status": "not yet verified; require final stdout receipt and normal exit0"}
            create_raw(root/"OUTER_STATUS.json", encoded(status), 1 << 20)
            archive = preserve_archive(root, artifact)
        except BaseException as error:
            finalization_errors.append({"stage": "preserve_archive", **error_record(error)})
        passed = (failure is None and not finalization_errors and exit_code == 0
                  and child_result is not None and child_result.get("passed") is True
                  and archive is not None and archive["full_sha_crc_eof"])
        usage = resource.getrusage(resource.RUSAGE_SELF)
        child_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = {"schema": VERSION, "passed": passed, "normal_must_also_succeed": True,
                   "child_exit_code": exit_code, "failure": failure,
                   "finalization_errors": finalization_errors,
                   "archive": archive, "streams": streams,
                   "source_before": source_before, "source_after": after,
                   "wall_seconds": time.monotonic()-started,
                   "parent_cpu_seconds": usage.ru_utime+usage.ru_stime,
                   "child_cpu_seconds": child_usage.ru_utime+child_usage.ru_stime,
                   "cpu_budget_scope": "parent60/75 and child430/450 are separate; total hard<=525 CPU seconds",
                   "source_only_author_handoff_did_not_run_this_matrix": True}
        receipt_bytes = encoded(receipt)
        # Outside the ZIP avoids a self-hash cycle. Full normal stdout carries
        # this final receipt and is required together with the original archive.
        try:
            if archive and archive["file"]["bytes"]+len(receipt_bytes) > PROTOCOL["limits"]["export_total_cap_bytes"]:
                raise BudgetExceeded("Artifact plus final receipt exceeds 32 MiB")
            create_raw(root.parent/"KL_PORTFOLIO_FINAL_RECEIPT_V1.json", receipt_bytes, 1 << 20)
        except BaseException as error:
            passed = False
            receipt["passed"] = False
            receipt["finalization_errors"].append({"stage": "final_receipt", **error_record(error)})
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_alarm)
    print(json.dumps(receipt, sort_keys=True, separators=(",", ":")), flush=True)
    return 0 if passed else 1


def normalize_entry_argv(argv, script_file):
    """Only the formal provider's single repeated absolute script path is removed."""
    args = list(argv)
    if len(args) == 1:
        try:
            supplied = Path(args[0])
            if supplied.is_absolute() and supplied.resolve() == Path(script_file).resolve():
                return []
        except (OSError, RuntimeError, ValueError):
            pass
    return args


def main():
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(12000)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("first_qualification_v1"))
    parser.add_argument("--artifact", type=Path, default=Path(ARTIFACT))
    parser.add_argument("--expected-source-sha")
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(normalize_entry_argv(sys.argv[1:], __file__))
    # The formal --source plan pins the staged file outside this program. Its
    # no-argv entry records that file's actual hash and passes it to the child.
    # A direct normal invocation may additionally supply the frozen hash here.
    if args.expected_source_sha is None:
        if args.child:
            raise ValueError("Internal child requires the actual parent's source pin")
        args.expected_source_sha = file_pin(Path(__file__).resolve())["sha256"]
    if (len(args.expected_source_sha) != 64
            or any(c not in "0123456789abcdef" for c in args.expected_source_sha)):
        raise ValueError("Exact frozen source SHA256 required")
    if args.child:
        return child_run(args.output, args.expected_source_sha)
    return run_once(args.output, args.artifact, args.expected_source_sha)


if __name__ == "__main__":
    raise SystemExit(main())
