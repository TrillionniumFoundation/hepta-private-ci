"""One bounded adaptation batch for an existing proved HIA image.

Read the fixed prior Python RESULT; independently derive Fraction laws and
boundary expectations. Reuse the original run_native_batch exactly once.
No reference-suite rerun, compilation, prover, RNG, or model invocation.
"""
from __future__ import annotations
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import platform
import stat
import struct
import sys
import traceback
import zipfile
from fractions import Fraction

MAX_BYTES = 8 * 1024 * 1024
MAX_FILES = 64
NAMES = ("uniform_02_words", "all_minimum", "all_maximum", "unequal_five",
         "small_stop_lead", "exact_count16_reduction",
         "one_large_0", "one_large_1", "one_large_2", "one_large_3",
         "one_large_4", "profile_spanning_coprime")
SIGNATURES = {"choose_output": {"params": ["u32"] * 6, "returns": ["u32"]}}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def exception_text():
    return "".join(traceback.TracebackException.from_exception(
        sys.exc_info()[1], capture_locals=False, max_group_width=sys.maxsize,
        max_group_depth=sys.maxsize).format())

def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def finite_float(word):
    value = float(word)
    need(math.isfinite(value), "nonfinite JSON number")
    return value

def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_float=finite_float,
                      parse_constant=lambda _: need(False, "nonfinite JSON literal"))

def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns)

def read(path, limit=MAX_BYTES):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical input path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size <= limit, "bounded regular single-link input")
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "input open race")
        raw = stream.read(limit + 1)
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "input read race")
    need(len(raw) == before.st_size and stamp(path.lstat()) == stamp(before), "input changed")
    return raw, list(stamp(before))

def pinned(path, identity):
    raw, observed = read(path)
    need(digest(raw) == identity, "input identity: " + str(path))
    return raw, observed

def write(path, raw):
    need(type(raw) is bytes, "immutable output bytes")
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        need(stream.write(raw) == len(raw), "short output write")
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read(path)[0] == raw, "output readback")

def inventory(root):
    def scan_error(error):
        raise error
    need(stat.S_ISDIR(root.lstat().st_mode), "output root type")
    files = {}
    total = 0
    for directory, dirs, names in os.walk(root, followlinks=False, onerror=scan_error):
        need(stat.S_ISDIR(Path(directory).lstat().st_mode), "directory type")
        for name in dirs:
            need(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), "directory link")
        for name in sorted(names):
            path = Path(directory) / name
            raw, _ = read(path)
            relative = path.relative_to(root).as_posix()
            files[relative] = digest(raw)
            total += len(raw)
            need(len(files) <= MAX_FILES and total <= MAX_BYTES, "output capacity")
    return dict(sorted(files.items()))

def fraction_pair(value):
    need(type(value) is list and len(value) == 2
         and all(type(x) is str and x.isascii() and x.isdecimal() for x in value),
         "canonical positive Fraction pair")
    result = Fraction(int(value[0]), int(value[1]))
    need(result > 0 and value == [str(result.numerator), str(result.denominator)],
         "reduced positive Fraction")
    return result

