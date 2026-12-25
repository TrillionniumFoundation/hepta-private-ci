"""One exact saved-word preflight; no model, rounding proposal or solver."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

ROOT = Path(__file__).resolve().parent
HELPERS = Path("/workspace/scratch/601614ff46a5/neuron_full_tap_execution_v82")
KEY = "wsp601614-r3-196-word-preflight-20261220-v84"
LIMITS = {"cooperative_cpu_seconds": 3, "cpu_soft_seconds": 4,
          "cpu_hard_seconds": 5, "address_space_bytes": 128 << 20,
          "file_size_bytes": 2 << 20, "alarm_seconds": 8,
          "outer_timeout_seconds": 10, "outer_kill_after_seconds": 1,
          "row_bytes": 32768, "rows_bytes": 2 << 20,
          "control_bytes": 1 << 20, "fraction_bits": 8192}
OUTPUT_NAMES = ("INTENT.json", "RUNTIME_START.json", "WORD_ROWS.jsonl",
                "INDEX.json", "RESULT.json", "TERMINAL.json")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path, cap):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and 0 <= a.st_size <= cap, "bounded ordinary file")
        parts, left = [], a.st_size
        while left:
            b = os.read(fd, min(65536, left))
            need(bool(b), "complete input read")
            parts.append(b); left -= len(b)
        need(not os.read(fd, 1), "input did not grow")
        b = os.fstat(fd)
        need((a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) ==
             (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns), "stable input")
        return b"".join(parts)
    finally:
        os.close(fd)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check(item, cap):
    raw = read(item["path"], cap)
    need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "pinned bytes")
    return raw


def closed_audit(read_paths, write_paths):
    reads, writes = frozenset(read_paths), frozenset(write_paths)
    blocked = {"import", "compile", "exec", "os.fork", "os.forkpty", "os.exec",
               "os.posix_spawn", "os.system", "os.remove", "os.rmdir", "os.rename",
               "os.link", "os.symlink", "os.chmod", "os.chown", "os.truncate",
               "os.chdir", "os.mkdir", "os.listdir", "os.scandir", "os.putenv",
               "os.unsetenv", "os.kill", "os.killpg", "resource.setrlimit",
               "sys.settrace", "sys.setprofile", "sys.addaudithook"}
    def hook(event, args):
        if event == "open":
            path, mode, flags = args
            need(type(path) is str and os.path.isabs(path), "absolute file identity")
            path = os.path.normpath(path)
            writing = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            need(path in (writes if writing else reads), "closed preflight file access")
        elif event in blocked or event.startswith(("socket.", "subprocess.", "ctypes.")):
            raise PermissionError("preflight audit denied " + event)
    sys.addaudithook(hook)


def process_identity():
    fd = os.open("/proc/self/stat", os.O_RDONLY)
    try:
        raw = os.read(fd, 8192)
        need(len(raw) < 8192 and not os.read(fd, 1), "bounded process identity")
    finally:
        os.close(fd)
    return {"pid": os.getpid(), "proc_start_ticks": raw.decode().rsplit(")", 1)[1].split()[19]}


def boundary(signum, frame):
    raise TimeoutError("fixed preflight process resource boundary")


def bits(text, width):
    need(type(text) is str and len(text) == width // 4 and
         all(c in "0123456789abcdef" for c in text), "canonical hexadecimal word")
    return int(text, 16)


def rational(word):
    """IEEE binary64 bits -> exact rational, using integers only."""
    need(type(word) is int and 0 <= word < 1 << 64, "binary64 word")
    sign, exponent, fraction = word >> 63, (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(exponent != 2047, "finite saved binary64")
    n, e = (fraction, -1074) if exponent == 0 else (
        (1 << 52) + fraction, exponent - 1023 - 52)
    if sign:
        n = -n
    return Fraction(n << e, 1) if e >= 0 else Fraction(n, 1 << -e)


def lift32(word):
    """Exact integer bit lift, including the sign of zero."""
    need(type(word) is int and 0 <= word < 1 << 32, "binary32 word")
    sign, exponent, fraction = word >> 31, (word >> 23) & 255, word & ((1 << 23) - 1)
    need(exponent != 255, "finite saved binary32 endpoint")
    if exponent:
        return (sign << 63) | ((exponent - 127 + 1023) << 52) | (fraction << 29)
    if fraction == 0:
        return sign << 63
    k = fraction.bit_length() - 1
    return (sign << 63) | ((k - 149 + 1023) << 52) | ((fraction - (1 << k)) << (52 - k))


def exact32(word):
    """Return an exact representation witness or None. Never round a value."""
    sign, exponent, fraction = word >> 63, (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(exponent != 2047, "finite Q word")
    n, e = (fraction, -1074) if exponent == 0 else (
        (1 << 52) + fraction, exponent - 1023 - 52)
    if n == 0:
        result = sign << 31
    else:
        k = n.bit_length() - 1 + e
        if k > 127 or k < -149:
            return None
        quantum = k - 23 if k >= -126 else -149
        shift = e - quantum
        if shift < 0 and n % (1 << -shift):
            return None
        m = n << shift if shift >= 0 else n >> -shift
        if k >= -126:
            need(1 << 23 <= m < 1 << 24, "normal exact F32 significand")
            result = (sign << 31) | ((k + 127) << 23) | (m - (1 << 23))
        else:
            need(0 < m < 1 << 23, "subnormal exact F32 significand")
            result = (sign << 31) | m
    need(lift32(result) == word, "original F64 word preserved by exact representation")
    return result


def bounded_fraction(value):
    need(max(value.numerator.bit_length(), value.denominator.bit_length()) <=
         LIMITS["fraction_bits"], "bounded exact integer representation")
    return value


def saved_fraction(text):
    need(type(text) is str and len(text) <= 2500 and
         all(c in "0123456789/-" for c in text), "bounded saved rational text")
    return bounded_fraction(Fraction(text))


def main():
    started_cpu, started_wall = time.process_time(), time.monotonic()
    signal.signal(signal.SIGXCPU, boundary); signal.signal(signal.SIGALRM, boundary)
    resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_soft_seconds"], LIMITS["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"], LIMITS["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["file_size_bytes"], LIMITS["file_size_bytes"]))
    signal.alarm(LIMITS["alarm_seconds"])
    need(len(sys.argv) == 2 and sys.argv[1] == str(ROOT / "REQUEST_FROZEN.json"), "fixed request argv")
    request_raw = read(sys.argv[1], 65536); request = json.loads(request_raw)
    need(request["key"] == KEY and request["limits"] == LIMITS, "fixed request identity and limits")
    need(request["output_root"] == str(ROOT / "actual") and request["output_names"] == list(OUTPUT_NAMES),
         "fixed exclusive outputs")
    need(request["input_roles"] == ["parameters", "directed_domain", "directed_domain_result",
                                   "non_Q_identity", "common_report", "original_LP_result"],
         "fixed six saved input roles")
    for item in request["sources"] + request["provenance"]:
        check(item, 65536)
    check(request["interpreter"], 16 << 20)
    need(str(Path(sys.executable).resolve()) == request["interpreter"]["path"] and
         sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
         "isolated pinned interpreter")
    profile_raw = check(request["inherited_runtime_profile"], 65536)
    profile = json.loads(profile_raw)
    cache = ROOT / "absent_bytecode_cache_v84"
    need(not cache.exists(), "private cache prefix absent")
    sys.pycache_prefix = str(cache)
    sys.path.insert(0, str(HELPERS))
    global Fraction
    Fraction = importlib.import_module("fractions").Fraction
    out = importlib.import_module("output_sink")
    runtime = importlib.import_module("runtime_inventory")
    need(str(Path(out.__file__).resolve()) == str(HELPERS / "output_sink.py") and
         str(Path(runtime.__file__).resolve()) == str(HELPERS / "runtime_inventory.py"),
         "actual helper source paths")
    need("numpy" not in sys.modules and not any(n.startswith(("scipy", "torch")) for n in sys.modules),
         "no numerical/model backend")
    actual = ROOT / "actual"
    os.mkdir(actual, 0o700)  # Existence rejects a repeated invocation, without overwrite.
    identity = process_identity()
    write_paths = {str(actual / name) for name in OUTPUT_NAMES}
    input_paths = {v["path"] for v in request["inputs"].values()}
    read_paths = write_paths | input_paths | {sys.argv[1], "/proc/self/stat", "/proc/self/maps",
        request["inherited_runtime_profile"]["path"]} | {x["path"] for x in
        request["sources"] + request["provenance"] + profile["files"]}
    closed_audit(read_paths, write_paths)
    def emit(name, value):
        return out.write_raw(str(actual / name), out.encoded(value), LIMITS["control_bytes"])
    counts = {"difference_square_terms": 0, "squared_distance_additions": 0,
              "F64_saved_word_decodes": 0, "Q_F32_representation_checks": 0,
              "exact_F32_witness_lifts": 0, "domain_F32_endpoint_lifts": 0,
              "Q_directed_domain_checks": 0, "Q_bound_comparisons": 0,
              "P196_domain_identity_checks": 0, "saved_parent_rational_decodes": 0,
              "completed_row_writes": 0, "budget_checks": 0}
    no_calls = {k: 0 for k in ("model_calls", "NumPy_calls", "solver_calls", "training_calls",
                 "coefficient_selection_calls", "candidate_writes", "rounding_proposal_calls",
                 "box_endpoint_reconstruction_calls", "new_metadata_runs")}
    row_fd, row_bytes, row_hash = None, 0, hashlib.sha256()
    error, summary, before, after = None, None, None, None
    completed = False
    def budget():
        counts["budget_checks"] += 1
        need(time.process_time() - started_cpu <= LIMITS["cooperative_cpu_seconds"], "cooperative CPU boundary")
    def decode(word):
        counts["F64_saved_word_decodes"] += 1
        return rational(word)
    emit("INTENT.json", {"schema": "q147-r3-word-preflight-intent-v84", "key": KEY,
         "request": pin(request_raw), "process": identity, "limits": LIMITS,
         "no_auto_retry": True, "all_three_verdicts_retained": True})
    try:
        before = runtime.verify(profile, [ROOT, HELPERS]); budget()
        emit("RUNTIME_START.json", {"inherited_profile": request["inherited_runtime_profile"],
             "actual": before, "new_metadata_run": False, "process": identity})
        raw = {k: check(request["inputs"][k], 128 << 10) for k in request["input_roles"]}
        params = raw["parameters"]
        need(len(params) == 5488, "686 saved F64 words")
        common = json.loads(raw["common_report"])
        nonq = json.loads(raw["non_Q_identity"])
        old_result = json.loads(raw["original_LP_result"])
        need(pin(params[:1176]) == {k: common["q0"][k] for k in ("bytes", "sha256")}, "original R3 Q147 bytes")
        need(pin(params[3528:3920]) == nonq["fixed_B49_original_F64"] and
             nonq["all_non_Q_fields_equal"] is True and nonq["before_any_solver"] is True,
             "retained non-Q and B49 identity")
        need(old_result["scientific_completed"] is True and
             old_result["counts"]["original_R3_head_word_checks"] == 196 and
             old_result["counts"]["pre_solver_B49_word_equalities"] == 49 and
             old_result["actual_original_Actor_BLAS_bridge_qualified"] is False,
             "inherited actual identity with explicit open Actor bridge")
        domain_result = json.loads(raw["directed_domain_result"])
        domain_part = domain_result["rows"]["parts"][0]
        need(len(domain_result["rows"]["parts"]) == 1 and domain_result["rows"]["rows"] == 147 and
             pin(raw["directed_domain"]) == {k: domain_part[k] for k in ("bytes", "sha256")} and
             domain_result["COMMON_reserve_bounds_used"] is False, "original directed box, not COMMON reserve box")
        lines = raw["directed_domain"].splitlines()
        need(len(lines) == 147 and all(0 < len(v) <= 8192 for v in lines), "147 bounded domain records")
        domain = [json.loads(v) for v in lines]
        original = params[:1176] + params[3528:3920]
        parent = params[3920:5488]
        need(len(original) == len(parent) == 1568, "R3 and P196 distinct fixed roles")
        total = Fraction(0)
        failed32, outside, witnesses = [], [], 0
        row_fd = os.open(str(actual / "WORD_ROWS.jsonl"), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        for j in range(196):
            budget()
            qw = int.from_bytes(original[8*j:8*j+8], "little")
            pw = int.from_bytes(parent[8*j:8*j+8], "little")
            q, p = decode(qw), decode(pw)
            difference = bounded_fraction(q - p)
            term = bounded_fraction(difference * difference)
            total = bounded_fraction(total + term)
            counts["difference_square_terms"] += 1; counts["squared_distance_additions"] += 1
            record = {"index": j, "role": "Q" if j < 147 else "B",
                      "R3_F64_word": format(qw, "016x"), "P196_F64_word": format(pw, "016x"),
                      "difference_squared_exact": str(term)}
            if j < 147:
                witness = exact32(qw); counts["Q_F32_representation_checks"] += 1
                if witness is None:
                    failed32.append(j)
                else:
                    witnesses += 1; counts["exact_F32_witness_lifts"] += 1
                d = domain[j]
                need(d["coordinate"] == j and d["COMMON_reserve_bounds_used_for_proposal"] is False,
                     "original domain coordinate and origin")
                lw, uw = bits(d["lower_F64_word"], 64), bits(d["upper_F64_word"], 64)
                need(lift32(bits(d["lower_F32_word"], 32)) == lw and
                     lift32(bits(d["upper_F32_word"], 32)) == uw, "saved exact inward endpoint words")
                counts["domain_F32_endpoint_lifts"] += 2
                lo, hi = decode(lw), decode(uw)
                need(lo <= hi, "ordered saved directed domain")
                need(saved_fraction(d["parent_exact"]) == p, "P196 origin of the original directed box")
                counts["saved_parent_rational_decodes"] += 1
                counts["P196_domain_identity_checks"] += 1
                lower_ok, upper_ok = lo <= q, q <= hi
                inside = lower_ok and upper_ok
                counts["Q_bound_comparisons"] += 2; counts["Q_directed_domain_checks"] += 1
                if not inside:
                    outside.append(j)
                record.update({"exact_F32_representable": witness is not None,
                    "F32_exact_representation_witness": None if witness is None else format(witness, "08x"),
                    "lower_F64_word": d["lower_F64_word"], "upper_F64_word": d["upper_F64_word"],
                    "lower_bound_passed": lower_ok, "upper_bound_passed": upper_ok,
                    "inside_original_directed_box": inside})
            encoded = out.encoded(record)
            need(len(encoded) <= LIMITS["row_bytes"] and row_bytes + len(encoded) <= LIMITS["rows_bytes"],
                 "bounded fixed rows output")
            offset = 0
            while offset < len(encoded):
                written = os.write(row_fd, encoded[offset:]); need(written > 0, "complete row write")
                offset += written
            row_hash.update(encoded); row_bytes += len(encoded)
            counts["completed_row_writes"] += 1
        remaining = bounded_fraction(Fraction(16) - total)
        need(counts["difference_square_terms"] == 196 and counts["Q_F32_representation_checks"] == 147
             and counts["Q_directed_domain_checks"] == 147 and counts["F64_saved_word_decodes"] == 686,
             "fixed finite operations completed")
        summary = {"R3_P196_squared_distance_exact": str(total), "remaining_of_16_exact": str(remaining),
                   "original_196_head_radius_passed": total <= 16,
                   "strictly_positive_remaining_budget": remaining > 0,
                   "all_147_Q_exact_F32_representable": not failed32,
                   "exact_F32_representable_Q_count": witnesses, "nonrepresentable_Q_indices": failed32,
                   "all_147_Q_in_original_directed_box": not outside, "out_of_box_Q_indices": outside,
                   "F_keep_storage_and_Q_box_prerequisites_for_F_round_passed": not failed32 and not outside,
                   "new_sidecar_budget_approved": False, "new_sidecar_radius_or_box_selected": False,
                   "parent_modified": False, "full_family_subset_proved": False,
                   "Actor_return_bits_or_policy_feasibility_qualified": False}
        budget()
        after = runtime.verify(profile, [ROOT, HELPERS]); budget()
        need(process_identity() == identity, "same child through actual completion")
        completed = True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:1000]}
    finally:
        if row_fd is not None:
            os.fsync(row_fd); os.close(row_fd)
        row_pin = None
        if row_fd is not None:
            row_raw = read(actual / "WORD_ROWS.jsonl", LIMITS["rows_bytes"])
            row_pin = pin(row_raw)
            if row_pin != {"bytes": row_bytes, "sha256": row_hash.hexdigest()}:
                completed = False
                error = {"type": "RowReadbackMismatch", "message": "complete-write prefix differs from actual file; actual retained"}
        emit("INDEX.json", {"complete": completed, "rows": counts["completed_row_writes"],
             "WORD_ROWS": row_pin, "prefix_preserved": True,
             "durability": "unbuffered row writes; fsync at normal or handled-exception finalization only"})
        result = {"schema": "q147-r3-word-preflight-result-v84", "key": KEY, "request": pin(request_raw),
                  "scientific_completed": completed, "three_verdicts": summary, "counts": counts,
                  "zero_calls": no_calls, "error": error, "process": identity,
                  "runtime_before_verified": before is not None, "runtime_after_verified": after is not None,
                  "inherited_runtime_profile": request["inherited_runtime_profile"],
                  "cost": {"cpu_seconds_from_main": time.process_time() - started_cpu,
                           "wall_seconds_from_main": time.monotonic() - started_wall,
                           "max_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
                  "all_negative_logical_outcomes_are_completed_results": True,
                  "hard_termination_may_leave_only_unindexed_prefix": True}
        result_pin = emit("RESULT.json", result)
        emit("TERMINAL.json", {"scientific_completed": completed, "result": result_pin,
             "process": identity, "exit_code": 0 if completed else 2, "no_auto_retry": True})
    print(json.dumps({"key": KEY, "scientific_completed": completed, "result": result_pin}, sort_keys=True))
    return 0 if completed else 2


if __name__ == "__main__":
    raise SystemExit(main())
