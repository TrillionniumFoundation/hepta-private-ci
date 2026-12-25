"""Single finite execution of the unmodified upstream protected-ridge primitive."""
from fractions import Fraction
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import os
import platform
import resource
import signal
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
START_WALL = time.monotonic()
START_CPU = time.process_time()
PHASE = "input_identity"
RESULTS = []
CHECKS = []
OFFICIAL_CALLS = 0
OFFICIAL_CALL_ATTEMPTS = 0


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, description):
    CHECKS.append({"condition": description, "passed": bool(condition)})
    if not condition:
        raise RuntimeError(description)


def emit_new(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"file": path.name, "bytes": len(data), "sha256": sha(data)}


def Fmatrix(a):
    return [[Fraction(v) for v in row] for row in a]


def transpose(a):
    return [list(row) for row in zip(*a)]


def mm(a, b):
    bt = transpose(b)
    return [[sum((x * y for x, y in zip(row, col)), Fraction(0)) for col in bt] for row in a]


def solve_fraction(a, b):
    """Gauss-Jordan over exact rationals; no library numerical solver."""
    n = len(a)
    if not n:
        return []
    out = [list(a[i]) + list(b[i]) for i in range(n)]
    for col in range(n):
        pivot = next((i for i in range(col, n) if out[i][col]), None)
        if pivot is None:
            raise ArithmeticError("independent rational normal equation is singular")
        out[col], out[pivot] = out[pivot], out[col]
        divisor = out[col][col]
        out[col] = [v / divisor for v in out[col]]
        for i in range(n):
            if i != col:
                factor = out[i][col]
                out[i] = [v - factor * w for v, w in zip(out[i], out[col])]
    return [row[n:] for row in out]


def rational_oracle(case, ridge):
    x, r, u = (Fmatrix(case[name]) for name in ("x", "r", "oracle_basis"))
    d, k, n, outdim = len(x[0]), len(u[0]), len(x), len(r[0])
    if not k:
        return [[Fraction(0) for _ in range(outdim)] for _ in range(d)]
    z = mm(x, u)
    ztz, utu, ztr = mm(transpose(z), z), mm(transpose(u), u), mm(transpose(z), r)
    lam = Fraction.from_float(ridge)
    a = [[ztz[i][j] / n + lam * utu[i][j] for j in range(k)] for i in range(k)]
    b = [[ztr[i][j] / n for j in range(outdim)] for i in range(k)]
    return mm(u, solve_fraction(a, b))


def float_mm(a, b):
    bt = transpose(b)
    return [[math.fsum(float(x) * float(y) for x, y in zip(row, col)) for col in bt] for row in a]


def maxabs(a):
    return max((abs(float(v)) for row in a for v in row), default=0.0)


def mse(a, b):
    return math.fsum((float(x) - float(y)) ** 2 for ra, rb in zip(a, b) for x, y in zip(ra, rb)) / (len(a) * len(a[0]))


