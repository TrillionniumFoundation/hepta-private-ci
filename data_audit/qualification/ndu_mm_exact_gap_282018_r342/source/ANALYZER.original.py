"""Fixed saved-data analysis; no model, optimization, subprocess, or network."""

import time

START = time.monotonic()

import hashlib
import json
import os
import stat
import struct
import sys
import traceback

ROOT = "/home/qian-qi/ndu-mm-exact-gap-282018-v2"
OLD = "/home/qian-qi/ndu-coarsened-mm-c7fa-282018-v1"
LIMITS = {"work_seconds": 240, "final_seconds_from_start": 270,
          "integer_bits": 131072, "read_bytes": 8388608,
          "write_bytes": 16777216, "operations": 20000000,
          "stdin_bytes": 131072, "decimal_places": 60}
INPUT_LAYOUT = {'source_order': ['text', 'image', 'audio', 'video'], 'model_order': ['text', 'audio', 'image', 'video'], 'source_to_model_indices': [0, 2, 1, 3], 'per_modality_words': 768, 'raw_f32_targets': 'SOURCE_ORDER; one block permutation at ingress', 'saved_mm64': 'MODEL_ORDER with cue omitted; no permutation', 'saved_actual': 'MODEL_ORDER; no permutation, then omit cue', 'normalization_applied': False, 'config_source_sha256': 'e7229d198f2cc634e9fc352861d16cac023307ff10b06515ad112de43920ec02', 'admit_source_sha256': '935b387a689a1760809d273fc8fc4f473f5a157de49eeb369c066c1b48d9a125'}
META = ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")
R = {"schema": "ndu.mm-exact-gap.result.v2", "complete": False,
     "first_error": None, "late_errors": [], "reads": [], "writes": [],
     "geometry": [], "points": [], "current": None, "groups": {},
     "work": {},
     "target_layout": {"contract": INPUT_LAYOUT, "f32_vectors_reordered": 0,
                       "copied_scalar_words": 0, "mm64_permutations": 0,
                       "actual_permutations": 0},
     "scope": "fixed training objective; output-space bounds, not parameter distance or holdout bounds",
     "model_calls": 0, "fit_calls": 0, "solver_calls": 0, "child_calls": 0}
COUNTS = R["work"]
DEADLINE = START + LIMITS["work_seconds"]
READ = WRITE = OPS = MAX_BITS = 0
CREATED = False


def require(value, message):
    if not value:
        raise ValueError(message)


def gate():
    if time.monotonic() > DEADLINE:
        raise TimeoutError("absolute cooperative deadline")


def count(name, units=1):
    global OPS
    OPS += units
    COUNTS[name] = COUNTS.get(name, 0) + units
    if OPS > LIMITS["operations"]:
        raise ValueError("operation cap")
    gate()


def integer(value):
    global MAX_BITS
    bits = abs(value).bit_length()
    MAX_BITS = max(MAX_BITS, bits)
    require(bits <= LIMITS["integer_bits"], "integer bit cap")
    return value


def add(a, b):
    count("integer_add")
    require(max(abs(a).bit_length(), abs(b).bit_length()) + 1
            <= LIMITS["integer_bits"], "conservative raw-sum bit cap")
    return integer(a + b)


def mul(a, b):
    count("integer_multiply")
    require(not a or not b or abs(a).bit_length() + abs(b).bit_length()
            <= LIMITS["integer_bits"], "conservative raw-product bit cap")
    return integer(a * b)


def shift(a, bits):
    count("integer_shift")
    require(bits >= 0 and (not a or abs(a).bit_length() + bits
            <= LIMITS["integer_bits"]), "raw-shift bit cap")
    return integer(a << bits)


def gcd(a, b):
    count("gcd_calls")
    a, b = abs(a), abs(b)
    while b:
        count("gcd_steps")
        a, b = b, a % b
    return a


def quotient(a, b):
    count("integer_exact_division")
    require(b > 0, "positive exact divisor")
    q, remainder = divmod(a, b)
    require(remainder == 0, "exact division remainder")
    return integer(q)


def rat(n, d=1):
    count("rational_normalize")
    integer(n)
    integer(d)
    require(d > 0, "positive rational denominator")
    g = gcd(n, d)
    return (quotient(n, g), quotient(d, g))


