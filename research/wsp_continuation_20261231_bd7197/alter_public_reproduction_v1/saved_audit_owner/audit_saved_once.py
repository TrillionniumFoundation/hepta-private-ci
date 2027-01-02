"""Read-only custody and saved-array arithmetic audit. Never import producer code."""
import os
import sys
import time
import signal
import resource

START = time.monotonic()
def terminate(_signum, _frame):
    os._exit(124)
signal.signal(signal.SIGALRM, terminate)
signal.signal(signal.SIGXCPU, terminate)
signal.signal(signal.SIGXFSZ, terminate)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ})
resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.setitimer(signal.ITIMER_REAL, 30)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
sys.dont_write_bytecode = True

import ast
import hashlib
import io
import json
import math
import stat
import struct
import zipfile
from fractions import Fraction as Q
from pathlib import Path

INPUT = Path("/home/qian-qi/HeptaRuntimeTasks/wsp-alter-public90-bd719729-v1/saved_custody_v1")
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/wsp-alter-saved-audit-bd719729-v1")
OUT = ROOT / "actual_once"
EXECUTION_ID = "wsp-bd719729-alter-saved-arithmetic-once-v1"
INDEX_SHA = "ca0980a49da843c25f616b63c9cbd38ce9fe94faa33689c1e57c35e60082183e"
INDEX_BYTES = 13610
COUNTS = {"explicit_read_bytes": 0, "explicit_read_calls": 0,
          "records_completed": 0, "arrays_decoded": 0, "words_decoded": 0,
          "reference_matmul_calls": 0, "reference_dot_calls": 0,
          "reference_dot_products": 0, "quadratic_evaluations": 0,
          "endpoint_metric_sets": 0, "numeric_comparisons": 0,
          "historical_rows_checked": 0, "RNG_calls": 0,
          "producer_imports": 0, "optimizer_updates": 0, "gradient_calls": 0,
          "model_calls": 0, "HIA_calls": 0}
OWNED = False
RECORDS = None
MAX_BITS = 16384
PEAK_OBSERVED_BITS = 0
ABS_TOL = Q(1, 1000000000)
REL_TOL = Q(1, 1000000000)


def need(ok, code):
    if not ok:
        raise ValueError(code)


