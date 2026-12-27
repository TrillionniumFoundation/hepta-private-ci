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


def hash_root(root, label, state, meter_class, deadline, expected=None):
    data = state["roots"][label]
    data["path"] = str(root)
    data["before"] = metadata_snapshot(root, label, meter_class, deadline)
    helper, digest, groups = meter_class(FINAL), sha256(), state["inode_groups"]
    need(root.resolve(strict=True) == root and root.parent.resolve(strict=True) == root.parent,
         "canonical_warm_root_and_parent")

    def named(fd, name):
        check(deadline)
        IO["walk_stat_calls"] += 1
        return os.stat(name, dir_fd=fd, follow_symlinks=False)

    def add(rel, metadata):
        digest.update((json.dumps([rel, metadata], ensure_ascii=True,
                                  separators=(",", ":")) + "\n").encode())

    def walk(parent_fd, name, path, depth):
        check(deadline)
        need(depth <= 64, "warm_directory_depth")
        before = named(parent_fd, name)
        need(stat.S_ISDIR(before.st_mode), "ordinary_warm_directory")
        fd, primary = open_dir(name, parent_fd), None
        try:
            need(stamp(os.fstat(fd)) == stamp(before), "warm_open_directory_identity")
            rel_dir = path.relative_to(root).as_posix()
            need(len(os.fsencode(rel_dir)) <= 4096, "warm_directory_path_bound")
            state["directories"] += 1
            need(state["directories"] <= 30000, "warm_directory_cap")
            key = str(before.st_dev) + ":" + str(before.st_ino)
            need(key not in state["directory_identities"], "no_repeated_warm_directory_inode")
            state["directory_identities"][key] = label + "/" + rel_dir
            state["manifest_entry_bytes"] += len(encode({rel_dir: stamp(before)}))
            need(state["manifest_entry_bytes"] <= 48 << 20, "warm_manifest_entry_bytes")
            data["directories"][rel_dir] = stamp(before)
            if expected is not None:
                need(expected["directories"].get(rel_dir) == stamp(before),
                     "repeat_directory_matches_original_inventory")
            add(rel_dir + "/", stamp(before))
            names, iterator, iterator_error = [], None, None
            try:
                iterator = os.scandir(fd)
                IO["walk_scandir_opens"] += 1
                while True:
                    check(deadline)
                    need(IO["walk_next_calls"] < 320000, "warm_scandir_next_cap")
                    IO["walk_next_calls"] += 1
                    try:
                        entry = next(iterator)
                    except StopIteration:
                        break
                    IO["walk_names"] += 1
                    need(IO["walk_names"] <= 260000 and entry.name not in (".", "..") and
                         "/" not in entry.name and "\x00" not in entry.name,
                         "warm_directory_name_bound")
                    names.append(entry.name)
            except BaseException as exc:
                iterator_error = exc
                raise
            finally:
                if iterator is not None:
                    try:
                        iterator.close()
                        IO["walk_scandir_closes"] += 1
                    except BaseException as exc:
                        IO["cleanup_errors"].append({"operation": "scandir_close",
                            "type": type(exc).__name__, "message": str(exc)})
                        if iterator_error is None:
                            raise
            need(len(names) == len(set(names)), "unique_directory_names")
            dirs, files = [], []
            for child in names:
                s = named(fd, child)
                (dirs if stat.S_ISDIR(s.st_mode) else files).append((child, s))
            for child, st in sorted(files, key=lambda pair: pair[0]):
                check(deadline)
                file_path = path / child
                rel = file_path.relative_to(root).as_posix()
                need(len(os.fsencode(rel)) <= 4096, "warm_relative_path_bound")
                state["entries"] += 1
                need(state["entries"] <= 100000, "warm_entry_cap")
                state["last_started_path"] = str(file_path)
                need(stamp(named(fd, child)) == stamp(st), "warm_named_file_start")
                if stat.S_ISLNK(st.st_mode):
                    helper.license_link(file_path, rel, root, label, st, deadline)
                    raw = read_link(child, fd)
                    need(len(raw) == st.st_size and stamp(named(fd, child)) == stamp(st),
                         "same_original_license_link")
                    item = {"kind": "symlink", "pin": pin(raw), "metadata": stamp(st)}
                else:
                    need(stat.S_ISREG(st.st_mode), "warm_regular_payload_only")
                    _, observed = read_file(file_path, deadline, 512 << 20,
                                            target_alias=True, parent_fd=fd)
                    need(observed["metadata"] == stamp(st), "warm_file_same_initial_stamp")
                    item = {"kind": "regular", "pin": observed["pin"], "metadata": observed["metadata"]}
                    inode = str(st.st_dev) + ":" + str(st.st_ino)
                    group = groups.setdefault(inode, {"metadata": stamp(st),
                        "pin": observed["pin"], "names": []})
                    need(group["metadata"] == stamp(st) and group["pin"] == observed["pin"],
                         "same_inode_whole_payload")
                    group["names"].append(label + "/" + rel)
                need(rel not in data["files"], "one_warm_file_name")
                if expected is not None and expected["files"].get(rel) != item:
                    state["mismatch"] = {"path": str(file_path), "actual": item,
                                         "expected": expected["files"].get(rel)}
                    raise ValueError("repeat_file_full_hash_or_metadata_mismatch")
                state["manifest_entry_bytes"] += len(encode({rel: item}))
                need(state["manifest_entry_bytes"] <= 48 << 20, "warm_manifest_entry_bytes")
                data["files"][rel] = item
                state["logical_bytes"] += st.st_size
                need(state["logical_bytes"] <= 12 << 30, "warm_roots_original_logical_ceiling")
                add(rel, stamp(st))
                state["files_completed"] += 1
            for child, st in sorted(dirs, key=lambda pair: pair[0]):
                need(stamp(named(fd, child)) == stamp(st), "warm_child_directory_start")
                walk(fd, child, path / child, depth + 1)
            need(stamp(os.fstat(fd)) == stamp(before) and
                 stamp(named(parent_fd, name)) == stamp(before), "warm_directory_parent_rejoin")
        except BaseException as exc:
            primary = exc
            raise
        finally:
            close_fd(fd, "dir", primary)

    parent_before = root.parent.lstat()
    parent_fd, primary = open_dir(root.parent), None
    try:
        need(stamp(os.fstat(parent_fd)) == stamp(parent_before), "warm_root_parent_identity")
        walk(parent_fd, root.name, root, 0)
        need(stamp(os.fstat(parent_fd)) == stamp(parent_before) and
             stamp(root.parent.lstat()) == stamp(parent_before), "warm_root_parent_after")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_fd(parent_fd, "dir", primary)
    data["content_metadata_sha256"] = digest.hexdigest()
    data["after"] = metadata_snapshot(root, label, meter_class, deadline)
    fields = ("root", "strict", "entries", "directories", "bytes", "vanished",
              "metadata_sha256", "active_feature_sockets")
    left, right = data["before"]["row"], data["after"]["row"]
    need(all(left[k] == right[k] for k in fields) and
         data["content_metadata_sha256"] == left["metadata_sha256"] and
         len(data["files"]) == left["entries"] and len(data["directories"]) == left["directories"] and
         sum(item["metadata"][6] for item in data["files"].values()) == left["bytes"],
         "complete_content_and_two_metadata_passes_join")
    data["complete"] = True