def prepare_cases(result, binding):
    need(result["schema"] == "exact-policy-bridge-functional-checks-v1"
         and result["passed"] is True and result["HIA_native_execution"] is False,
         "prior reference result status")
    need(result["source_manifest_sha256"] == binding["reference_manifest_sha256"]
         and result["source_before_after"] == binding["reference_source_files"],
         "prior source identity")
    need(result["valid_cases"] == 12 and result["hia_u32_compatible_cases"] == 11
         and result["expected_rejections"] == 21 and result["model_calls"] == 0
         and result["random_samples"] == 0 and result["optimizer_calls"] == 0,
         "prior fixed scope")
    need(result["hia_u32_capacity_rejections"] == ["hia_capacity:profile_spanning_coprime"],
         "prior capacity rejection")
    rows = result["rows"]
    need(type(rows) is list and tuple(row["name"] for row in rows) == NAMES,
         "fixed 12-row order")
    cases, details, excluded = [], [], []
    for row in rows:
        raw = bytes.fromhex(row["raw_f32_le_hex"])
        need(len(raw) == 20 and raw.hex() == row["raw_f32_le_hex"], "F32 raw words")
        values = struct.unpack("<5f", raw)
        need(all(math.isfinite(x) and 2**-16 <= x <= 1 for x in values), "F32 domain")
        exact = tuple(Fraction(x) for x in values)
        probabilities = tuple(Fraction(1, 16) + Fraction(11, 16) * x / sum(exact)
                              for x in exact)
        need(tuple(fraction_pair(x) for x in row["expected_probabilities"]) == probabilities,
             "independent F32/Fraction probabilities")
        minimum = math.lcm(16, *(p.denominator for p in probabilities))
        law = row["hia_u32_law"]
        detail = {"name": row["name"], "raw_f32_le_hex": raw.hex(),
                  "probabilities": [[str(p.numerator), str(p.denominator)]
                                    for p in probabilities],
                  "minimum_exact_multiple_of_16": minimum}
        if law is None:
            need(row["name"] == NAMES[-1] and minimum > 4294967280, "capacity rejection")
            excluded.append({**detail, "HIA_calls": 0, "reason": "u32 denominator capacity"})
            continue
        need(type(law) is dict and set(law) == {"masses", "denominator"}, "law fields")
        masses, denominator = law["masses"], law["denominator"]
        need(type(masses) is list and len(masses) == 5
             and all(type(n) is int and 0 <= n <= 0xffffffff for n in masses),
             "exact five u32 masses")
        need(type(denominator) is int and denominator == minimum
             and 16 <= denominator <= 4294967280 and denominator % 16 == 0
             and sum(masses) == denominator
             and all(denominator//16 <= n <= 3*denominator//4 for n in masses),
             "existing HIA ABI bounds")
        need(tuple(Fraction(n, denominator) for n in masses) == probabilities,
             "exact saved HIA law")
        prefix = 0
        records = []
        for action, count in enumerate(masses):
            for endpoint, rank in (("first", prefix), ("last", prefix + count - 1)):
                u, cumulative, expected = Fraction(rank, denominator), Fraction(0), None
                for index, probability in enumerate(probabilities):
                    cumulative += probability
                    if u < cumulative:
                        expected = index
                        break
                need(expected == action, "independent Fraction inverse-CDF")
                cases.append({"function": "choose_output", "arguments": masses + [rank],
                              "expected": {"status": "returned", "values": [expected]}})
                records.append({"call_index": len(cases)-1, "action": action,
                                "endpoint": endpoint, "rank": rank,
                                "expected": expected})
            prefix += count
        details.append({**detail, "hia_u32_law": law, "boundaries": records})
    need(len(details) == 11 and len(excluded) == 1 and len(cases) == 110,
         "fixed 11 x 5 x 2 batch")
    return cases, {"admitted": details, "excluded": excluded, "calls": 110}

def check_return(value, cases, elf_sha256):
    need(type(value) is dict and value.get("status") == "returned"
         and value.get("termination_confirmed") is True and value.get("started") is True
         and type(value.get("returncode")) is int and value["returncode"] == 0,
         "original native caller terminal")
    need(value["stderr_sha256"] == hashlib.sha256(b"").hexdigest(), "native stderr")
    report = value["report"]
    need(report["schema"] == "hepta.hia.agent.native-observation.v1"
         and report["artifact_sha256"] == elf_sha256 and report["complete"] is True
         and report["planned_cases"] == 110 and report["completed_cases"] == 110
         and report["measured_calls"] == 110 and report["warmup"] == 0
         and report["repetitions"] == 1, "native report scope")
    observations = report["observations"]
    need(type(observations) is list and len(observations) == 110, "native observations")
    for observed, expected in zip(observations, cases):
        need(observed["status"] == "returned" and observed["mismatch"] is False
             and type(observed["values"]) is list and len(observed["values"]) == 1
             and type(observed["values"][0]) is int
             and observed["values"] == expected["expected"]["values"], "native boundary result")

def archive(root):
    files = inventory(root)
    target = root.parent / (root.name + ".originals.zip")
    with target.open("xb") as stream:
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as output:
            for name in files:
                raw, _ = read(root / name)
                need(digest(raw) == files[name], "archive source changed")
                output.writestr(name, raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(target.stat().st_size <= MAX_BYTES, "archive capacity")
    with zipfile.ZipFile(target) as source:
        need(source.namelist() == list(files), "archive exact namespace")
        for name, identity in files.items():
            need(digest(source.read(name)) == identity, "archive CRC/SHA")
    need(inventory(root) == files, "post-archive namespace/bytes")
    raw, _ = read(target)
    return {"archive": digest(raw), "members": len(files),
            "raw_bytes": sum(x["bytes"] for x in files.values()),
            "all_namespace_CRC_SHA_checked": True}

def main():
    need(len(sys.argv) == 3, "usage: check_hia_adapter.py REQUEST.json REQUEST_SHA256")
    request_path = Path(sys.argv[1])
    request_raw, request_info = read(request_path)
    need(hashlib.sha256(request_raw).hexdigest() == sys.argv[2], "request SHA")
    request = parse(request_raw)
    need(set(request) == {"schema", "source_manifest_sha256", "reference_result", "output"}
         and request["schema"] == "exact-policy-hia-adapter-request-v1", "request fields")
    here = Path(__file__).resolve().parent
    manifest_raw, manifest_info = read(here / "SOURCE_MANIFEST.json")
    need(hashlib.sha256(manifest_raw).hexdigest() == request["source_manifest_sha256"],
         "new source manifest")
    manifest = parse(manifest_raw)
    need(manifest["schema"] == "exact-policy-hia-adapter-source-v1"
         and set(manifest["files"]) == {"check_hia_adapter.py", "PROTOCOL.json", "SOURCE_BINDINGS.json"},
         "source closure")
    originals, before = {}, {str(request_path): {**digest(request_raw), "stamp": request_info}}
    for name, identity in manifest["files"].items():
        raw, info = pinned(here/name, identity)
        originals["source/"+name] = raw
        before[str(here/name)] = {**digest(raw), "stamp": info}
    originals["source/SOURCE_MANIFEST.json"] = manifest_raw
    before[str(here/"SOURCE_MANIFEST.json")] = {**digest(manifest_raw), "stamp": manifest_info}
    binding = parse(originals["source/SOURCE_BINDINGS.json"])
    need(set(request["reference_result"]) == {"path", "bytes", "sha256"}, "reference descriptor")
    ref = request["reference_result"]
    need({k:ref[k] for k in ("bytes","sha256")} == binding["reference_result"], "fixed reference")
    raw, info = pinned(ref["path"], binding["reference_result"])
    originals["inputs/reference_RESULT.original.json"] = raw
    before[ref["path"]] = {**digest(raw), "stamp": info}
    result = parse(raw)
    for name, identity in binding["caller_sources"].items():
        path = str(Path(binding["installed_package_root"])/"hepta"/name)
        raw, info = pinned(path, identity)
        originals["caller/"+name] = raw
        before[path] = {**digest(raw), "stamp": info}
    elf, info = pinned(binding["elf"]["path"], {k:binding["elf"][k] for k in ("bytes","sha256")})
    originals["inputs/candidate_ELF.original"] = elf
    before[binding["elf"]["path"]] = {**digest(elf), "stamp": info}
    output = Path(request["output"])
    need(output.is_absolute() and output.parent.resolve(strict=True)/output.name == output
         and not output.exists() and not output.is_symlink(), "new canonical output")
    need(all(not Path(path).is_relative_to(output) and not output.is_relative_to(Path(path).parent)
             for path in before), "output separated from all source/input directories")
    for suffix in (".originals.zip", ".ARCHIVE_RECEIPT.json"):
        future = output.parent/(output.name+suffix)
        need(not future.exists() and not future.is_symlink(), "create-only archive")
    os.umask(0o077)
    output.mkdir(mode=0o700)
    attempted, observed, passed, errors, after = False, None, False, [], {}
    try:
        for name, raw in originals.items():
            write(output/name, raw)
        write(output/"REQUEST.original.json", request_raw)
        write(output/"SOURCE_INPUT_BEFORE.json", canonical(before))
        write(output/"ENVIRONMENT.json", canonical({"python": platform.python_version(),
              "executable": sys.executable, "machine": platform.machine(),
              "platform": sys.platform, "byteorder": sys.byteorder}))
        need(sys.platform == "linux" and platform.machine() == "x86_64"
             and sys.byteorder == "little", "existing ELF host ABI")
        cases, oracle = prepare_cases(result, binding)
        write(output/"FRACTION_ORACLE.json", canonical(oracle))
        write(output/"NATIVE_CASES.json", canonical(cases))
        need(not any(n == "hepta" or n.startswith("hepta.") for n in sys.modules), "fresh caller import")
        sys.path.insert(0, binding["installed_package_root"])
        caller = importlib.import_module("hepta.hia_agent_runner")
        for name in binding["caller_sources"]:
            module_name = "hepta" if name == "__init__.py" else "hepta."+name[:-3]
            module = sys.modules[module_name]
            need(Path(module.__file__).resolve() ==
                 Path(binding["installed_package_root"])/"hepta"/name, "original module origin")
        write(output/"CALL_INTENT.json", canonical({"original_caller_batches": 1,
              "calls": 110, "warmup": 0, "repetitions": 1,
              "timeout_ms": 30000, "memory_bytes": 268435456,
              "capacity_rejected_case_not_called": NAMES[-1]}))
        attempted = True
        observed = caller.run_native_batch(elf, SIGNATURES, cases, warmup=0,
                    repetitions=1, timeout_ms=30000, memory_bytes=268435456)
        write(output/"CALLER_RETURN.original_value.json", canonical(observed))
        check_return(observed, cases, binding["elf"]["sha256"])
        passed = True
    except BaseException:
        trace = exception_text()
        errors.append(trace)
        sys.stderr.write(trace)
        write(output/"EXCEPTION.original.txt", trace.encode())
    try:
        for path in before:
            raw, info = read(path)
            after[path] = {**digest(raw), "stamp": info}
        need(after == before, "source/input identity changed")
    except BaseException:
        trace = exception_text()
        errors.append(trace)
        sys.stderr.write(trace)
        write(output/"POSTCHECK_EXCEPTION.original.txt", trace.encode())
        passed = False
    write(output/"SOURCE_INPUT_AFTER.json", canonical(after))
    hold = after != before or (attempted and
           (not isinstance(observed, dict) or observed.get("termination_confirmed") is not True))
    summary = {"schema": "exact-policy-hia-adapter-result-v1", "passed": passed and not hold,
               "hold_runtime": hold, "original_caller_batch_attempted": attempted,
               "fixed_admitted_laws": 11, "fixed_calls": 110, "native_returncode":
               observed.get("returncode") if isinstance(observed, dict) else None,
               "native_report_complete": isinstance(observed, dict) and isinstance(observed.get("report"), dict)
               and observed["report"].get("complete") is True,
               "source_input_unchanged": after == before, "errors": errors,
               "no_new_compilation_or_proof": True, "no_reference_suite_rerun": True,
               "no_RNG_or_model_or_performance_claim": True,
               "child_raw_streams_retained": False,
               "child_stream_SHA_and_original_caller_return_retained": observed is not None}
    write(output/"RESULT.json", canonical(summary))
    write(output/"FILE_MANIFEST.json", canonical({"files": inventory(output)}))
    try:
        need(not hold, "uncertain source or process identity; retain prefix without complete archive")
        receipt = archive(output)
        receipt.update({"schema": "exact-policy-hia-adapter-archive-v1",
                        "passed": summary["passed"], "source_manifest_sha256": request["source_manifest_sha256"],
                        "request_sha256": sys.argv[2], "output_files": inventory(output)})
        write(output.parent/(output.name+".ARCHIVE_RECEIPT.json"), canonical(receipt))
    except BaseException:
        trace = exception_text()
        sys.stderr.write(trace)
        write(output/"FINALIZATION_FAILURE.original.txt", trace.encode())
        return 1
    print(json.dumps({"passed": summary["passed"], "calls": 110,
                      "archive": receipt["archive"]}, sort_keys=True))
    return 0 if summary["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
