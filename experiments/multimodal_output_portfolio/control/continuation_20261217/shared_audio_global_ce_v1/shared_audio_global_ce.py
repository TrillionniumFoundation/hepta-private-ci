"""Train-only shared PCM residual proposal. No model, codec or bias execution.
Input is one frozen Git data checkout plus exact embedded metadata originals.
The unquantized interval search is a scientific proposal, never an adoption gate.
"""
import array
import hashlib
import io
import json
import lzma
import os
import resource
import signal
import stat
import struct
import sys
import time
import zipfile
from fractions import Fraction as F
from fractions import Fraction
from math import factorial

DATA_COMMIT = "fe66932432d7967e2e50e3b19487f3f2a215a502"
PREFIX = "experiments/multimodal_output_portfolio/control/continuation_20261217/"
FAILED_REL = PREFIX + "audio_bias_inverse_v1/full_reception/originals_59_failed_prefix.zip.xz"
BANK_REL = PREFIX + "epic16_encode_e11_actual_v1/originals/"
FAILED = "/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-audio-bias-inverse-20261218-v1/run_01"
RECOVERY = "/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-recovery-20261218-v1/run_01"
BANK = "/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11/bank_01"
ORIGINAL_RUN = "/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-memory-generator-law-floor-20261218-v1/RUN_BOUND.json"
SELECTOR = "/home/qian-qi/HeptaRuntimeTasks/ndu-audio-zero-bin-residual-selector-20261218-v1/SEARCH.json"
BASE_SHA = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
BASE_ID = "c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1"
FLOOR_SHA = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
FLOOR_ID = "6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664"
CORE_SHA = "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a"
TRAIN = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
MODES = ("text", "image", "audio", "video")
N, K, LOW, HIGH, D = 16000, 68717379600000, -32767, 32767, 1024
BINS = tuple((N*k//15, N*(k+1)//15) for k in range(15))
BITS, GRID, MAX_RATIONAL_BITS = 192, 1 << 192, 4096
MAX_TOTAL, MAX_U, EXP_DEGREE, LOG_TERMS = 16384, 32, 40, 96
INPUT_CAP, OUTPUT_CAP = 262144, 8 << 20
CAPS = {
    "source.original.py": 65536, "input.original.json": INPUT_CAP,
    "interval_core.original.py": 16384, "ADMISSION.json": 131072,
    "PROBLEM.json": 1048576, "BRANCH.json": 262144, "BASELINE.json": 131072,
    "SEARCH.jsonl": 2097152, "LINES.json": 262144, "COEFFICIENTS.json": 32768,
    "RESIDUAL.i16le": 32000, "CANDIDATE.json": 262144, "GAP.json": 262144,
    "RESULT.json": 131072, "RECEIPT.json": 131072, "ARTIFACT_MANIFEST.json": 65536}
MENU = {
    "coordinates": 64, "support": "original selector normalized_pairs order",
    "orientation": "e_i-minus-e_j; old sign is not a constraint",
    "coefficient_min": -1024, "coefficient_max": 1024, "coordinate_sweeps": 1,
    "grid_points_per_line": 2049, "adjacent_comparisons_per_line": 12,
    "partition_evaluations": 1538, "uniform_branch_failure": "UNKNOWN_NO_FALLBACK",
    "precision_bits": 192, "exp_degree": 40, "rational_bits": 4096,
    "post_search_gap": "lambda0-continuous-box"}
START_WALL, START_CPU = time.monotonic(), time.process_time()
OUT = DATA_ROOT = None
WRITTEN, PHYSICAL, READS = {}, {}, {}
LOG = None
LOG_BYTES = LOG_ROWS = 0
LOG_HASH = hashlib.sha256()
WORK = dict.fromkeys(("exp_terms", "exp_squares", "log_terms", "beta_exp_calls",
    "group_exp_calls", "partition_calls", "adjacent_comparisons", "floor_tests",
    "complete_grid_points", "completed_lines", "SSE_sample_words", "coefficient_entries",
    "box_terms", "leaf_rows", "gap_weighted_terms", "gap_coordinate_bounds",
    "query_SSE_updates", "full_partition_dot_terms"), 0)
REPORT = {
    "schema": "shared-audio-global-ce-ci-result.v1", "complete": False,
    "status": "STARTING", "candidate_available": False, "adoption": False,
    "scientific_search_over_saved_training_data": True,
    "model_calls": 0, "encoder_calls": 0, "head_calls": 0, "actor_calls": 0,
    "codec_calls": 0, "autograd_calls": 0, "bias_realization_calls": 0,
    "development_payload_reads": 0, "full103_acceptance_authenticated_here": False,
    "actual_new_Q32_interval": None, "actual_model_32_floor": None,
    "accepted_state_changed": False, "natural_population_guarantee": False,
    "active_line": None, "completed_incumbent_d": [0]*64, "work": WORK}


class Rejected(ValueError):
    pass


class BudgetExceeded(RuntimeError):
    pass


def need(ok, message):
    if not ok:
        raise Rejected(message)


def check(publication=False):
    wall, cpu = time.monotonic()-START_WALL, time.process_time()-START_CPU
    if wall > (588 if publication else 540) or cpu > (549 if publication else 480):
        raise BudgetExceeded("publication budget" if publication else "work budget")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode("utf-8")


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def reject(_):
        raise Rejected("nonfinite JSON")
    need(type(raw) is bytes and len(raw) <= 4 << 20, "bounded JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def qpair(value):
    value = bounded(value)
    return [str(value.numerator), str(value.denominator)]


def qread(value):
    need(type(value) is list and len(value) == 2 and
         all(type(x) is str and 0 < len(x) <= 1235 for x in value), "rational array")
    n, d = map(int, value)
    need(str(n) == value[0] and str(d) == value[1] and d > 0, "canonical rational integers")
    result = bounded(F(n, d))
    need(qpair(result) == value, "reduced rational array")
    return result


def endpoint(value):
    need(type(value) is dict and set(value) == {"numerator", "denominator"}, "CE endpoint object")
    return qread([value["numerator"], value["denominator"]])


def integer(value, bits=128):
    need(type(value) is int and abs(value).bit_length() <= bits, "bounded exact integer")
    return value


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, stat.S_IMODE(s.st_mode)]


def safe_directory(path):
    need(os.path.isabs(path) and os.path.normpath(path) == path, "canonical absolute directory")
    current = "/"
    for part in path.split("/")[1:]:
        current = os.path.join(current, part)
        s = os.lstat(current)
        need(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode), "nofollow directory")
    return path


def read_fixed(path, size, digest, cap, publication=False):
    check(publication)
    need(type(size) is int and 0 <= size <= cap, "bounded file size")
    safe_directory(os.path.dirname(path))
    before_path = os.lstat(path)
    need(stat.S_ISREG(before_path.st_mode) and before_path.st_size == size, "regular exact file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stamp(before) == stamp(before_path), "opened inode")
        parts, total = [], 0
        while total < size:
            check(publication)
            block = os.read(fd, min(65536, size-total))
            need(block, "complete file read")
            parts.append(block)
            total += len(block)
        need(os.read(fd, 1) == b"", "bounded EOF")
        after = os.fstat(fd)
    finally:
        os.close(fd)
    raw = b"".join(parts)
    need(stamp(before) == stamp(after) == stamp(os.lstat(path))
         and sha(raw) == digest, "stable full file SHA")
    return raw, stamp(before)


def save(name, value, raw=False):
    check(True)
    body = value if raw else canonical(value)
    need(name in CAPS and name not in WRITTEN and type(body) is bytes
         and len(body) <= CAPS[name], "create-only output cap")
    used = sum(x["bytes"] for x in WRITTEN.values())
    need(used + len(body) + (0 if "SEARCH.jsonl" in WRITTEN else LOG_BYTES) <= OUTPUT_CAP,
         "aggregate output cap")
    path = os.path.join(OUT, name)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        at = 0
        while at < len(body):
            check(True)
            n = os.write(fd, body[at:at+65536])
            need(n > 0, "complete output write")
            at += n
        os.fsync(fd)
    finally:
        os.close(fd)
    reread, version = read_fixed(path, len(body), sha(body), CAPS[name], True)
    need(reread == body, "complete output readback")
    WRITTEN[name] = {"bytes": len(body), "sha256": sha(body), "version": version}


def log_row(row):
    global LOG_BYTES, LOG_ROWS
    check()
    raw = canonical(row)
    need(LOG is not None and LOG_BYTES + len(raw) <= CAPS["SEARCH.jsonl"], "query log bound")
    need(sum(x["bytes"] for x in WRITTEN.values()) + LOG_BYTES + len(raw) <= OUTPUT_CAP, "log total")
    at = 0
    while at < len(raw):
        check()
        n = os.write(LOG, raw[at:])
        need(n > 0, "complete query row")
        at += n
    LOG_HASH.update(raw)
    LOG_BYTES += len(raw)
    LOG_ROWS += 1


def close_log():
    global LOG
    if LOG is None:
        return
    fd, LOG = LOG, None
    os.fsync(fd)
    os.close(fd)
    raw, version = read_fixed(os.path.join(OUT, "SEARCH.jsonl"), LOG_BYTES, LOG_HASH.hexdigest(),
                              CAPS["SEARCH.jsonl"], True)
    WRITTEN["SEARCH.jsonl"] = {"bytes": len(raw), "sha256": sha(raw), "version": version}


def limits():
    need(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12)
         and sys.platform.startswith("linux") and sys.byteorder == "little", "new CI Python profile")
    need(array.array("h").itemsize == 2, "native PCM word size")
    settings = ((resource.RLIMIT_AS, 1 << 30, 1 << 30),
                (resource.RLIMIT_CPU, 550, 551), (resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
                (resource.RLIMIT_NOFILE, 64, 64), (resource.RLIMIT_CORE, 0, 0))
    for which, soft, hard in settings:
        oldsoft, oldhard = resource.getrlimit(which)
        if oldhard != resource.RLIM_INFINITY:
            hard = min(hard, oldhard)
        if oldsoft != resource.RLIM_INFINITY:
            soft = min(soft, oldsoft)
        resource.setrlimit(which, (min(soft, hard), hard))
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    def alarm_handler(*_):
        raise BudgetExceeded("590 second publication alarm")
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(590)
    return {"python": sys.version, "executable": sys.executable, "byteorder": sys.byteorder,
            "limits": {str(k): list(resource.getrlimit(k)) for k, _, _ in settings},
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "single_process_stdlib": True, "cgroup_cpu_or_memory_claimed": False}


# Exact text copies from e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40.

def bounded(value):
    value = Fraction(value)
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
         <= MAX_RATIONAL_BITS, "rational bit limit")
    return value


def ceil_div(n, d):
    need(type(d) is int and d > 0, "positive integer divisor")
    return -(-n // d)


def interval(lo, hi):
    need(type(lo) is int and type(hi) is int and lo <= hi, "ordered grid interval")
    need(max(abs(lo), abs(hi)).bit_length() <= BITS + 17, "grid magnitude limit")
    return lo, hi


def quantize(value):
    value = bounded(value)
    n, d = value.numerator * GRID, value.denominator
    return interval(n // d, ceil_div(n, d))


def add(a, b):
    return interval(a[0] + b[0], a[1] + b[1])


def subtract(a, b):
    return interval(a[0] - b[1], a[1] - b[0])


def multiply(a, b):
    corners = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    return interval(min(corners) // GRID, ceil_div(max(corners), GRID))


def divide_int(a, n):
    return interval(a[0] // n, ceil_div(a[1], n))


def intersect(a, lo, hi):
    return interval(max(a[0], lo), min(a[1], hi))


def exp_negative(u, work):
    u = bounded(u)
    need(0 <= u <= MAX_U, "centered exponent domain")
    if u == 0:
        return GRID, GRID
    scaled, squares = u, 0
    while scaled > Fraction(1, 2):
        scaled /= 2
        squares += 1
    need(squares <= 6, "exponential scaling limit")
    z = quantize(scaled)
    term, total = (GRID, GRID), (GRID, GRID)
    for n in range(1, EXP_DEGREE + 1):
        term = divide_int(multiply(term, z), n)
        total = subtract(total, term) if n % 2 else add(total, term)
    tail = ceil_div(GRID, (1 << 41) * factorial(41))
    result = intersect(interval(total[0] - tail, total[1]), 0, GRID)
    for _ in range(squares):
        result = intersect(multiply(result, result), 0, GRID)
    need(result[0] > 0, "unresolved positive exponential")
    work["exp_terms"] += EXP_DEGREE
    work["exp_squares"] += squares
    return result


def log_unit(value, work):
    value = bounded(value)
    need(1 <= value <= 2, "log unit domain")
    if value == 1:
        return 0, 0
    t = quantize(bounded((value - 1) / (value + 1)))
    t2, term, total = multiply(t, t), t, (0, 0)
    for j in range(LOG_TERMS):
        total = add(total, divide_int(term, 2 * j + 1))
        term = multiply(term, t2)
    # 2 sum(t^(2j+1)/(2j+1)); t <= 1/3 for the exact input.
    tail = ceil_div(9 * GRID, 4 * 193 * 3 ** 193)
    work["log_terms"] += LOG_TERMS
    return interval(2 * total[0], 2 * total[1] + tail)


def log_positive(value, log_two, work):
    value = bounded(value)
    need(Fraction(1, MAX_TOTAL) <= value <= 1, "normalized partition domain")
    if value == 1:
        return 0, 0
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    scale = Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)
    if value < scale:
        exponent -= 1
        scale /= 2
    need(-14 <= exponent <= 0, "log binary reduction limit")
    z = bounded(value / scale)
    base = interval(exponent * log_two[1], exponent * log_two[0])
    return add(base, log_unit(z, work))


def relative_name(name):
    need(type(name) is str and name and name.isascii() and "\\" not in name
         and not name.startswith("/") and all(p not in ("", ".", "..") for p in name.split("/")),
         "relative ordinary path")
    return name


def ci_file(relative, size, digest, cap):
    relative_name(relative)
    path = os.path.join(DATA_ROOT, relative)
    body, version = read_fixed(path, size, digest, cap)
    PHYSICAL[relative] = {"bytes": size, "sha256": digest, "version": version}
    return body


def manifest_files(raw, complete, count, schema):
    value = parse(raw)
    need(value["schema"] == schema and value["complete"] is complete
         and value["manifest_excludes_itself"] is True
         and type(value["files"]) is list and len(value["files"]) == count-1,
         "original manifest scope")
    result = {}
    for item in value["files"]:
        name = relative_name(item["name"])
        need(name not in result and name != "ARTIFACT_MANIFEST.json"
             and 0 < integer(item["bytes"]) <= 4 << 20, "original manifest entries")
        result[name] = item
    need(sum(x["bytes"] for x in result.values()) == value["total_before_manifest"],
         "original manifest total")
    return result


def load_originals(spec):
    need(spec["data_commit"] == DATA_COMMIT and spec["schema"] == "hepta.shared-audio-global-ce-proposal.ci-input.v1"
         and spec["source_basename"] == os.path.basename(__file__) and spec["menu"] == MENU,
         "fixed CI input and scientific menu")
    expected = {
        "failed_manifest": ("failed59", "ARTIFACT_MANIFEST.json"),
        "checkpoint": ("failed59", "checkpoints/proposed.f32le"),
        "layout": ("failed59", "checkpoints/proposed.layout.json"),
        "content": ("failed59", "train_candidate/content.json"),
        "interval": ("failed59", "train_candidate/interval.json"),
        "interval_input": ("failed59", "train_candidate/interval_input.json"),
        "inverse": ("failed59", "inverse_queries.json"),
        "bias_changes": ("failed59", "head2_bias_changes.json"),
        "codec": ("failed59", "source_originals/codec.py"),
        "model": ("failed59", "source_originals/legacy_model.py"),
        "tree_source": ("failed59", "source_originals/tree.py"),
        "interval_source": ("failed59", "source_originals/interval.py"),
        "bank_manifest": ("git_file", BANK_REL+"BANK_MANIFEST.json")}
    embedded_paths = {
        "recovery_manifest": RECOVERY+"/ARTIFACT_MANIFEST.json",
        "recovery_decision": RECOVERY+"/decision.json",
        "recovery_quality": RECOVERY+"/quality_measures.json",
        "recovery_functional": RECOVERY+"/functional_models.json",
        "selector_search": SELECTOR, "run_bound": ORIGINAL_RUN}
    for key in embedded_paths:
        expected[key] = ("embedded", key)
    for k in range(8):
        expected[f"tree_{k:02d}"] = ("failed59", f"train_candidate/tree_{k:02d}.json")
        expected[f"bundle_{k:02d}"] = ("failed59", f"train_candidate/tree_{k:02d}.payloads.bin")
        expected[f"target_{k:02d}"] = ("git_file", BANK_REL+f"packets/{k+8:02d}/targets.audio.wav")
    roles = spec["roles"]
    need(set(roles) == set(expected) and len(roles) == 43
         and sum(r["bytes"] for r in roles.values()) == 12002377
         and set(spec["embedded_originals"]) == set(embedded_paths), "43 logical originals")
    transport = spec["failed59_transport"]
    need(transport == {
        "relative_path": FAILED_REL, "bytes": 3961184,
        "sha256": "27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130",
        "git_blob": "1191f64743433f3c27a01f26b62807007ca1ab3a",
        "zip_bytes": 23360175,
        "zip_sha256": "ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67"},
        "fixed failed59 transport")
    packed = ci_file(FAILED_REL, transport["bytes"], transport["sha256"], 4 << 20)
    check()
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
    raw_zip = decoder.decompress(packed, max_length=transport["zip_bytes"]+1)
    need(decoder.eof and not decoder.unused_data and decoder.check == lzma.CHECK_CRC64
         and len(raw_zip) == transport["zip_bytes"] and sha(raw_zip) == transport["zip_sha256"],
         "bounded complete single XZ stream")
    originals = {}
    with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as archive:
        infos = archive.infolist()
        need(len(infos) == 59 and not archive.comment
             and len({i.filename for i in infos}) == 59, "59 unique ZIP members")
        cursor = 0
        for info in infos:
            check()
            name = relative_name(info.filename)
            need(not info.is_dir() and info.compress_type == zipfile.ZIP_STORED
                 and info.flag_bits & 9 == 0 and not info.extra and not info.comment
                 and info.header_offset == cursor and 0 < info.file_size <= 4 << 20
                 and info.compress_size == info.file_size and not name.startswith("retained_dev/"),
                 "bounded flat STORED failed prefix without dev")
            local = struct.unpack_from("<4s5H3I2H", raw_zip, cursor)
            need(local[0] == b"PK\x03\x04" and local[2] == info.flag_bits
                 and local[3] == 0 and local[6] == info.CRC
                 and local[7] == local[8] == info.file_size
                 and local[9] == len(name) and local[10] == 0
                 and raw_zip[cursor+30:cursor+30+len(name)] == name.encode("ascii"),
                 "exact local ZIP header")
            body = archive.read(info)  # zipfile checks the complete member CRC.
            need(len(body) == info.file_size, "complete member")
            originals[name] = body
            cursor += 30 + len(name) + len(body)
        central_bytes = sum(46+len(i.filename) for i in infos)
        need(cursor == archive.start_dir and len(raw_zip) == cursor+central_bytes+22,
             "no hidden ZIP prefix, extra or tail")
        end = struct.unpack_from("<4s4H2IH", raw_zip, len(raw_zip)-22)
        need(end == (b"PK\x05\x06", 0, 0, 59, 59, central_bytes, cursor, 0), "exact ZIP end")
    fm = manifest_files(originals["ARTIFACT_MANIFEST.json"], False, 59,
                        "audio-bias-inverse-artifact-manifest.v1")
    need(set(originals) == set(fm) | {"ARTIFACT_MANIFEST.json"}
         and sum(map(len, originals.values())) == 23352245, "exact failed namespace")
    for name, item in fm.items():
        need(len(originals[name]) == item["bytes"] and sha(originals[name]) == item["sha256"],
             "every failed-prefix member SHA")
    result = {}
    for key, (carrier, location) in expected.items():
        check()
        pin = roles[key]
        need(pin["carrier"] == carrier, "logical carrier")
        if carrier == "failed59":
            need(pin["member"] == location and pin["path"] == FAILED+"/"+location, "failed source path")
            body = originals[location]
        elif carrier == "embedded":
            need(pin["member"] == key and pin["path"] == embedded_paths[key], "embedded origin path")
            body = spec["embedded_originals"][key].encode("utf-8")
        else:
            original = BANK+"/"+location[len(BANK_REL):]
            need(pin["relative"] == location and pin["path"] == original, "Git bank source mapping")
            body = ci_file(location, pin["bytes"], pin["sha256"], 1 << 20)
        need(len(body) == pin["bytes"] and sha(body) == pin["sha256"], "logical original full SHA")
        result[key] = body
        READS[key] = dict(pin)
    need(len(PHYSICAL) == 10 and sum(len(x.encode("utf-8")) for x in spec["embedded_originals"].values()) == 81105,
         "ten physical training-only files and six embedded originals")
    return result


def admit(spec):
    data = load_originals(spec)
    roles = spec["roles"]
    rm = manifest_files(data["recovery_manifest"], True, 44, "audio-bias-recovery-artifact-manifest.v1")
    need(parse(data["recovery_manifest"])["original_failed_manifest_sha256"] == sha(data["failed_manifest"]),
         "recovery bound to original failure")
    for key, name in (("recovery_decision", "decision.json"), ("recovery_quality", "quality_measures.json"),
                      ("recovery_functional", "functional_models.json")):
        need(rm[name]["bytes"] == len(data[key]) and rm[name]["sha256"] == sha(data[key]),
             "embedded recovery original matches actual manifest")
    terminal_raw = spec["recovery_terminal_original_utf8"].encode("utf-8")
    need(len(terminal_raw) == 733 and sha(terminal_raw) ==
         "61dd917fd932a6c5f6c0a9276e8b8b99d4afa213a5dc2db65bc2257622ff42ec", "actual recovery terminal bytes")
    terminal = parse(terminal_raw)
    need(terminal["job_id"] == "1a29038a7a0-774e-9d1a" and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["output_complete"] is True
         and terminal["output_durable"] is True and terminal["terminal_publication_confirmed"] is True
         and terminal["timed_out"] is False and terminal["automatic_retry"] is False, "normal recovery success")
    decision, functional, quality = (parse(data[x]) for x in
                                     ("recovery_decision", "recovery_functional", "recovery_quality"))
    need(decision["decision"] == "COMMIT" and decision["committed"] is True
         and decision["method_invariants_passed"] is True and decision["conditional32_floor"]["passed"] is True
         and decision["strict_CE"]["strictly_accepted"] is True
         and decision["source_failed_job_remains_failed"] is True, "actual committed recovery")
    model = functional["retained"]
    id_body = dict(model)
    identity = id_body.pop("identity_sha256")
    need(identity == BASE_ID and sha(canonical(id_body)) == BASE_ID and model == decision["retained"]
         and model == functional["candidate"] and model["checkpoint_sha256"] == BASE_SHA
         and model["route"] == "text-initial-memory-v1" and model["tree_entrypoint"] == "build_tree_text_memory",
         "new functional baseline")
    for key, field in (("codec", "codec_source_sha256"), ("model", "model_source_sha256"),
                       ("tree_source", "tree_route_source_sha256")):
        need(sha(data[key]) == model[field], "original inference source identity")
    need(sha(data["interval_source"]) == CORE_SHA, "unchanged exact interval core")
    need(len(data["checkpoint"]) == 3308492 and sha(data["checkpoint"]) == BASE_SHA
         and rm["checkpoints/retained.f32le"]["sha256"] == BASE_SHA, "full new checkpoint")
    layout = parse(data["layout"])
    need(layout["parameters"] == 827123 and layout["static_output_feedback"] is False
         and layout["sha256"] == BASE_SHA and rm["checkpoints/retained.layout.json"]["sha256"] == sha(data["layout"]),
         "original checkpoint layout")
    floors = parse(data["run_bound"])["generator_continuation"]["quality_floors"]
    need(floors == quality["fixed_floors"] and floors["checkpoint_sha256"] == FLOOR_SHA
         and floors["accepted_functional_identity"] == FLOOR_ID and len(floors["rows"]) == 8,
         "original32 thresholds, not reset to new baseline")
    search, inverse, changes = (parse(data[x]) for x in ("selector_search", "inverse", "bias_changes"))
    pairs = search["normalized_pairs"]
    need(search["complete_scan"] is True and search["development_used"] is False
         and len(pairs) == 64 and len(inverse["found_pairs"]) == 64
         and inverse["actual_head_calls"] == 5472 and changes["candidate_sha256"] == BASE_SHA
         and changes["changed_F32_words"] == 128 and changes["all_other_parameter_bytes_unchanged"] is True,
         "fixed prior support and realized new baseline")
    need([{k: f[k] for k in ("i", "j", "sign", "d")} for f in inverse["found_pairs"]] == pairs
         and all(f["level"] == 0 for f in inverse["found_pairs"]), "original realized support and amplitudes")
    occupied = set()
    for pair in pairs:
        i, j = integer(pair["i"]), integer(pair["j"])
        need(0 <= i < j < N and i not in occupied and j not in occupied
             and any(a <= i < j < b for a, b in BINS)
             and pair["sign"] in (-1, 1) and 1 <= integer(pair["d"]) <= D, "64 disjoint same-bin pairs")
        occupied.update((i, j))
    bank = parse(data["bank_manifest"])
    need(len(bank["packets"]) == 16 and bank["actual_forward_count"] == 64, "frozen bank metadata")
    save("interval_core.original.py", data["interval_source"], True)
    save("ADMISSION.json", {"schema": "shared-audio-ci-admission.v1", "passed": True,
        "data_commit": DATA_COMMIT, "logical_originals": READS, "physical_reads": PHYSICAL,
        "logical_count": 43, "logical_bytes": 12002377, "failed59_namespace_SHA_verified": True,
        "all44_bodies_read_here": False, "recovery_terminal_sha256": sha(terminal_raw),
        "baseline": model, "original_floor_checkpoint": FLOOR_SHA, "original_floor_identity": FLOOR_ID,
        "independent_new_CI_runtime": True, "atomic_snapshot_claimed": False,
        "development_payload_reads": 0, "model_imports": 0,
        "full103_acceptance_authenticated_here": False})
    return data, pairs, bank, floors, quality


def wav_pcm(raw):
    header = (b"RIFF"+struct.pack("<I", 32036)+b"WAVEfmt "
              +struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16)
              +b"data"+struct.pack("<I", 32000))
    need(len(raw) == 32044 and raw[:44] == header, "fixed mono16000 PCM16 WAV")
    values = array.array("h")
    values.frombytes(raw[44:])
    need(values.itemsize == 2 and len(values) == 16000, "16000 little-endian PCM words")
    return values

def feedback_hex(values):
    return struct.pack("<16d", *(sum(values[a:b])/32768.0/(b-a) for a, b in BINS), 1.0).hex()

def split_payloads(record, bundle):
    storage, cursor, result = record["payload_storage"], 0, []
    need(record["schema"] == "neural-media-complete-tree-payload-v1"
         and record["source_record_schema"] == "neural-media-actual-tree-text-initial-memory-v1"
         and record["payloads_fully_saved"] is True and len(record["payloads"]) == 76
         and storage["schema"] == "concatenated-codec-bytes.v1"
         and storage["count"] == 76 and storage["deduplicated"] is False
         and len(storage["offsets"]) == 76 and storage["bundle"]["bytes"] == len(bundle)
         and storage["bundle"]["sha256"] == sha(bundle), "complete original tree bundle")
    for item, offset in zip(record["payloads"], storage["offsets"]):
        need(type(item["bytes"]) is int and 0 < item["bytes"] <= 32768 and offset == cursor,
             "complete contiguous raw payload partition")
        raw = bundle[cursor:cursor+item["bytes"]]
        need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "original payload full SHA")
        result.append(raw)
        cursor += len(raw)
    need(cursor == len(bundle), "no unbound bundle tail")
    return result


def policy_record(node):
    words = node["policy_f32_hex"]
    need(type(words) is str and len(words) == 40 and words == bytes.fromhex(words).hex(),
         "original five F32 policy words")
    values = [F.from_float(v) for v in struct.unpack("<5f", bytes.fromhex(words))]
    need(all(v > 0 for v in values) and node["legal_actions"] == list(range(5))
         and node["completed_modalities"] == [True]*4, "complete five-action menu")
    total = sum(values, F(0))
    normalized = [v/total for v in values]
    quotas = [11*v for v in normalized]
    counts = [q.numerator//q.denominator for q in quotas]
    order = sorted(range(5), key=lambda j: (-(quotas[j]-counts[j]), j))
    for j in order[:11-sum(counts)]:
        counts[j] += 1
    counts = [v+1 for v in counts]
    need(counts == node["integer_counts"] and sum(counts) == 16
         and [qpair(v) for v in normalized] == node["normalized_represented_probabilities"],
         "exact original legal Hamilton allocation")
    h = node["state_f32_hex"]
    need(type(h) is str and len(h) == 128 and h == bytes.fromhex(h).hex()
         and all(((w >> 23) & 255) != 255 for w in struct.unpack("<16I", bytes.fromhex(h))),
         "saved finite public F32 state")
    return counts


def build_problem(data, pairs, bank, floors, quality):
    observations, leaves, contexts, atoms, aliases = [], [], [], [], {}
    minima, maxima = [HIGH]*N, [LOW]*N
    canonical_paths = None
    for c, video_id in enumerate(TRAIN):
        check()
        packet = bank["packets"][c+8]
        need(packet["video_id"] == video_id and packet["participant_id"] == video_id.split("_")[0]
             and packet["split"] == "train" and packet["mask"] == [1]*4, "fixed training context")
        record = parse(data[f"tree_{c:02d}"])
        target_raw = data[f"target_{c:02d}"]
        need(packet["targets"][2]["sha256"] == sha(target_raw) and packet["targets"][2]["bytes"] == len(target_raw)
             and record["video_id"] == video_id and record["targets_sha256"] == [x["sha256"] for x in packet["targets"]],
             "actual target and context identities")
        target = wav_pcm(target_raw)
        bodies = split_payloads(record, data[f"bundle_{c:02d}"])
        need(record["payload_storage"]["bundle"]["name"] == f"train_candidate/tree_{c:02d}.payloads.bin"
             and record["requested_modalities"] == [True]*4 and record["root_legal_actions"] == list(range(5))
             and len(record["policy_nodes"]) == 9 and len(record["leaves"]) == 73
             and len(record["first_branches"]) == 8 and record["integer_total"] == 1024
             and record["failure_probability_count"] == 0 and record["all_canonical_paths_constructed"] is True,
             "complete original H2 tree")
        modes = list(MODES)
        for a in range(4):
            for _ in (-1, 1):
                modes += [MODES[a]] + [MODES[b] for b in range(4) for _ in (-1, 1)]
        need([p["mode"] for p in record["payloads"]] == modes, "canonical 76 emission order")
        qualities, local = [], {}
        for pid, (p, raw) in enumerate(zip(record["payloads"], bodies)):
            need(p["decoded_valid"] is True and p["structural_complete"] is True,
                 "every canonical payload complete")
            q = qread(p["quality"])
            need(0 <= q <= 1, "saved rational quality domain")
            qualities.append(q)
            if p["mode"] != "audio":
                continue
            y = wav_pcm(raw)
            need(all(LOW <= v <= HIGH for v in y), "old codec generated PCM range")
            sse = 0
            for k, (t, v) in enumerate(zip(target, y)):
                if k % 2048 == 0:
                    check()
                sse += (t-v)**2
            WORK["SSE_sample_words"] += N
            need(0 <= sse <= K and q == 1-F(sse, K), "recomputed audio SSE equals saved quality")
            need(p["feedback_f64_hex"] == feedback_hex(y), "saved audio feedback bytes")
            G = []
            for pair in pairs:
                i, j = pair["i"], pair["j"]
                G.append(integer((target[i]-y[i])-(target[j]-y[j]), 18))
                minima[i], minima[j] = min(minima[i], y[i]), min(minima[j], y[j])
                maxima[i], maxima[j] = max(maxima[i], y[i]), max(maxima[j], y[j])
            WORK["coefficient_entries"] += 64
            local[pid] = len(observations)
            observations.append({"context": c, "video_id": video_id, "payload_id": pid,
                "wav_sha256": p["sha256"], "target_sha256": sha(target_raw),
                "feedback_f64_hex": p["feedback_f64_hex"], "SSE0": integer(sse, 47), "G": G,
                "quality0": q, "count": 0, "bmax": F(0), "leaf_indices": []})
        need(len(local) == 19, "all nineteen audio occurrences")
        counts = [policy_record(n) for n in record["policy_nodes"]]
        for n in record["policy_nodes"]:
            key = n["public_history_sha256"]
            value = [n["state_f32_hex"], n["policy_f32_hex"], n["integer_counts"], n["legal_actions"]]
            need(key not in aliases or aliases[key] == value, "same public-history digest has same saved actor")
            aliases[key] = value
        expected = [(["STOP"], list(range(4)), 64*counts[0][4], 0)]
        cursor, branch_index = 4, 0
        for a in range(4):
            for sigma in (-1, 1):
                first = cursor
                current = list(range(4))
                current[a] = first
                ell, first_stop = counts[1+branch_index], len(expected)
                expected.append(([a, sigma, "STOP"], list(current), 2*counts[0][a]*ell[4], 1))
                refinement = []
                for b in range(4):
                    sub = []
                    for tau in (-1, 1):
                        last = first+1+2*b+(tau+1)//2
                        terminal = list(current)
                        terminal[b] = last
                        sub.append(len(expected))
                        expected.append(([a, sigma, b, tau], terminal, counts[0][a]*ell[b], 2))
                    refinement.append(sub)
                branch = record["first_branches"][branch_index]
                need(branch["first_action"] == a and branch["stop_leaf"] == first_stop
                     and branch["refine_leaves"] == refinement and branch["legal_actions"] == list(range(5))
                     and branch["public_key"] == record["policy_nodes"][1+branch_index]["public_history_sha256"],
                     "complete canonical branch mapping")
                cursor += 9
                branch_index += 1
        weighted, uniform = [F(0)]*4, [F(0)]*4
        fee_mean, reward_mean = F(0), F(0)
        depth_mass = [0]*3
        for ell, (leaf, (path, ids, count, depth)) in enumerate(zip(record["leaves"], expected)):
            check()
            need(leaf["path"] == path and leaf["payload_ids"] == ids and leaf["count"] == count > 0
                 and leaf["depth"] == depth and leaf["structural_complete"] is True
                 and leaf["terminal_status"] == "complete", "all73 exact positive canonical leaves")
            qs = [qualities[i] for i in ids]
            joint, fee = sum(qs, F(0))/8 + min(qs)/2, F((10, 15, 19)[depth], 64)
            reward = joint-fee
            need(qread(leaf["quality"]) == joint and qread(leaf["fee"]) == fee
                 and qread(leaf["reward"]) == reward and leaf["reward_q32_raw"] == round(reward*(1 << 32)),
                 "saved leaf utility, fee and exact Q32")
            atoms.append({"count": count, "reward_q32_raw": leaf["reward_q32_raw"],
                          "continuation_f64_bits": "0000000000000000"})
            s = local[ids[2]]
            nonaudio = [qs[m] for m in (0, 1, 3)]
            A, b = sum(nonaudio, F(0))/8, min(nonaudio)
            C = A-fee+b/2
            need(0 <= 1+C <= 2, "common beta exponent center")
            observations[s]["count"] += count
            observations[s]["bmax"] = max(observations[s]["bmax"], b)
            observations[s]["leaf_indices"].append(len(leaves))
            leaves.append({"context": c, "leaf": ell, "path": path, "payload_ids": ids,
                           "audio_occurrence": s, "count": count, "A": A, "b": b, "fee": fee, "C": C,
                           "reward0": reward, "quality0": qs})
            for m in range(4):
                weighted[m] += count*qs[m]
                uniform[m] += qs[m]
            fee_mean += count*fee
            reward_mean += count*reward
            depth_mass[depth] += count
            WORK["leaf_rows"] += 1
        need(cursor == 76 and sum(depth_mass) == 1024, "whole context law")
        saved = quality["candidate"]["contexts"][c]
        means, mu = [q/1024 for q in weighted], [q/73 for q in uniform]
        need(saved["video_id"] == video_id and saved["targets_sha256"] == record["targets_sha256"]
             and saved["policy_weighted_quality"] == [qpair(q) for q in means]
             and saved["fixed_mu_quality"] == [qpair(q) for q in mu]
             and saved["expected_fee"] == qpair(fee_mean/1024)
             and saved["expected_reward"] == qpair(reward_mean/1024)
             and saved["all_node_counts"] == counts and saved["depth_mass"] == depth_mass
             and saved["incomplete_mass"] == 0, "actual saved recovery law reaggregation")
        floor = floors["rows"][c]
        thresholds = [qread(q) for q in floor["policy_law_quality_floor"]]
        need(floor["video_id"] == video_id and floor["law_denominator"] == 1024
             and all(means[m] == thresholds[m] for m in (0, 1, 3)) and means[2] > thresholds[2],
             "original32 floor origin and current eight positive audio slacks")
        ss = [observations[s] for s in local.values()]
        need(sum(s["count"] for s in ss) == 1024 and all(s["count"] > 0 for s in ss), "terminal audio weights")
        budget = bounded((1-thresholds[2])*1024*K)
        need(budget.denominator == 1, "exact original audio floor SSE budget")
        contexts.append({"video_id": video_id, "indices": list(local.values()), "means": means,
            "mu": mu, "thresholds": thresholds, "fee": fee_mean/1024, "reward": reward_mean/1024,
            "weighted_SSE0": sum(s["count"]*s["SSE0"] for s in ss), "SSE_budget": budget.numerator,
            "Gbar_integer": [sum(s["count"]*s["G"][j] for s in ss) for j in range(64)]})
        paths = [e[0] for e in expected]
        need(canonical_paths is None or canonical_paths == paths, "same fixed canonical path measure")
        canonical_paths = paths
    need(len(observations) == 152 and len(leaves) == 584 and WORK["SSE_sample_words"] == 2432000,
         "complete actual training PCM score checks")
    strict_input = canonical({"eta_f64_bits": "3ff0000000000000", "atoms": atoms})[:-1]
    need(strict_input == data["interval_input"], "original strict input bytes without LF")
    enclosed = parse(data["interval"])
    need(enclosed["input_sha256"] == sha(strict_input) and enclosed["atom_count"] == 584
         and enclosed["total_count"] == 8192, "original interval metadata")
    content = parse(data["content"])
    need(content["context_ids"] == list(TRAIN) and content["denominator"] == 584
         and content["policy_counts_used_as_mu"] is False and content["incomplete_path_count"] == 0
         and content["quality_means"] == [qpair(sum(c["mu"][m] for c in contexts)/8) for m in range(4)],
         "fixed uniform content, distinct from own-law floors")
    box = []
    for pair in pairs:
        i, j = pair["i"], pair["j"]
        lo = max(-D, LOW-minima[i], maxima[j]-HIGH)
        hi = min(D, HIGH-maxima[i], minima[j]-LOW)
        need(-D <= lo <= 0 <= hi <= D, "nonempty no-clip coefficient box")
        box.append([lo, hi])
    branch = []
    for s, obs in enumerate(observations):
        terms = [max(2*lo*lo-2*g*lo, 2*hi*hi-2*g*hi)
                 for (lo, hi), g in zip(box, obs["G"])]
        maximum = integer(obs["SSE0"]+sum(terms), 47)
        need(0 <= maximum <= K, "whole-box PCM SSE domain")
        WORK["box_terms"] += 64
        margin = 1-F(maximum, K)-obs["bmax"]
        branch.append({"occurrence": s, "SSE_max": maximum, "endpoint_terms": terms,
                       "bmax": qpair(obs["bmax"]), "quality_minus_bmax": qpair(margin),
                       "leaf_indices": obs["leaf_indices"], "passed": margin >= 0})
    return {"observations": observations, "leaves": leaves, "contexts": contexts, "box": box,
            "pairs": pairs, "branch": branch, "uniform": all(b["passed"] for b in branch),
            "baseline_interval": enclosed, "roles": READS}


def json_problem(p):
    obs = []
    for row in p["observations"]:
        obs.append({**row, "bmax": qpair(row["bmax"]), "quality0": qpair(row["quality0"])})
    leaves = [{**row, **{k: qpair(row[k]) for k in ("A", "b", "fee", "C", "reward0")},
               "quality0": [qpair(x) for x in row["quality0"]]} for row in p["leaves"]]
    contexts = [{**row, **{k: [qpair(x) for x in row[k]] for k in ("means", "mu", "thresholds")},
                 "fee": qpair(row["fee"]), "reward": qpair(row["reward"])} for row in p["contexts"]]
    return {"schema": "shared-audio-exact-64-problem.v1", "baseline_checkpoint": BASE_SHA,
            "baseline_functional_identity": BASE_ID, "original_floor_checkpoint": FLOOR_SHA,
            "original_floor_identity": FLOOR_ID, "sample_count": N, "quality_denominator": K,
            "coordinate_orientation": "e_i-minus-e_j", "observations": obs,
            "leaves": leaves, "contexts": contexts, "pairs": p["pairs"], "box": p["box"],
            "roles": READS, "all152_audio_qualities_recomputed_from_actual_PCM_and_train_targets": True,
            "other_modalities_scores_recomputed": False, "other_modalities_raw_SHA_verified": True,
            "model_or_codec_executed": False, "development_payload_reads": 0}


def exponential(value, beta=False):
    check()
    need(0 <= value <= (2 if beta else F(1, 8)), "restricted exponential input")
    key, cap = ("beta_exp_calls", 584) if beta else ("group_exp_calls", 1538*152)
    need(WORK[key] < cap, "exponential entry cap")
    WORK[key] += 1
    box = exp_negative(value, WORK)
    need(WORK["exp_terms"] <= 9374400 and WORK["exp_squares"] <= 1168, "Taylor and squaring caps")
    return box


def make_beta(p):
    sums = [[0, 0] for _ in range(152)]
    for leaf in p["leaves"]:
        a = exponential(1+leaf["C"], True)
        s, count = leaf["audio_occurrence"], leaf["count"]
        sums[s][0] += count*a[0]
        sums[s][1] += count*a[1]
    boxes = [interval(lo//8192, ceil_div(hi, 8192)) for lo, hi in sums]
    need(all(0 < lo <= hi <= GRID for lo, hi in boxes), "positive grouped beta intervals")
    return boxes


def SSE_values(p, d):
    norm2 = sum(x*x for x in d)
    result = []
    for s in p["observations"]:
        check()
        value = integer(s["SSE0"]-2*sum(g*x for g, x in zip(s["G"], d))+2*norm2, 47)
        need(0 <= value <= K, "whole residual SSE domain")
        result.append(value)
        WORK["full_partition_dot_terms"] += 64
    return result


def weighted_SSE(p, d):
    norm2 = sum(x*x for x in d)
    result = [integer(c["weighted_SSE0"]-2*sum(g*x for g, x in zip(c["Gbar_integer"], d))+2048*norm2, 63)
              for c in p["contexts"]]
    need(all(0 <= value <= 1024*K for value in result), "weighted SSE domain")
    return result


def partition_box(p, beta, d, tag, sse=None):
    check()
    need(WORK["partition_calls"] < 1538, "finite partition cap")
    WORK["partition_calls"] += 1
    call = WORK["partition_calls"]
    log_row({"event": "partition_enter", "call": call, "tag": tag, "d": d})
    if sse is None:
        sse = SSE_values(p, d)
    need(len(sse) == 152 and all(0 <= integer(x, 47) <= K for x in sse), "complete SSE vector")
    lo = hi = 0
    terms = []
    for b, S in zip(beta, sse):
        a = multiply(b, exponential((1-F(S, K))/8))
        need(a[0] > 0, "strictly positive grouped term")
        terms.append(a)
        lo += a[0]
        hi += a[1]
    box = interval(lo, hi)
    need(0 < lo <= hi <= GRID, "positive centered partition")
    log_row({"event": "partition_complete", "call": call, "tag": tag,
             "grid": [str(lo), str(hi)], "SSE_sha256": sha(struct.pack("<152q", *sse))})
    return {"d": list(d), "sse": list(sse), "box": box, "terms": terms, "call": call}


def coordinate_query(p, beta, current, j, value, tag):
    old = current["d"][j]
    d = list(current["d"])
    d[j] = value
    delta, square_delta = value-old, 2*(value*value-old*old)
    sse = [integer(S-2*s["G"][j]*delta+square_delta, 47)
           for S, s in zip(current["sse"], p["observations"])]
    WORK["query_SSE_updates"] += 152
    return partition_box(p, beta, d, tag, sse)


def feasible_line(p, current, j):
    d, old = current["d"], current["d"][j]
    weighted = weighted_SSE(p, d)
    actual = [sum(p["observations"][s]["count"]*current["sse"][s] for s in c["indices"])
              for c in p["contexts"]]
    need(weighted == actual and all(v <= c["SSE_budget"] for v, c in zip(weighted, p["contexts"])),
         "current incumbent exact eight-floor feasibility")
    lo, hi = p["box"][j]
    feasible = []
    bitmap = bytearray(257)
    audit = hashlib.sha256()
    for value in range(-D, D+1):
        check()
        differences = []
        for c, old_sse in zip(p["contexts"], weighted):
            new_sse = integer(old_sse-2*c["Gbar_integer"][j]*(value-old)+2048*(value*value-old*old), 63)
            differences.append(integer(c["SSE_budget"]-new_sse, 63))
            WORK["floor_tests"] += 1
        ok = lo <= value <= hi and all(x >= 0 for x in differences)
        if ok:
            feasible.append(value)
            bitmap[(value+D)//8] |= 1 << ((value+D) % 8)
        audit.update(struct.pack("<9q", value, *differences))
        WORK["complete_grid_points"] += 1
    need(feasible and old in feasible and feasible == list(range(feasible[0], feasible[-1]+1)),
         "complete contiguous feasible integer line")
    result = {"coordinate": j, "current": old, "box": [lo, hi],
              "feasible": [feasible[0], feasible[-1]], "feasible_count": len(feasible),
              "all2049_eight_floor_rows_sha256": audit.hexdigest(),
              "feasible_bitset_le_hex": bitmap.hex()}
    log_row({"event": "feasible_line", **result})
    return result


def search_once(p, beta):
    current = partition_box(p, beta, [0]*64, "baseline")
    baseline, lines = current, []
    for j in range(64):
        check()
        REPORT["active_line"] = j
        line = feasible_line(p, current, j)
        left, right = line["feasible"]
        base, best = current, current
        comparisons = []
        reason = "SINGLETON" if left == right else "COMPARISON_CAP"
        for comparison in range(12):
            if left == right:
                reason = "ADJACENT_SIGNS_RESOLVED"
                break
            check()
            mid = (left+right)//2
            a = coordinate_query(p, beta, base, j, mid, f"line{j}/comparison{comparison}/left")
            b = coordinate_query(p, beta, base, j, mid+1, f"line{j}/comparison{comparison}/right")
            for point in (a, b):
                if point["box"][1] < best["box"][0]:
                    best = point
            WORK["adjacent_comparisons"] += 1
            if a["box"][1] < b["box"][0]:
                direction, right = "positive_adjacent_difference", mid
            elif b["box"][1] < a["box"][0]:
                direction, left = "negative_adjacent_difference", mid+1
            else:
                direction, reason = "unresolved_overlap", "OVERLAP_STOP"
            row = {"comparison": comparison, "mid": mid, "left_call": a["call"],
                   "right_call": b["call"], "direction": direction, "remaining": [left, right]}
            comparisons.append(row)
            log_row({"event": "adjacent_comparison", "coordinate": j, **row})
            if direction == "unresolved_overlap":
                break
        need(best["d"] == base["d"] or best["box"][1] < base["box"][0], "strict partition-only update")
        current = best
        need(all(v <= c["SSE_budget"] for v, c in zip(weighted_SSE(p, current["d"]), p["contexts"])),
             "updated incumbent exact eight floors")
        line.update(comparisons=comparisons, stop_reason=reason, remaining=[left, right],
                    selected=current["d"][j], selected_call=current["call"],
                    strictly_improved=current["d"] != base["d"])
        lines.append(line)
        WORK["completed_lines"] += 1
        REPORT["completed_incumbent_d"] = list(current["d"])
        log_row({"event": "line_complete", "coordinate": j, "selected": current["d"][j],
                 "call": current["call"], "reason": reason})
    # Independent full dot products check the incremental coordinate SSE updates.
    final = partition_box(p, beta, current["d"], "final_full_residual")
    need(final["sse"] == current["sse"] and final["terms"] == current["terms"]
         and final["box"] == current["box"], "full final residual and interval replay")
    need(final["d"] == [0]*64 or final["box"][1] < baseline["box"][0], "direct baseline strict comparison")
    REPORT["active_line"] = None
    return baseline, final, lines


def objective_enclosure(box, log_two):
    lower = -1-F(log_positive(F(box[1], GRID), log_two, WORK)[1], GRID)
    upper = -1-F(log_positive(F(box[0], GRID), log_two, WORK)[0], GRID)
    need(lower <= upper and WORK["log_terms"] <= 480, "unquantized objective interval")
    return bounded(lower), bounded(upper)


def continuous_gap(p, final, objective):
    # Lambda=0 drops eight balls only for an upper bound, never for search feasibility.
    lower_sum = sum(a[0] for a in final["terms"])
    upper_sum = sum(a[1] for a in final["terms"])
    need(0 < lower_sum <= upper_sum, "positive final tilted denominator")
    A = F(1, 4*K)
    rows, gap = [], F(0)
    for j, ((lo, hi), value) in enumerate(zip(p["box"], final["d"])):
        check()
        lower = upper = 0
        for s, a in zip(p["observations"], final["terms"]):
            g = s["G"][j]
            lower += g*(a[0] if g >= 0 else a[1])
            upper += g*(a[1] if g >= 0 else a[0])
            WORK["gap_weighted_terms"] += 1
        corners = [bounded(F(n, d)) for n in (lower, upper) for d in (lower_sum, upper_sum)]
        gradients = [bounded((min(corners)-2*value)/(4*K)), bounded((max(corners)-2*value)/(4*K))]
        dlo, dhi = lo-value, hi-value
        values = []
        for g in gradients:
            delta = min(F(dhi), max(F(dlo), bounded(g/(2*A))))
            values.append(bounded(g*delta-A*delta*delta))
            WORK["gap_coordinate_bounds"] += 1
        bound = max(values)
        need(bound >= 0, "nonnegative coordinate gap bound")
        gap = bounded(gap+bound)
        rows.append({"coordinate": j, "gradient_interval": [qpair(g) for g in gradients],
                     "delta_box": [dlo, dhi], "gain_upper": qpair(bound)})
    need(WORK["gap_weighted_terms"] == 9728 and WORK["gap_coordinate_bounds"] == 128, "finite gap work")
    return {"schema": "shared-audio-lambda0-continuous-box-upper.v1", "available": True,
        "lambda": ["0"]*8, "strong_concavity_quadratic_coefficient": qpair(A), "rows": rows,
        "J_star_minus_J_current_upper": qpair(gap),
        "continuous_J_star_upper": qpair(bounded(objective[1]+gap)),
        "additional_exp_calls": 0, "eight_ball_constraints_relaxed_for_bound_only": True,
        "integer_exact_residual_subsets_covered": True, "actual_F32_realizability_proved": False,
        "global_optimum_claimed": False}


def candidate_record(p, final):
    d, sse = final["d"], final["sse"]
    z = [0]*N
    normalized = []
    for value, pair, (lo, hi) in zip(d, p["pairs"], p["box"]):
        need(lo <= integer(value, 12) <= hi, "final integer no-clip box")
        z[pair["i"]], z[pair["j"]] = value, -value
        if value:
            normalized.append({"i": pair["i"], "j": pair["j"], "sign": 1 if value > 0 else -1, "d": abs(value)})
    need(all(sum(z[a:b]) == 0 for a, b in BINS), "exact zero feedback bin sums")
    raw = struct.pack("<16000h", *z)
    norm2 = sum(v*v for v in z)
    need(norm2 == 2*sum(v*v for v in d) <= 1 << 27, "PCM residual norm")
    rows = []
    for s, (obs, new_sse) in enumerate(zip(p["observations"], sse)):
        rows.append({"occurrence": s, "video_id": obs["video_id"], "payload_id": obs["payload_id"],
                     "SSE_before": obs["SSE0"], "SSE_after": new_sse,
                     "SSE_gain": obs["SSE0"]-new_sse, "quality_before": qpair(obs["quality0"]),
                     "quality_after": qpair(1-F(new_sse, K))})
    floors, weighted = [], weighted_SSE(p, d)
    for c, (context, value) in enumerate(zip(p["contexts"], weighted)):
        audio = 1-F(value, 1024*K)
        for m in range(4):
            mean = audio if m == 2 else context["means"][m]
            delta = mean-context["thresholds"][m]
            need(delta >= 0, "final exact original32 floor")
            floors.append({"video_id": context["video_id"], "modality": m, "mean": qpair(mean),
                           "original_floor": qpair(context["thresholds"][m]),
                           "slack": qpair(delta), "passed": True})
    return raw, {"schema": "shared-audio-integer-residual-proposal.v1", "available": True,
        "nonempty": any(d), "baseline_checkpoint": BASE_SHA, "d": d,
        "normalized_pairs": normalized, "PCM_residual_sha256": sha(raw),
        "PCM_residual_norm_squared": norm2, "head_bias_norm_squared": None,
        "all15_bin_sums": [0]*15, "all152_no_clip_by_original_box": True,
        "occurrences": rows, "D_min": min(r["SSE_gain"] for r in rows),
        "occurrences_with_negative_gain": sum(r["SSE_gain"] < 0 for r in rows),
        "every_occurrence_improvement_required": False, "same_law32_floors": floors,
        "historical_uniform_strict_B": False, "other_three_uniform_means_unchanged": True,
        "actual_bias_realization": None, "actual_full_tree_acceptance": None, "adoption": False}


def main():
    global OUT, DATA_ROOT, LOG
    exit_code, created, runtime = 1, False, None
    source_digest = input_digest = None
    try:
        runtime = limits()
        need(len(sys.argv) == 5, "source-SHA input-SHA Git-data-root new-output-dir")
        source_digest, input_digest = sys.argv[1:3]
        DATA_ROOT = safe_directory(os.path.abspath(sys.argv[3]))
        OUT = os.path.abspath(sys.argv[4])
        need(os.path.normpath(sys.argv[3]) == DATA_ROOT and os.path.normpath(sys.argv[4]) == OUT
             and not OUT.startswith(DATA_ROOT+"/") and OUT != DATA_ROOT, "external create-only output root")
        safe_directory(os.path.dirname(OUT))
        source_path = os.path.abspath(__file__)
        source_size = os.lstat(source_path).st_size
        source_raw, source_version = read_fixed(source_path, source_size, source_digest, CAPS["source.original.py"])
        input_raw = sys.stdin.buffer.read(INPUT_CAP+1)
        need(0 < len(input_raw) <= INPUT_CAP and sha(input_raw) == input_digest, "complete fixed INPUT")
        spec = parse(input_raw)
        os.mkdir(OUT, 0o700)
        created = True
        save("source.original.py", source_raw, True)
        save("input.original.json", input_raw, True)
        LOG = os.open(os.path.join(OUT, "SEARCH.jsonl"), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        data, pairs, bank, floors, quality = admit(spec)
        problem = build_problem(data, pairs, bank, floors, quality)
        save("PROBLEM.json", json_problem(problem))
        save("BRANCH.json", {"schema": "shared-audio-whole-box-branch.v1",
            "uniform_audio_nonminimum": problem["uniform"], "rows": problem["branch"],
            "failure_does_not_prove_infeasibility": True, "fallback_enabled": False})
        REPORT["whole_box_uniform_branch"] = problem["uniform"]
        baseline = {"schema": "shared-audio-baseline.v1", "checkpoint_sha256": BASE_SHA,
            "functional_identity": BASE_ID, "original_Q32_interval": problem["baseline_interval"],
            "actual152_SSE_quality_checks": WORK["SSE_sample_words"] == 2432000,
            "32_floor_origin_reconciled": True, "other_modality_target_scores_recomputed": False,
            "original_floor_checkpoint": FLOOR_SHA, "fixed_law_denominator": 8192,
            "exact_current_means": [[qpair(q) for q in c["means"]] for c in problem["contexts"]],
            "fixed_uniform_means": [[qpair(q) for q in c["mu"]] for c in problem["contexts"]],
            "cached_sources_or_models_imported": False}
        if not problem["uniform"]:
            REPORT.update(status="UNKNOWN_UNIFORM_BRANCH_NOT_PROVED", candidate_available=False)
            lines, residual = [], bytes(32000)
            coefficients = {"available": False, "reason": "whole-box branch not proved", "d": None}
            candidate = {"available": False, "adoption": False, "search_executed": False}
            gap = {"available": False, "reason": "uniform branch not proved", "additional_exp_calls": 0}
        else:
            beta = make_beta(problem)
            before, after, lines = search_once(problem, beta)
            log_two = log_unit(F(2), WORK)
            before_J, after_J = objective_enclosure(before["box"], log_two), objective_enclosure(after["box"], log_two)
            saved_interval = problem["baseline_interval"]["ce_interval"]
            old_lo, old_hi = endpoint(saved_interval["lower"]), endpoint(saved_interval["upper"])
            need(before_J[0] <= old_hi+F(1, 1 << 33) and before_J[1] >= old_lo-F(1, 1 << 33),
                 "independent unquantized baseline overlaps original Q32-error enclosure")
            baseline.update(analytic_J_interval=[qpair(v) for v in before_J],
                scaled_partition_grid=[str(v) for v in before["box"]],
                beta_intervals_grid=[[str(v) for v in b] for b in beta],
                original_Q32_error_overlap_verified=True)
            residual, candidate = candidate_record(problem, after)
            changed = after["d"] != [0]*64
            gain = (after_J[0]-before_J[1], after_J[1]-before_J[0]) if changed else (F(0), F(0))
            candidate.update(analytic_J_interval=[qpair(v) for v in after_J],
                analytic_CE_gain_interval=[qpair(v) for v in gain],
                final_scaled_partition_grid=[str(v) for v in after["box"]],
                final152_weighted_terms_grid=[[str(v) for v in a] for a in after["terms"]],
                strict_unquantized_descent_by_partition=changed,
                ideal_zero_width_preflight=changed and gain[0] > F(1, 1 << 31),
                future_new_Q32_width_upper_budget=qpair(gain[0]-F(1, 1 << 31)-(old_hi-old_lo)),
                actual_new_Q32_width=None, sufficient_actual_width_preflight=None,
                future_actual_Q32_gate_still_required=True)
            coefficients = {"available": True, "orientation": "e_i-minus-e_j", "d": after["d"],
                            "normalized_pairs": candidate["normalized_pairs"], "box": problem["box"]}
            gap = continuous_gap(problem, after, after_J)
            REPORT.update(status="INTEGER_RESIDUAL_PROPOSED" if changed else "NO_PROVEN_IMPROVEMENT_ONE_SWEEP",
                          candidate_available=changed, completed_incumbent_d=list(after["d"]))
        save("BASELINE.json", baseline)
        save("LINES.json", {"complete": True, "coordinate_order": list(range(64)),
             "completed": len(lines), "lines": lines, "overlap_means_unknown_sign": True})
        save("COEFFICIENTS.json", coefficients)
        save("RESIDUAL.i16le", residual, True)
        save("CANDIDATE.json", candidate)
        save("GAP.json", gap)
        close_log()
        for relative, original in PHYSICAL.items():
            _, version = read_fixed(os.path.join(DATA_ROOT, relative), original["bytes"], original["sha256"],
                                    4 << 20, True)
            need(version == original["version"], "full postread original physical version")
        _, version = read_fixed(source_path, source_size, source_digest, CAPS["source.original.py"], True)
        need(version == source_version, "source stable after search")
        REPORT.update(complete=True, physical_inputs_after_verified=True,
                      no_atomic_snapshot_claimed=True, logical_originals=43, physical_files=10,
                      scientifically_valid_only_with_complete_publication=True)
        exit_code = 0
    except BudgetExceeded as exc:
        REPORT.update(status="UNKNOWN_BUDGET", failure=str(exc), candidate_available=False)
        exit_code = 2
    except Rejected as exc:
        unknown = str(exc) in ("rational bit limit", "grid magnitude limit", "unresolved positive exponential")
        REPORT.update(status="UNKNOWN_ARITHMETIC_DOMAIN" if unknown else "REJECTED_DATA_OR_DOMAIN",
                      failure=str(exc), candidate_available=False)
        exit_code = 2 if unknown else 1
    except Exception as exc:
        REPORT.update(status="FAILED", failure=type(exc).__name__+": "+str(exc)[:1024], candidate_available=False)
        exit_code = 1
    finally:
        if created:
            try:
                close_log()
                REPORT.update(runtime=runtime, source_sha256=source_digest, input_sha256=input_digest,
                    wall_seconds=time.monotonic()-START_WALL, cpu_seconds=time.process_time()-START_CPU,
                    observed_maxrss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                    complete_query_rows=LOG_ROWS, complete_query_bytes=LOG_BYTES)
                save("RESULT.json", REPORT)
                save("RECEIPT.json", {"schema": "shared-audio-ci-receipt.v1", "exit_code": exit_code,
                    "complete_search_report": REPORT["complete"], "adoption": False,
                    "wall_seconds": time.monotonic()-START_WALL, "cpu_seconds": time.process_time()-START_CPU,
                    "runtime": runtime, "source_sha256": source_digest, "input_sha256": input_digest,
                    "physical_reads": PHYSICAL, "logical_original_bytes": 12002377,
                    "partial_output_on_failure_preserved": True, "full103_acceptance_authenticated_here": False})
                names = sorted(os.listdir(OUT))
                need(set(names) <= set(CAPS), "no unexpected output names")
                if exit_code == 0:
                    need(set(WRITTEN) == set(CAPS)-{"ARTIFACT_MANIFEST.json"} and set(names) == set(WRITTEN),
                         "all fifteen completed products before manifest")
                missing = sorted(set(names)-set(WRITTEN))
                save("ARTIFACT_MANIFEST.json", {"schema": "shared-audio-ci-artifacts.v1",
                    "complete": exit_code == 0 and REPORT["complete"], "manifest_excludes_itself": True,
                    "expected_success_file_count_including_manifest": 16,
                    "files": [{"name": name, **pin} for name, pin in sorted(WRITTEN.items())],
                    "total_before_manifest": sum(x["bytes"] for x in WRITTEN.values()),
                    "unbound_partial_output_names": missing, "adoption": False})
            except Exception as exc:
                exit_code = 2
                REPORT["publication_failure"] = type(exc).__name__+": "+str(exc)[:512]
    print(json.dumps({"schema": "shared-audio-ci-terminal.v1", "exit_code": exit_code,
                      "status": REPORT["status"], "complete": REPORT["complete"],
                      "output_root": OUT, "adoption": False}, sort_keys=True, separators=(",", ":")), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
