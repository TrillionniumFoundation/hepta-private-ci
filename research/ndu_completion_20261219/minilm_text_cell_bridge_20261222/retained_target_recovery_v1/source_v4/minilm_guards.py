"""Fixed MiniLM qualification joins; original byte reader and process Owner stay in use."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import time
import byte_inputs as bio
from byte_inputs import require, check_time, stamp

ROOT = bio.ROOT
SOURCE = bio.SOURCE
TREE = ROOT / "checkout_v1"
CACHE = ROOT / "cargo_home"
BUILD = ROOT / "build_run_v3"
INTEGRATION = ROOT / "integration_run_v1"
TARGET = ROOT / "build_run_v2/target"
TOOLCHAIN = Path("/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu")
GIB = 1 << 30


def duplicate_safe(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=duplicate_safe,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def read_json(path, deadline, expected=None, cap=8 << 20):
    pin, raw, metadata = bio.read_file(path, deadline, cap, keep=True)
    require(expected is None or pin == expected, "pinned_JSON:" + str(path))
    return decode(raw), {"pin": pin, "metadata": metadata}


def put(path, raw, deadline, cap):
    require(len(raw) <= cap, "output_member_cap")
    bio.write_new(path, raw)
    pin, actual, metadata = bio.read_file(path, deadline, cap, keep=True)
    require(actual == raw, "whole_output_readback")
    return {"pin": pin, "metadata": metadata}


def put_json(path, value, deadline, cap=8 << 20):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False) + "\n").encode()
    return put(path, raw, deadline, cap)


def record_error(record, exc, field="first_error"):
    item = {"type": type(exc).__name__, "message": str(exc)[:4000]}
    if record.get(field) is None:
        record[field] = item
    else:
        record.setdefault("cleanup_errors", []).append(item)


def source_snapshot(freeze, freeze_pin, deadline, result):
    require(len(freeze["files"]) <= 64 and freeze["source_root"] == str(SOURCE),
            "fixed_flat_source")
    names = set()
    for path in SOURCE.iterdir():
        require(len(names) < 65 and path.is_file() and not path.is_symlink(),
                "source_flat_regular_only")
        names.add(path.name)
    expected = dict(freeze["files"], **{"SOURCE_FREEZE.json": freeze_pin})
    require(names == set(expected), "complete_source_inventory")
    for name, pin in sorted(expected.items()):
        require(Path(name).name == name, "source_basename")
        row = {"pin": None, "metadata": None}
        result[name] = row
        actual, _, metadata = bio.read_file(SOURCE / name, deadline, 4 << 20)
        row.update(pin=actual, metadata=metadata)
        require(actual == pin, "source_full_SHA:" + name)


def tree_snapshot(plan, deadline, result):
    require(plan["schema"] == "hepta.minilm.real-worker-tree.v1"
            and plan["root"] == str(TREE) and plan["count"] == 10505
            and plan["bytes"] == 110829486 and TREE.resolve(strict=True) == TREE,
            "fixed_joined_tree")
    expected = plan["files"]
    seen, count, total = set(), 0, 0
    def error(exc):
        raise exc
    for directory, dirs, files in os.walk(TREE, followlinks=False, onerror=error):
        check_time(deadline)
        count += 1
        require(count <= 4096 and len(Path(directory).relative_to(TREE).parts) <= 32,
                "bounded_source_directories")
        for name in list(dirs):
            require(not (Path(directory) / name).is_symlink(), "no_source_directory_link")
        for name in sorted(files):
            path = Path(directory) / name
            rel = path.relative_to(TREE).as_posix()
            require(rel in expected and rel not in seen and len(seen) < 12000,
                    "complete_exact_source_member")
            seen.add(rel)
            wanted = expected[rel]
            before = path.lstat()
            row = {"pin": None, "metadata": list(stamp(before)), "blob_sha": None}
            result[rel] = row
            if wanted["mode"] == "120000":
                require(rel == "codex-rs/vendor/bubblewrap/LICENSE"
                        and stat.S_ISLNK(before.st_mode), "only_source_license_link")
                raw = os.readlink(path).encode()
                require(raw == b"COPYING" and path.resolve(strict=True) ==
                        path.parent / "COPYING" and stamp(path.lstat()) == stamp(before),
                        "source_license_relation")
                pin = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
            else:
                pin, raw, metadata = bio.read_file(path, deadline, 128 << 20, keep=True)
                require(metadata == list(stamp(before)) and
                        ("100755" if before.st_mode & 0o111 else "100644") == wanted["mode"],
                        "source_mode_and_metadata")
            blob = bio.blob_id(raw)
            row.update(pin=pin, blob_sha=blob)
            require(pin["bytes"] == wanted["bytes"] and blob == wanted["blob_sha"]
                    and ("sha256" not in wanted or pin["sha256"] == wanted["sha256"]),
                    "exact_Git_blob_and_length:" + rel)
            total += pin["bytes"]
            require(total <= 128 << 20, "source_total_bytes")
    require(seen == set(expected) and len(seen) == plan["count"]
            and total == plan["bytes"], "complete_source_tree")


def cache_snapshot(plan, deadline, result, initial=False):
    require(plan["schema"] == "hepta.minilm.fixed-cargo-cache.v1"
            and plan["root"] == str(CACHE) and plan["count"] == 2268
            and plan["total_bytes"] == 343508292, "fixed_original_dependency_set")
    total = 0
    pair_plan, _ = read_json(SOURCE/"CACHE_LINK_PAIRS.json", deadline)
    pairs = {row["primary"]: row for row in pair_plan["pairs"]}
    require(len(pairs) == 10, "ten_original_pack_pairs")
    for rel, expected in sorted(plan["files"].items()):
        bio.safe_relative(rel)
        row = {"pin": None, "metadata": None}
        result[rel] = row
        path = CACHE/rel
        before = path.lstat()
        if not initial and rel in pairs and before.st_nlink == 2:
            alias = CACHE/pairs[rel]["alias"]
            require(alias.resolve(strict=True) == alias
                    and stamp(alias.lstat()) == stamp(before), "exact_owned_pack_alias")
            alias_pin, _, alias_metadata = bio.read_file(alias, deadline, 64 << 20, single=False)
            require(alias_pin == pairs[rel]["pin"] and alias_metadata == list(stamp(before)),
                    "whole_exact_alias_payload")
            row["alias"] = {"path": str(alias), "pin": alias_pin, "metadata": alias_metadata}
        else:
            require(before.st_nlink == 1, "ordinary_single_cache_input")
        pin, _, metadata = bio.read_file(path, deadline, 64 << 20, single=before.st_nlink == 1)
        require(metadata == list(stamp(before)), "same_pair_primary_stamp")
        row.update(pin=pin, metadata=metadata)
        require(pin["sha256"] == expected["sha256"] and
                (expected["bytes"] is None or pin["bytes"] == expected["bytes"]),
                "original_cache_payload:" + rel)
        total += pin["bytes"]
    require(len(result) == 2268 and total == 343508292, "whole_original_cache_bytes")
    for suffix in ("config", "config.toml", "credentials", "credentials.toml"):
        require(not os.path.lexists(CACHE/suffix), "no_undeclared_cargo_configuration")
    if initial:
        seen = set()
        def error(exc):
            raise exc
        for directory, dirs, files in os.walk(CACHE, followlinks=False, onerror=error):
            check_time(deadline)
            require(len(Path(directory).relative_to(CACHE).parts) <= 16
                    and all(not (Path(directory)/n).is_symlink() for n in dirs),
                    "new_cache_ordinary_directories")
            for name in files:
                rel = (Path(directory)/name).relative_to(CACHE).as_posix()
                require(rel in plan["files"] and rel not in seen, "initial_cache_no_extra")
                seen.add(rel)
        require(seen == set(plan["files"]), "initial_cache_complete")


def command_environment(output):
    return {"PATH": str(TOOLCHAIN/"bin")+":/usr/bin:/bin", "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8", "TMPDIR": str(output/"tmp"), "CARGO_HOME": str(CACHE),
        "CARGO_TARGET_DIR": str(TARGET), "CARGO_NET_OFFLINE": "true",
        "CARGO_TERM_COLOR": "never", "CARGO_INCREMENTAL": "0", "RUST_BACKTRACE": "0",
        "RUSTC": str(TOOLCHAIN/"bin/rustc"), "RUSTDOC": str(TOOLCHAIN/"bin/rustdoc"),
        "CC": "/usr/bin/x86_64-linux-gnu-gcc-13", "AR": "/usr/bin/x86_64-linux-gnu-ar",
        "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER": "/usr/bin/x86_64-linux-gnu-gcc-13",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(SOURCE/"empty_git_config"),
        "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}


def completed_H(h):
    require(type(h) is dict and type(h.get("exit_code")) is int and h["exit_code"] == 0
        and type(h.get("job_id")) is str and bool(h["job_id"])
        and type(h.get("request_digest")) is str and len(h["request_digest"]) == 64
        and all(h.get(k) is True for k in ("complete", "durable", "terminal_confirmed",
            "stdout_eof", "stderr_eof")), "accepted_actual_H")


def retain_lib(stdout, deadline, result):
    selected, finished = [], []
    for line in stdout.splitlines():
        check_time(deadline)
        row = decode(line)
        if row.get("reason") == "build-finished":
            finished.append(row)
        target = row.get("target", {})
        if (row.get("reason") == "compiler-artifact"
                and target.get("name") == "codex_hepta_infer_worker_host"
                and target.get("kind") == ["lib"] and row["profile"]["test"] is True):
            require(row["manifest_path"] == str(TREE/"codex-rs/hepta-infer-worker-host/Cargo.toml")
                and target["src_path"] == str(TREE/"codex-rs/hepta-infer-worker-host/src/lib.rs")
                and type(row.get("executable")) is str, "actual_joined_lib_test")
            selected.append(row)
    require(len(selected) == len(finished) == 1 and finished[0]["success"] is True,
            "unique_successful_real_lib_test")
    original = Path(selected[0]["executable"])
    require(original.parent == TARGET/"x86_64-unknown-linux-gnu/ci-test/deps"
            and original.resolve(strict=True) == original, "lib_test_fixed_target_deps")
    result.update(compiler_artifact=selected[0], original_path=str(original),
                  original_pin=None, original_metadata=None, retained=None)
    before = original.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_mode & 0o111 and before.st_size <= 512 << 20,
            "lib_test_single_name_executable")
    # Only a lib-test is selected. Cargo's hardlinked ordinary main executable is
    # not admitted here; a different observed layout remains a saved failure.
    directory = BUILD/"execution_artifacts"
    directory.mkdir(mode=0o700)
    destination = directory/"worker_host_lib_test"
    result["retained_attempt"] = str(destination)
    stream = destination.open("xb")
    primary = None
    try:
        pin, _, metadata = bio.read_file(original, deadline, 512 << 20, dest=stream)
        result.update(original_pin=pin, original_metadata=metadata)
        stream.flush()
        os.fsync(stream.fileno())
        os.fchmod(stream.fileno(), 0o755)
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
        raise
    finally:
        bio.close_one(stream, primary)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    copied, _, copy_metadata = bio.read_file(destination, deadline, 512 << 20)
    require(copied == pin and copy_metadata[:2] != metadata[:2]
            and stat.S_IMODE(copy_metadata[2]) == 0o755, "independent_whole_artifact_copy")
    result["retained"] = {"path": str(destination), "pin": copied, "metadata": copy_metadata}


def artifact_after(artifact, deadline):
    for prefix, path, pin, metadata in (
        ("Cargo", artifact["original_path"], artifact["original_pin"], artifact["original_metadata"]),
        ("retained", artifact["retained"]["path"], artifact["retained"]["pin"],
         artifact["retained"]["metadata"])):
        actual, _, stamp_now = bio.read_file(path, deadline, 512 << 20)
        require(actual == pin and stamp_now == metadata, "same_full_artifact:" + prefix)


def output_inventory(output, deadline):
    result, total = {}, 0
    def error(exc):
        raise exc
    for directory, dirs, files in os.walk(output, followlinks=False, onerror=error):
        if Path(directory) == output and "target" in dirs:
            dirs.remove("target")
        require(all(not (Path(directory)/n).is_symlink() for n in dirs),
                "ordinary_output_directories")
        for name in sorted(files):
            path = Path(directory)/name
            rel = path.relative_to(output).as_posix()
            # Cargo's target is fully disk-metered, not falsely claimed immutable.
            if rel.startswith("target/"):
                continue
            require(len(result) < 256, "retained_output_count")
            pin, _, metadata = bio.read_file(path, deadline, 512 << 20)
            result[rel] = {"pin": pin, "metadata": metadata}
            total += pin["bytes"]
            require(total <= 1 << 30, "retained_output_total")
    return result