def original_cache_join(state, cache_plan, pair_plan):
    need(cache_plan["count"] == 2268 and cache_plan["total_bytes"] == 343508292 and
         cache_plan["root"] == str(CACHE) and len(pair_plan["pairs"]) == 10,
         "original_cache_and_pair_contracts")
    files = state["roots"]["warm_cache"]["files"]
    pairs = {item["primary"]: item for item in pair_plan["pairs"]}
    need(len(pairs) == 10, "unique_original_pack_pairs")
    total = 0
    observed = {}
    for name, wanted in sorted(cache_plan["files"].items()):
        item = files[name]
        need(item["kind"] == "regular" and item["pin"]["sha256"] == wanted["sha256"] and
             (wanted["bytes"] is None or item["pin"]["bytes"] == wanted["bytes"]),
             "same_2268_original_cache_payloads")
        links = item["metadata"][5]
        if links == 2 and name in pairs:
            pair, alias = pairs[name], files[pairs[name]["alias"]]
            need(alias["kind"] == "regular" and alias["pin"] == item["pin"] == pair["pin"] and
                 alias["metadata"] == item["metadata"], "original_exact_two_name_pack_alias")
            observed[name] = {"alias": pair["alias"], "pin": alias["pin"],
                              "metadata": alias["metadata"]}
        else:
            need(links == 1, "original_nonpair_cache_single_link")
        total += item["pin"]["bytes"]
    need(len(cache_plan["files"]) == 2268 and total == 343508292, "whole_2268_cache_byte_total")
    state["original_cache"] = {"files": 2268, "bytes": total, "actual_two_name_pairs": observed,
                              "generated_names_are_also_fully_hashed": True}



