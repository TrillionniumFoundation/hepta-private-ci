#!/usr/bin/env python3
"""Observe ordinary Windows ACL inheritance; never grant product authority."""

import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import uuid

PREFIX = "research/hcsn/stem_weight_programming_20270101/windows_sqlite_acl_diagnostic_v1"
LOCK = PREFIX + "/SOURCE_LOCK.json"
NATIVE = "scripts/windows_parent_identity_probe.py"
REQUIRED = {
    "scripts/windows_acl_inheritance_probe.py",
    "scripts/run_windows_sqlite_acl_diagnostic.ps1",
    ".github/scripts/setup-private-windows-temp.ps1",
    NATIVE,
    "codex-rs/state/src/sqlite_windows_security.rs",
    "codex-rs/state/src/sqlite_windows_handles.rs",
    "codex-rs/state/src/sqlite_recovery_windows.rs",
    "codex-rs/state/src/sqlite_bootstrap_windows.rs",
    "docs/modules/cognitive.store/IMPLEMENTATION_MAP.json",
    PREFIX + "/PROTOCOL_ZH.md",
}


def git(repo, *args):
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), *args],
        check=True, capture_output=True, timeout=30,
    ).stdout


def source_identity(repo, expected):
    if not re.fullmatch(r"[0-9a-f]{40}", expected):
        raise ValueError("an immutable event source SHA is required")
    head = git(repo, "rev-parse", "HEAD").decode().strip()
    if head != expected or git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all"):
        raise RuntimeError("the actual checkout must be the expected clean source")
    raw = (repo / LOCK).read_bytes()
    if raw != git(repo, "cat-file", "blob", f"{head}:{LOCK}"):
        raise RuntimeError("the diagnostic lock differs from the trusted source commit")
    lock = json.loads(raw)
    entries = lock["files"]
    paths = [x["path"] for x in entries]
    if len(paths) != len(set(paths)) or not REQUIRED.issubset(paths):
        raise RuntimeError("the complete diagnostic input set is required")
    files = {}
    for entry in entries:
        relative = entry["path"]
        path = repo / relative
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(repo):
            raise RuntimeError(f"source path escapes the checkout: {relative}")
        actual = path.read_bytes()
        committed = git(repo, "cat-file", "blob", f"{head}:{relative}")
        digest = hashlib.sha256(actual).hexdigest()
        if actual != committed or digest != entry["sha256"] or len(actual) != entry["bytes"]:
            raise RuntimeError(f"frozen source mismatch: {relative}")
        files[relative] = {"sha256": digest, "bytes": len(actual)}
    return {
        "head": head, "tree": git(repo, "rev-parse", "HEAD^{tree}").decode().strip(),
        "lock_sha256": hashlib.sha256(raw).hexdigest(), "files": files,
    }


