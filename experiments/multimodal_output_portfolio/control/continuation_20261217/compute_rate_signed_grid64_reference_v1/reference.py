#!/usr/bin/python3.12
"""Fixed integer grid reference; no model/network/subprocess; root alone executes."""
import datetime, hashlib, json, time
import math, random
import os, resource, stat, sys, traceback
from pathlib import Path

BASE = Path("/home/qian-qi/HeptaRuntimeTasks")
OUT = BASE / "ndu-compute-rate-signed-grid64-20261218-v1"
SCRIPT = BASE / "ndu-compute-rate-signed-grid64-20261218-v1.py"
N, P, SCALE, REF_P = 64, 24, 1 << 30, 96
REF_SCALE, RATIO = 64 << REF_P, 1 << (REF_P - P)
CAP, RESERVE, START = 2 << 20, 128 << 10, time.monotonic()
FILES, TOTAL, CREATED = {}, 0, False
REPORT = {"schema": "hepta.compute-rate-signed-grid64.reference.v1", "passed": False,
          "cases": [], "active": None, "enumerated_total": 0, "checks": 0,
          "rng_calls": 0, "error": None, "natural_model_or_hia_accepted": False}

class DomainError(ValueError):
    pass

def need(condition, message):
    REPORT["checks"] += 1
    if not condition:
        raise RuntimeError(message)

def checkpoint():
    if time.monotonic() - START >= 45:
        raise TimeoutError("45-second cooperative deadline")

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def version(st):
    return ":".join(str(x) for x in (st.st_dev, st.st_ino, st.st_size,
                                    st.st_mtime_ns, st.st_ctime_ns))

def put(name, value, append=False, final=False):
    global TOTAL
    data = encode(value)
    need("/" not in name and name not in ("", ".", ".."), "output name")
    need(TOTAL + len(data) <= CAP - (0 if final else RESERVE), "aggregate bytes")
    need((name in FILES) == append, "create-only output/known append")
    need(len(FILES) + int(not append) <= 32, "output count")
    flags = os.O_WRONLY | os.O_NOFOLLOW | (os.O_APPEND if append else os.O_CREAT | os.O_EXCL)
    fd = os.open(OUT / name, flags, 0o600)
    before = os.fstat(fd)
    try:
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular output")
        if append:
            need((before.st_dev, before.st_ino, before.st_size) == FILES[name], "append identity")
        pos = 0
        while pos < len(data):
            wrote = os.write(fd, data[pos:])
            need(wrote > 0, "zero write")
            pos += wrote
        os.fsync(fd)
    finally:
        after = os.fstat(fd)
        TOTAL += after.st_size - before.st_size
        FILES[name] = (after.st_dev, after.st_ino, after.st_size)
        os.close(fd)

def domain(h, d):
    for label, values, low, high in (("h", h, -1024, 1024), ("d", d, -1024, 1024)):
        if type(values) is not list or len(values) != 4:
            raise DomainError(label + "_shape")
        if any(type(x) is not int for x in values):
            raise DomainError(label + "_integer")
        if any(x < low or x > high for x in values):
            raise DomainError(label + "_range")

def root24(k):
    need(type(k) is int and 0 <= k <= 64, "root domain")
    n, lo, hi, rounds, biggest = k << 48, 0, 1 << 28, 0, 0
    while hi - lo > 1:
        need(rounds < 28, "binary search iterations")
        mid = (lo + hi) // 2
        square = mid * mid
        need(square < 1 << 56, "binary search product")
        biggest = max(biggest, square)
        if square <= n:
            lo = mid
        else:
            hi = mid
        rounds += 1
    need(lo * lo <= n < (lo + 1) * (lo + 1), "root postcondition")
    return {"k": k, "n_decimal": str(n), "lo": lo,
            "hi": lo + int(lo * lo != n), "rounds": rounds,
            "largest_mid_square_decimal": str(biggest)}

def component_interval(h, d, k, roots):
    base = h * k * (1 << 24)
    a, b = 8 * d * roots[k]["lo"], 8 * d * roots[k]["hi"]
    return base + min(a, b), base + max(a, b)

def allocation_interval(h, d, counts, roots):
    terms = [component_interval(h[i], d[i], counts[i], roots) for i in range(4)]
    return sum(t[0] for t in terms), sum(t[1] for t in terms)