def close_fd(fd, kind, primary):
    try:
        os.close(fd)
        IO["closes" if kind == "file" else "walk_dir_closes"] += 1
        if kind == "dir":
            IO["walk_dir_live"] -= 1
    except BaseException as exc:
        IO["cleanup_errors"].append({"operation": "close_" + kind,
                                    "type": type(exc).__name__, "message": str(exc)})
        if primary is None:
            raise


def open_dir(path_or_name, parent_fd=None):
    need(IO["walk_dir_opens"] < 61000 and IO["walk_dir_live"] < 66, "walk_directory_fd_cap")
    fd = os.open(path_or_name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                 dir_fd=parent_fd)
    IO["walk_dir_opens"] += 1
    IO["walk_dir_live"] += 1
    IO["walk_dir_peak"] = max(IO["walk_dir_peak"], IO["walk_dir_live"])
    return fd


def sync_directory(path, deadline):
    check(deadline)
    need(path.resolve(strict=True) == path, "canonical_fsync_directory")
    fd, primary = open_dir(path), None
    try:
        os.fsync(fd)
        IO["fsyncs"] += 1
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_fd(fd, "dir", primary)


def put(name, raw, cap, deadline, written):
    check(deadline)
    need(Path(name).name == name and len(raw) <= cap and
         IO["written_bytes"] + len(raw) <= WRITE_CAP, "bounded_new_admission_output")
    path = OUTPUT / name
    need(path.parent.resolve(strict=True) == OUTPUT, "new_output_parent")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    IO["opens"] += 1
    written[name] = {"complete": False, "written_bytes": 0, "pin": None, "metadata": None}
    primary = None
    try:
        need(stat.S_ISREG(os.fstat(fd).st_mode) and os.fstat(fd).st_nlink == 1,
             "new_output_independent_inode")
        view = memoryview(raw)
        while written[name]["written_bytes"] < len(raw):
            check(deadline)
            pos = written[name]["written_bytes"]
            need(IO["write_calls"] < 8192, "admission_write_call_cap")
            IO["write_calls"] += 1
            n = os.write(fd, view[pos:pos + (1 << 20)])
            need(n > 0, "positive_output_write")
            IO["written_bytes"] += n
            written[name]["written_bytes"] += n
        os.fsync(fd)
        IO["fsyncs"] += 1
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_fd(fd, "file", primary)
    _, row = read_file(path, deadline, cap, pin(raw))
    need(row["metadata"][2] == (stat.S_IFREG | 0o600) and row["metadata"][5] == 1,
         "retained_output_mode_and_links")
    written[name].update({"complete": True, "pin": row["pin"], "metadata": row["metadata"]})
    sync_directory(OUTPUT, deadline)
    return row


def compress_manifest(value):
    raw = encode(value)
    need(len(raw) <= 64 << 20, "decoded_target_manifest_64MiB")
    compressed = gzip.compress(raw, compresslevel=6, mtime=0)
    need(len(compressed) <= 65 << 20, "compressed_target_manifest_65MiB")
    return compressed, pin(raw)


def whole_root_sample(meter_module, deadline, reserve_write):
    meter = warm_meter_class(meter_module)(FINAL)
    meter.check_free(deadline, "warm_admission_fixed_root", force=True)
    meter.sample(ROOT, deadline, strict=True)
    report = meter.report()
    need(report["last"]["complete"] is True, "whole_root_scan_complete")
    need(report["last"]["aggregate_bytes"] + reserve_write <= 12 << 30,
         "original_12GiB_root_including_admission_outputs")
    vfs = os.statvfs(ROOT)
    need(vfs.f_bavail * vfs.f_frsize >= (12 << 30) + reserve_write,
         "original_12GiB_free_plus_transport_headroom")
    return report



def forbid_cache_controls():
    for name in ("config", "config.toml", "credentials", "credentials.toml"):
        need(not os.path.lexists(CACHE / name), "no_private_or_override_Cargo_file:" + name)