def main():
    global PHASE, OFFICIAL_CALLS, OFFICIAL_CALL_ATTEMPTS
    lock_bytes = (ROOT / "LOCK.json").read_bytes()
    lock = json.loads(lock_bytes)
    for name, metadata in lock["files"].items():
        data = (ROOT / name).read_bytes()
        require(len(data) == metadata["bytes"] and sha(data) == metadata["sha256"], "frozen input identity: " + name)
    contract_bytes = (ROOT / "CONTRACT.json").read_bytes()
    contract = json.loads(contract_bytes)
    require(contract["number_of_official_calls"] == 8 and len(contract["cases"]) == 8, "eight predeclared calls")
    require(not sys.flags.optimize, "Python assertions are not optimized (require itself uses explicit exceptions)")
    mem = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        name, value = line.split(":", 1)
        fields = value.split()
        if fields and fields[0].isdigit():
            mem[name] = int(fields[0]) * (1024 if len(fields) > 1 and fields[1] == "kB" else 1)
    require(mem.get("MemAvailable", 0) >= contract["minimum_mem_available_bytes_before_torch_import"], "available host RAM at least frozen pre-import minimum")
    thread_env = {key: os.environ.get(key) for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
    require(all(value == "1" for value in thread_env.values()), "all requested CPU thread environments equal one")
    PHASE = "import_torch"
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    require(torch.__version__ == contract["expected_torch_version"], "expected previously captured Torch build")
    require(torch.get_num_threads() == 1 and torch.get_num_interop_threads() == 1, "one intra-op and one inter-op thread")
    spec = importlib.util.spec_from_file_location("official_msp_protected_ridge", ROOT / "vendor/protected_ridge.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    eps = torch.finfo(torch.float64).eps
    for case in contract["cases"]:
        PHASE = "case:" + case["id"]
        x = torch.tensor(case["x"], dtype=torch.float64, device="cpu", requires_grad=True)
        r = torch.tensor(case["r"], dtype=torch.float64, device="cpu", requires_grad=True)
        p = torch.tensor(case["p"], dtype=torch.float64, device="cpu").reshape(len(case["p"]), x.shape[1]).requires_grad_(True)
        original = [v.detach().clone() for v in (x, r, p)]
        ridge = max(.01 * x.detach().double().square().mean().item(), eps)
        independent_scale = max(.01 * (sum(int(v) ** 2 for row in case["x"] for v in row) / (len(case["x"]) * len(case["x"][0]))), eps)
        require(ridge == independent_scale, case["id"] + ": ridge uses pre-projection feature scale")
        OFFICIAL_CALL_ATTEMPTS += 1
        with torch.enable_grad():
            answer = module.protected_ridge(x, r, p)
        OFFICIAL_CALLS += 1
        require(answer.dtype == torch.float64 and str(answer.device) == "cpu", case["id"] + ": CPU binary64 output")
        require(not answer.requires_grad and answer.grad_fn is None, case["id"] + ": detached output without backward graph")
        require(all(v.grad is None and torch.equal(v.detach(), saved) for v, saved in zip((x, r, p), original)), case["id"] + ": inputs unchanged and gradients untouched")
        delta = answer.tolist()
        require(tuple(answer.shape) == (x.shape[1], r.shape[1]) and bool(torch.isfinite(answer).all()), case["id"] + ": finite correct output extent")
        oracle = rational_oracle(case, ridge)
        oracle_error = maxabs([[Fraction.from_float(float(a)) - b for a, b in zip(ra, rb)] for ra, rb in zip(delta, oracle)])
        require(oracle_error <= contract["absolute_numeric_tolerance"], case["id"] + ": independent exact-rational oracle agreement")
        predicted = float_mm(case["x"], delta)
        residual = [[a - b for a, b in zip(ra, rb)] for ra, rb in zip(predicted, case["r"])]
        grad = float_mm(transpose(case["x"]), residual)
        grad = [[v / len(case["x"]) + ridge * w for v, w in zip(ra, rb)] for ra, rb in zip(grad, delta)]
        stationarity = maxabs(float_mm(transpose(case["oracle_basis"]), grad)) if case["oracle_basis"][0] else 0.0
        require(stationarity <= contract["stationarity_absolute_tolerance"], case["id"] + ": constrained stationarity residual")
        if len(p):
            singular = torch.linalg.svdvals(p.detach()).tolist()
            cutoff = eps * max(p.shape) * max(singular)
            retained_rank = sum(s > cutoff for s in singular)
            protection_error = maxabs(float_mm(case["p"], delta))
        else:
            singular, cutoff, retained_rank, protection_error = [], 0.0, 0, 0.0
        require(retained_rank == case["expected_retained_rank"], case["id"] + ": frozen retained numerical rank")
        require(protection_error <= contract["protection_absolute_tolerance"], case["id"] + ": raw protected-row numeric error within tolerance")
        zeros = [[0.0] * r.shape[1] for _ in range(x.shape[0])]
        result = {
            "case_id": case["id"], "group": case["group"],
            "x_shape": list(x.shape), "protected_shape": list(p.shape), "output_shape": list(answer.shape),
            "ridge": ridge, "ridge_hex": ridge.hex(), "delta": delta,
            "rational_oracle": [[str(v) for v in row] for row in oracle],
            "oracle_max_abs_error": oracle_error, "constrained_stationarity_max_abs": stationarity,
            "raw_protected_row_max_abs_drift": protection_error,
            "svd_singular_values": singular, "svd_rank_cutoff": cutoff, "retained_numerical_rank": retained_rank,
            "before_mse": mse(zeros, case["r"]), "after_mse": mse(predicted, case["r"]),
            "prediction_on_declared_points": predicted,
            "objective": math.fsum(v * v for row in residual for v in row) / (2 * len(residual)) + ridge * math.fsum(v * v for row in delta for v in row) / 2,
        }
        RESULTS.append(result)
    PHASE = "cross_case_checks"
    by_id = {r["case_id"]: r for r in RESULTS}
    thresholds = contract["cross_case_requirements"]
    weak, scaled = by_id["threshold_weak"], by_id["threshold_rescaled"]
    weak_drift = abs(weak["delta"][1][0])
    require(weak_drift > thresholds["weak_threshold_unit_span_drift_gt"], "rank threshold: unit e2 in the exact full span can drift substantially")
    require(maxabs(scaled["delta"]) <= thresholds["rescaled_threshold_update_max_abs_le"], "rank threshold: rescaled same exact span is fully protected")
    collision, augmented = by_id["colliding_features"], by_id["augmented_features"]
    require(collision["after_mse"] >= thresholds["colliding_feature_mse_ge"], "feature collision: identical features cannot fit opposite targets")
    require(augmented["after_mse"] < thresholds["augmented_feature_mse_lt"], "explicit observable channel: frozen synthetic residual is fitted")
    signs = sum(int(v[0] * y > 0) for v, y in zip(augmented["prediction_on_declared_points"], (-1, 1)))
    require(signs == thresholds["augmented_feature_sign_correct"], "explicit observable channel: both predeclared signs correct")
    require(OFFICIAL_CALLS == contract["number_of_official_calls"], "exact predeclared official call budget")
    require(sha((ROOT / "vendor/protected_ridge.py").read_bytes()) == contract["source"]["sha256"], "original upstream source still unchanged")
    cpu_model = next((line.partition(":")[2].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")), None)
    out = {
        "schema": "msp-protected-ridge-primitive-result-v1", "status": "PASS",
        "scope": contract["scope"], "lock_sha256": sha(lock_bytes), "contract_sha256": sha(contract_bytes),
        "source": contract["source"], "official_call_count": OFFICIAL_CALLS, "official_call_attempts": OFFICIAL_CALL_ATTEMPTS, "number_of_groups": contract["number_of_groups"],
        "runtime": {"python": sys.version, "executable": sys.executable, "python_binary_sha256": sha(Path(sys.executable).read_bytes()),
                    "torch": torch.__version__, "torch_module_sha256": sha(Path(torch.__file__).read_bytes()),
                    "platform": platform.platform(), "cpu_model": cpu_model, "mem_available_before_import_bytes": mem.get("MemAvailable"),
                    "intraop_threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(), "thread_environment": thread_env},
        "results": RESULTS, "checks": CHECKS,
        "cross_case": {"same_exact_full_span_rank_threshold_unit_e2_drift": weak_drift,
                       "feature_collision_real_mse_lower_bound": "1 (any deterministic scalar output on identical features)",
                       "augmented_sign_correct_on_two_predeclared_points": signs},
        "cost": {"wall_seconds": time.monotonic() - START_WALL, "process_cpu_seconds": time.process_time() - START_CPU,
                 "ru_maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "model_forwards": 0, "backward_calls": 0, "optimizer_steps": 0, "api_generation_calls": 0},
        "limits": ["Synthetic primitive only; no MSP-Bench model/task/dataset results", "Numeric tolerances are not outward-rounded certificates", "Thresholded numerical rank is not scale-invariant exact-real span preservation", "Added observable feature is an explicit representation change, not a weight-only solution"],
    }
    PHASE = "publish_result"
    receipt = emit_new(ROOT / "RESULT.json", out)
    print(json.dumps({"status": "PASS", "result": receipt, "official_calls": OFFICIAL_CALLS, "checks": len(CHECKS), "lock_sha256": sha(lock_bytes)}, sort_keys=True), flush=True)


def timeout_handler(signum, frame):
    raise TimeoutError("frozen internal wall deadline exceeded")


if __name__ == "__main__":
    try:
        signal.signal(signal.SIGALRM, timeout_handler)
        signal.alarm(80)
        main()
        signal.alarm(0)
    except BaseException as error:
        signal.alarm(0)
        failure = {"schema": "msp-protected-ridge-primitive-failure-v1", "status": "FAIL", "phase": PHASE,
                   "exception_type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
                   "official_calls_completed": OFFICIAL_CALLS, "official_call_attempts": OFFICIAL_CALL_ATTEMPTS, "partial_results": RESULTS, "checks": CHECKS,
                   "wall_seconds": time.monotonic() - START_WALL}
        try:
            evidence = emit_new(ROOT / "FAILURE.json", failure)
            print(json.dumps({"status": "FAIL", "evidence": evidence, "phase": PHASE, "message": str(error)}, sort_keys=True), flush=True)
        finally:
            raise