def security(native, handle):
    owner, group, dacl, descriptor = [C.c_void_p() for _ in range(4)]
    status = native.GetSecurityInfo(
        handle, 1, 7, C.byref(owner), C.byref(group), C.byref(dacl),
        None, C.byref(descriptor),
    )
    try:
        if status or not descriptor.value or not native.IsValidSecurityDescriptor(descriptor):
            raise RuntimeError(f"GetSecurityInfo descriptor status={status}")
        control, revision = W.USHORT(), W.DWORD()
        native.ok("GetSecurityDescriptorControl", descriptor, C.byref(control), C.byref(revision))
        result = {
            "token_user": native.sid_text(native.current_user()),
            "owner": native.sid_text(native.sid(owner.value)),
            "group": native.sid_text(native.sid(group.value)),
            "control": control.value, "revision": revision.value,
            "dacl_null": not bool(dacl.value), "aces": [],
        }
        if not dacl.value:
            return result
        if not native.IsValidAcl(dacl):
            raise RuntimeError("the observed DACL is structurally invalid")
        info = (W.DWORD * 3)()
        native.ok("GetAclInformation", dacl, info, C.sizeof(info), 2)
        count, used, free = map(int, info)
        if used < 8 or used + free > 65535 or count > (used - 8) // 4:
            raise RuntimeError("the observed DACL exceeds its bounded Windows layout")
        raw = C.string_at(dacl.value, used)
        if int.from_bytes(raw[4:6], "little") != count:
            raise RuntimeError("the observed ACL entry counts disagree")
        result.update(ace_count=count, acl_bytes_in_use=used, raw_dacl_hex=raw.hex())
        offset = 8
        for index in range(count):
            if offset + 4 > used:
                raise RuntimeError("ACE header exceeds the observed DACL")
            kind, flags, size = struct.unpack_from("<BBH", raw, offset)
            if size < 4 or offset + size > used:
                raise RuntimeError("ACE exceeds the observed DACL")
            ace = raw[offset:offset + size]
            row = {"index": index, "type": kind, "flags": flags, "bytes": size, "raw_hex": ace.hex()}
            if kind in (0, 1):
                if size < 16:
                    raise RuntimeError("ordinary ACE has no complete SID header")
                sid_size = 8 + 4 * ace[9]
                if sid_size > size - 8 or sid_size > 68:
                    raise RuntimeError("ordinary ACE SID exceeds the bounded ACE")
                sid = native.sid(dacl.value + offset + 8)
                if len(sid) != sid_size:
                    raise RuntimeError("ordinary ACE SID lengths disagree")
                row.update(mask=int.from_bytes(ace[4:8], "little"), sid=native.sid_text(sid))
            result["aces"].append(row)
            offset += size
        return result
    finally:
        if descriptor.value:
            native.LocalFree(descriptor)


def observe(native, path):
    native.canonical_parent(path)
    handle = native.nt_open(path, 0x001200A1)
    before = native.metadata(handle)
    acl = security(native, handle)
    after = native.metadata(handle)
    return {
        "path": str(path), "metadata": after, "metadata_before": before,
        "stable_read": before == after, "security": acl,
    }


def same_object(a, b):
    keys = ("volume", "file_id", "creation_time", "attributes", "links", "directory")
    return all(a["metadata"][k] == b["metadata"][k] for k in keys)


