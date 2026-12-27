"""Post-closure Cargo target admission, with separate bounded I/O; no compiler/Owner/model."""
from hashlib import sha256
from pathlib import Path
import gzip
import json
import os
import stat
import sys
import time
import types

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
SOURCE = ROOT / "source_v3"
PRIOR = ROOT / "build_run_v2"
TARGET = PRIOR / "target"
CACHE = ROOT / "cargo_home"
OUTPUT = ROOT / "warm_target_admission_v1"
PYTHON = Path("/usr/bin/python3.12")
FREEZE_PIN = {"bytes":3388,"sha256":"a11a8e39bbf88c6ccd9d04e5921a180f70cdbb928ba1bcd8b62752c407d110c1"}
PYTHON_PIN = {"bytes":8014048,"sha256":"665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"}
PAYLOAD_PINS = {"byte_inputs":{"bytes":9429,"sha256":"a1bc43c3ea8e66b30a7be4d191e67774215c1eba0ab1a6fd3c0ba955509d9f65"},"new_meter":{"bytes":18767,"sha256":"08e08469a24d36d6c17bb9890666acc5292059f71a17a5ea505ee9d7be3d27e9"}}
PRIOR_NAMES = {
    "RESULT.json", "commands/cargo_worker_host_lib.argv.json",
    "commands/cargo_worker_host_lib.stdin.bin", "commands/cargo_worker_host_lib.stdout.bin",
    "commands/cargo_worker_host_lib.stderr.bin", "commands/cargo_worker_host_lib.receipt.json"}