def positive_prefixes(h, d, positive, roots):
    counts, gap = [0] * 4, 0
    rows = [{"s": 0, "counts": counts.copy(), "L": 0, "U": 0, "Gamma": 0,
             "selected": None, "delta": 0, "frontier_L": [], "frontier_U": []}]
    if REPORT["active"] is not None: REPORT["active"]["candidate_prefix"] = rows
    for step in range(64):
        checkpoint()
        lower = [(h[i] << 24) + 8 * d[i] * (roots[counts[i] + 1]["lo"] - roots[counts[i]]["hi"])
                 for i in positive]
        upper = [(h[i] << 24) + 8 * d[i] * (roots[counts[i] + 1]["hi"] - roots[counts[i]]["lo"])
                 for i in positive]
        chosen_pos = max(range(len(positive)), key=lambda j: (lower[j], -positive[j]))
        chosen = positive[chosen_pos]
        delta = max([0] + [upper[j] - lower[chosen_pos] for j in range(len(positive)) if j != chosen_pos])
        need(all(l <= u for l, u in zip(lower, upper)), "positive frontier interval")
        need(0 <= delta <= 1 << 14, "positive marginal gap")
        counts[chosen] += 1
        gap += delta
        lo, hi = allocation_interval(h, d, counts, roots)
        need(sum(counts) == step + 1 and 0 <= gap <= (step + 1) * (1 << 14), "prefix budget")
        need(0 <= hi - lo <= 1 << 15 and all(-(1 << 63) <= x < 1 << 63
             for x in lower + upper + [lo, hi, gap]), "prefix int64")
        rows.append({"s": step + 1, "counts": counts.copy(), "L": lo, "U": hi, "Gamma": gap,
                     "selected": chosen, "delta": delta, "frontier_L": lower, "frontier_U": upper})
    return rows

def solve(h, d, roots):
    domain(h, d)
    positive = [i for i in range(4) if d[i] > 0]
    nonpositive = [i for i in range(4) if d[i] <= 0]
    prefixes = positive_prefixes(h, d, positive, roots) if positive else []
    options = []
    if positive:
        last = prefixes[64]
        options.append({"j": -1, "k": 0, "prefix": 64, "L": last["L"], "U": last["U"] + last["Gamma"]})
        for j in nonpositive:
            for k in range(65):
                p = prefixes[64 - k]
                lo, hi = component_interval(h[j], d[j], k, roots)
                options.append({"j": j, "k": k, "prefix": 64 - k,
                                "L": p["L"] + lo, "U": p["U"] + p["Gamma"] + hi})
    else:
        for j in range(4):
            lo, hi = component_interval(h[j], d[j], 64, roots)
            options.append({"j": j, "k": 64, "prefix": 0, "L": lo, "U": hi})
    chosen_index = max(range(len(options)), key=lambda i: (options[i]["L"], -i))
    choice = options[chosen_index]
    counts = prefixes[choice["prefix"]]["counts"].copy() if positive else [0] * 4
    if choice["j"] >= 0:
        counts[choice["j"]] = choice["k"]
    lo, hi = allocation_interval(h, d, counts, roots)
    global_upper = max(row["U"] for row in options)
    gap = global_upper - lo
    need(len(options) <= 196 and len(prefixes) in (0, 65), "candidate enumeration size")
    need(sum(counts) == 64 and all(type(k) is int and 0 <= k <= 64 for k in counts), "selected feasible")
    need(sum(counts[j] > 0 for j in nonpositive) <= 1, "nonpositive support")
    need(lo == choice["L"] and lo <= hi <= global_upper, "candidate interval identity")
    need(0 <= gap <= (1 << 20) + (1 << 15), "global grid interval bound")
    need(all(-(1 << 63) <= row[key] < 1 << 63 for row in options for key in ("L", "U")), "candidate int64")
    result = {"h": h, "d": d, "positive": positive, "nonpositive": nonpositive,
              "counts": counts, "gap_scaled": gap, "scale_decimal": str(SCALE),
              "value_lower_decimal": str(lo), "value_upper_decimal": str(hi),
              "global_grid_upper_decimal": str(global_upper),
              "choice_index": chosen_index, "prefixes": prefixes, "options": options,
              "packed_word_not_used": True}
    need(len(encode(result)) <= 60 << 10, "bounded candidate publication")
    return result

