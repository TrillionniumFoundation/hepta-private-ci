"""Finite exact single-readout qualification; no model/native/real checkpoint."""
import hashlib
import json
import os
import platform
import resource
import stat
import sys
import time
import types
from fractions import Fraction as F
from pathlib import Path

def require(ok, message):
    if not ok:
        raise AssertionError(message)

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == os.getuid(), "owned single-link regular source")
        require(before.st_size <= cap, "input byte cap")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "input changed during bounded read")
    require(len(raw) == before.st_size and len(raw) <= cap, "complete bounded read")
    return raw

def write_once(path, value):
    raw = canonical(value)
    require(len(raw) <= 1 << 20, "artifact byte cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)



def load_modules(sources, root):
    names = ("exact_arithmetic", "exact_problem", "closed_form_solver", "optimality_validator")
    modules = {}
    for name in names:
        require(name not in sys.modules, "isolated module namespace")
        module = types.ModuleType(name)
        module.__file__ = str(root / (name + ".py"))
        sys.modules[name] = module
        exec(compile(sources[name + ".py"], module.__file__, "exec"), module.__dict__)
        modules[name] = module
    return modules


def fw(x):
    x = F(x)
    return {"n": str(x.numerator), "d": str(x.denominator)}


def qw(x):
    return {"r": fw(x), "s": fw(0)}


def problem(A, b, Q, beta):
    return canonical({"schema": "pft.single-readout-rational-problem.v1",
                      "d": len(beta), "m": len(A),
                      "A": [[fw(x) for x in row] for row in A],
                      "b": [fw(x) for x in b],
                      "Q": [[fw(x) for x in row] for row in Q],
                      "beta": [fw(x) for x in beta]})


def positive_fixtures():
    I2 = [[1, 0], [0, 1]]
    def p2(beta, Q=I2):
        return problem([[1, 0]], [1], Q, beta)
    I16 = [[int(i == j) for j in range(16)] for i in range(16)]
    return [
        ("P01_toy_d3", problem([[1, 0, 0], [F(3, 2), F(-1, 2), 0]], [0, 1],
                             [[2, -1, -1], [-1, 2, -1], [-1, -1, 2]], [1, 0, 0])),
        ("P02_kernel_mean_cancel", p2([1, 1], [[1, 0], [0, 0]])),
        ("P03_constant_mean", p2([1, 0])),
        ("P04_rho_gt_one", p2([1, 2])),
        ("P05_rho_one_q0_positive", p2([1, 1])),
        ("P06_rho_one_q0_zero", p2([1, 1], [[0, 0], [0, 1]])),
        ("P07_rho_lt_one_clamped", p2([F(1, 4), F(1, 2)])),
        ("P08_threshold_equality", p2([F(1, 2), F(1, 2)], [[3, 0], [0, 1]])),
        ("P09_interior_positive", p2([1, F(1, 2)])),
        ("P10_interior_negative", p2([-1, F(1, 2)])),
        ("P11_qstar_zero_nonzero_risk_interior", p2([1, F(1, 2)], [[0, 0], [0, 1]])),
        ("P12_zero_risk_kernel", p2([1, 1], [[0, 0], [0, 0]])),
        ("P13_zero_q_constant_nonzero_risk", p2([1, 0], [[0, 0], [0, 0]])),
        ("P14_nonorthogonal_null_basis", problem([[1, 1, 1]], [1],
                                                [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [1, 1, 1])),
        ("P15_singular_H_annihilated_kernel", problem([[1, 0, 0]], [1],
                                                     [[1, 0, 0], [0, 1, 0], [0, 0, 0]], [1, 1, 0])),
        ("P16_redundant_consistent_A", problem([[1, 0], [2, 0]], [1, 2], I2, [1, 0])),
        ("P17_no_constraints", problem([], [], I2, [0, 0])),
        ("P18_unique_weight", problem(I2, [1, -2], I2, [0, 1])),
        ("P19_max_dimensions", problem(I16 + I16, [0] * 32, I16, [1] * 16)),
        ("P20_max_input_denominator_bits", problem([[1]], [F(1, 1 << 127)], [[1]], [0])),
        ("P21_max_input_numerator_bits", problem([[1]], [(1 << 128) - 1], [[1]], [0])),
    ]



def known_values(index, parsed, report):
    w, risk = parsed["weight"], parsed["risk"]
    weights = {
        1: (0, -2, -1), 2: (1, -1), 3: (1, 0), 4: (1, F(-1, 2)),
        5: (1, -1), 6: (1, -1), 7: (1, F(-1, 2)), 8: (1, -1),
        11: (1, 0), 12: (1, -1), 13: (1, 0),
        14: (F(1, 3), F(1, 3), F(1, 3)), 15: (1, -1, 0),
        16: (1, 0), 17: (0, 0), 18: (1, -2), 19: tuple([0] * 16),
        20: (F(1, 1 << 127),), 21: ((1 << 128) - 1,),
    }
    if index in weights:
        require(len(w) == len(weights[index]) and all(x == y for x, y in zip(w, weights[index])),
                "independent exact expected weight")
    if index in (9, 10):
        require(w[0] == 1 and 3 * w[1] * w[1] == 1
                and w[1].sign() == (-1 if index == 9 else 1), "independent interior weight")
    values = {2: 1, 3: 2, 6: 1, 8: 2, 11: 1, 12: 0, 13: 1,
              16: 2, 17: 0, 19: 0, 20: F(1, 1 << 127), 21: (1 << 128) - 1}
    squares = {1: 6, 4: F(5, 4), 5: 2, 7: F(5, 4), 15: 2}
    shifted = {9: (1, F(3, 4)), 10: (1, F(3, 4)), 14: (1, F(1, 3)), 18: (2, 5)}
    if index in values:
        require(risk == values[index], "independent exact expected risk")
    if index in squares:
        require(risk.sign() > 0 and risk * risk == squares[index], "independent squared risk")
    if index in shifted:
        shift, square = shifted[index]
        require((risk - shift).sign() > 0 and (risk - shift) * (risk - shift) == square,
                "independent shifted squared risk")
    if index == 11:
        e = report["dual_energy"]
        require(F(int(e["r"]["n"]), int(e["r"]["d"])) == F(1, 4)
                and e["s"] == fw(0), "zero-q interior dual energy")
    return {"expected_weight_and_risk_checked": True, "risk": report["risk"],
            "D": report["D"], "branch_used_as_oracle": False}


def run_suite(modules, event, counts, rows, outputs):
    algebra, codec = modules["exact_arithmetic"], modules["exact_problem"]
    solver, validator = modules["closed_form_solver"], modules["optimality_validator"]
    fixtures = positive_fixtures()
    by_name = dict(fixtures)
    stored = {}

    def solve(raw, **kwargs):
        counts["solver_attempts"] += 1
        try:
            result = solver.solve_exact(raw, **kwargs)
        except BaseException:
            counts["solver_raises"] += 1
            raise
        counts["solver_returns"] += 1
        return result

    def validate(raw, witness):
        counts["validator_attempts"] += 1
        try:
            result = validator.validate_exact(raw, witness)
        except BaseException:
            counts["validator_raises"] += 1
            raise
        counts["validator_returns"] += 1
        return result

    def primitive(function):
        counts["primitive_attempts"] += 1
        try:
            result = function()
        except BaseException:
            counts["primitive_raises"] += 1
            raise
        counts["primitive_returns"] += 1
        return result

    def case(name, category, function):
        counts["cases_attempted"] += 1
        event({"event": "STARTED", "case": name, "counts": dict(counts)})
        details = function()
        counts["cases_returned"] += 1
        require(type(details) is dict, "case returns bounded detail object")
        counts["cases_validated"] += 1
        counts[category] += 1
        rows.append({"case": name, "category": category, "status": "PASSED", "details": details})
        event({"event": "VALIDATED", "case": name, "counts": dict(counts), "details": details})

    def refusal(function, expected_type, fragment):
        try:
            function()
        except BaseException as exc:
            require(type(exc) is expected_type and fragment in str(exc),
                    "specific rejection type and reason")
            counts["expected_rejections_validated"] += 1
            return {"exception": type(exc).__name__, "message": str(exc)[:300]}
        raise AssertionError("expected refusal was accepted")

    def positive(index, name, raw):
        witness, cost = solve(raw)
        item = {"case": name, "problem_utf8": raw.decode(), "problem_identity": pin(raw),
                "witness_utf8": witness.decode(), "witness_identity": pin(witness),
                "solve_cost": cost, "status": "RETURNED_UNVALIDATED"}
        outputs.append(item)
        report = validate(raw, witness)
        item["validation"] = report
        require(report["accepted"] and report["branch_used_for_mathematical_acceptance"] is False,
                "independent optimality predicate accepts")
        check_arithmetic = algebra.Arithmetic()
        mini = {"d": report["d"], "m": report["m"], "sha256": pin(raw)["sha256"]}
        parsed = codec.read_witness(witness, mini, check_arithmetic)
        details = known_values(index, parsed, report)
        item["known_value_check_rational_operations"] = check_arithmetic.operations
        item["status"] = "VALIDATED"
        stored[name] = (raw, witness)
        return details

    for index, (name, raw) in enumerate(fixtures, 1):
        case(name, "positive_solves_validated", lambda i=index, n=name, r=raw: positive(i, n, r))


    def arithmetic_case(which):
        arithmetic = algebra.Arithmetic()
        field = algebra.Field(F(9, 4) if which == 3 else F(5) if which == 4 else F(2), arithmetic)
        root = field.root()
        if which == 1:
            require((1 - root).sign() < 0 and (3 - 2 * root).sign() > 0, "known irrational signs")
        elif which == 2:
            require((1 + root).inverse() == -1 + root, "known exact inverse")
        elif which == 3:
            require(field.D == 0 and root == F(3, 2), "rational-square canonical fold")
        else:
            require((2 + 3 * root) * (2 - 3 * root) == -41, "known exact product")
        return {"rational_operations": arithmetic.operations}
    arithmetic_ids = ("A01_known_surd_signs", "A02_known_inverse",
                      "A03_rational_square_fold", "A04_known_product")
    for which, name in enumerate(arithmetic_ids, 1):
        case(name, "arithmetic_cases_validated", lambda k=which: primitive(lambda: arithmetic_case(k)))

    p3 = by_name["P03_constant_mean"]
    def modified_problem(change):
        value = json.loads(p3)
        change(value)
        return canonical(value)

    raw_rejections = [
        ("R01_inconsistent_A", problem([[1, 0], [1, 0]], [1, 2], [[1, 0], [0, 1]], [1, 0]),
         codec.InfeasibleConstraints, "exactly inconsistent"),
        ("R02_negative_PSD_diagonal", modified_problem(lambda x: x["Q"][0].__setitem__(0, fw(-1))),
         ValueError, "not positive semidefinite"),
        ("R03_zero_diagonal_nonzero_cross", problem([[1, 0]], [1], [[0, 1], [1, 0]], [1, 0]),
         ValueError, "zero PSD diagonal"),
        ("R04_asymmetric_Q", modified_problem(lambda x: x["Q"][0].__setitem__(1, fw(1))),
         ValueError, "not exactly symmetric"),
        ("R05_zero_denominator", modified_problem(lambda x: x["b"][0].__setitem__("d", "0")),
         ValueError, "noncanonical fraction"),
        ("R06_unreduced_fraction", modified_problem(lambda x: x["b"].__setitem__(0, {"n": "2", "d": "4"})),
         ValueError, "must be reduced"),
        ("R07_JSON_float", modified_problem(lambda x: x["b"].__setitem__(0, 1.25)),
         ValueError, "JSON floating-point"),
        ("R08_JSON_NaN", p3.replace(b'"n":"1"', b'"n":NaN', 1),
         ValueError, "JSON floating-point"),
        ("R09_d17", modified_problem(lambda x: x.__setitem__("d", 17)),
         ValueError, "problem dimensions"),
        ("R10_m33", modified_problem(lambda x: x.__setitem__("m", 33)),
         ValueError, "problem dimensions"),
        ("R11_input_129_bits", modified_problem(lambda x: x["b"].__setitem__(0, fw(1 << 128))),
         algebra.CapacityError, "input bit capacity"),
    ]
    for name, raw, exc, fragment in raw_rejections:
        case(name, "input_rejection_cases_validated",
             lambda r=raw, e=exc, f=fragment: refusal(lambda: solve(r), e, f))

    def oversized_input():
        observed = {"json_calls": 0, "sha_calls": 0}
        original_json, original_sha = codec.json.loads, codec.hashlib.sha256
        def json_forbidden(*args, **kwargs):
            observed["json_calls"] += 1
            raise AssertionError("oversize input reached JSON")
        def sha_forbidden(*args, **kwargs):
            observed["sha_calls"] += 1
            raise AssertionError("oversize input reached SHA")
        try:
            codec.json.loads, codec.hashlib.sha256 = json_forbidden, sha_forbidden
            details = refusal(lambda: solve(b" " * (codec.MAX_INPUT_BYTES + 1)),
                              algebra.CapacityError, "JSON byte capacity")
        finally:
            codec.json.loads, codec.hashlib.sha256 = original_json, original_sha
        require(observed == {"json_calls": 0, "sha_calls": 0}, "preparse/prehash byte refusal")
        return dict(details, **observed)
    case("R12_input_byte_cap_plus_one", "input_rejection_cases_validated", oversized_input)

    duplicate = p3[:-2] + b',"d":2}\n'
    case("R13_duplicate_JSON_key", "input_rejection_cases_validated",
         lambda: refusal(lambda: solve(duplicate), ValueError, "duplicate JSON"))
    boolean = modified_problem(lambda x: x.__setitem__("d", True))
    case("R14_bool_dimension", "input_rejection_cases_validated",
         lambda: refusal(lambda: solve(boolean), ValueError, "problem dimensions"))
    case("R15_low_operation_budget", "input_rejection_cases_validated",
         lambda: refusal(lambda: solve(by_name["P01_toy_d3"], max_operations=1),
                         algebra.CapacityError, "operation capacity"))
    case("R16_intermediate_bit_capacity", "input_rejection_cases_validated",
         lambda: refusal(lambda: primitive(lambda: algebra.Arithmetic().mul(F((1 << 8192) - 1), F(2))),
                         algebra.CapacityError, "intermediate exceeds bit capacity"))


    def altered_witness(change, origin="P03_constant_mean"):
        raw, witness = stored[origin]
        value = json.loads(witness)
        change(value)
        return raw, canonical(value)

    witness_rejections = [
        ("C01_wrong_problem_SHA", altered_witness(lambda x: x.__setitem__("problem_sha256", "0" * 64)),
         ValueError, "different problem bytes"),
        ("C02_exact_constraint_violation", altered_witness(lambda x: x["weight"].__setitem__(0, qw(2))),
         ValueError, "violates exact A w = b"),
        ("C03_negative_reported_risk", altered_witness(lambda x: x.__setitem__("risk", qw(-2))),
         ValueError, "reported risk"),
        ("C04_dual_scalar_bound", altered_witness(lambda x: x.__setitem__("s", qw(2))),
         ValueError, "scalar exceeds"),
        ("C05_h_outside_range_Q", altered_witness(lambda x: x["h"].__setitem__(1, qw(1)),
                                                 "P02_kernel_mean_cancel"),
         ValueError, "not in exact range Q"),
        ("C06_dual_energy_exceeds_one", altered_witness(lambda x: x["h"].__setitem__(0, qw(2))),
         ValueError, "energy outside"),
        ("C07_g_decomposition", altered_witness(lambda x: x["g"].__setitem__(0, qw(3))),
         ValueError, "differs from s beta"),
        ("C08_multiplier_identity", altered_witness(lambda x: x["lambda"].__setitem__(0, qw(3))),
         ValueError, "differs from A transpose"),
    ]
    def loosen(x):
        x["s"] = qw(0)
        for name in ("h", "g", "lambda"):
            x[name] = [qw(0) for _ in x[name]]
    witness_rejections += [
        ("C09_valid_but_loose_dual", altered_witness(loosen),
         ValueError, "primal upper value and feasible dual lower value differ"),
        ("C10_negative_D", altered_witness(lambda x: x.__setitem__("D", fw(-1))),
         ValueError, "negative real radicand"),
        ("C11_noncanonical_square_D", altered_witness(lambda x: x.__setitem__("D", fw(1))),
         ValueError, "noncanonical rational-square"),
        ("C12_radical_coefficient_in_D0", altered_witness(lambda x: x["weight"][0].__setitem__("s", fw(1))),
         ValueError, "nonzero radical coefficient"),
    ]
    for name, (raw, witness), exc, fragment in witness_rejections:
        case(name, "witness_rejection_cases_validated",
             lambda r=raw, w=witness, e=exc, f=fragment: refusal(lambda: validate(r, w), e, f))


    def oversized_witness():
        observed = {"problem_json_calls": 0, "candidate_json_calls": 0}
        original_json = codec.json.loads
        def json_observer(value, *args, **kwargs):
            if len(value) > codec.MAX_WITNESS_BYTES:
                observed["candidate_json_calls"] += 1
                raise AssertionError("oversize candidate reached JSON")
            observed["problem_json_calls"] += 1
            return original_json(value, *args, **kwargs)
        try:
            codec.json.loads = json_observer
            details = refusal(lambda: validate(p3, b" " * (codec.MAX_WITNESS_BYTES + 1)),
                              algebra.CapacityError, "JSON byte capacity")
        finally:
            codec.json.loads = original_json
        require(observed == {"problem_json_calls": 1, "candidate_json_calls": 0},
                "valid original problem parsed, oversized candidate never parsed")
        return dict(details, **observed)
    case("C13_witness_byte_cap_plus_one", "witness_rejection_cases_validated", oversized_witness)
    raw, witness = altered_witness(lambda x: x["weight"][0].__setitem__("r", fw(1 << 8192)))
    case("C14_witness_coefficient_8193_bits", "witness_rejection_cases_validated",
         lambda: refusal(lambda: validate(raw, witness), algebra.CapacityError, "input bit capacity"))

    def bad_preimage():
        calls = {"substituted_preimage_calls": 0}
        original = validator.quadratic_system
        def incorrect(matrix, rhs, n, field):
            calls["substituted_preimage_calls"] += 1
            return [field.constant(0) for _ in range(n)]
        try:
            validator.quadratic_system = incorrect
            raw, witness = stored["P03_constant_mean"]
            details = refusal(lambda: validate(raw, witness), ValueError,
                              "Q times returned preimage differs from h")
        finally:
            validator.quadratic_system = original
        require(calls["substituted_preimage_calls"] == 1, "single injected helper return")
        return dict(details, **calls)
    case("C15_incorrect_shared_RREF_preimage", "witness_rejection_cases_validated", bad_preimage)

def main():
    started, cpu_started = time.monotonic(), time.process_time()
    require(len(sys.argv) == 4, "protocol, external SHA, output")
    protocol_path = Path(sys.argv[1])
    root = protocol_path.parent
    require(root.is_absolute() and root.resolve() == root, "canonical source directory")
    protocol_raw = read_regular(protocol_path, 65536)
    require(pin(protocol_raw)["sha256"] == sys.argv[2], "external protocol SHA")
    protocol = json.loads(protocol_raw)
    require(protocol["schema"] == "pft.single-readout-exact-qualified-run.v1", "protocol schema")
    plan_raw = read_regular(root / "QUALIFICATION_PLAN.json", 65536)
    require(pin(plan_raw) == protocol["qualification_plan_identity"], "fixed qualification plan")
    require(str(root) == protocol["task_root"], "frozen task root")
    out = Path(sys.argv[3])
    require(out == root / "actual_attempt1" and out.is_dir() and not out.is_symlink(),
            "owned create-only output directory")
    host = protocol["host"]
    require(type(host) is dict, "host binding absent; source-only template is not executable")
    executable = Path(sys.executable).resolve(strict=True)
    require(str(executable) == host["resolved_executable"]
            and pin(executable.read_bytes()) == host["executable_identity"], "fixed Python binary")
    require(platform.python_version() == host["python_version"] and sys.version == host["python_full"],
            "fixed Python patch build")
    require(platform.machine() == host["machine"] and sys.platform == "linux"
            and os.getuid() == host["uid"], "fixed host shape")
    require(hashlib.sha256(Path("/etc/machine-id").read_bytes()).hexdigest()
            == host["machine_id_sha256"], "host identity")
    limits = {
        "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "AS": list(resource.getrlimit(resource.RLIMIT_AS)),
        "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "NOFILE": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
        "CORE": list(resource.getrlimit(resource.RLIMIT_CORE)),
    }
    require(limits == protocol["limits"] == {
        "CPU": [10, 12], "AS": [134217728, 134217728],
        "FSIZE": [2097152, 2097152], "NOFILE": [64, 64], "CORE": [0, 0]},
        "actual inherited bounded resource profile")
    require(sorted(os.sched_getaffinity(0)) == protocol["affinity"]
            and os.getpriority(os.PRIO_PROCESS, 0) == 15, "actual one-CPU/nice")

    sources = {}
    for name, identity in protocol["sources"].items():
        require(name == Path(name).name, "flat source path")
        raw = read_regular(root / name, 65536)
        require(pin(raw) == identity, "source identity " + name)
        sources[name] = raw
    require(set(sources) == {"exact_arithmetic.py", "exact_problem.py", "closed_form_solver.py",
                            "optimality_validator.py", "qualify_exact.py", "run_once.py"},
            "exact source roster")
    counts = dict(cases_attempted=0, cases_returned=0, cases_validated=0,
                  positive_solves_validated=0, arithmetic_cases_validated=0,
                  input_rejection_cases_validated=0, witness_rejection_cases_validated=0,
                  solver_attempts=0, solver_returns=0, solver_raises=0,
                  validator_attempts=0, validator_returns=0, validator_raises=0,
                  primitive_attempts=0, primitive_returns=0, primitive_raises=0,
                  expected_rejections_validated=0, events_fsynced=0)
    rows, outputs = [], []
    result = {
        "schema": "pft.single-readout-exact-qualification-result.v1",
        "status": "STARTED", "protocol_sha256": sys.argv[2],
        "pid": os.getpid(), "parent_pid": os.getppid(),
        "scope": "finite synthetic exact single-readout solves and optimality checks; no real checkpoint/model/native",
        "native_calls": 0, "LLM_loads": 0, "LLM_forwards": 0, "real_checkpoint_matrix_calls": 0,
        "actual_limits": limits, "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
    }
    ledger = (out / "CASE_EVENTS.jsonl").open("xb")
    def event(value):
        raw = canonical(value)
        require(len(raw) <= 4096, "bounded event")
        ledger.write(raw)
        ledger.flush()
        os.fsync(ledger.fileno())
        counts["events_fsynced"] += 1
    try:
        modules = load_modules(sources, root)
        run_suite(modules, event, counts, rows, outputs)
        require(counts == protocol["expected_counts"], "complete exact finite qualification counts")
        require([row["case"] for row in rows] == protocol["case_ids"], "fixed ordered case roster")
        result["status"] = "PASSED"
    except BaseException as exc:
        result["status"] = "FAILED"
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)[:1024]}
        try:
            event({"event": "FAILED", "counts": dict(counts), "failure": result["failure"]})
        except BaseException as write_error:
            result["failure_event_write_error"] = type(write_error).__name__
    finally:
        try:
            ledger.close()
        except BaseException as exc:
            result["status"] = "FAILED"
            result["ledger_close_error"] = type(exc).__name__

    source_bookends = True
    try:
        for name, identity in protocol["sources"].items():
            require(pin(read_regular(root / name, 65536)) == identity, "source bookend " + name)
        require(read_regular(protocol_path, 65536) == protocol_raw, "protocol bookend")
        require(read_regular(root / "QUALIFICATION_PLAN.json", 65536) == plan_raw, "qualification plan bookend")
    except BaseException as exc:
        source_bookends = False
        result["status"] = "FAILED"
        result["bookend_error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
    forbidden = [name for name in sys.modules
                 if any(name == prefix or name.startswith(prefix + ".")
                        for prefix in ("torch", "numpy", "scipy", "sympy", "cvxpy"))]
    if forbidden:
        result["status"] = "FAILED"
    result.update(counts=counts, cases=rows, source_bookends_match=source_bookends,
                  forbidden_modules=forbidden, positive_outputs_count=len(outputs),
                  entry_cpu_seconds_before_artifacts=time.process_time() - cpu_started,
                  entry_wall_seconds_before_artifacts=time.monotonic() - started,
                  max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    try:
        result["ledger_identity"] = pin(read_regular(out / "CASE_EVENTS.jsonl", 1 << 20))
        result["positive_outputs_identity"] = write_once(
            out / "PRIMAL_DUAL_WITNESSES.json",
            {"schema": "pft.synthetic-single-readout-witnesses.v1", "results": outputs})
    except BaseException as exc:
        result["status"] = "FAILED"
        result["artifact_error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
        print(json.dumps({"status": "ARTIFACT_IO_FAILED", "counts": counts,
                          "error": type(exc).__name__}, sort_keys=True), file=sys.stderr)
    result["returned_call_method_counts"] = {
        "solver_arithmetic_methods": sum(item["solve_cost"]["rational_operations"] for item in outputs),
        "validator_arithmetic_methods": sum(item.get("validation", {}).get("rational_operations", 0) for item in outputs),
        "known_check_arithmetic_methods": sum(item.get("known_value_check_rational_operations", 0) for item in outputs),
        "rejected_call_method_totals": None,
        "includes_Fraction_construction_normalization_isqrt_JSON_hash_direct_comparison": False,
    }
    result["entry_cpu_seconds_before_result"] = time.process_time() - cpu_started
    result["entry_wall_seconds_before_result"] = time.monotonic() - started
    try:
        identity = write_once(out / "RESULT.json", result)
    except BaseException as exc:
        print(json.dumps({"status": "RESULT_IO_FAILED", "counts": counts,
                          "error": type(exc).__name__}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "counts": counts,
                      "result_identity": identity}, sort_keys=True))
    return 0 if result["status"] == "PASSED" else 1

if __name__ == "__main__":
    raise SystemExit(main())