def same_path(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--phase", choices=("initial", "final"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--setup-record", type=Path)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--before-sha256")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise RuntimeError("actual Windows is required; no target simulation")
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("the frozen diagnostic requires native Python 3.12")
    repo = args.repo.resolve(strict=True)
    if Path(__file__).resolve() != repo / "scripts/windows_acl_inheritance_probe.py":
        raise RuntimeError("the executed observer must be the frozen checkout source")
    with args.output.open("x", encoding="utf-8") as output:
        output.write("{}\n")
    record = {
        "schema": "hepta.windows-acl-inheritance-observation.v1",
        "phase": args.phase, "qualification_claimed": False,
        "observer_modified_existing_acl": False, "pid": os.getpid(), "errors": [],
        "python": {"executable": sys.executable, "version": sys.version, "implementation": sys.implementation.name},
        "environment": {k: os.environ.get(k) for k in ("TEMP", "TMP", "TEST_TMPDIR")},
        "observations": {},
    }
    native = None
    before = None

    def save():
        args.output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    def capture(name, path):
        try:
            observed = observe(native, path)
            record["observations"][name] = observed
            if not observed["stable_read"]:
                raise RuntimeError("metadata changed during the diagnostic read")
            return observed
        except Exception as error:
            record["errors"].append({"stage": name, "type": type(error).__name__, "message": str(error)})
            return None
        finally:
            save()

    try:
        record["source_before"] = source_identity(repo, args.expected_head)
        spec = importlib.util.spec_from_file_location("_frozen_windows_native", repo / NATIVE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # Reuse only the frozen Native bindings, never its stale SOURCE_HASHES/main.
        native = module.Native()
        root = native.canonical(args.root)
        record["root"] = str(root)
        root_before = capture("root", root)
        if root_before is None:
            raise RuntimeError("the root could not be observed")
        if args.phase == "initial":
            if args.setup_record is None or args.before is not None:
                raise ValueError("initial observation requires the original setup receipt")
            setup_raw = args.setup_record.read_bytes()
            setup = json.loads(setup_raw.decode("utf-8-sig"))
            record["setup_receipt"] = {"sha256": hashlib.sha256(setup_raw).hexdigest(), "record": setup}
            if (
                setup["kind"] != "private Windows CI temporary-parent preparation"
                or not same_path(setup["path"], args.root)
                or setup["existing_acl_modified"] is not False
                or setup["protected_dacl"] is not True
                or setup["ace_count"] != 1 or setup["ace_flags"] != 3 or setup["ace_mask"] != 2032127
            ):
                raise RuntimeError("the fresh setup receipt does not match this root")
            sec = root_before["security"]
            expected_ace = {"type": 0, "flags": 3, "mask": 2032127, "sid": setup["token_user"]}
            if (
                sec["owner"] != setup["owner"] or sec["owner"] != sec["token_user"]
                or sec["dacl_null"] or not sec["control"] & 0x1000 or len(sec["aces"]) != 1
                or any(sec["aces"][0].get(k) != v for k, v in expected_ace.items())
            ):
                raise RuntimeError("the initial root differs from its private creation receipt")
            probe = root / ("p" + uuid.uuid4().hex[:8])
            fleet = probe / "fleet"
            record["probe"] = str(probe)
            record["fleet"] = str(fleet)
            save()
            native.ok("CreateDirectoryW", str(probe), None)
            if capture("probe", probe) is None:
                raise RuntimeError("the created probe could not be safely observed")
            native.ok("CreateDirectoryW", str(fleet), None)
            if capture("fleet", fleet) is None:
                raise RuntimeError("the created fleet could not be safely observed")
            root_after = capture("root_after_probe_creation", root)
            if root_after is not None:
                record["root_identity_unchanged_during_probe"] = same_object(root_before, root_after)
                record["root_security_unchanged_during_probe"] = root_before["security"] == root_after["security"]
                if not record["root_identity_unchanged_during_probe"] or not record["root_security_unchanged_during_probe"]:
                    raise RuntimeError("the fresh root changed during ordinary probe creation")
        else:
            if args.before is None or not re.fullmatch(r"[0-9a-f]{64}", args.before_sha256 or ""):
                raise ValueError("final observation requires the independently retained initial digest")
            raw = args.before.read_bytes()
            if hashlib.sha256(raw).hexdigest() != args.before_sha256:
                raise RuntimeError("the retained initial observation changed")
            before = json.loads(raw)
            if (
                before["phase"] != "initial" or before["errors"]
                or before["root"] != str(root)
                or before["source_before"] != record["source_before"]
            ):
                raise RuntimeError("initial observation has different source/root or recorded errors")
            probe = Path(before["probe"])
            fleet = Path(before["fleet"])
            if probe.parent != root or not re.fullmatch(r"p[0-9a-f]{8}", probe.name) or fleet != probe / "fleet":
                raise RuntimeError("the retained probe paths are not children of this root")
            record["initial_sha256"] = args.before_sha256
            for name in ("probe", "fleet"):
                record[name] = before[name]
                capture(name, Path(before[name]))
            compared = {}
            for name in ("root", "probe", "fleet"):
                current = record["observations"].get(name)
                prior = before["observations"].get(name)
                if current is not None and prior is not None:
                    compared[name] = {
                        "same_object": same_object(prior, current),
                        "same_security": prior["security"] == current["security"],
                    }
            record["comparison"] = compared
            if any(not row["same_object"] for row in compared.values()):
                raise RuntimeError("a named diagnostic directory has a different identity")
    except BaseException as error:
        record["errors"].append({"stage": "phase", "type": type(error).__name__, "message": str(error)})
    finally:
        if native is not None:
            native.handles.close()
            record["cleanup_errors"] = native.cleanup_errors
            if native.cleanup_errors:
                record["errors"].append({"stage": "handle_cleanup", "errors": native.cleanup_errors})
        try:
            record["source_after"] = source_identity(repo, args.expected_head)
            if record.get("source_before") != record["source_after"]:
                raise RuntimeError("source identity changed during observation")
        except Exception as error:
            record["errors"].append({"stage": "source_after", "type": type(error).__name__, "message": str(error)})
        record["status"] = "diagnostic_error" if record["errors"] else "observed"
        save()
    return int(bool(record["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