def empty_inventory():
    return {"schema": "hepta.minilm.warm-target-content.v1", "complete": False,
            "roots": {key: {"path": str(path), "complete": False, "files": {}, "directories": {},
                            "before": None, "after": None}
                      for key, path in (("warm_target", TARGET), ("warm_cache", CACHE))},
            "entries": 0, "directories": 0, "files_completed": 0, "logical_bytes": 0,
            "manifest_entry_bytes": 0, "hardlink_group_bytes": 0, "hardlink_groups": {},
            "last_started_path": None, "inode_groups": {}, "directory_identities": {},
            "first_error": None, "metadata_is_sampled_not_atomic": True}


def full_content_pass(state, meter_class, cache_plan, pairs, deadline, expected=None):
    forbid_cache_controls()
    for key, path in (("warm_target", TARGET), ("warm_cache", CACHE)):
        hash_root(path, key, state, meter_class, deadline,
                  None if expected is None else expected["roots"][key])
    aliases = state["hardlink_groups"]
    for key, item in state["inode_groups"].items():
        need(item["metadata"][5] == len(item["names"]), "all_hardlink_names_inside_two_warm_roots")
        if len(item["names"]) > 1:
            state["hardlink_group_bytes"] += len(encode({key: item}))
            need(state["hardlink_group_bytes"] <= 8 << 20, "bounded_hardlink_manifest_bytes")
            aliases[key] = item
    state["hardlink_groups"] = aliases
    state["inode_group_count"] = len(state.pop("inode_groups"))
    state["directory_inode_count"] = len(state.pop("directory_identities"))
    original_cache_join(state, cache_plan, pairs)
    # Rejoin BOTH roots after the common full pass, not only after each root locally.
    for key, path in (("warm_target", TARGET), ("warm_cache", CACHE)):
        after = metadata_snapshot(path, key, meter_class, deadline)
        before = state["roots"][key]["before"]["row"]
        need(all(after["row"][field] == before[field] for field in
                 ("entries", "directories", "bytes", "metadata_sha256", "vanished")),
             "common_after_both_content_roots")
        state["roots"][key]["common_after"] = after
    forbid_cache_controls()
    need(IO["walk_dir_live"] == 0 and IO["walk_dir_opens"] == IO["walk_dir_closes"] and
         IO["walk_scandir_opens"] == IO["walk_scandir_closes"] and not IO["cleanup_errors"],
         "content_pass_descriptors_closed")
    state["complete"] = True


def compare_content(a, b):
    need(a["complete"] is True and b["complete"] is True and
         all(a[k] == b[k] for k in ("entries", "directories", "files_completed", "logical_bytes",
             "hardlink_groups", "inode_group_count", "directory_inode_count", "original_cache",
             "manifest_entry_bytes", "hardlink_group_bytes")),
         "complete_inventory_common_totals_and_aliases")
    for key in ("warm_target", "warm_cache"):
        x, y = a["roots"][key], b["roots"][key]
        need(x["path"] == y["path"] and x["files"] == y["files"] and
             x["directories"] == y["directories"] and
             x["content_metadata_sha256"] == y["content_metadata_sha256"],
             "all_warm_names_full_hashes_and_nine_field_metadata_equal")


def summarize_pass(state, started):
    return {"complete": state["complete"], "entries": state["entries"],
            "directories": state["directories"], "logical_bytes": state["logical_bytes"],
            "wall_ns": time.monotonic_ns() - started,
            "metadata_sha256": {key: value.get("content_metadata_sha256")
                                for key, value in state["roots"].items()},
            "io": decode(encode(IO))}


def input_config():
    need(__debug__ and sys.flags.isolated == sys.flags.no_site ==
         sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little" and
         Path(sys.executable).resolve(strict=True) == PYTHON, "isolated_actual_desktop_controller")
    raw = sys.stdin.buffer.read((1 << 20) + 1)
    need(len(raw) <= 1 << 20, "fixed_admission_stdin_1MiB")
    cfg = decode(raw)
    IO["stdin_requested_bytes"], IO["stdin_returned_bytes"] = (1 << 20) + 1, len(raw)
    need(type(cfg) is dict and set(cfg) == {"schema", "approved", "source_publication",
         "output_root", "accepted_closed_build", "payloads"} and
         cfg["schema"] == "hepta.minilm.warm-target-admission-request.v1" and
         cfg["approved"] is True and cfg["output_root"] == str(OUTPUT) and
         type(cfg["source_publication"]) is str and len(cfg["source_publication"]) == 40 and
         all(x in "0123456789abcdef" for x in cfg["source_publication"]) and
         cfg["source_publication"] != "0" * 40,
         "Root_approved_fixed_admission_request")
    return cfg, pin(raw)

