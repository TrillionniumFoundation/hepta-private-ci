"""One fixed functional check of interval_kernel.py; ROOT is the sole launcher."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True
import dataclasses
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import time

START = time.monotonic()
SCHEMA = "hepta.rational_interval_functional.v1"
EXPECTED = {
    "head_evaluations": 0, "head_nodes": 1, "softmax_nodes": 3,
    "tanh_calls": 5, "exp_menus": 40, "taylor_terms": 1280,
    "squarings": 89, "negative_reciprocals": 9,
    "physical_contexts": 1, "physical_leaves": 73,
    "quality_rows": 4, "guard_rows": 3,
    "recursive_contexts": 3, "profile_cohorts": 0,
    "local_aggregates": 36, "implicit_aggregates": 12,
    "inverse_endpoints": 28, "inverse_midpoints": 2240,
    "inverse_bracket_checks": 56,
}
RECORDS = []
FILES = []
READS = {}
CHECKS = 0
BYTES = 0


class Rejected(ValueError):
    pass


class Limited(RuntimeError):
    pass


def require(condition, label):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise Rejected(label)


def work(seal=False):
    if time.process_time() > (28 if seal else 25):
        raise Limited("whole-process CPU")
    if time.monotonic() - START > (43 if seal else 40):
        raise Limited("whole-run wall")


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(Rejected(x)))


def read_pin(role, pin):
    require(set(pin) == {"path", "bytes", "sha256", "git_blob"},
            "exact source pin fields")
    require(type(pin["path"]) is str and type(pin["bytes"]) is int and
            0 < pin["bytes"] <= 131072 and type(pin["sha256"]) is str and
            len(pin["sha256"]) == 64 and type(pin["git_blob"]) is str and
            len(pin["git_blob"]) == 40, "source pin types and bounds")
    path = Path(pin["path"])
    info = path.stat()
    require(path.is_absolute() and not path.is_symlink() and
            stat.S_ISREG(info.st_mode) and info.st_size == pin["bytes"],
            "regular absolute bounded source")
    raw = path.read_bytes()
    require(len(raw) <= 131072 and len(raw) == pin["bytes"] and
            hashlib.sha256(raw).hexdigest() == pin["sha256"], "whole source SHA")
    git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(git_blob == pin["git_blob"], "whole immutable Git object")
    READS[role] = {"pin": pin, "raw": raw}
    return raw


def encoded(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if dataclasses.is_dataclass(value):
        return {field.name: encoded(getattr(value, field.name))
                for field in dataclasses.fields(value)}
    if type(value) is dict:
        return {key: encoded(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [encoded(item) for item in value]
    if value is None or type(value) in (str, int, bool, float):
        return value
    raise Rejected("unserializable functional evidence")


def save(directory, name, value):
    global BYTES
    work(True)
    raw = canonical(encoded(value))
    require(len(raw) <= 1 << 20 and BYTES + len(raw) <= 4 << 20,
            "original output allowances")
    path = directory / name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == raw, "whole output readback")
    BYTES += len(raw)
    FILES.append({"name": name, "bytes": len(raw),
                  "sha256": hashlib.sha256(raw).hexdigest()})


def record(kind, case, result, expected=None):
    work()
    RECORDS.append({"kind": kind, "case": case, "result": result,
                    "expected": expected})


def contains(interval, value, label):
    require(interval.lo <= value <= interval.hi, label)


def h(value):
    return F(9, 8) * value + F(1, 64) * value**3


def h_contains(interval, rhs, label):
    require(h(interval.lo) <= rhs <= h(interval.hi), label)


def functional_menu(module, ledger):
    S, Q = 1 << 128, 1 << 80
    I, P = module.Interval, module.point
    cases = (
        (F(0), F(0), F(0)),
        (F(1), F(1), F(1)),
        (F(-1), F(-1), F(-1)),
        (F(1, 2*S), F(0), F(1, S)),
        (F(-1, 2*S), F(-1, S), F(0)),
        (F(S+1, 2*S), F(1, 2), F(1, 2)+F(1, S)),
        (F(S-1, 2*S), F(1, 2)-F(1, S), F(1, 2)),
        (F(-(S+1), 2*S), F(-1, 2)-F(1, S), F(-1, 2)),
    )
    for index, (value, lo, hi) in enumerate(cases):
        got = module.outward128(P(value), ledger)
        require(got.lo == lo and got.hi == hi, "independent signed rounding case")
        record("round128", index, got, I(lo, hi))

    e0_tanh = module.positive_exp(F(0), "tanh", ledger)
    e176 = module.positive_exp(F(176), "tanh", ledger)
    e0_softmax = module.signed_softmax_exp(F(0), ledger)
    eneg = module.signed_softmax_exp(F(-3, 2), ledger)
    epos = module.signed_softmax_exp(F(3, 2), ledger)
    contains(e0_tanh, F(1), "exp0 tanh scaling")
    contains(e0_softmax, F(1), "exp0 softmax scaling")
    require(e176.lo > 1 + 176 + F(176**2, 2) and
            e176.hi < F(16, 5)**256, "exp176 independent rational coarse bounds")
    require(0 < eneg.lo <= eneg.hi < 1 < epos.lo <= epos.hi < 6,
            "signed exp monotonic coarse bounds")
    require(eneg.lo * epos.lo <= 1 <= eneg.hi * epos.hi,
            "signed reciprocal identity enclosed")
    for name, result in (("tanh0", e0_tanh), ("tanh176", e176),
                         ("softmax0", e0_softmax), ("softmax_minus3over2", eneg),
                         ("softmax_plus3over2", epos)):
        record("exp", name, result)

    uniform = module.softmax5((P(F(1, 2)),) * 5, ledger)
    for result in uniform.latent + uniform.action:
        contains(result, F(1, 5), "equal logits exact uniform law")
    record("softmax", "uniform_half", uniform, F(1, 5))
    logits = tuple(P(value) for value in (F(-3, 2), F(-1, 2), F(0), F(1, 2), F(3, 2)))
    mixed = module.softmax5(logits, ledger)
    require(all(mixed.action[i].hi < mixed.action[i+1].lo for i in range(4)),
            "strictly ordered logits")
    record("softmax", "ordered_symmetric", mixed)

    node = module.node_bounds((F(-88), F(-1), F(0), F(1), F(88)), ledger)
    for left, right in ((0, 4), (1, 3)):
        require(node.tanh[left].lo == -node.tanh[right].hi and
                node.tanh[left].hi == -node.tanh[right].lo,
                "odd tanh enclosure reflection")
    contains(node.tanh[2], F(0), "tanh0")
    require(node.tanh[3].lo > F(1, 2) and node.tanh[4].lo > F(1, 2),
            "positive tanh analytic bound")
    require(all(node.softmax.action[i].hi < node.softmax.action[i+1].lo
                for i in range(4)), "bounded node monotonicity")
    record("node", "preactivation_bound_and_sign", node)

    inverse = {}
    for index, rhs in enumerate((F(0), F(1), F(289, 512), F(1, 2))):
        result = module.inverse_point80(rhs, ledger)
        h_contains(result, rhs, "independent endpoint cubic check")
        inverse[rhs] = result
        record("inverse80", index, result, rhs)
    require(inverse[F(0)] == I(F(0), F(1, Q)), "zero still uses fixed80 grid")
    require(inverse[F(289, 512)] == I(F(1, 2), F(1, 2)+F(1, Q)),
            "exact rational half root and strict upper bracket")

    local_cases = (
        ("bernoulli_half", (P(0), P(1)), (P(F(1, 2)), P(F(1, 2))),
         False, F(1, 2), F(7, 16)),
        ("constant_half", (P(F(1, 2)), P(F(1, 2))),
         (P(F(1, 3)), P(F(2, 3))), False, F(1, 2), F(1, 2)),
        ("uncertain_children", (I(F(1, 4), F(1, 2)), I(F(1, 2), F(3, 4))),
         (P(F(1, 2)), P(F(1, 2))), False, F(1, 2), F(1, 2)),
        ("uncertain_normalized_weights", (P(0), P(1)),
         (I(F(1, 4), F(1, 2)), I(F(1, 2), F(3, 4))),
         True, F(1, 2), F(7, 16)),
    )
    for name, values, weights, normalized, known_mean, known_risk in local_cases:
        for profile in module.PROFILES:
            result = module.aggregate_bounds(values, weights, profile, ledger,
                                              total_is_one=normalized)
            expected = known_mean if profile == module.PROFILES[0] else known_risk
            if profile == module.PROFILES[2]:
                h_contains(result.value, expected, "known realization implicit local value")
            else:
                contains(result.value, expected, "known realization local value")
            if name == "constant_half":
                require(result.second_moment == P(F(1, 4)) and
                        result.variance == P(0), "squared support constant variance")
            record("local_R", name + "/" + profile, result, expected)

    exact_q = (P(F(1, 5)),) * 5
    leaves = module.physical_law((exact_q,) * 9, ledger)
    contains(leaves[0], F(1, 5), "root STOP exact physical mass")
    for index in range(1, 73):
        target = F(1, 50) if (index-1) % 9 == 0 else F(1, 100)
        contains(leaves[index], target, "two original physical chance factors")
    record("physical_law", "uniform_five_actions", leaves)

    quality = tuple((F(1, 2), F(index != 0), F(index == 0), F(index != 0))
                    for index in range(73))
    margins = module.quality_bounds(leaves, quality,
                                   (F(1, 2), F(3, 4), F(1, 4), F(4, 5)),
                                   F(1, 1000), F(1, 100), ledger)
    for actual, expected in zip(margins.raw, (F(0), F(1, 20), F(-1, 20), F(0))):
        contains(actual, expected, "known exact quality margin")
    for actual, expected in zip(margins.guards, (F(39, 1000), F(-61, 1000), F(-11, 1000))):
        contains(actual, expected, "known exact centered guard")
    require(margins.raw_status == ("pass", "pass", "fail", "unresolved") and
            margins.guard_status == ("pass", "fail", "fail"),
            "pass fail unresolved without relaxed tolerances")
    record("quality", "toy_constants_not_original_policy_thresholds", margins)

    groups = tuple(tuple(range(1+9*i, 10+9*i)) for i in range(6)) + (tuple(range(55, 73)),)
    payoff = (F(0),) + (F(1),) * 72
    for profile in module.PROFILES:
        result = module.recursive_context(leaves, payoff, groups, profile, ledger)
        if profile == module.PROFILES[0]:
            contains(result.root.value, F(4, 5), "full recursive exact mean")
        elif profile == module.PROFILES[1]:
            contains(result.root.value, F(19, 25), "full recursive exact mean variance")
        else:
            v = inverse[F(1)]
            lo = F(4, 5)*v.lo - F(1, 25)*v.lo**2
            hi = F(4, 5)*v.hi - F(1, 25)*v.hi**2
            require(h(result.root.value.lo) <= lo <= hi <= h(result.root.value.hi),
                    "two layers retained with outer variance")
        record("recursive", profile, result)

    invalid = (
        ("positive_exp_outside", lambda: module.positive_exp(F(177), "tanh", ledger)),
        ("signed_exp_outside", lambda: module.signed_softmax_exp(F(2), ledger)),
        ("tanh_outside", lambda: module.tanh_point(F(89), ledger)),
        ("four_logits", lambda: module.softmax5((P(0),) * 4, ledger)),
        ("zero_total", lambda: module.aggregate_bounds((P(0), P(1)), (P(0), P(0)),
                                                       module.PROFILES[0], ledger)),
        ("negative_rhs", lambda: module.inverse_point80(F(-1, 10), ledger)),
        ("binary_float", lambda: module.exact(0.5)),
        ("reversed_interval", lambda: I(F(1), F(0))),
    )
    before = dict(ledger.counts)
    for name, call in invalid:
        try:
            call()
        except module.KernelRejected as error:
            record("expected_rejection", name, {"exception": type(error).__name__,
                                                "reason": str(error)})
        else:
            raise Rejected("invalid domain was accepted: " + name)
    require(ledger.counts == before, "invalid cases rejected before scientific menu increments")
    require(ledger.counts == EXPECTED, "complete unchanged fixed functional work")
    require(len(RECORDS) == 45, "all45 functional records")
    work()


def limits():
    require(sys.implementation.name == "cpython" and
            sys.version_info[:3] == (3, 12, 16), "pinned functional runtime")
    require(os.name == "posix" and hasattr(os, "sched_getaffinity"),
            "Linux resource interface")
    allowed = os.sched_getaffinity(0)
    require(bool(allowed), "available CPU")
    chosen = min(allowed)
    os.sched_setaffinity(0, {chosen})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"
    def timeout(signum, frame):
        raise Limited("hard wall alarm")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(45)
    require(os.sched_getaffinity(0) == {chosen} and
            os.getpriority(os.PRIO_PROCESS, 0) >= 15, "single CPU and nice15")
    return {"python": sys.version, "affinity": [chosen],
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "work_cpu_seconds": 25, "work_wall_seconds": 40,
            "seal_cpu_seconds": 28, "seal_wall_seconds": 43,
            "hard_cpu_seconds": [30, 31], "hard_wall_seconds": 45,
            "address_space_bytes": 512 << 20, "single_file_bytes": 1 << 20,
            "total_output_bytes": 4 << 20, "bytecode_writes_disabled": True}


def main():
    module = ledger = directory = runtime = None
    owned = False
    status, reason, exit_code = "UNKNOWN_PREFIX", None, 1
    publication_complete = False
    try:
        runtime = limits()
        request = sys.stdin.buffer.read(16385)
        require(len(request) <= 16384, "bounded functional request")
        spec = parse(request)
        require(set(spec) == {"schema", "source", "kernel", "output", "expected_counts"}
                and spec["schema"] == SCHEMA and spec["expected_counts"] == EXPECTED,
                "exact frozen functional request")
        require(spec["source"]["path"] == str(Path(__file__).resolve()), "own source path")
        read_pin("source", spec["source"])
        read_pin("kernel", spec["kernel"])
        directory = Path(spec["output"])
        require(directory.is_absolute() and not directory.exists() and
                not directory.is_symlink(), "fresh functional output namespace")
        directory.mkdir(mode=0o700)
        owned = True
        name = "hepta_rational_interval_kernel_functional_v1"
        require(name not in sys.modules, "unloaded pinned kernel identity")
        descriptor = importlib.util.spec_from_file_location(name, spec["kernel"]["path"])
        require(descriptor is not None and descriptor.loader is not None,
                "normal source loader")
        module = importlib.util.module_from_spec(descriptor)
        sys.modules[name] = module
        descriptor.loader.exec_module(module)
        require(module.PROFILES == ("mean", "recursive_mean_variance",
                                    "implicit_cubic_q8over9"), "original profile names")
        ledger = module.Accounting()
        functional_menu(module, ledger)
        for entry in READS.values():
            require(Path(entry["pin"]["path"]).read_bytes() == entry["raw"],
                    "all pinned source bytes unchanged")
        status, exit_code = "COMPLETE_FIXED_FUNCTIONAL_VERIFICATION", 0
    except Exception as error:
        if isinstance(error, (Limited, MemoryError, TimeoutError)) or (
                module is not None and isinstance(error, getattr(module, "KernelLimit", ()))):
            status = "UNKNOWN_RESOURCE_LIMIT"
        elif isinstance(error, Rejected) or (
                module is not None and isinstance(error, getattr(module, "KernelRejected", ()))):
            status = "REJECTED_FUNCTIONAL_OR_ADMISSION"
        else:
            status = "UNKNOWN_IMPLEMENTATION_OR_IO"
        reason = type(error).__name__ + ":" + str(error)
    primary = {"status": status, "reason": reason, "exit_code": exit_code}
    try:
        require(owned and directory is not None and directory.is_dir(), "owned output required")
        save(directory, "FUNCTION_CASES.json", {
            "schema": SCHEMA + ".cases", "records": RECORDS,
            "fixed_record_count": 45, "functional_toy_data_only": True,
            "no_actual_candidate_or_original_policy_thresholds_evaluated": True,
        })
        snapshot = None if ledger is None else ledger.snapshot()
        save(directory, "COUNTS.json", {
            "schema": SCHEMA + ".counts", "observed": snapshot, "expected": EXPECTED,
            "runner_checks": CHECKS, "fixed_menu_complete": exit_code == 0,
            "counters_are_named_algorithm_steps_not_all_integer_operations": True,
        })
        save(directory, "RESULT.json", {
            "schema": SCHEMA + ".result", **primary,
            "input_pins": {key: item["pin"] for key, item in READS.items()},
            "all45_fixed_cases_completed": exit_code == 0,
            "normal_exit0_and_all5_outputs_required": True,
            "candidate_HEADS_bound": False, "new_policy_lower_accepted": False,
            "actual_Torch_or_F32_execution_law_certified": False,
            "original_global_NDU_optimality_proved": False,
        })
        save(directory, "RECEIPT.json", {
            "schema": SCHEMA + ".receipt", **primary, "runtime": runtime,
            "cpu_seconds": time.process_time(),
            "wall_seconds": time.monotonic() - START,
            "maxrss_bytes_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "new_model_calls": 0, "new_solver_calls": 0,
            "new_actual_policy_cases": 0, "fixed_functional_exp_menu": 40,
            "observed_functional_exp_menus": None if ledger is None else ledger.counts["exp_menus"],
            "fixed_functional_inverse_endpoint_menu": 28,
            "observed_functional_inverse_endpoints": None if ledger is None else ledger.counts["inverse_endpoints"],
            "source_inputs_before_after_equal": exit_code == 0,
        })
        save(directory, "MANIFEST.json", {"schema": SCHEMA + ".manifest",
                                         "files": list(FILES),
                                         "manifest_excludes_itself": True})
        require(len(FILES) == 5 and
                {item["name"] for item in FILES} == {item.name for item in directory.iterdir()},
                "all five exact functional outputs")
        publication_complete = True
    except Exception as error:
        status, reason, exit_code = ("UNKNOWN_PUBLICATION_PREFIX",
                                    type(error).__name__ + ":" + str(error), 1)
    signal.alarm(0)
    print(json.dumps({"status": status, "reason": reason, "exit_code": exit_code,
                      "primary": primary, "publication_complete": publication_complete,
                      "files": len(FILES), "bytes": BYTES}, sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