def radd(a, b):
    return rat(add(mul(a[0], b[1]), mul(b[0], a[1])), mul(a[1], b[1]))


def rsub(a, b):
    return radd(a, (-b[0], b[1]))


def rmul(a, b):
    return rat(mul(a[0], b[0]), mul(a[1], b[1]))


def rdiv(a, b):
    require(b[0] > 0, "positive rational divisor")
    return rat(mul(a[0], b[1]), mul(a[1], b[0]))


def power(a, n):
    value = 1
    for _ in range(n):
        value = mul(value, a)
    return value


def qjson(q):
    return {"numerator": str(q[0]), "denominator": str(q[1])}


def upward(q):
    require(q[0] >= 0, "nonnegative displayed bound")
    scale = power(10, LIMITS["decimal_places"])
    count("decimal_division")
    digits, remainder = divmod(mul(q[0], scale), q[1])
    if remainder:
        digits = add(digits, 1)
    text = str(digits).zfill(LIMITS["decimal_places"] + 1)
    return text[:-LIMITS["decimal_places"]] + "." + text[-LIMITS["decimal_places"]:]


def metadata(st):
    return {key: str(getattr(st, "st_" + key)) for key in META}


def error(exc):
    return {"type": type(exc).__name__, "message": str(exc),
            "traceback": "".join(traceback.format_exception(exc))}


def record_error(exc, where):
    item = {"where": where, **error(exc)}
    if R["first_error"] is None:
        R["first_error"] = item
    else:
        R["late_errors"].append(item)


def close_fd(fd, primary, where):
    try:
        os.close(fd)
    except BaseException as exc:
        if primary is None:
            raise
        R["late_errors"].append({"where": where, **error(exc)})


def read_file(spec, phase):
    global READ
    gate()
    row = {"path": spec["path"], "phase": phase, "bytes_read": 0,
           "complete": False, "error": None}
    R["reads"].append(row)
    fd = None
    primary = None
    digest = hashlib.sha256()
    chunks = []
    try:
        st = os.lstat(spec["path"])
        before = metadata(st)
        row["before"] = before
        require(stat.S_ISREG(st.st_mode), "input is not a regular file")
        require(st.st_size == spec["bytes"], "input size")
        if spec.get("metadata_decimal") is not None:
            require(before == spec["metadata_decimal"], "frozen input metadata")
        fd = os.open(spec["path"], os.O_RDONLY | os.O_NOFOLLOW)
        require(metadata(os.fstat(fd)) == before, "open input identity")
        while True:
            gate()
            require(READ < LIMITS["read_bytes"], "read byte cap")
            piece = os.read(fd, min(65536, spec["bytes"] + 1 - row["bytes_read"],
                                    LIMITS["read_bytes"] - READ))
            READ += len(piece)
            row["bytes_read"] += len(piece)
            digest.update(piece)
            row["sha256_prefix"] = digest.hexdigest()
            require(row["bytes_read"] <= spec["bytes"], "input grew")
            if not piece:
                break
            chunks.append(piece)
        after = metadata(os.fstat(fd))
        row["after"] = after
        require(after == before == metadata(os.lstat(spec["path"])), "input changed")
        require(row["bytes_read"] == spec["bytes"] and digest.hexdigest() == spec["sha256"],
                "input bytes/hash")
        row["complete"] = True
        return b"".join(chunks), before
    except BaseException as exc:
        primary = exc
        row["error"] = error(exc)
        raise
    finally:
        if fd is not None:
            close_fd(fd, primary, "read close " + spec["path"])


def serial(value):
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    if type(value) is int and abs(value) > 9007199254740991:
        return str(value)
    return value


