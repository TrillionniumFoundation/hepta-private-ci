"""One create-only copy stage; no compiler, qualification, model or network execution."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

PREP = Path("/home/qian-qi/.cache/ndu-mm384-preparation-282018-v1")
SOURCE, OUTPUT = PREP / "source_v1", PREP / "run_v1"
ROOT = Path("/home/qian-qi/.cache/ndu-mm384-282018-v2")
PLAN_SHA = "f491080e3cb4e13c24be31aac3b407a325514059c3155526a1cade2431f6153c"
STARTED = time.monotonic()
WORK, FINAL = STARTED + 510, STARTED + 570
EARLY = {"read_bytes": 0, "read_calls": 0, "files": {}, "cleanup": []}
OWNED_NAMES = {"source_v1", "checkout_v1", "cargo_home",
               "COMPILER_PROFILE.actual.json", "NUMERIC_BINDING.actual.json"}
FORBIDDEN = {"build_run_v1", "integration_run_v1",
             "AUTH_build_v1.json", "AUTH_integration_v1.json"}


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def initial(path, cap):
    need(time.monotonic() < WORK and path.resolve(strict=True) == path, "initial_plain_path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         0 <= before.st_size <= cap, "initial_regular_bounded_file")
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
    raw, primary = bytearray(), None
    try:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "initial_open_identity")
        while len(raw) < before.st_size:
            need(time.monotonic() < WORK and EARLY["read_calls"] < 256, "initial_read_bound")
            amount = min(1048576, before.st_size - len(raw))
            need(EARLY["read_bytes"] + amount <= 16 << 20, "initial_byte_cap")
            EARLY["read_calls"] += 1
            part = stream.read(amount)
            EARLY["read_bytes"] += len(part)
            need(part, "initial_premature_eof")
            raw.extend(part)
        need(EARLY["read_bytes"] + 1 <= 16 << 20, "initial_eof_budget")
        EARLY["read_calls"] += 1
        extra = stream.read(1)
        EARLY["read_bytes"] += len(extra)
        need(extra == b"" and stamp(os.fstat(stream.fileno())) == stamp(before),
             "initial_complete_stable_file")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            stream.close()
        except BaseException as exc:
            EARLY["cleanup"].append({"type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise
    need(stamp(path.lstat()) == stamp(before), "initial_final_identity")
    raw = bytes(raw)
    EARLY["files"][str(path)] = {"pin": pin(raw), "metadata": list(stamp(before))}
    return raw


def error(record, exc, field="first_error"):
    item = {"type": type(exc).__name__, "message": str(exc)[:4000]}
    if record.get(field) is None:
        record[field] = item
    else:
        record["cleanup_errors"].append(item)


def main():
    need(len(sys.argv) == 3 and len(sys.argv[1]) == len(sys.argv[2]) == 64
         and set(sys.argv[1] + sys.argv[2]) <= set("0123456789abcdef"), "fixed_arguments")
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "isolated_no_site_no_bytecode")
    need(Path(__file__).absolute() == SOURCE / "prepare_start.py" and
         SOURCE.resolve(strict=True) == SOURCE, "fixed_preparation_source")
    own = initial(SOURCE / "prepare_start.py", 65536)
    need(pin(own)["sha256"] == sys.argv[1], "Root_selected_entry_pin")
    raw_plan = initial(SOURCE / "PLAN.json", 65536)
    need(pin(raw_plan)["sha256"] == PLAN_SHA, "fixed_complete_plan")
    plan = decode(raw_plan)
    raw_config = initial(PREP / "CONFIG.json", 65536)
    need(pin(raw_config)["sha256"] == sys.argv[2], "Root_selected_complete_config")
    config = decode(raw_config)
    need(set(config) == {"schema", "approved", "qualification_source_publication",
         "preparation_source_publication", "observer_acceptance_publication",
         "entry_pin", "plan_pin", "qualification_execution_authorized"},
         "exact_config_slots")
    need(config["schema"] == "hepta.minilm.qualification-preparation-config.v1"
         and config["approved"] is True and config["qualification_execution_authorized"] is False
         and config["entry_pin"] == pin(own) and config["plan_pin"] == pin(raw_plan)
         and config["observer_acceptance_publication"] == plan["observer"]["publication"],
         "preparation_only_authority")
    for key in ("qualification_source_publication", "preparation_source_publication"):
        value = config[key]
        need(type(value) is str and len(value) == 40 and value != "0" * 40
             and set(value) <= set("0123456789abcdef"), "Root_normal_source_publication")
    need(plan["root"] == str(ROOT) and plan["preparation_root"] == str(PREP),
         "fixed_plan_paths")
    for name in ("byte_inputs.py", "prepare_minilm.py"):
        raw = initial(SOURCE / name, 65536)
        need(pin(raw) == plan["inputs"][name], "pinned_preparation_helper")
    sys.path.insert(0, str(SOURCE))
    bio = importlib.import_module("byte_inputs")
    prepare = importlib.import_module("prepare_minilm")
    need(Path(bio.__file__) == SOURCE / "byte_inputs.py" and
         Path(prepare.__file__) == SOURCE / "prepare_minilm.py", "exact_helper_origins")
    bio.READ_CAP, bio.WRITE_CAP, bio.READ_CALL_CAP = 3 << 30, 512 << 20, 200000
    bio.IO["read_bytes"], bio.IO["read_calls"] = EARLY["read_bytes"], EARLY["read_calls"]
    record = {"schema": "hepta.minilm.qualification-preparation-result.v1",
        "passed": False, "first_error": None, "late_output_error": None,
        "cleanup_errors": [], "python_cleanup": [], "config_pin": pin(raw_config),
        "plan_pin": pin(raw_plan), "entry_pin": pin(own), "authority": config,
        "bootstrap": EARLY, "inputs_before": {}, "inputs_after": {},
        "compile_only": [], "payload_writes": [], "readbacks_before": {},
        "readbacks_after": {}, "old_top_before": None, "old_top_after": None,
        "base_before": None, "base_after": None, "cache_before": None, "cache_after": None,
        "current_compiler_profile_observed": False, "compiler_reference_copied": False,
        "qualification_materialization_complete": False, "Cargo_calls": 0,
        "Owner_calls": 0, "model_forwards": 0, "training_calls": 0,
        "network_requests": 0, "install_calls": 0,
        "terminal_success_requires_H0_summary_and_complete_manifest": True}
    work = prepare.new_work()
    made_output = False
    files = old_tree = cache_files = pairs = None
    candidate_before = None

    def plain_directory(path):
        need(path.resolve(strict=True) == path and stat.S_ISDIR(path.lstat().st_mode),
             "canonical_plain_directory")

    def root_top():
        if not os.path.lexists(ROOT):
            return {"exists": False, "root_identity": None, "entries": {}}
        plain_directory(ROOT)
        st = ROOT.lstat()
        entries = {}
        for path in sorted(ROOT.iterdir()):
            need(len(entries) < 128 and path.name not in (".", ".."), "bounded_top_inventory")
            entries[path.name] = list(stamp(path.lstat()))
        return {"exists": True, "root_identity": list(stamp(st)[:5]), "entries": entries}

    def bounded_tree_metadata(root, expected, deadline):
        directories = {"."}
        for name in expected:
            parent = Path(name).parent
            while str(parent) != ".":
                directories.add(parent.as_posix())
                parent = parent.parent
        need(len(directories) <= 4096, "fixed_source_directory_bound")
        seen_dirs, seen_files, digest = set(), set(), sha256()
        def fail(exc):
            raise exc
        for directory, dirs, names in os.walk(root, followlinks=False, onerror=fail):
            bio.check_time(deadline)
            directory = Path(directory)
            relative = directory.relative_to(root).as_posix()
            need(relative in directories and relative not in seen_dirs, "exact_source_directory")
            plain_directory(directory)
            seen_dirs.add(relative)
            dirs.sort()
            for name in dirs:
                need(not (directory / name).is_symlink(), "no_source_directory_symlink")
            before = directory.lstat()
            digest.update(json.dumps([relative + "/", list(stamp(before))],
                separators=(",", ":")).encode() + b"\n")
            for name in sorted(names):
                path = directory / name
                rel = path.relative_to(root).as_posix()
                need(rel in expected and rel not in seen_files, "exact_source_metadata_member")
                seen_files.add(rel)
                item = path.lstat()
                if expected[rel]["mode"] == "120000":
                    need(rel == "codex-rs/vendor/bubblewrap/LICENSE"
                         and stat.S_ISLNK(item.st_mode) and os.readlink(path) == "COPYING"
                         and path.resolve(strict=True) == path.parent / "COPYING",
                         "one_exact_source_license_link")
                else:
                    need(stat.S_ISREG(item.st_mode) and item.st_nlink == 1,
                         "ordinary_single_source_file")
                digest.update(json.dumps([rel, list(stamp(item))],
                    separators=(",", ":")).encode() + b"\n")
                need(stamp(path.lstat()) == stamp(item), "stable_source_member_metadata")
            need(stamp(directory.lstat()) == stamp(before), "stable_source_directory_metadata")
        need(seen_dirs == directories and seen_files == set(expected), "complete_bounded_metadata")
        return {"files": len(seen_files), "directories": len(seen_dirs),
                "sha256": digest.hexdigest()}

    def check_free(reserve_remaining_writes=False):
        bio.check_time(FINAL)
        st = os.statvfs(ROOT if os.path.lexists(ROOT) else ROOT.parent)
        amount = st.f_bavail * st.f_frsize
        remaining = bio.WRITE_CAP - bio.IO["write_bytes"] if reserve_remaining_writes else 0
        need(0 <= remaining <= bio.WRITE_CAP, "remaining_write_bound")
        required = (12 << 30) + remaining
        record.setdefault("free_observations", []).append(amount)
        record.setdefault("required_free_observations", []).append(required)
        need(amount >= required, "preparation_free_including_remaining_writes"
             if reserve_remaining_writes else "unchanged_qualification_free_floor")

    def put(path, raw, deadline, cap, payload=False):
        bio.check_time(deadline)
        need(len(raw) <= cap and len(raw) <= bio.WRITE_CAP - bio.IO["write_bytes"],
             "bounded_create_only_write")
        need(path.parent.resolve(strict=True) == path.parent, "plain_write_parent")
        item = {"path": str(path), "pin": pin(raw), "complete": False}
        if payload:
            record["payload_writes"].append(item)
        old_errors = len(bio.CLEANUP)
        stream = os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                   0o600), "wb")
        primary = None
        try:
            count = stream.write(raw)
            bio.IO["write_bytes"] += count
            bio.IO["write_calls"] += 1
            need(count == len(raw), "complete_write")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException as exc:
            primary = exc
            raise
        finally:
            bio.close_one(stream, primary)
        prepare.sync_dir(path.parent)
        actual, _, metadata = bio.read_file(path, deadline, cap)
        need(actual == pin(raw) and len(bio.CLEANUP) == old_errors, "whole_readback_and_close")
        item.update(complete=True, metadata=metadata)
        return item

    def json_output(name, value):
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
               + "\n").encode()
        item = put(OUTPUT / name, raw, FINAL, 16 << 20)
        return item["pin"]

    try:
        plain_directory(PREP)
        need(not os.path.lexists(OUTPUT), "unique_preparation_output_absent")
        OUTPUT.mkdir(mode=0o700)
        prepare.sync_dir(PREP)
        made_output = True
        inputs = {}
        for name, wanted in plan["inputs"].items():
            need(Path(name).name == name, "input_basename")
            actual, raw, metadata = bio.read_file(SOURCE / name, WORK, 8 << 20, keep=True)
            record["inputs_before"][name] = {"pin": actual, "metadata": metadata}
            need(actual == wanted, "fixed_preparation_input:" + name)
            inputs[name] = raw
            if name.endswith(".json"):
                decode(raw)
        native = decode(inputs["QUALIFICATION_SOURCE_BUNDLE.json"])
        need(native["schema"] == "hepta.minilm.qualification-native-source.v1"
             and native["index_blob"] == plan["qualification_index"]
             and len(native["files"]) == 21, "original_qualification_native_bundle")
        native_raw = {}
        for row in native["files"]:
            name = row["name"]
            need(name not in native_raw and Path(name).name == name and name in plan["native_sources"],
                 "exact_native_basename")
            raw = row["content"].encode("utf-8")
            want = plan["native_sources"][name]
            need(pin(raw) == {k: want[k] for k in ("bytes", "sha256")} and
                 bio.blob_id(raw) == row["blob_sha"] == want["blob_sha"] and
                 row["bytes"] == want["bytes"] and row["sha256"] == want["sha256"],
                 "full_embedded_native_bytes")
            native_raw[name] = raw
        need(set(native_raw) == set(plan["native_sources"]) and
             sum(map(len, native_raw.values())) == 2122447, "all_twenty_one_native_files")
        freeze = decode(native_raw["SOURCE_FREEZE.json"])
        need(pin(native_raw["SOURCE_FREEZE.json"]) == plan["qualification_source_freeze"] and
             freeze["source_root"] == str(ROOT / "source_v1") and
             set(freeze["files"]) == set(native_raw) - {"SOURCE_FREEZE.json"} and
             all(freeze["files"][name] == pin(raw) for name, raw in native_raw.items()
                 if name != "SOURCE_FREEZE.json"), "original_source_freeze_complete")
        files, members, old_tree, cache_files, pairs = prepare.admit(
            plan, {name: inputs[name] for name in plan["source_maps"]},
            inputs["SOURCE_DELTA_BUNDLE.json"], decode(native_raw["TREE.json"]),
            decode(native_raw["CACHE_PLAN.json"]), inputs["CACHE_LENGTHS.actual.json"],
            native_raw["CACHE_LINK_PAIRS.json"],
            work, WORK)
        need(str(prepare.OLD_TREE) == plan["base_source"] and
             str(prepare.OLD_CACHE) == plan["base_cache"], "exact_copy_source_paths")
        for name, raw in sorted(native_raw.items()):
            if name.endswith(".py"):
                code = compile(raw, str(ROOT / "source_v1" / name), "exec", dont_inherit=True)
                del code
                record["compile_only"].append("source_v1/" + name)
        for name, raw in sorted(members.items()):
            if name.endswith(".py"):
                code = compile(raw, str(ROOT / "checkout_v1" / name), "exec", dont_inherit=True)
                del code
                record["compile_only"].append("checkout_v1/" + name)
        need(len(record["compile_only"]) == 17, "fixed_seventeen_parse_only_no_execution")
        accepted = decode(inputs["ACCEPTED_OBSERVATION.json"])
        need(accepted["accepted_by_Root"] is True and
             accepted["publication"] == plan["observer"]["publication"] and
             accepted["result"] == plan["observer"]["parent_result"], "accepted_observer_only")
        actual, raw, metadata = bio.read_file(plan["observer"]["candidate_path"], WORK,
                                               4 << 20, keep=True)
        candidate_before = {"pin": actual, "metadata": metadata}
        need(actual == plan["observer"]["candidate"], "actual_original_candidate_bytes")
        candidate = decode(raw)
        need(candidate["actual"] is False and candidate["runtime"]["actual"] is False
             and candidate["observation_H"] is None and candidate["observation_record_pin"] is None,
             "unmodified_saved_candidate")
        candidate["actual"] = candidate["runtime"]["actual"] = True
        candidate["observation_H"] = accepted["H"]
        candidate["observation_record_pin"] = accepted["result"]
        need(candidate == decode(inputs["NUMERIC_BINDING.proposed.json"]),
             "only_four_declared_observer_field_fills")
        profile = decode(inputs["COMPILER_PROFILE.reference.json"])
        tools = decode(native_raw["TOOL_PLAN.json"])
        need(profile["schema"] == "ndu.owner.compiler-profile.v1" and
             profile["toolchain"] == tools["toolchain"] and profile["target"] == tools["target"]
             and profile["scope"] == tools["scope"] and set(profile["rows"]) == set(tools["files"])
             and len(profile["rows"]) == len(profile["objects"]) == 97 and
             profile["bytes"] == 637943421 and profile["snapshot_executes_compiler"] is False,
             "original_profile_matches_current_declared_tools")
        need(ROOT.parent.resolve(strict=True) == ROOT.parent, "plain_qualification_parent")
        record["old_top_before"] = root_top()
        need(not (set(record["old_top_before"]["entries"]) & (OWNED_NAMES | FORBIDDEN)),
             "all_new_targets_and_future_outputs_absent")
        check_free(reserve_remaining_writes=True)
        base_meta = bounded_tree_metadata(prepare.OLD_TREE, old_tree, WORK)
        bio.tree_identities(prepare.OLD_TREE, old_tree, WORK)
        need(base_meta == bounded_tree_metadata(prepare.OLD_TREE, old_tree, WORK),
             "whole_old_source_preflight_stable")
        record["base_before"] = base_meta
        work["old_tree_before"] = prepare.metadata_digest(prepare.OLD_TREE, old_tree, WORK)
        record["cache_before"] = {"complete": False, "files": {}, "bytes": 0}
        prepare.private_cache_snapshot(prepare.OLD_CACHE, cache_files, pairs, None,
                                       record["cache_before"], WORK)
        if not os.path.lexists(ROOT):
            ROOT.mkdir(mode=0o700)
            prepare.sync_dir(ROOT.parent)
        plain_directory(ROOT)
        record["created_root_identity"] = list(stamp(ROOT.lstat())[:5])
        (ROOT / "source_v1").mkdir(mode=0o700)
        prepare.sync_dir(ROOT)
        for name, raw in sorted(native_raw.items()):
            item = put(ROOT / "source_v1" / name, raw, WORK, 4 << 20, payload=True)
            record["readbacks_before"]["source_v1/" + name] = item
        for target, source_name in (("COMPILER_PROFILE.actual.json", "COMPILER_PROFILE.reference.json"),
                                    ("NUMERIC_BINDING.actual.json", "NUMERIC_BINDING.proposed.json")):
            item = put(ROOT / target, inputs[source_name], WORK, 4 << 20, payload=True)
            record["readbacks_before"][target] = item
        record["compiler_reference_copied"] = True
        prepare.prepare(files, members, cache_files, pairs, old_tree,
                        record["cache_before"], ROOT, work, WORK)
        work["workspace_before_metadata"] = bounded_tree_metadata(ROOT / "checkout_v1", files, WORK)
        record["copy_complete_before_final_checks"] = True
    except BaseException as exc:
        error(record, exc)
    finally:
        if made_output:
            try:
                if old_tree is not None and record["base_before"] is not None:
                    bio.tree_identities(prepare.OLD_TREE, old_tree, FINAL)
                    record["base_after"] = bounded_tree_metadata(prepare.OLD_TREE, old_tree, FINAL)
                    need(record["base_after"] == record["base_before"], "old_source_first_last_equal")
                if cache_files is not None and record["cache_before"] is not None:
                    record["cache_after"] = {"complete": False, "files": {}, "bytes": 0}
                    prepare.private_cache_snapshot(prepare.OLD_CACHE, cache_files, pairs,
                        record["cache_before"], record["cache_after"], FINAL)
                    need(record["cache_after"] == record["cache_before"], "old_cache_all_metadata_equal")
                if work["prepared"]:
                    wanted = {name: {k: row[k] for k in ("mode", "bytes", "sha256")}
                              for name, row in files.items()}
                    bio.tree_identities(ROOT / "checkout_v1", wanted, FINAL)
                    work["workspace_after_metadata"] = bounded_tree_metadata(ROOT / "checkout_v1", files, FINAL)
                    need(work["workspace_after_metadata"] == work["workspace_before_metadata"],
                         "new_source_tree_first_last_metadata_equal")
                    work["workspace_after_complete"] = True
                    work["private_cache_after"] = {"complete": False, "files": {}, "bytes": 0}
                    prepare.private_cache_snapshot(ROOT / "cargo_home", cache_files, pairs,
                        work["private_cache_before"], work["private_cache_after"], FINAL)
                    need(work["private_cache_after"] == work["private_cache_before"],
                         "new_private_cache_full_first_last_equal")
                for name, before in record["readbacks_before"].items():
                    actual, _, metadata = bio.read_file(ROOT / name, FINAL, 4 << 20)
                    record["readbacks_after"][name] = {"pin": actual, "metadata": metadata}
                    need(actual == before["pin"] and metadata == before["metadata"],
                         "second_complete_payload_readback")
                if candidate_before is not None:
                    actual, _, metadata = bio.read_file(plan["observer"]["candidate_path"], FINAL, 4 << 20)
                    record["candidate_after"] = {"pin": actual, "metadata": metadata}
                    need(record["candidate_after"] == candidate_before, "original_candidate_unchanged")
                for name, before in record["inputs_before"].items():
                    actual, _, metadata = bio.read_file(SOURCE / name, FINAL, 8 << 20)
                    record["inputs_after"][name] = {"pin": actual, "metadata": metadata}
                    need(record["inputs_after"][name] == before, "all_preparation_inputs_unchanged")
                for path, before in EARLY["files"].items():
                    actual, _, metadata = bio.read_file(path, FINAL, 65536)
                    need(actual == before["pin"] and metadata == before["metadata"],
                         "bootstrap_plan_config_unchanged")
                record["old_top_after"] = root_top()
                if record["old_top_before"] is not None:
                    old = record["old_top_before"]
                    now = record["old_top_after"]
                    need(not old["exists"] or old["root_identity"] == now["root_identity"],
                         "existing_qualification_root_identity")
                    if record.get("created_root_identity") is not None:
                        need(now["root_identity"] == record["created_root_identity"],
                             "same_created_or_existing_qualification_root")
                    for name, metadata in old["entries"].items():
                        need(now["entries"].get(name) == metadata, "old_top_item_preserved")
                    need(set(now["entries"]) - set(old["entries"]) <= OWNED_NAMES and
                         not (set(now["entries"]) & FORBIDDEN), "no_early_qualification_or_AUTH")
                    if work["prepared"]:
                        need(set(now["entries"]) - set(old["entries"]) == OWNED_NAMES,
                             "five_complete_new_top_members")
                check_free()
            except BaseException as exc:
                error(record, exc)
            record["python_cleanup"] = list(bio.CLEANUP)
            if EARLY["cleanup"] or bio.CLEANUP:
                error(record, RuntimeError("retained_close_errors"))
            record["qualification_materialization_complete"] = bool(
                record["first_error"] is None and work["prepared"]
                and work["workspace_after_complete"] and work["private_cache_after"]["complete"]
                and len(record["readbacks_after"]) == 23 and len(record["compile_only"]) == 17)
            record["passed"] = record["qualification_materialization_complete"]
            record["candidate_before"] = candidate_before
            record["IO_before_outputs"] = dict(bio.IO)
            record["elapsed_ns_before_outputs"] = int((time.monotonic() - STARTED) * 1000000000)
            try:
                outputs = {"PREPARATION.json": json_output("PREPARATION.json", work)}
                outputs["RESULT.json"] = json_output("RESULT.json", record)
                json_output("OUTPUT_MANIFEST.json",
                    {"schema": "hepta.minilm.qualification-preparation-output.v1",
                     "files": outputs, "complete_inventory": True,
                     "total_bytes": sum(row["bytes"] for row in outputs.values())})
                need(not bio.CLEANUP, "late_output_close_errors")
            except BaseException as exc:
                error(record, exc, "late_output_error")
        success = bool(record["passed"] and record["first_error"] is None
                       and record["late_output_error"] is None and not record["cleanup_errors"]
                       and not bio.CLEANUP and not EARLY["cleanup"])
        summary = {"passed": success, "first_error": record["first_error"],
            "late_output_error": record["late_output_error"],
            "python_cleanup": list(bio.CLEANUP), "Cargo_calls": 0, "Owner_calls": 0,
            "model_forwards": 0, "qualification_execution_authorized": False,
            "materialization_complete": record["qualification_materialization_complete"],
            "source_members": work["source_files_copied"],
            "cache_members": work["cache_files_copied"], "compile_only": len(record["compile_only"]),
            "IO_final": dict(bio.IO)}
        raw = (json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        need(len(raw) <= 65536, "bounded_terminal_summary")
        need(sys.stdout.buffer.write(raw) == len(raw), "complete_terminal_stdout")
        sys.stdout.buffer.flush()
        return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