def descriptor(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def json_raw(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def safe_relative(value):
    need(type(value) is str and value and not value.startswith("/")
         and all(part not in ("", ".", "..") for part in value.split("/")),
         "SAFE_RELATIVE_PATH")
    return value


def read_regular(path, cap):
    global COUNTS
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap,
             "BOUNDED_REGULAR_INPUT")
        raw = bytearray()
        while True:
            block = os.read(fd, min(65536, cap + 1 - len(raw)))
            if not block:
                break
            raw.extend(block)
            need(len(raw) <= cap, "READ_BYTE_LIMIT")
        b = os.fstat(fd)
        need((a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns) ==
             (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns, b.st_ctime_ns),
             "STABLE_SINGLE_FILE_READ")
    finally:
        os.close(fd)
    COUNTS["explicit_read_bytes"] += len(raw)
    COUNTS["explicit_read_calls"] += 1
    need(COUNTS["explicit_read_bytes"] <= 64 << 20, "TOTAL_EXPLICIT_READ_LIMIT")
    return bytes(raw)


def write(name, raw):
    need(type(raw) is bytes and len(raw) <= 4 << 20 and Path(name).name == name,
         "FLAT_OUTPUT_LIMIT")
    fd = os.open(str(OUT / name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    return {"path": name, **descriptor(raw)}


def emit(kind, payload):
    need(RECORDS is not None and COUNTS["records_completed"] < 512, "RECORD_COUNT")
    raw = (json.dumps({"kind": kind, "payload": payload}, sort_keys=True,
                      separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 65536, "RECORD_BYTES")
    RECORDS.write(raw); RECORDS.flush(); os.fsync(RECORDS.fileno())
    COUNTS["records_completed"] += 1


def rational(value):
    global PEAK_OBSERVED_BITS
    need(type(value) is Q, "EXACT_RATIONAL")
    size = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    PEAK_OBSERVED_BITS = max(PEAK_OBSERVED_BITS, size)
    need(size <= MAX_BITS, "RATIONAL_RESULT_BIT_LIMIT")
    return value


def pack_q(value):
    value = rational(value)
    return {"numerator_hex": ("-" if value < 0 else "") + hex(abs(value.numerator)),
            "denominator_hex": hex(value.denominator)}


def reported_q(value):
    need(type(value) in (float, int) and math.isfinite(value), "FINITE_REPORTED_NUMBER")
    return Q(value)


def close_to(exact, reported, label):
    exact = rational(exact)
    saved = reported_q(reported)
    tolerance = ABS_TOL + REL_TOL * max(abs(exact), abs(saved))
    difference = abs(exact - saved)
    COUNTS["numeric_comparisons"] += 1
    result = {"label": label, "exact": pack_q(exact), "reported": reported,
              "absolute_difference": pack_q(difference), "tolerance": pack_q(tolerance),
              "pass": difference <= tolerance}
    emit("numeric_comparison", result)
    need(result["pass"], "SAVED_NUMERIC_MISMATCH:" + label)
    return result


def deny_effects(event, args):
    if event.startswith(("socket.", "subprocess.", "http.client.")) or event in (
            "os.system", "os.fork", "os.forkpty", "os.posix_spawn", "os.exec", "pty.spawn"):
        raise RuntimeError("AUDIT_FORBIDDEN_EFFECT:" + event)
    if event == "import" and str(args[0]).split(".")[0] in (
            "numpy", "scipy", "torch", "wsp_cl", "worker", "random"):
        raise RuntimeError("AUDIT_FORBIDDEN_IMPORT:" + str(args[0]))

SHAPES = {
    "A": (4, 24), "B": (16, 4), "Cn": (24, 24), "Cg": (24, 24),
    "A1": (4, 24), "dWs": (16, 24), "dW_dense": (16, 24),
    "ss": (41,), "Tn": (41,), "Tg": (41,), "N": (41,), "F": (41,),
    "A_o4": (4, 24), "AlphaEdit_A": (4, 24), "RegMean_A": (4, 24),
    "fixed_B_A_final_parameter": (4, 24), "fixed_B_A_final_deltaW": (16, 24),
    "dense_deltaW_final_parameter": (16, 24), "dense_deltaW_final_deltaW": (16, 24)}


def inventory():
    result = set()
    directories = 0
    for here, dirs, files in os.walk(INPUT, followlinks=False):
        directories += 1
        need(directories <= 64, "INPUT_DIRECTORY_LIMIT")
        for name in dirs + files:
            path = Path(here) / name
            mode = path.lstat().st_mode
            need(not stat.S_ISLNK(mode), "NO_INPUT_SYMLINKS")
            need(stat.S_ISDIR(mode) if name in dirs else stat.S_ISREG(mode),
                 "REGULAR_INPUT_NAMESPACE")
        for name in files:
            result.add(str((Path(here) / name).relative_to(INPUT)))
            need(len(result) <= 80, "INPUT_FILE_COUNT_LIMIT")
    return result


def custody(index_raw):
    index = json.loads(index_raw)
    need(index["schema"] == "hepta.alter-complete-saved-custody.v1"
         and index["only_saved_bytes_read"] is True
         and index["new_math_RNG_gradient_model_calls"] == 0, "SAVED_INDEX_SCOPE")
    entries = index["files"]
    need(len(entries) == 79 and len({x["path"] for x in entries}) == 79,
         "SAVED_INDEX_COUNT")
    expected = {"COMPLETE_SAVED_INDEX.json"} | {safe_relative(x["path"]) for x in entries}
    need(inventory() == expected, "COMPLETE_SAVED_NAMESPACE")
    data = {"COMPLETE_SAVED_INDEX.json": index_raw}
    for item in entries:
        path = safe_relative(item["path"])
        raw = read_regular(INPUT / path, 512 << 10)
        actual = descriptor(raw)
        passed = actual == {k: item[k] for k in ("bytes", "sha256")}
        emit("source_file_identity", {"path": path, "expected": item,
                                      "actual": actual, "pass": passed})
        need(passed, "SAVED_FILE_SHA:" + path)
        data[path] = raw
    need(sum(len(x) for x in data.values()) == 609245, "COMPLETE_SAVED_BYTES")
    raw_zip = data["ALTER_FULL_CUSTODY.zip"]
    need(descriptor(raw_zip) == index["source_archive"], "ORIGINAL_ARCHIVE_IDENTITY")
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
        infos = archive.infolist()
        need(len(infos) == 25 and len({x.filename for x in infos}) == 25,
             "ORIGINAL_ARCHIVE_25_MEMBERS")
        need(sum(x.file_size for x in infos) <= 1 << 20, "ORIGINAL_ARCHIVE_EXPANSION")
        need(all(not x.is_dir() and x.file_size <= 512 << 10 for x in infos),
             "ORIGINAL_ARCHIVE_REGULAR_FILES")
        expected_members = set()
        complete = json.loads(data["cloud_case/COMPLETE_INDEX.json"])
        need(len(complete["files"]) == 24, "ORIGINAL_COMPLETE_INDEX")
        for row in complete["files"]:
            path = safe_relative(row["path"])
            need(descriptor(data["cloud_case/" + path]) ==
                 {k: row[k] for k in ("bytes", "sha256")}, "INNER_ORIGINAL_MEMBER")
            expected_members.add(path)
        expected_members.add("COMPLETE_INDEX.json")
        need({x.filename for x in infos} == expected_members, "ORIGINAL_MEMBER_NAMESPACE")
        for info in infos:
            path = safe_relative(info.filename)
            raw = archive.read(info)
            need(raw == data["cloud_case/" + path], "ORIGINAL_ZIP_EXTRACTED_BYTES")
    emit("archive_custody", {"members": 25, "CRC_and_uncompressed_bytes_verified": True,
                             "source_archive": descriptor(raw_zip)})
    return index, data


def parse_arrays(raw):
    arrays, payloads = {}, {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == 19 and {x.filename for x in infos} ==
             {x + ".npy" for x in SHAPES}, "EXACT_19_ARRAY_NAMESPACE")
        need(sum(x.file_size for x in infos) <= 65536, "NPZ_EXPANSION_LIMIT")
        for info in infos:
            need(not info.is_dir() and info.file_size <= 8192, "BOUNDED_NPY")
            name = info.filename[:-4]
            data = archive.read(info)
            need(data[:6] == b"\x93NUMPY", "NPY_MAGIC")
            major, minor = data[6], data[7]
            need((major, minor) in ((1, 0), (2, 0), (3, 0)), "NPY_VERSION")
            size_width = 2 if major == 1 else 4
            header_len = int.from_bytes(data[8:8 + size_width], "little")
            start = 8 + size_width
            need(0 < header_len <= 4096, "NPY_HEADER_LIMIT")
            header = ast.literal_eval(data[start:start + header_len].decode(
                "utf-8" if major == 3 else "latin1").strip())
            need(type(header) is dict and set(header) ==
                 {"descr", "fortran_order", "shape"}, "NPY_HEADER_KEYS")
            need(header["descr"] == "<f8" and type(header["fortran_order"]) is bool
                 and type(header["shape"]) is tuple
                 and all(type(x) is int and x > 0 for x in header["shape"])
                 and header["shape"] == SHAPES[name], "NPY_F64_SHAPE:" + name)
            shape = header["shape"]
            count = math.prod(shape)
            payload = data[start + header_len:]
            need(len(payload) == count * 8 and count <= 576, "NPY_PAYLOAD_SIZE")
            words = struct.unpack("<" + "Q" * count, payload)
            values = struct.unpack("<" + "d" * count, payload)
            need(all(math.isfinite(x) for x in values), "FINITE_SAVED_F64")
            exact = [rational(Q(x)) for x in values]
            if len(shape) == 1:
                arrays[name] = exact
            else:
                rows, cols = shape
                arrays[name] = [[exact[i + j * rows] if header["fortran_order"]
                                 else exact[i * cols + j] for j in range(cols)]
                                for i in range(rows)]
            payloads[name] = payload
            COUNTS["arrays_decoded"] += 1
            COUNTS["words_decoded"] += count
            emit("saved_array", {"name": name, "shape": shape,
                 "fortran_order": header["fortran_order"], "elements": count,
                 "raw_npy": descriptor(data), "payload": descriptor(payload),
                 "negative_zero_words": sum(w == 0x8000000000000000 for w in words)})
    need(COUNTS["arrays_decoded"] == 19 and COUNTS["words_decoded"] == 3917,
         "FIXED_ARRAY_WORD_COUNTS")
    return arrays, payloads

def check_control(data):
    get = lambda path: json.loads(data[path])
    result = get("cloud_case/actual_once/RESULT.json")
    need(result["schema"] == "hepta.alter-public-ridge-gd256.result.v1"
         and result["status"] == "COMPLETED_AUTHOR_EXAMPLE_AND_FIXED_QUADRATIC_CONTROLS",
         "ORIGINAL_RESULT_STATUS")
    original_id = "wsp-bd719729-alter-public-ridge-gd256-v1"
    need(result["execution_id"] == original_id and result["author_example_executions"] == 1
         and result["author_groups"] == {"fam": True, "ge": True, "p1": True, "p2": True},
         "ORIGINAL_AUTHOR_CHECKS")
    need(result["saved_array_count"] == 19 and result["production_adoptions"] == 0
         and result["whole_model_training_steps"] == 0
         and result["HIA_native_calls"] == 0
         and result["full_REA_or_ALTER_agent_session_reproduced"] is False,
         "ORIGINAL_RESULT_SCOPE")
    need(result["source_and_listed_runtime_unchanged"] is True, "ORIGINAL_POSTCHECK")
    author = get("cloud_case/AUTHOR_SOURCE_MANIFEST.json")
    need(author["repository"] == "lzrbit/ALTER"
         and author["observed_tree"] == "770e482888011db216801645a3971f4627831254"
         and len(author["files"]) == 8, "AUTHOR_ORIGINAL_IDENTITY")
    for item in author["files"]:
        name = safe_relative(item["path"])
        raw = data["cloud_case/author_original/" + name]
        need(descriptor(raw) == {k: item[k] for k in ("bytes", "sha256")}
             and raw == data["source/author_original/" + name], "AUTHOR_DUAL_COPY")
    need(data["cloud_case/worker.py"] == data["source/worker.py"]
         and descriptor(data["cloud_case/worker.py"])["sha256"] ==
             "143ef9d4d235a6fb15ad3fa820372d03bbc789dca3542c86dc91b1792676096f",
         "ORIGINAL_WORKER_IDENTITY")
    artifact = get("cloud_case/actual_once/ARTIFACT_MANIFEST.json")
    need(artifact["self_and_terminal_excluded"] is True and len(artifact["files"]) == 6,
         "ACTUAL_MANIFEST_SCOPE")
    for item in artifact["files"]:
        need(descriptor(data["cloud_case/actual_once/" + safe_relative(item["path"])]) ==
             {k: item[k] for k in ("bytes", "sha256")}, "ACTUAL_MANIFEST_MEMBER")
    terminal = get("cloud_case/actual_once/TERMINAL.json")
    need(terminal["intended_exit_code"] == 0 and terminal["all_author_checks"] is True
         and terminal["gradient_updates_completed"] == 512, "WORKER_TERMINAL")
    need({k: terminal["result"][k] for k in ("bytes", "sha256")} ==
         descriptor(data["cloud_case/actual_once/RESULT.json"]), "WORKER_RESULT_BINDING")
    child = get("cloud_case/CHILD_EXTERNAL_TERMINAL.json")
    need(child["error"] is None and child["child"]["exit_code"] == 0
         and child["child"]["reaped"] is True and child["child"]["attempted"] is True
         and child["child"]["automatic_retry"] is False, "CHILD_EXTERNAL_EXIT")
    normal = get("normal_cli/RESULT.private.json")
    need(normal["normal_release_confirmed"] is True
         and normal["all_route_and_source_postchecks"] is True
         and normal["automatic_retry"] is False
         and normal["automatic_account_rotation"] is False, "NORMAL_ROUTE_RESULT")
    need(normal["counts"]["cli_popen_attempts"] == normal["counts"]["cli_popen_created"] ==
         normal["counts"]["cli_reaped"] == normal["counts"]["cli_terminal_observed"] == 4,
         "FOUR_ORIGINAL_CLI")
    for phase in ("plan", "execute", "inspect", "collect"):
        row = get("normal_cli/" + phase + ".RETURN.json")
        need(row["step"] == phase and row["exit_code"] == 0 and row["reaped"] is True
             and row["cleanup_completed"] is True, "ORIGINAL_CLI_RETURN")
        need(row["stdout"] == descriptor(data["normal_cli/" + phase + ".stdout"])
             and row["stderr"] == descriptor(data["normal_cli/" + phase + ".stderr"]),
             "ORIGINAL_CLI_LOG_BYTES")
    collect = get("normal_cli/collect.stdout")
    need(collect["ok"] is True, "NORMAL_COLLECT_OK")
    c = collect["result"]
    release, run = c["receipts"]["release"], c["receipts"]["run"]
    need(c["state"] == "COLLECTED" and run["state"] == "succeeded"
         and run["cloud_execution_stopped"] is True and run["submit_attempts"] == 1,
         "PROVIDER_SCIENCE_TERMINAL")
    need(release["phase"] == "released" and release["owned_runtime"] is True
         and release["owned_kernel"] is True and release["release_submit_attempts"] == 1
         and release["key"] == c["provision_key"]
         and c["effects"]["release"]["status"] == "confirmed", "NORMAL_OWNED_RELEASE")
    nterm = get("normal_cli/TERMINAL.json")
    need(nterm["all_four_cli_reaped"] is True and nterm["planned_process_exit_code"] == 0
         and nterm["result"] == descriptor(data["normal_cli/RESULT.private.json"]),
         "NORMAL_TERMINAL_BINDING")
    external = get("external/H_NORMAL_OBSERVATION.json")
    state = external["status"]
    need(state["state"] == "succeeded" and state["exit_code"] == 0
         and state["timed_out"] is False and state["output_complete"] is True
         and state["output_durable"] is True
         and state["terminal_publication_confirmed"] is True, "H_AUTHORITATIVE_STATUS")
    logs = data["cloud_case/actual_once/author.stdout.original.log"].decode()
    need("ALL CHECKS PASSED" in logs and "FAIL" not in logs
         and data["cloud_case/actual_once/author.stderr.original.log"] == b"",
         "ORIGINAL_AUTHOR_LOGS")
    emit("original_execution_scope", {
        "actual_H_job_id": state["job_id"], "external_status_is_whitelisted_projection": True,
        "child_exit_zero": True, "child_reaped": True, "four_CLI_exit_zero": True,
        "normal_owned_release": True, "author_groups_reported": result["author_groups"],
        "unreplayed_author_checks": ["RNG perturbation checks", "matrix rank",
              "gradient norm", "GE solves", "finite-difference slopes",
              "O4 eigenspace", "RegMean alternate solve"],
        "scope": "Synthetic saved operator outputs only; no VLA, checkpoint or holdout claim."})
    return result, normal, child, external

def dot(left, right):
    need(len(left) == len(right), "REFERENCE_DOT_DIMENSION")
    COUNTS["reference_dot_calls"] += 1
    COUNTS["reference_dot_products"] += len(left)
    total = Q()
    for a, b in zip(left, right):
        total = rational(total + rational(a * b))
    return total


def matmul(left, right):
    need(left and right and all(len(row) == len(right) for row in left)
         and all(len(row) == len(right[0]) for row in right), "REFERENCE_MATMUL_DIMENSION")
    COUNTS["reference_matmul_calls"] += 1
    columns = tuple(zip(*right))
    return [[dot(row, column) for column in columns] for row in left]


def subtract(left, right):
    need(len(left) == len(right) and all(len(a) == len(b) for a, b in zip(left, right)),
         "REFERENCE_SUBTRACT_DIMENSION")
    return [[rational(x - y) for x, y in zip(a, b)] for a, b in zip(left, right)]


def flat(matrix):
    return [x for row in matrix for x in row]


def quadratic(matrix, covariance):
    COUNTS["quadratic_evaluations"] += 1
    columns = tuple(zip(*covariance))
    total = Q()
    for row in matrix:
        product = [dot(row, column) for column in columns]
        total = rational(total + dot(product, row))
    return total


def matrix_close(left, right, label):
    need(len(left) == len(right), "MATRIX_COMPARE_ROWS")
    worst = Q()
    ok = True
    for a, b in zip(left, right):
        need(len(a) == len(b), "MATRIX_COMPARE_COLUMNS")
        for x, y in zip(a, b):
            difference = abs(x - y)
            worst = max(worst, difference)
            if difference > ABS_TOL + REL_TOL * max(abs(x), abs(y)):
                ok = False
    emit("saved_factor_composition", {"label": label,
         "largest_absolute_entry_difference": pack_q(worst), "pass": ok,
         "comparison": "Exact dyadic composition against saved rounded F64 values"})
    need(ok, "SAVED_FACTOR_COMPOSITION:" + label)


def squared_distance(left, right):
    delta = flat(subtract(left, right))
    return dot(delta, delta)


def norm_report_agrees(square, reported, label):
    r = reported_q(reported)
    need(r >= 0, "NONNEGATIVE_REPORTED_NORM")
    tol = ABS_TOL + REL_TOL * abs(r)
    lo, hi = max(Q(), r - tol), r + tol
    passed = lo * lo <= square <= hi * hi
    COUNTS["numeric_comparisons"] += 1
    emit("saved_distance_check", {"label": label, "exact_squared_distance": pack_q(square),
         "reported_distance": reported, "tolerance_on_distance": pack_q(tol),
         "squared_enclosure_pass": passed, "new_sqrt_calls": 0})
    need(passed, "SAVED_DISTANCE_MISMATCH:" + label)


def check_arrays(arrays, payloads, result):
    A, B, Cn, Cg = (arrays[k] for k in ("A", "B", "Cn", "Cg"))
    parent = arrays["dWs"]
    exact_parent = matmul(B, A)
    exact_direct = matmul(B, arrays["A1"])
    exact_A_final = matmul(B, arrays["fixed_B_A_final_parameter"])
    matrix_close(exact_parent, parent, "parent_B_times_A")
    matrix_close(exact_A_final, arrays["fixed_B_A_final_deltaW"], "fixed_B_final")
    need(payloads["dense_deltaW_final_parameter"] == payloads["dense_deltaW_final_deltaW"],
         "DENSE_PARAMETER_OUTPUT_EXACT_WORDS")
    mu = reported_q(result["fixed_objective"]["mu"])
    need(mu > 0 and result["fixed_objective"]["s"] == 1, "FIXED_POSITIVE_MU_S1")
    mu_recipe = sum(Cg[i][i] for i in range(24)) / 24000
    close_to(mu_recipe, result["fixed_objective"]["mu"], "mu_recipe")
    reports = {"initial": result["initial"], "direct": result["direct"],
        "fixed_B_A": result["gradient_controls"]["fixed_B_A"]["final"],
        "dense_deltaW": result["gradient_controls"]["dense_deltaW"]["final"]}
    matrices = {"initial": parent, "direct": exact_direct,
        "fixed_B_A": arrays["fixed_B_A_final_deltaW"],
        "dense_deltaW": arrays["dense_deltaW_final_deltaW"]}
    exact_metrics = {}
    for label, matrix in matrices.items():
        new = quadratic(subtract(matrix, parent), Cn)
        guard = quadratic(matrix, Cg)
        norm = dot(flat(matrix), flat(matrix))
        objective = rational(new + guard + rational(mu * norm))
        actual = {"new_fidelity_quadratic": new, "guard_energy_quadratic": guard,
                  "squared_frobenius": norm, "same_s1_regularized_objective": objective}
        comparisons = [close_to(value, reports[label][key], label + "." + key)
                       for key, value in actual.items()]
        COUNTS["endpoint_metric_sets"] += 1
        exact_metrics[label] = actual
        emit("endpoint_metrics", {"endpoint": label, "comparisons": comparisons})
    # Distances only consume saved matrices. No gradient or optimizer is called.
    dense_opt = arrays["dW_dense"]
    norm_report_agrees(squared_distance(exact_direct, dense_opt),
                       result["author_P1_dense_factor_gap"], "author_direct_dense_gap")
    for name in ("fixed_B_A", "dense_deltaW"):
        norm_report_agrees(squared_distance(matrices[name], dense_opt),
             result["gradient_controls"][name]["history"][-1]["distance_to_dense_closed_form"],
             name + ".final_distance")
    norm_report_agrees(squared_distance(parent, dense_opt),
             result["gradient_controls"]["fixed_B_A"]["history"][0]["distance_to_dense_closed_form"],
             "parent_distance")
    need(exact_metrics["direct"]["same_s1_regularized_objective"] <
         exact_metrics["dense_deltaW"]["same_s1_regularized_objective"] <
         exact_metrics["fixed_B_A"]["same_s1_regularized_objective"] <
         exact_metrics["initial"]["same_s1_regularized_objective"], "SAVED_ENDPOINT_ORDER")
    emit("saved_endpoint_order", {"order_low_to_high":
          ["direct", "dense_deltaW_256", "fixed_B_A_256", "parent"],
          "only_this_saved_synthetic_problem": True, "equal_compute_claimed": False})
    return exact_metrics

def check_histories(arrays, result):
    mu = reported_q(result["fixed_objective"]["mu"])
    all_histories = {}
    for name in ("fixed_B_A", "dense_deltaW"):
        control = result["gradient_controls"][name]
        need(control["completed_updates"] == control["update_gradient_evaluations"] == 256
             and control["backprop_engine_calls"] == 0
             and control["equal_flop_or_equal_wall_budget_claimed"] is False,
             "ORIGINAL_GRADIENT_CONTROL_SCOPE")
        rows = control["history"]
        need(len(rows) == 17 and [x["completed_updates"] for x in rows] == list(range(0, 257, 16)),
             "SAVED_HISTORY_CADENCE")
        metrics = ("new_fidelity_quadratic", "guard_energy_quadratic",
                   "squared_frobenius", "same_s1_regularized_objective",
                   "distance_to_dense_closed_form")
        trends = {key: {"strict_increases": 0, "strict_decreases": 0,
                        "equal_pairs": 0} for key in metrics}
        for i, row in enumerate(rows):
            values = {key: reported_q(row[key]) for key in metrics}
            need(all(x >= 0 for x in values.values()), "NONNEGATIVE_SAVED_HISTORY")
            check = close_to(values["new_fidelity_quadratic"] + values["guard_energy_quadratic"] +
                             mu * values["squared_frobenius"],
                             row["same_s1_regularized_objective"],
                             name + ".saved_metric_identity." + str(i))
            if i:
                previous = rows[i - 1]
                for key in metrics:
                    old, new = reported_q(previous[key]), values[key]
                    trends[key]["strict_increases" if new > old else
                                "strict_decreases" if new < old else "equal_pairs"] += 1
                for key in ("same_s1_regularized_objective", "distance_to_dense_closed_form"):
                    old, new = reported_q(previous[key]), values[key]
                    need(new <= old + ABS_TOL + REL_TOL * max(abs(old), abs(new)),
                         "SAVED_HISTORY_NONINCREASE:" + name + "." + key)
            COUNTS["historical_rows_checked"] += 1
        for key, value in control["final"].items():
            need(type(value) is type(rows[-1][key]) and value == rows[-1][key],
                 "FINAL_HISTORY_IDENTITY")
        for key, value in result["initial"].items():
            need(type(value) is type(rows[0][key]) and value == rows[0][key],
                 "INITIAL_HISTORY_IDENTITY")
        lm = reported_q(result["fixed_objective"]["lambda_max_M"])
        lb = reported_q(result["fixed_objective"]["lambda_max_BtB"])
        need(lm > 0 and lb > 0, "SAVED_POSITIVE_CURVATURE")
        eta = 1 / (2 * lm * (lb if name == "fixed_B_A" else Q(1)))
        close_to(eta, control["step_size"], name + ".saved_step_size_formula")
        all_histories[name] = {"rows": 17, "completed_update_stride": 16,
             "trends": trends, "unrecorded_intermediate_weights_reconstructed": False}
        emit("saved_gradient_history", {"name": name, **all_histories[name]})
    need(COUNTS["historical_rows_checked"] == 34, "HISTORY_ROWS_TOTAL")
    ss, new, guard, norms, regularized = (arrays[k] for k in ("ss", "Tn", "Tg", "N", "F"))
    need(all(ss[i] < ss[i + 1] for i in range(40)) and ss[0] > 0, "SAVED_POSITIVE_S_PATH")
    close_to(ss[0], 0.01, "saved_s_first")
    close_to(ss[-1], 100.0, "saved_s_last")
    for i in range(41):
        close_to(new[i] + mu * norms[i], float(regularized[i]), "P2.regularized_identity." + str(i))
    author_tolerance = Q(1e-12)
    guard_monotone = all(guard[i + 1] - guard[i] <= author_tolerance for i in range(40))
    regularized_monotone = all(regularized[i + 1] - regularized[i] >= -author_tolerance for i in range(40))
    emit("saved_author_P2_path", {"samples": 41, "guard_nonincreasing": guard_monotone,
         "regularized_fidelity_nondecreasing": regularized_monotone,
         "comparison_tolerance_original_binary64": 1e-12,
         "path_weights_and_finite_difference_slopes_recomputed": False})
    need(guard_monotone and regularized_monotone, "SAVED_AUTHOR_P2_MONOTONICITY")
    return all_histories


def output_cap():
    names = []
    total = 0
    for path in OUT.iterdir():
        s = path.lstat()
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1
             and s.st_size <= 4 << 20, "FINAL_REGULAR_OUTPUT")
        names.append(path.name); total += s.st_size
    need(len(names) <= 32 and total <= 8 << 20, "FINAL_OUTPUT_TREE_BOUND")
    return {"files": len(names), "bytes": total}


def fsync_dir(path):
    fd = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def main():
    global OWNED, RECORDS
    need(Path(__file__).resolve().parent == ROOT and sys.flags.isolated == 1
         and sys.flags.dont_write_bytecode == 1, "FIXED_ISOLATED_AUDIT_ENTRY")
    need(len(sys.argv) == 3 and sys.argv[1] == "--admission-sha256", "FIXED_AUDIT_ARGUMENTS")
    admission_raw = read_regular(ROOT / "ROOT_ADMISSION.json", 16384)
    need(descriptor(admission_raw)["sha256"] == sys.argv[2], "ROOT_ADMISSION_DIGEST")
    admission = json.loads(admission_raw)
    need(admission["schema"] == "hepta.alter.saved-arithmetic-admission.v1"
         and admission["execution_id"] == EXECUTION_ID
         and admission["saved_only_audit_admitted"] is True
         and admission["producer_execution_replay_admitted"] is False
         and admission["input_root"] == str(INPUT)
         and admission["output_root"] == str(OUT), "ROOT_SAVED_ONLY_ADMISSION")
    freeze_raw = read_regular(ROOT / "SOURCE_FREEZE.json", 32768)
    need(descriptor(freeze_raw)["sha256"] == admission["source_freeze_sha256"],
         "AUDIT_SOURCE_FREEZE")
    freeze = json.loads(freeze_raw)
    need(freeze["schema"] == "hepta.alter.saved-audit-source-freeze.v1"
         and freeze["bound_file_count"] == len(freeze["files"]) == 4, "AUDIT_FREEZE_SHAPE")
    frozen_raw = {}
    for entry in freeze["files"]:
        path = safe_relative(entry["path"])
        raw = read_regular(ROOT / path, 262144)
        need(descriptor(raw) == {k: entry[k] for k in ("bytes", "sha256")},
             "AUDIT_SOURCE_BINDING")
        frozen_raw[path] = raw
    need(set(frozen_raw) == {"audit_saved_once.py", "PROTOCOL.json", "INPUT_BINDINGS.json",
                            "basis/COMPLETE_SAVED_INDEX.json"}, "EXACT_AUDIT_CLOSURE")
    need(descriptor(frozen_raw["audit_saved_once.py"])["sha256"] ==
         admission["audit_source_sha256"], "SELF_SOURCE_IDENTITY")
    binding = json.loads(frozen_raw["INPUT_BINDINGS.json"])
    need(binding["index"] == {"bytes": INDEX_BYTES, "sha256": INDEX_SHA}
         and binding["input_root"] == str(INPUT), "SAVED_INPUT_BINDING")
    index_raw = read_regular(INPUT / "COMPLETE_SAVED_INDEX.json", 32768)
    need(descriptor(index_raw) == binding["index"] and
         index_raw == frozen_raw["basis/COMPLETE_SAVED_INDEX.json"], "ORIGINAL_INDEX_BYTES")
    need(not OUT.exists(), "NEW_AUDIT_NAMESPACE")
    OUT.mkdir(mode=0o700)
    OWNED = True
    write("INTENT.json", json_raw({"execution_id": EXECUTION_ID,
        "source_freeze_sha256": admission["source_freeze_sha256"],
        "root_admission": descriptor(admission_raw), "input_index": binding["index"],
        "scope": "Saved bytes and saved-array arithmetic only",
        "new_author_RNG_optimizer_gradient_forward_calls_planned": 0,
        "limits": {"alarm_exit_seconds": 30, "CPU_soft_hard_seconds": [20, 21],
                   "address_space_bytes": 512 << 20, "required_provider_seconds": 35}}))
    executable = Path(sys.executable).resolve()
    exe_raw = read_regular(executable, 32 << 20)
    write("RUNTIME.json", json_raw({"python": sys.version,
        "nominal_executable": sys.executable, "regular_executable": str(executable),
        "regular_executable_identity": descriptor(exe_raw), "affinity": sorted(os.sched_getaffinity(0)),
        "binding_scope": "Auditor source and actual interpreter only; not a complete OS closure",
        "third_party_array_or_scientific_modules_imported": False}))
    need(not any(k.split(".")[0] in {"numpy", "scipy", "torch", "wsp_cl"} for k in sys.modules),
         "NO_PRODUCER_OR_ARRAY_LIBRARY_IMPORT")
    sys.addaudithook(deny_effects)
    fd = os.open(str(OUT / "RECORDS.private.jsonl"),
                 os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as records:
        RECORDS = records
        index, data = custody(index_raw)
        result, normal, child, external = check_control(data)
        arrays, payloads = parse_arrays(data["cloud_case/actual_once/SYNTHETIC_ARRAYS.npz"])
        metrics = check_arrays(arrays, payloads, result)
        histories = check_histories(arrays, result)
        for entry in index["files"]:
            raw = read_regular(INPUT / entry["path"], 512 << 10)
            need(descriptor(raw) == {k: entry[k] for k in ("bytes", "sha256")},
                 "SAVED_INPUT_POSTCHECK")
        need(read_regular(INPUT / "COMPLETE_SAVED_INDEX.json", 32768) == index_raw,
             "SAVED_INDEX_POSTCHECK")
        need(inventory() == set(data), "SAVED_NAMESPACE_POSTCHECK")
        for entry in freeze["files"]:
            need(read_regular(ROOT / entry["path"], 262144) == frozen_raw[entry["path"]],
                 "AUDITOR_SOURCE_POSTCHECK")
        need(COUNTS["reference_matmul_calls"] == 3 and COUNTS["quadratic_evaluations"] == 8
             and COUNTS["endpoint_metric_sets"] == 4
             and COUNTS["reference_dot_calls"] == 4360
             and COUNTS["reference_dot_products"] == 84480
             and COUNTS["numeric_comparisons"] == 100, "FIXED_SAVED_ARITHMETIC_COUNTS")
        emit("successful_saved_audit", {"input_count": 80, "source_and_saved_inputs_unchanged": True,
            "counts": dict(COUNTS), "peak_explicit_rational_bits": PEAK_OBSERVED_BITS})
    RECORDS = None
    report = {"schema": "hepta.alter.saved-arithmetic-result.v1", "execution_id": EXECUTION_ID,
       "status": "COMPLETED_SAVED_ONLY_AUDIT", "review_pass": True,
       "input_index": binding["index"], "source_freeze_sha256": admission["source_freeze_sha256"],
       "original_result": descriptor(data["cloud_case/actual_once/RESULT.json"]),
       "counts_before_final_outputs": dict(COUNTS),
       "peak_explicit_rational_bits": PEAK_OBSERVED_BITS,
       "bit_peak_scope": "Explicit decoded, dot-product and reported rational values; not Fraction library internals",
       "independent_endpoint_objectives": {k: pack_q(v["same_s1_regularized_objective"])
                                          for k, v in metrics.items()},
       "reported_endpoint_objectives": {"initial": result["initial"]["same_s1_regularized_objective"],
          "direct": result["direct"]["same_s1_regularized_objective"],
          "dense_deltaW_256": result["gradient_controls"]["dense_deltaW"]["final"]["same_s1_regularized_objective"],
          "fixed_B_A_256": result["gradient_controls"]["fixed_B_A"]["final"]["same_s1_regularized_objective"]},
       "histories": histories, "original_author_groups": result["author_groups"],
       "original_claims_not_reexecuted": ["RNG draws", "20 perturbations", "gradient norm",
          "rank", "GE solves", "O4 eigenspace", "RegMean solve", "finite-difference slopes"],
       "original_science_cost_prefixes": {"worker_wall_from_start": result["wall_seconds_prefix"],
          "worker_CPU_from_process_origin": result["CPU_seconds_prefix"],
          "author_nested_wall": result["author_seconds"],
          "cloud_child_observer_wall": child["elapsed_seconds"],
          "normal_chain_wall_before_result_fsync": normal["elapsed_before_result_fsync"]},
       "cost_intervals_not_added": True, "audit_wall_prefix": time.monotonic() - START,
       "audit_CPU_from_process_origin": time.process_time(),
       "new_RNG_optimizer_gradient_model_HIA_calls": 0,
       "original_512_updates_not_replayed": True, "intermediate_weights_not_saved_or_reconstructed": True,
       "source_and_saved_input_postchecks": True, "not_atomic_against_hostile_concurrent_changes": True,
       "equal_compute_or_real_checkpoint_or_holdout_quality_claimed": False,
       "complete_original_source_runtime_binary_custody_claimed": False,
       "production_adoptions": 0, "external_exit_required": True}
    result_descriptor = write("RESULT.public.json", json_raw(report))
    members = []
    for path in sorted(OUT.iterdir()):
        if path.is_file():
            raw = read_regular(path, 4 << 20)
            members.append({"path": path.name, **descriptor(raw)})
    manifest = write("ARTIFACT_MANIFEST.json", json_raw({
        "files": members, "self_and_terminal_excluded": True}))
    write("TERMINAL.json", json_raw({"execution_id": EXECUTION_ID, "intended_exit_code": 0,
        "result": result_descriptor, "manifest": manifest,
        "wall_before_terminal_fsync": time.monotonic() - START,
        "CPU_from_process_origin": time.process_time(), "external_exit_required": True}))
    fsync_dir(OUT)
    cap = output_cap()
    need(time.monotonic() - START < 29 and time.process_time() < 19, "AUDIT_SUCCESS_BUDGET")
    print(json.dumps({"status": "COMPLETED_SAVED_ONLY_AUDIT", "result": result_descriptor,
                      "final_output": cap, "producer_replay_calls": 0}), flush=True)
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except BaseException as error:
        failure = {"execution_id": EXECUTION_ID, "error_type": type(error).__name__,
                   "message": str(error)[:2048], "counts": dict(COUNTS),
                   "existing_prefix_preserved": True, "automatic_retry": False,
                   "wall_prefix": time.monotonic() - START, "external_exit_required": True}
        if OWNED:
            try:
                write("FAILURE.json", json_raw(failure)); fsync_dir(OUT)
            except BaseException:
                pass
        print(json.dumps(failure, allow_nan=False), file=sys.stderr, flush=True)
        code = 1
    raise SystemExit(code)