def encoded(value):
    return (json.dumps(serial(value), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def save(name, content, final=False):
    global WRITE
    gate()
    require("/" not in name and name not in ("", ".", ".."), "output name")
    ceiling = LIMITS["write_bytes"] - (65536 if final else 1048576)
    require(WRITE + len(content) <= ceiling, "write byte cap/final reserve")
    row = {"name": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
           "written_bytes": 0, "complete": False, "error": None}
    R["writes"].append(row)
    fd = None
    primary = None
    try:
        fd = os.open(ROOT + "/" + name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while row["written_bytes"] < len(content):
            gate()
            written = os.write(fd, content[row["written_bytes"]:row["written_bytes"] + 65536])
            require(written > 0, "zero output write")
            WRITE += written
            row["written_bytes"] += written
        os.fsync(fd)
        gate()
        row["metadata_decimal"] = metadata(os.fstat(fd))
        row["complete"] = True
    except BaseException as exc:
        primary = exc
        row["error"] = error(exc)
        raise
    finally:
        if fd is not None:
            close_fd(fd, primary, "write close " + name)
    return {k: row[k] for k in ("name", "bytes", "sha256", "metadata_decimal")}


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    def nonfinite(value):
        raise ValueError("nonfinite JSON token: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def decode(raw, width):
    require(len(raw) % (width // 8) == 0, "IEEE input length")
    frac_bits, exp_bits, bias = (23, 8, 127) if width == 32 else (52, 11, 1023)
    values = []
    for offset in range(0, len(raw), width // 8):
        count("decoded_f" + str(width))
        bits = int.from_bytes(raw[offset:offset + width // 8], "little")
        exponent = (bits >> frac_bits) & ((1 << exp_bits) - 1)
        fraction = bits & ((1 << frac_bits) - 1)
        require(exponent != (1 << exp_bits) - 1, "nonfinite IEEE value")
        mantissa = fraction + ((1 << frac_bits) if exponent else 0)
        e = (exponent if exponent else 1) - bias - frac_bits
        if not mantissa:
            COUNTS["negative_zero_f" + str(width)] = COUNTS.get("negative_zero_f" + str(width), 0) + (bits >> (width - 1))
            values.append((0, 0))
            continue
        while e < 0 and mantissa % 2 == 0:
            count("dyadic_reduce")
            mantissa //= 2
            e += 1
        numerator = shift(mantissa, e) if e >= 0 else mantissa
        if bits >> (width - 1):
            numerator = -numerator
        denominator_bits = max(0, -e)
        if width == 32:
            require(abs(numerator) <= (1 << denominator_bits), "original feature abs<=1")
        values.append((integer(numerator), denominator_bits))
    return values


def hidden(values, cue):
    require(len(values) == 3072, "four-mode vector length")
    return [value for mode in range(4) if mode != cue
            for value in values[mode * 768:(mode + 1) * 768]]


def lift(values, k):
    return [shift(n, k - e) for n, e in values]


def distance(a, b, name):
    require(len(a) == len(b) == 2304, "hidden vector length")
    total = 0
    for x, y in zip(a, b, strict=True):
        count(name + "_coordinates")
        delta = add(x, -y)
        total = add(total, mul(delta, delta))
    count(name)
    return total


def report_float(value):
    require(type(value) is float, "original binary64 report field")
    raw = struct.pack("<d", value)
    n, k = decode(raw, 64)[0]
    return rat(n, shift(1, k)), raw.hex()


def compare(value, exact):
    q, bits = report_float(value)
    return {"reported_f64le_hex": bits, "reported_exact": qjson(q),
            "reported_minus_exact": qjson(rsub(q, exact))}


def analyze(cue, kind, targets, tk, diameter_n, point, score, run):
    row = {"cue": cue, "kind": kind, "complete": False, "phase": "distances",
           "hidden_modes": [mode for mode in range(4) if mode != cue], "distances": []}
    R["current"] = row
    k = max(tk, max(e for _, e in point))
    t = shift(1, k)
    t2 = mul(t, t)
    y = lift(point, k)
    lifted = [[shift(x, k - tk) for x in a] for a in targets]
    ns = []
    qs = []
    losses = []
    for context, a in zip(range(8, 16), lifted, strict=True):
        n = distance(y, a, "point_distance")
        q = add(mul(3, t2), n)
        ns.append(n)
        qs.append(q)
        loss = rat(n, q)
        losses.append(loss)
        row["distances"].append({"context": context, "N": str(n), "Q": str(q),
                                 "distance_squared": qjson(rat(n, t2)), "loss": qjson(loss)})
    dn = max(shift(diameter_n, 2 * (k - tk)), max(ns))
    row.update({"k": k, "T": str(t), "diameter_squared": qjson(rat(dn, t2))})
    require(dn < t2, "enlarged-hull diameter_squared is not strictly below 1")
    m = rat(mul(18, mul(add(t2, -dn), mul(t2, t2))), power(add(mul(3, t2), dn), 3))
    row["curvature_m"] = qjson(m)
    row["phase"] = "LCM"
    p = 1
    squares = [mul(q, q) for q in qs]
    for square in squares:
        p = mul(quotient(p, gcd(p, square)), square)
    weights = [quotient(p, square) for square in squares]
    row["LCM_P"] = str(p)
    row["LCM_weights"] = [str(w) for w in weights]
    row["phase"] = "gradient_norm"
    j2 = 0
    for j in range(2304):
        jj = 0
        for i in range(8):
            count("gradient_weighted_terms")
            jj = add(jj, mul(weights[i], add(y[j], -lifted[i][j])))
        j2 = add(j2, mul(jj, jj))
        count("gradient_coordinates")
        row["gradient_prefix"] = {"coordinates": j + 1, "sum_J_squared": j2}
    norm = rat(mul(36, mul(power(t, 6), j2)), mul(64, mul(p, p)))
    exact = (0, 1)
    for loss in losses:
        exact = radd(exact, loss)
    exact = rdiv(exact, (8, 1))
    gap = rdiv(norm, rmul((2, 1), m))
    dist = rdiv(norm, rmul(m, m))
    row.update({"loss": qjson(exact), "gradient_norm_squared": qjson(norm),
                "sum_J_squared": str(j2), "gap_upper": qjson(gap),
                "distance_squared_upper": qjson(dist), "gap_upper_decimal_60": upward(gap),
                "distance_squared_upper_decimal_60": upward(dist),
                "original_score_comparison": compare(score["summary"]["train"]["per_cue_loss"][cue], exact)})
    score_rows = [r for r in score["rows"] if r["split"] == "train" and r["cue"] == cue]
    require([r["context"] for r in score_rows] == list(range(8, 16)), "score training row order")
    row["row_score_comparisons"] = []
    for original, loss in zip(score_rows, losses, strict=True):
        require(original["clock"] == 0 and original["fee"] == 0, "original explicit STOP")
        row["row_score_comparisons"].append({"context": original["context"],
                                             **compare(original["bounded_loss"], loss)})
    if kind == "mm64":
        fit = run["fits"][cue]
        require(fit["cue"] == cue and fit["complete"] is True and
                fit["final_vector_file"] == "cue" + str(cue) + "-iterate64.f64le", "MM final identity")
        row["original_MM_final_loss_comparison"] = compare(fit["final_loss"], exact)
    row.update({"complete": True, "phase": "complete"})
    del row["gradient_prefix"]
    row["work_snapshot"] = {"operations": OPS, "max_integer_bits": MAX_BITS,
                            "elapsed_seconds": time.monotonic() - START}
    artifact = save("POINT_" + str(cue) + "_" + kind + ".json", encoded(row))
    R["points"].append({"cue": cue, "kind": kind, "complete": True,
                        "artifact": artifact, "work_snapshot": row["work_snapshot"]})
    R["current"] = None
    return exact, gap, dist


def execute(cfg, content):
    run = parse(content["run"])
    index = parse(content["index"])
    require(run["complete"] is True and run["training_context_order"] == list(range(8, 16)), "original run/order")
    require(index["schema"] == "ndu.coarsened-mm.physical-output-index.v1" and
            index["complete"] is True and index["candidate_complete"] is True and
            index["first_error"] is None and len(index["files"]) == 279, "original artifact index")
    by_path = {row["path"]: row for row in index["files"]}
    require(len(by_path) == 279, "original artifact unique paths")
    for spec in cfg["inputs"]:
        if spec["role"] in ("mm64", "actual", "run"):
            original = by_path[spec["path"]]
            require(all(original[key] == spec[key] for key in ("bytes", "sha256", "metadata_decimal")), "index source join")
    source_features = [decode(content["feature" + str(i)], 32) for i in range(8, 16)]
    require(all(len(values) == 3072 for values in source_features), "feature shape")
    features = []
    for values in source_features:
        count("target_ingress_scalar_copies", 3072)
        features.append([value for source_mode in INPUT_LAYOUT["source_to_model_indices"]
                         for value in values[source_mode * 768:(source_mode + 1) * 768]])
        R["target_layout"]["f32_vectors_reordered"] += 1
        R["target_layout"]["copied_scalar_words"] += 3072
    scores = {row["name"]: row for row in run["scores"]}
    for name in ("intended_mm", "original_model_actual"):
        require(scores[name]["complete"] is True and scores[name]["control"] == "explicit STOP", "original score scope")
    groups = {"mm64": [], "actual": []}
    for cue in range(4):
        dyadic = [hidden(values, cue) for values in features]
        tk = max(e for a in dyadic for _, e in a)
        targets = [lift(a, tk) for a in dyadic]
        geometry = {"cue": cue, "k": tk, "pairs": [], "complete": False}
        R["geometry"].append(geometry)
        dn = 0
        for i in range(8):
            for j in range(i + 1, 8):
                n = distance(targets[i], targets[j], "target_pair")
                dn = max(dn, n)
                geometry["pairs"].append({"contexts": [i + 8, j + 8],
                                           "distance_squared": qjson(rat(n, shift(1, 2 * tk)))})
        geometry["diameter_squared"] = qjson(rat(dn, shift(1, 2 * tk)))
        geometry["complete"] = True
        geometry["work_snapshot"] = {"operations": OPS, "max_integer_bits": MAX_BITS}
        geometry["artifact"] = save("GEOMETRY_" + str(cue) + ".json", encoded(geometry))
        for kind, score_name in (("mm64", "intended_mm"), ("actual", "original_model_actual")):
            point = decode(content[kind + str(cue)], 64)
            if kind == "actual":
                point = hidden(point, cue)
            require(len(point) == 2304, "point hidden shape")
            groups[kind].append(analyze(cue, kind, targets, tk, dn, point, scores[score_name], run))
    for kind, rows in groups.items():
        sums = [(0, 1), (0, 1), (0, 1)]
        for row in rows:
            for i in range(3):
                sums[i] = radd(sums[i], row[i])
        mean_loss, mean_gap = (rdiv(sums[i], (4, 1)) for i in (0, 1))
        R["groups"][kind] = {"points": 4, "mean_loss": qjson(mean_loss),
                             "mean_gap_upper": qjson(mean_gap), "mean_gap_upper_decimal_60": upward(mean_gap),
                             "joint_output_distance_squared_upper": qjson(sums[2])}
        name = "intended_mm" if kind == "mm64" else "original_model_actual"
        R["groups"][kind]["original_ndu_comparison"] = compare(
            scores[name]["summary"]["train"]["ndu_root"], (-mean_loss[0], mean_loss[1]))
    require(COUNTS["target_ingress_scalar_copies"] == 24576 and
            COUNTS["target_pair"] == 112 and COUNTS["point_distance"] == 64 and
            COUNTS["gradient_coordinates"] == 18432 and COUNTS["gradient_weighted_terms"] == 147456,
            "complete fixed work counts")


def main():
    global CREATED, DEADLINE, READ
    cfg = None
    snapshots = {}
    try:
        sys.set_int_max_str_digits(40000)
        raw = sys.stdin.buffer.read(LIMITS["stdin_bytes"] + 1)
        READ += len(raw)
        require(len(raw) <= LIMITS["stdin_bytes"], "stdin cap")
        cfg = parse(raw)
        source = sys.orig_argv[sys.orig_argv.index("-c") + 1].encode()
        require(cfg["schema"] == "ndu.mm-exact-gap.config.v2" and cfg["limits"] == LIMITS and
                cfg["root"] == ROOT and cfg["old_root"] == OLD and
                cfg["input_layout"] == INPUT_LAYOUT, "fixed configuration")
        require(len(source) == cfg["source"]["bytes"] and hashlib.sha256(source).hexdigest()
                == cfg["source"]["sha256"], "exact source binding")
        require(sys.version_info[:3] == (3, 12, 3) and sys.executable == "/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python" and
                sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
                "qualified isolated standard-library Python")
        R["runtime"] = {"version": sys.version, "executable": sys.executable,
                        "metadata_decimal": metadata(os.stat(sys.executable)),
                        "identity_scope": "current path/version/metadata plus original qualified hash; no full dynamic closure"}
        require(R["runtime"]["metadata_decimal"] == cfg["python"]["metadata_decimal"], "Python metadata")
        R["configuration"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        require(len(cfg["inputs"]) == 18 and len({s["path"] for s in cfg["inputs"]}) == 18,
                "exact 18 unique inputs")
        expected = {"index": OLD + "/ARTIFACT_INDEX.json", "run": OLD + "/result/RUN_RESULT.json"}
        expected.update({"feature" + str(i): OLD + "/inputs/features/context_" + str(i).zfill(2) + ".f32le" for i in range(8, 16)})
        expected.update({kind + str(cue): OLD + "/result/cue" + str(cue) + suffix
                         for kind, suffix in (("mm64", "-iterate64.f64le"), ("actual", "-actual-output.f64le")) for cue in range(4)})
        require({s["id"]: s["path"] for s in cfg["inputs"]} == expected, "fixed input whitelist")
        require([s["role"] for s in cfg["inputs"]].count("feature") == 8 and
                [s["role"] for s in cfg["inputs"]].count("mm64") == 4 and
                [s["role"] for s in cfg["inputs"]].count("actual") == 4 and
                [s["role"] for s in cfg["inputs"]].count("run") == 1 and
                [s["role"] for s in cfg["inputs"]].count("index") == 1, "fixed input roles")
        R["planned_points"] = [{"cue": cue, "kind": kind} for cue in range(4)
                               for kind in ("mm64", "actual")]
        os.mkdir(ROOT, 0o700)
        CREATED = True
        save("ANALYZER.py", source)
        save("CONFIG.json", raw)
        save("STARTED.json", encoded({"source": cfg["source"], "configuration": R["configuration"], "runtime": R["runtime"]}))
        content = {}
        for spec in cfg["inputs"]:
            content[spec["id"]], snapshots[spec["path"]] = read_file(spec, "before")
        execute(cfg, content)
    except BaseException as exc:
        record_error(exc, "analysis")
    finally:
        DEADLINE = START + LIMITS["final_seconds_from_start"]
        if cfg is not None and CREATED:
            for spec in cfg.get("inputs", []):
                try:
                    _, after = read_file(spec, "after")
                    require(spec["path"] in snapshots and snapshots[spec["path"]] == after, "full before/after identity")
                except BaseException as exc:
                    record_error(exc, "input postcheck " + spec.get("path", "?"))
            try:
                after = metadata(os.stat(sys.executable))
                R["runtime_after_metadata_decimal"] = after
                require(after == R["runtime"]["metadata_decimal"], "Python metadata changed")
                R["loaded_module_names"] = sorted(sys.modules)
                require(not any(name == prefix or name.startswith(prefix + ".")
                                for name in sys.modules for prefix in ("torch", "numpy", "coarsened_mm", "public_cohort")),
                        "unexpected non-stdlib candidate/model import")
            except BaseException as exc:
                record_error(exc, "runtime postcheck")
        R["complete"] = R["first_error"] is None and not R["late_errors"] and len(R["points"]) == 8
        R["uncompleted_points"] = [point for point in R.get("planned_points", [])
                                    if not any(row["cue"] == point["cue"] and row["kind"] == point["kind"]
                                               for row in R["points"])]
        R["budget_before_result_write"] = {"read_bytes": READ, "write_bytes": WRITE,
                                            "operations": OPS, "max_integer_bits": MAX_BITS,
                                            "elapsed_seconds": time.monotonic() - START}
        R["result_snapshot_rule"] = "RESULT excludes its own write attempt and later stdout; stdout reports its complete pin"
        try:
            require(CREATED, "create-only output root not created")
            result = save("RESULT.json", encoded(R), final=True)
        except BaseException as exc:
            record_error(exc, "final result write")
            result = None
            R["complete"] = False
        summary = {"schema": "ndu.mm-exact-gap.summary.v2", "complete": R["complete"],
                   "completed_points": len(R["points"]), "first_error": R["first_error"],
                   "late_errors": R["late_errors"], "result": result,
                   "read_bytes": READ, "file_write_bytes_before_stdout": WRITE, "operations": OPS,
                   "max_integer_bits": MAX_BITS, "model_calls": 0}
        summary_bytes = encoded(summary)
        require(len(summary_bytes) <= 65536 and WRITE + len(summary_bytes) <= LIMITS["write_bytes"],
                "summary/total output cap")
        sys.stdout.buffer.write(summary_bytes)
        sys.stdout.buffer.flush()
    return 0 if R["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