def wrong_direct_greedy(h, d, roots):
    counts, trace = [0] * 4, []
    for step in range(64):
        lower = []
        for i in range(4):
            old = component_interval(h[i], d[i], counts[i], roots)
            nxt = component_interval(h[i], d[i], counts[i] + 1, roots)
            lower.append(nxt[0] - old[1])
        chosen = max(range(4), key=lambda i: (lower[i], -i))
        counts[chosen] += 1
        trace.append({"step": step + 1, "lower": lower, "chosen": chosen, "counts": counts.copy()})
    lo, hi = allocation_interval(h, d, counts, roots)
    return {"counts": counts, "lower": lo, "upper": hi, "trace": trace}

def reference_roots(candidate):
    pairs, records = [], []
    for k in range(65):
        n = k << 192
        lo = math.isqrt(n)
        hi = lo + int(lo * lo != n)
        need(lo * lo <= n < (lo + 1) * (lo + 1), "reference isqrt")
        need(candidate[k]["lo"] == lo // RATIO
             and candidate[k]["hi"] == (hi + RATIO - 1) // RATIO, "independent candidate root")
        pairs.append((lo, hi))
        records.append({"k": k, "n_decimal": str(n), "lo_decimal": str(lo), "hi_decimal": str(hi)})
    put("roots.json", {"candidate_p": 24, "candidate": candidate, "reference_p": 96,
                       "reference": records, "reference_scale_decimal": str(REF_SCALE)})
    return pairs

def oracle(h, d, counts, roots):
    lows = [[h[i] * k * (1 << 96) + 8 * d[i] * roots[k][0 if d[i] >= 0 else 1]
             for k in range(65)] for i in range(4)]
    highs = [[h[i] * k * (1 << 96) + 8 * d[i] * roots[k][1 if d[i] >= 0 else 0]
              for k in range(65)] for i in range(4)]
    best_lo, best_hi, arg_lo, arg_hi, count = None, None, None, None, 0
    digest = hashlib.sha256()
    for a in range(65):
        for b in range(65 - a):
            for c in range(65 - a - b):
                k = [a, b, c, 64 - a - b - c]
                lo = sum(lows[i][k[i]] for i in range(4))
                hi = sum(highs[i][k[i]] for i in range(4))
                digest.update(bytes(k) + lo.to_bytes(16, "big", signed=True) + hi.to_bytes(16, "big", signed=True))
                if best_lo is None or lo > best_lo:
                    best_lo, arg_lo = lo, k
                if best_hi is None or hi > best_hi:
                    best_hi, arg_hi = hi, k
                count += 1
                REPORT["enumerated_total"] += 1
                REPORT["active"]["oracle_enumerated"] = count
                if count % 256 == 0:
                    REPORT["active"]["last_grid"] = k
                    REPORT["active"]["enumeration_prefix_sha256"] = digest.hexdigest()
                    checkpoint()
    need(count == 47905, "complete grid enumeration")
    selected_lo = sum(lows[i][counts[i]] for i in range(4))
    selected_hi = sum(highs[i][counts[i]] for i in range(4))
    return {"enumerated": count, "enumeration_sha256": digest.hexdigest(),
            "encoding": "lexicographic counts:4 bytes; lower/upper:signed big-endian 16 bytes each",
            "max_lower_decimal": str(best_lo), "max_upper_decimal": str(best_hi),
            "argmax_lower": arg_lo, "argmax_upper": arg_hi,
            "selected_lower_decimal": str(selected_lo), "selected_upper_decimal": str(selected_hi),
            "strict_gap_numerator_decimal": str(best_hi - selected_lo),
            "denominator_decimal": str(REF_SCALE)}

def cases():
    rows = [
        ("negative_greedy_counterexample", [0, -2, -1024, -1024], [-1, 0, 0, 0], [64, 0, 0, 0]),
        ("all_negative", [-2, 3, 0, 1], [-1, -2, -8, -1], [0, 64, 0, 0]),
        ("all_zero_ties", [0]*4, [0]*4, [64, 0, 0, 0]),
        ("all_positive_symmetric", [0]*4, [1]*4, [16]*4),
        ("one_positive", [0, 10, -1024, -1024], [1, -4, 0, 0], None),
        ("mixed_sign", [-2, 0, 10, -5], [1, 3, -4, 0], None),
        ("signed_boundary", [1024, -1024, 1024, -1024], [-1024, 1024, 512, -1024], None),
        ("zero_dominant", [0, 100, -5, -5], [1, 0, -3, -7], [0, 64, 0, 0])]
    for seed in range(62001, 62009):
        rng = random.Random(seed)
        rows.append(("seed_" + str(seed), [rng.randrange(-8, 9) for _ in range(4)],
                     [rng.randrange(-8, 9) for _ in range(4)], None))
        REPORT["rng_calls"] += 8
    REPORT["prng"] = {"seeds": list(range(62001, 62009)), "calls": 64,
                      "engine": "stdlib random.Random/CPython MT19937", "iid_claim": False}
    return rows

def rejections(roots):
    bad = [("h_none", None, [0]*4, "h_shape"), ("d_none", [0]*4, None, "d_shape"),
           ("h_short", [0]*3, [0]*4, "h_shape"), ("d_long", [0]*4, [0]*5, "d_shape"),
           ("h_bool", [True, 0, 0, 0], [0]*4, "h_integer"),
           ("d_bool", [0]*4, [False, 0, 0, 0], "d_integer"),
           ("h_float", [0.0, 0, 0, 0], [0]*4, "h_integer"),
           ("d_string", [0]*4, ["1", 0, 0, 0], "d_integer"),
           ("h_low", [-1025, 0, 0, 0], [0]*4, "h_range"),
           ("h_high", [1025, 0, 0, 0], [0]*4, "h_range"),
           ("d_low", [0]*4, [-1025, 0, 0, 0], "d_range"),
           ("d_high", [0]*4, [1025, 0, 0, 0], "d_range")]
    for label, h, d, expected in bad:
        try:
            solve(h, d, roots)
        except DomainError as exc:
            put("rejections.jsonl", {"case": label, "h": h, "d": d, "error": str(exc)},
                append="rejections.jsonl" in FILES)
            need(str(exc) == expected, "exact rejection reason: " + label)
        else:
            raise RuntimeError("invalid input accepted: " + label)
    REPORT["domain_rejections"] = len(bad)

def prepare():
    global CREATED
    need(sys.platform == "linux" and sys.version_info[:2] == (3, 12), "Linux Python3.12")
    need(len(sys.argv) == 2 and sys.argv[0] == str(SCRIPT)
         and len(sys.argv[1]) == 64 and all(c in "0123456789abcdef" for c in sys.argv[1]), "fixed argv")
    with os.fdopen(os.open(SCRIPT, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 65536, "source regular")
        raw = f.read(65537)
        need(version(before) == version(os.fstat(f.fileno())) and len(raw) == before.st_size, "source stable")
    sha = hashlib.sha256(raw).hexdigest()
    need(sha == sys.argv[1], "source SHA256")
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (CAP, CAP))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    allowed = sorted(os.sched_getaffinity(0))
    need(bool(allowed), "affinity available")
    os.sched_setaffinity(0, {allowed[0]})
    need(os.getpriority(os.PRIO_PROCESS, 0) >= 5, "nice at least5")
    os.mkdir(OUT, 0o700)
    CREATED = True
    REPORT.update({"source_sha256": sha, "source_version": version(before), "python": sys.version,
                   "executable": sys.executable, "affinity": sorted(os.sched_getaffinity(0)),
                   "rlimits": {name: resource.getrlimit(getattr(resource, name)) for name in
                               ("RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_CORE")},
                   "nice": os.getpriority(os.PRIO_PROCESS, 0), "output": str(OUT)})

def run():
    prepare()
    roots = [root24(k) for k in range(65)]
    REPORT["root24_iterations"] = sum(r["rounds"] for r in roots)
    ref = reference_roots(roots)
    rejections(roots)
    REPORT["signed_domain"] = {"h": [-1024, 1024], "d": [-1024, 1024],
                               "N": 64, "R": 1, "old_packed_gap_interface": False}
    rows = cases()
    put("cases.json", {"rows": rows, "prng": REPORT["prng"]})
    for index, (label, h, d, expected) in enumerate(rows):
        checkpoint()
        filename = "case_%02d.jsonl" % index
        REPORT["active"] = {"case": label, "file": filename, "oracle_enumerated": 0}
        candidate = solve(h, d, roots)
        put(filename, {"kind": "candidate", "case": label, "result": candidate})
        REPORT["active"].pop("candidate_prefix", None)
        actual = oracle(h, d, candidate["counts"], ref)
        put(filename, {"kind": "oracle", "case": label, "result": actual}, append=True)
        low, high = int(actual["selected_lower_decimal"]), int(actual["selected_upper_decimal"])
        bound = candidate["gap_scaled"] * RATIO + 16 * sum(abs(x) for x in d)
        need(0 <= int(actual["strict_gap_numerator_decimal"]) <= bound, "strict independent grid gap")
        need(int(candidate["value_lower_decimal"]) * RATIO <= low <= high
             <= int(candidate["value_upper_decimal"]) * RATIO, "reference inside candidate interval")
        need(expected is None or candidate["counts"] == expected, "fixed expected allocation")
        if label == "negative_greedy_counterexample":
            wrong = wrong_direct_greedy(h, d, roots)
            need(wrong["counts"] == [0, 64, 0, 0] and wrong["lower"] == wrong["upper"] == -2 * SCALE,
                 "direct negative greedy failure")
            need(int(candidate["value_lower_decimal"]) == -SCALE, "strict counterexample improvement")
            put(filename, {"kind": "negative_greedy_counterexample", "result": wrong,
                           "strict_improvement_scaled": SCALE}, append=True)
            REPORT["negative_greedy_failure_reproduced"] = True
        put(filename, {"kind": "verified", "known_gap_bound_numerator_decimal": str(bound),
                       "denominator_decimal": str(REF_SCALE), "passed": True}, append=True)
        REPORT["cases"].append({"case": label, "file": filename, "counts": candidate["counts"],
                                "gap_scaled": candidate["gap_scaled"], "passed": True})
        REPORT["active"] = None
    need(len(REPORT["cases"]) == 16 and REPORT["enumerated_total"] == 16 * 47905
         and REPORT["rng_calls"] == 64 and REPORT["domain_rejections"] == 12, "complete fixed workload")
    checkpoint()
    REPORT["passed"] = True

def inventory():
    result = []
    for name in sorted(FILES):
        with os.fdopen(os.open(OUT / name, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
            before = os.fstat(f.fileno())
            need((before.st_dev, before.st_ino, before.st_size) == FILES[name], "inventory identity")
            raw = f.read(before.st_size + 1)
            need(len(raw) == before.st_size and version(before) == version(os.fstat(f.fileno())), "inventory stable")
        result.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                       "version": version(before)})
    return result

def main():
    try:
        run()
    except BaseException as exc:
        REPORT["passed"] = False
        REPORT["error"] = {"type": type(exc).__name__, "message": str(exc)[:4096],
                           "traceback": traceback.format_exc()[:16000]}
    try:
        if CREATED:
            if REPORT["active"] and REPORT["active"]["file"] in FILES:
                put(REPORT["active"]["file"], {"kind": "failure", "error": REPORT["error"],
                    "partial": REPORT["active"]}, append=True, final=True)
            put("manifest.json", {"members": inventory(), "excludes": ["manifest.json", "report.json"]}, final=True)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        REPORT["cost"] = {"cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
            "cpu_total_seconds": usage.ru_utime + usage.ru_stime, "maxrss_bytes": usage.ru_maxrss * 1024,
            "wall_from_worker_clock_seconds": time.monotonic() - START,
            "scope": "through pre-final-report snapshot; H owns end-to-end resource receipt"}
        REPORT["finished_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        REPORT["bytes_before_report"] = TOTAL
        if CREATED:
            put("report.json", REPORT, final=True)
        print(encode({"passed": REPORT["passed"], "files": len(FILES), "bytes": TOTAL,
                      "error": REPORT["error"] if not CREATED else None}).decode("ascii"), end="")
        return 0 if REPORT["passed"] and CREATED else 1
    except BaseException as exc:
        print(encode({"passed": False, "original_error": REPORT["error"],
                      "publication_error": type(exc).__name__ + ": " + str(exc)[:4096]}).decode("ascii"), end="")
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
