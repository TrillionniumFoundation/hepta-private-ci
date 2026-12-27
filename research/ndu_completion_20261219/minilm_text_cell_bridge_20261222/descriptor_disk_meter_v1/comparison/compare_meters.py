"""Read-only old/new whole-root meter comparison; no compiler, Owner or model."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import time
import types

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
SOURCE = ROOT / "source_v3"
PYTHON = Path("/usr/bin/python3.12")
PAYLOAD_PINS = {"byte_inputs":{"bytes":9429,"sha256":"a1bc43c3ea8e66b30a7be4d191e67774215c1eba0ab1a6fd3c0ba955509d9f65"},"old_meter":{"bytes":11455,"sha256":"79294d3a60c2118b8f5a2c99b9d28424cb6d46bf482ffdea90804289cc26dac0"},"new_meter":{"bytes":18767,"sha256":"08e08469a24d36d6c17bb9890666acc5292059f71a17a5ea505ee9d7be3d27e9"}}
FREEZE_PIN = {"bytes":3388,"sha256":"a11a8e39bbf88c6ccd9d04e5921a180f70cdbb928ba1bcd8b62752c407d110c1"}
PYTHON_PIN = {"bytes":8014048,"sha256":"665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"}
IO = {"opens": 0, "closes": 0, "read_calls": 0, "requested_bytes": 0,
      "returned_bytes": 0, "cleanup_errors": []}
START_NS = time.monotonic_ns()
START = time.monotonic()
WORK = START + 240
FINAL = START + 280
READ_CAP = 32 << 20
SINGLE_CAP = 16 << 20


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def check(deadline):
    need(time.monotonic() < deadline, "comparison_absolute_deadline")


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def no_duplicates(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "duplicate_JSON_key")
        value[key] = item
    return value


def decode(raw):
    def reject(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicates,
                      parse_constant=reject)


def read(path, expected, deadline):
    check(deadline)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_input")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         0 <= before.st_size <= SINGLE_CAP, "ordinary_bounded_input")
    need(type(expected) is dict and set(expected) == {"bytes", "sha256"} and
         type(expected["bytes"]) is int and expected["bytes"] == before.st_size,
         "fixed_whole_input_length")
    need(IO["opens"] < 128, "bounded_input_opens")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    IO["opens"] += 1
    primary = None
    chunks, total = [], 0
    try:
        need(stamp(os.fstat(fd)) == stamp(before), "opened_input_identity")
        while total < before.st_size:
            check(deadline)
            amount = min(1 << 20, before.st_size - total)
            need(IO["read_calls"] < 8192 and
                 IO["requested_bytes"] + amount <= READ_CAP, "bounded_input_reads")
            IO["read_calls"] += 1
            IO["requested_bytes"] += amount
            raw = os.read(fd, amount)
            IO["returned_bytes"] += len(raw)
            need(0 < len(raw) <= amount, "complete_input_prefix")
            chunks.append(raw)
            total += len(raw)
        need(IO["read_calls"] < 8192 and IO["requested_bytes"] < READ_CAP, "input_EOF_budget")
        IO["read_calls"] += 1
        IO["requested_bytes"] += 1
        extra = os.read(fd, 1)
        IO["returned_bytes"] += len(extra)
        need(extra == b"" and stamp(os.fstat(fd)) == stamp(before), "complete_input_EOF_identity")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
            IO["closes"] += 1
        except BaseException as exc:
            IO["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise
    need(stamp(path.lstat()) == stamp(before), "input_after_identity")
    raw = b"".join(chunks)
    need(pin(raw) == expected, "whole_input_pin")
    return raw, {"path": str(path), "pin": expected, "metadata": stamp(before)}


def snapshot(deadline):
    check(deadline)
    raw, freeze = read(SOURCE / "SOURCE_FREEZE.json", FREEZE_PIN, deadline)
    value = decode(raw)
    need(value["schema"] == "hepta.minilm.qualification-freeze.v1" and
         value["source_root"] == str(SOURCE) and len(value["files"]) == 24,
         "original_24_source_freeze")
    actual = list(SOURCE.iterdir())
    need(len(actual) == 25 and {p.name for p in actual} ==
         set(value["files"]) | {"SOURCE_FREEZE.json"}, "exact_original_source_inventory")
    rows, texts = {"SOURCE_FREEZE.json": freeze}, {}
    for name, expected in sorted(value["files"].items()):
        need(Path(name).name == name, "flat_source_basename")
        raw, rows[name] = read(SOURCE / name, expected, deadline)
        if name in ("byte_inputs.py", "minilm_disk.py"):
            texts[name] = raw
    _, rows["controller_python"] = read(PYTHON, PYTHON_PIN, deadline)
    return rows, texts


def run():
    result = {"schema": "hepta.minilm.meter-fd-comparison.v1", "complete": False,
        "first_error": None, "cleanup_errors": [], "source_before": {}, "source_after": {},
        "payloads": PAYLOAD_PINS, "module_definition_execs": 0,
        "full_root_scans_attempted": 0, "full_root_scans_returned": 0,
        "old": None, "new": None, "equal": None, "io": IO,
        "compiler_invocations": 0, "Owner_runs": 0, "model_calls": 0,
        "explicit_filesystem_writes": 0, "network_calls": 0,
        "scope": "Two complete strict sampled walks; no atomic snapshot or reservation claim."}
    modules = []
    before = texts = None
    bio = None
    try:
        need(__debug__ and sys.flags.isolated == sys.flags.no_site ==
             sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little",
             "isolated_readonly_startup")
        raw = sys.stdin.buffer.read((128 << 10) + 1)
        need(0 < len(raw) <= 128 << 10, "bounded_request_stdin")
        cfg = decode(raw)
        need(type(cfg) is dict and set(cfg) == {"schema", "approved", "payloads"} and
             cfg["schema"] == "hepta.minilm.meter-fd-comparison-input.v1" and
             cfg["approved"] is True and set(cfg["payloads"]) == set(PAYLOAD_PINS),
             "Root_approved_exact_comparison_request")
        codes, source_bytes = {}, {}
        for key in ("byte_inputs", "old_meter", "new_meter"):
            item = cfg["payloads"][key]
            need(type(item) is dict and set(item) == {"encoding", "content"} and
                 item["encoding"] == "utf-8" and type(item["content"]) is str,
                 "exact_source_payload")
            data = item["content"].encode("utf-8")
            need(pin(data) == PAYLOAD_PINS[key], "frozen_comparison_source:" + key)
            source_bytes[key] = data
            codes[key] = compile(data, "bundle-member:" + key + ".py", "exec",
                                 dont_inherit=True, optimize=0)
        before, texts = snapshot(WORK)
        result["source_before"] = before
        need(texts["byte_inputs.py"] == source_bytes["byte_inputs"] and
             texts["minilm_disk.py"] == source_bytes["old_meter"],
             "actual_original_sources_match_comparison_parents")
        need("byte_inputs" not in sys.modules, "helper_module_not_preloaded")
        bio = types.ModuleType("byte_inputs")
        bio.__file__ = str(SOURCE / "byte_inputs.py")
        sys.modules["byte_inputs"] = bio
        exec(codes["byte_inputs"], bio.__dict__)
        result["module_definition_execs"] += 1
        for key, name in (("old_meter", "comparison_original_meter"),
                          ("new_meter", "comparison_descriptor_meter")):
            need(name not in sys.modules, "comparison_module_not_preloaded")
            module = types.ModuleType(name)
            module.__file__ = "bundle-member:" + key + ".py"
            sys.modules[name] = module
            modules.append((key, module))
            exec(codes[key], module.__dict__)
            result["module_definition_execs"] += 1
            need(module.ROOT == ROOT and module.NEW_ROOT_LIMIT == 12 * 1024 ** 3 and
                 module.MINIMUM_FREE == 12 * 1024 ** 3 and
                 module.AGGREGATE_LIMIT == 20 * 1024 ** 3 and
                 module.ACTIVE_ROOTS == {"minilm": ROOT} and module.RETAINED_ROOTS == {},
                 "same_root_and_original_disk_gates")
        for key, module in modules:
            check(WORK)
            meter = module.WorkerDisk(FINAL)
            saved = {"wall_ns": None, "bytes": None, "report": None}
            result["old" if key == "old_meter" else "new"] = saved
            started = finished = None
            try:
                meter.check_free(WORK, "comparison_before_" + key, force=True)
                result["full_root_scans_attempted"] += 1
                started = time.monotonic_ns()
                total = meter.sample(ROOT, deadline=WORK, strict=True)
                finished = time.monotonic_ns()
                result["full_root_scans_returned"] += 1
                saved["bytes"] = total
                need(meter.samples_attempted == meter.samples_completed == 1 and
                     meter.last["complete"] is True and not meter.last["first_error"],
                     "one_complete_strict_root_scan")
                meter.check_free(WORK, "comparison_after_" + key, force=True)
            finally:
                if started is not None:
                    saved["wall_ns"] = (time.monotonic_ns() if finished is None else finished) - started
                saved["report"] = meter.report()
        left = result["old"]["report"]["last"]["roots"]["minilm"]
        right = result["new"]["report"]["last"]["roots"]["minilm"]
        fields = ("root", "strict", "entries", "directories", "bytes", "vanished",
                  "metadata_sha256", "active_feature_sockets")
        result["equal"] = {field: left[field] == right[field] for field in fields}
        result["equal"]["license_identities"] = (
            result["old"]["report"]["license_identities"] ==
            result["new"]["report"]["license_identities"])
        need(all(result["equal"].values()) and left["vanished"] == 0 and
             result["old"]["bytes"] == result["new"]["bytes"], "full_scan_semantic_equality")
        result["timing"] = {"old_ns": result["old"]["wall_ns"],
            "new_ns": result["new"]["wall_ns"],
            "difference_ns": result["old"]["wall_ns"] - result["new"]["wall_ns"],
            "ratio_numerator": result["old"]["wall_ns"],
            "ratio_denominator": result["new"]["wall_ns"],
            "speedup_is_observed_not_an_admission_gate": True}
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if before is not None:
            try:
                after, _ = snapshot(FINAL)
                result["source_after"] = after
                need(before == after, "all_25_original_sources_and_controller_unchanged")
            except BaseException as exc:
                result["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
        if bio is not None:
            result["meter_helper_io"] = dict(bio.IO)
            result["cleanup_errors"].extend(bio.CLEANUP)
        result["cleanup_errors"].extend(IO["cleanup_errors"])
        if IO["opens"] != IO["closes"]:
            result["cleanup_errors"].append({"type": "OpenCloseMismatch", "message": str(IO)})
        result["elapsed_ns"] = time.monotonic_ns() - START_NS
        result["complete"] = (result["first_error"] is None and not result["cleanup_errors"] and
            result["full_root_scans_attempted"] == result["full_root_scans_returned"] == 2 and
            result["module_definition_execs"] == 3)
        raw = (json.dumps(result, ensure_ascii=True, sort_keys=True,
                         separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        need(len(raw) <= 128 << 10, "comparison_stdout_bound")
        need(sys.stdout.buffer.write(raw) == len(raw), "complete_comparison_stdout")
        sys.stdout.buffer.flush()
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(run())