READ_CAP, WRITE_CAP = 28 << 30, 128 << 20
START_NS, START = time.monotonic_ns(), time.monotonic()
WORK, FINAL = START + 1100, START + 1180
DECLARATIONS = {"compiled": 0, "definition_execs": 0}
IO = {"opens": 0, "closes": 0, "read_calls": 0, "requested_bytes": 0, "returned_bytes": 0,
      "write_calls": 0, "written_bytes": 0, "fsyncs": 0, "cleanup_errors": [],
      "walk_dir_opens": 0, "walk_dir_closes": 0, "walk_dir_live": 0, "walk_dir_peak": 0,
      "walk_scandir_opens": 0, "walk_scandir_closes": 0, "walk_next_calls": 0,
      "walk_names": 0, "walk_stat_calls": 0, "readlink_calls": 0, "readlink_bytes": 0}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def check(deadline):
    need(time.monotonic() < deadline, "target_admission_deadline")


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def duplicate_safe(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result


def decode(raw):
    def bad(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=duplicate_safe, parse_constant=bad)


def encode(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def read_link(path, parent_fd=None):
    raw = os.readlink(path, dir_fd=parent_fd).encode("utf-8")
    IO["readlink_calls"] += 1
    IO["readlink_bytes"] += len(raw)
    need(IO["readlink_calls"] <= 128 and IO["readlink_bytes"] <= 4096,
         "fixed_license_readlink_budget")
    return raw


def validate_pin(value, cap):
    need(type(value) is dict and set(value) == {"bytes", "sha256"} and
         type(value["bytes"]) is int and 0 <= value["bytes"] <= cap and
         type(value["sha256"]) is str and len(value["sha256"]) == 64 and
         all(c in "0123456789abcdef" for c in value["sha256"]), "bounded_selected_pin")


def read_file(path, deadline, cap, expected=None, keep=False, target_alias=False, parent_fd=None):
    check(deadline)
    need(path.is_absolute(), "absolute_admission_input")
    if parent_fd is None:
        need(not target_alias and path.resolve(strict=True) == path, "canonical_admission_input")
        before = path.lstat()
    else:
        need(target_alias and (path.is_relative_to(TARGET) or path.is_relative_to(CACHE)),
             "anchored_warm_payload_only")
        before = os.stat(path.name, dir_fd=parent_fd, follow_symlinks=False)
        IO["walk_stat_calls"] += 1
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap and
         (before.st_nlink == 1 or (target_alias and (path.is_relative_to(TARGET) or path.is_relative_to(CACHE)) and
                                   before.st_nlink > 1)), "bounded_regular_admission_input")
    if expected is not None:
        validate_pin(expected, cap)
        need(before.st_size == expected["bytes"], "selected_input_size")
    need(IO["opens"] < 201000, "admission_file_open_cap")
    fd = os.open(path if parent_fd is None else path.name,
                 os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent_fd)
    IO["opens"] += 1
    primary = None
    digest, chunks, total = sha256(), [], 0
    try:
        need(stamp(os.fstat(fd)) == stamp(before), "opened_admission_identity")
        while total < before.st_size:
            check(deadline)
            amount = min(1 << 20, before.st_size - total)
            need(IO["read_calls"] < 500000 and
                 IO["requested_bytes"] + amount <= READ_CAP, "admission_read_budget")
            IO["read_calls"] += 1
            IO["requested_bytes"] += amount
            data = os.read(fd, amount)
            IO["returned_bytes"] += len(data)
            need(0 < len(data) <= amount, "admission_full_content_prefix")
            total += len(data)
            digest.update(data)
            if keep:
                chunks.append(data)
        need(IO["read_calls"] < 500000 and IO["requested_bytes"] < READ_CAP,
             "admission_EOF_budget")
        IO["read_calls"] += 1
        IO["requested_bytes"] += 1
        data = os.read(fd, 1)
        IO["returned_bytes"] += len(data)
        need(data == b"" and stamp(os.fstat(fd)) == stamp(before),
             "admission_complete_EOF_identity")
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
    after = path.lstat() if parent_fd is None else os.stat(
        path.name, dir_fd=parent_fd, follow_symlinks=False)
    if parent_fd is not None:
        IO["walk_stat_calls"] += 1
    need(stamp(after) == stamp(before), "admission_input_after_identity")
    actual = {"bytes": total, "sha256": digest.hexdigest()}
    need(expected is None or actual == expected, "admission_whole_input_pin")
    return b"".join(chunks), {"path": str(path), "pin": actual, "metadata": stamp(before)}


def source_snapshot(deadline):
    raw, freeze = read_file(SOURCE / "SOURCE_FREEZE.json", deadline, 65536, FREEZE_PIN, True)
    data = decode(raw)
    need(data["source_root"] == str(SOURCE) and len(data["files"]) == 24,
         "original_source_v3_freeze")
    names = list(SOURCE.iterdir())
    need(len(names) == 25 and {p.name for p in names} ==
         set(data["files"]) | {"SOURCE_FREEZE.json"}, "original_source_v3_exact_inventory")
    rows, kept = {"SOURCE_FREEZE.json": freeze}, {}
    for name, expected in sorted(data["files"].items()):
        need(Path(name).name == name, "source_basename")
        retain = name in ("byte_inputs.py", "CACHE_PLAN.json", "CACHE_LINK_PAIRS.json")
        raw, rows[name] = read_file(SOURCE / name, deadline, 4 << 20, expected, retain)
        if retain:
            kept[name] = raw
    _, rows["controller_python"] = read_file(PYTHON, deadline, 16 << 20, PYTHON_PIN)
    return rows, kept


def failed_inputs(selected, deadline):
    need(type(selected) is dict and set(selected) ==
         {"accepted_by_Root", "normal_publication", "H", "manifest", "result", "owner_receipt"},
         "selected_closed_failure_fields")
    need(selected["accepted_by_Root"] is True and
         type(selected["normal_publication"]) is str and
         len(selected["normal_publication"]) == 40 and
         all(c in "0123456789abcdef" for c in selected["normal_publication"]) and
         selected["normal_publication"] != "0" * 40, "Root_accepted_original_failure")
    for key, cap in (("manifest", 1 << 20), ("result", 16 << 20), ("owner_receipt", 1 << 20)):
        validate_pin(selected[key], cap)
    h = selected["H"]
    need(type(h) is dict and type(h.get("exit_code")) is int and h["exit_code"] == 1 and
         type(h.get("job_id")) is str and bool(h["job_id"]) and h.get("host") == "desktop" and
         type(h.get("request_digest")) is str and len(h["request_digest"]) == 64 and
         all(c in "0123456789abcdef" for c in h["request_digest"]) and
         all(h.get(k) is True for k in
             ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof")) and
         h.get("timed_out") is False and h.get("cancelled") is False,
         "closed_original_H1_not_H_timeout")
    raw, mf = read_file(PRIOR / "MANIFEST.json", deadline, 1 << 20, selected["manifest"], True)
    manifest = decode(raw)
    need(type(manifest) is dict and set(manifest) == PRIOR_NAMES,
         "exact_six_original_manifest_members")
    rows, kept, total = {"MANIFEST.json": mf}, {}, 0
    for name in sorted(manifest):
        item = manifest[name]
        need(type(item) is dict and set(item) == {"pin", "metadata"}, "original_member_record")
        raw, row = read_file(PRIOR / name, deadline, 16 << 20, item["pin"], True)
        need(row["metadata"] == item["metadata"], "unchanged_original_member_metadata")
        rows[name], kept[name] = row, raw
        total += row["pin"]["bytes"]
        need(total <= 1 << 30, "original_member_bytes")
    need(rows["RESULT.json"]["pin"] == selected["result"] and
         rows["commands/cargo_worker_host_lib.receipt.json"]["pin"] == selected["owner_receipt"],
         "selected_result_and_original_receipt")
    result = decode(kept["RESULT.json"])
    receipt_name = "commands/cargo_worker_host_lib.receipt.json"
    receipt = decode(kept[receipt_name])
    need(result["schema"] == "hepta.minilm.qualification-result.v1" and
         result["stage"] == "build" and result["passed"] is False and result["tests"] == [] and
         result["source_freeze"] == FREEZE_PIN and len(result["commands"]) == 1 and
         result["first_error"] == {"type": "RuntimeError", "message": "actual_expected_exit"},
         "exact_unfinished_original_Cargo_stage")
    command = result["commands"][0]
    need(command["name"] == "cargo_worker_host_lib" and
         command["receipt_pin"] == rows[receipt_name]["pin"] and
         command["complete"] is False and receipt["schema"] == "ndu.owner.cargo-build-command.v3" and
         receipt["returncode"] == -9 and receipt["passed"] is False and
         receipt["first_error"] == {"type": "RuntimeError", "message": "absolute_deadline"} and
         receipt["cleanup_error"] is None and receipt["eof"] == {"stdout": True, "stderr": True} and
         all(receipt.get(k) is True for k in
             ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent")),
         "same_original_closed_deadline_Owner")
    argv = decode(kept["commands/cargo_worker_host_lib.argv.json"])
    need(argv["argv"] == command["argv"] == receipt["argv"] ==
         [str(ROOT.parent.parent / ".rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/cargo"),
          "test", "-p", "codex-hepta-infer-worker-host", "--lib", "--locked", "--offline",
          "--no-run", "--profile", "ci-test", "--target", "x86_64-unknown-linux-gnu",
          "-j1", "--message-format=json"] and
         argv["cwd"] == str(ROOT / "checkout_v1/codex-rs") and
         argv["stdin_bytes"] == 0 and argv["stdin_sha256"] == sha256(b"").hexdigest() and
         argv["environment_values_not_published"] is True and
         kept["commands/cargo_worker_host_lib.stdin.bin"] == b"",
         "original_Cargo_argv_cwd_and_stdin")
    for stream in ("stdout", "stderr"):
        p = rows["commands/cargo_worker_host_lib." + stream + ".bin"]["pin"]
        need(p["bytes"] == receipt["observed_bytes"][stream] ==
             receipt["retained_log_bytes"][stream] and
             p["sha256"] == receipt["observed_sha256"][stream], "original_full_stream_" + stream)
    return rows


def load_meter(payloads, helper):
    need(type(payloads) is dict and set(payloads) == set(PAYLOAD_PINS), "two_exact_payloads")
    codes = {}
    for name, expected in PAYLOAD_PINS.items():
        item = payloads[name]
        need(type(item) is dict and set(item) == {"encoding", "content"} and
             item["encoding"] == "utf-8" and type(item["content"]) is str,
             "exact_admission_payload")
        raw = item["content"].encode("utf-8")
        need(pin(raw) == expected and (name != "byte_inputs" or raw == helper),
             "whole_admission_payload_pin")
        codes[name] = compile(raw, "bundle-member:" + name + ".py", "exec",
                              dont_inherit=True, optimize=0)
        DECLARATIONS["compiled"] += 1
    need("byte_inputs" not in sys.modules and "warm_admission_meter" not in sys.modules,
         "admission_modules_not_preloaded")
    bio = types.ModuleType("byte_inputs")
    bio.__file__ = str(SOURCE / "byte_inputs.py")
    sys.modules["byte_inputs"] = bio
    exec(codes["byte_inputs"], bio.__dict__)
    DECLARATIONS["definition_execs"] += 1
    meter = types.ModuleType("warm_admission_meter")
    meter.__file__ = "bundle-member:new_meter.py"
    sys.modules[meter.__name__] = meter
    exec(codes["new_meter"], meter.__dict__)
    DECLARATIONS["definition_execs"] += 1
    need(meter.ROOT == ROOT and meter.NEW_ROOT_LIMIT == meter.MINIMUM_FREE == 12 << 30 and
         meter.AGGREGATE_LIMIT == 20 << 30, "unchanged_original_disk_gates")

    return bio, meter, warm_meter_class(meter)


def warm_meter_class(meter):
    need(meter.ROOT == ROOT and meter.NEW_ROOT_LIMIT == meter.MINIMUM_FREE == 12 << 30 and
         meter.AGGREGATE_LIMIT == 20 << 30, "same_original_disk_limits")
    class WarmDisk(meter.WorkerDisk):
        def license_link(self, path, relative, root, label, st, deadline):
            # Same two literal exceptions, charged to this independent reader.
            actual = path.relative_to(ROOT).as_posix()
            need(actual in (meter.COPY_LINK, meter.NEW_LINK) and
                 ((root == ROOT and label == "minilm") or
                  (root == CACHE and label == "warm_cache" and actual == meter.NEW_LINK)),
                 "only_original_literal_license_alias")
            raw = read_link(path)
            if actual == meter.COPY_LINK:
                need(pin(raw) == meter.COPY_PIN and path.resolve(strict=True).is_relative_to(
                    ROOT / "checkout_v1"), "original_source_license_alias")
            else:
                need(raw == b"../LICENSE", "original_generated_license_alias")
                target = path.parent.parent / "LICENSE"
                if label not in self.license_identities:
                    _, row = read_file(target, deadline, meter.LICENSE_PIN["bytes"],
                                       meter.LICENSE_PIN)
                    self.license_identities[label] = {"link": stamp(st), "target": row["metadata"]}
                old = self.license_identities[label]
                need(stamp(st) == old["link"] and stamp(target.lstat()) == old["target"],
                     "same_original_license_and_target")
            need(stamp(path.lstat()) == stamp(st), "original_license_after_metadata")

    return WarmDisk


def metadata_snapshot(root, label, meter_class, deadline):
    meter = meter_class(FINAL)
    meter.last = {"complete": False, "roots": {}, "first_error": None}
    started = time.monotonic_ns()
    count = meter.scan(root, label, deadline, True, 0)
    row = meter.last["roots"][label]
    need(row["complete"] is True and row["first_error"] is None and row["vanished"] == 0 and
         not row["cleanup_errors"] and count == row["bytes"], "complete_warm_metadata_snapshot")
    return {"path": str(root), "row": row, "wall_ns": time.monotonic_ns() - started,
            "license_identities": meter.license_identities}


