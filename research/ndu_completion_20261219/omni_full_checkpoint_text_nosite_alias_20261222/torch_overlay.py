"""SOURCE ONLY: official Torch entry overlay; provider files stay read-only."""
import base64
import csv
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import time

DIST = "torch-2.14.1+cu130.dist-info"
RUNTIME_ENTRY = {"bytes": 130557, "sha256": "e0a86783ebcd2e6eb5e573591520bc77ca9aa69c3af36a7a9eab2cad00539219"}
PREFIXES = {"torch", "torchgen", "functorch", DIST}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def snapshot(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode), "ordinary_reused_file")
    return [st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def identity(path, deadline):
    before = snapshot(path)
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            require(time.monotonic() < deadline, "reused_identity_deadline")
            digest.update(block)
            count += len(block)
    require(snapshot(path) == before and count == before[3], "reused_file_changed_while_reading")
    require(time.monotonic() < deadline, "reused_identity_completed_before_deadline")
    return {"bytes": count, "sha256": digest.hexdigest()}, before


def checked_package_sources(actual_package, expected, base, deadline):
    official_names = {name for name in expected if name.split("/")[0] != DIST}
    backup_name = "torch/__init__.py.orig"
    require(actual_package in (official_names, official_names | {backup_name}),
            "original_package_has_no_unrecorded_sources")
    backups = {}
    for name in sorted(actual_package - official_names):
        path = base / name
        require(snapshot(path)[3] == expected["torch/__init__.py"]["bytes"],
                "official_backup_exact_extent")
        actual, before = identity(path, deadline)
        require(actual == expected["torch/__init__.py"], "official_backup_exact_entry_bytes")
        backups[name] = {"path": str(path), "identity": actual, "stat": before}
    return backups


def parse_record(raw):
    result = {}
    for fields in csv.reader(io.StringIO(raw.decode("utf-8"), newline="")):
        require(len(fields) == 3 and fields[0] not in result and "\\" not in fields[0],
                "official_unique_record_row")
        name = PurePosixPath(fields[0])
        require(not name.is_absolute() and ".." not in name.parts and "." not in name.parts and
                str(name) == fields[0] and name.parts[0] in PREFIXES, "bounded_torch_record_path")
        if fields[1] == fields[2] == "":
            require(fields[0] == DIST + "/RECORD", "only_official_record_self_blank")
            result[fields[0]] = None
        else:
            require(fields[1].startswith("sha256=") and fields[2].isdigit(), "official_record_sha_size")
            text = fields[1][7:]
            decoded = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
            require(len(decoded) == 32, "official_record_digest_extent")
            result[fields[0]] = {"bytes": int(fields[2]), "sha256": decoded.hex()}
    require(len(result) == 12261, "fixed_complete_official_torch_record")
    return result


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def prepare(members, output, evidence, deadline, emit):
    output, evidence = Path(output), Path(evidence)
    require(not any(name == "torch" or name.startswith("torch.") for name in sys.modules),
            "no_torch_import_or_hot_replacement")
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 13, 18) and
            sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize,
            "fixed_preimport_python")
    require(sys.pycache_prefix is not None and Path(sys.pycache_prefix).is_dir() and
            not Path(sys.pycache_prefix).is_symlink() and not list(Path(sys.pycache_prefix).rglob("*")),
            "fresh_empty_pycache_prevents_old_bytecode")
    require(not output.exists() and not output.is_symlink() and evidence.is_dir(),
            "new_owned_overlay_and_existing_evidence")
    dist = importlib.metadata.distribution("torch")
    base = Path(dist.locate_file("")).resolve(strict=True)
    require(dist.version == "2.14.1+cu130" and base == Path("/usr/local/lib/python3.13/dist-packages"),
            "fixed_provider_distribution_location")
    expected = parse_record(members[DIST + "/RECORD"])
    require(set(members) == {"torch/__init__.py", DIST + "/METADATA", DIST + "/WHEEL", DIST + "/RECORD"},
            "exact_four_official_ordinary_overlay_files")
    actual_package = set()
    for prefix in PREFIXES - {DIST}:
        root = base / prefix
        require(root.is_dir() and not root.is_symlink(), "ordinary_provider_package_root")
        for path in root.rglob("*"):
            if "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            require(not path.is_symlink() and (path.is_file() or path.is_dir()),
                    "no_original_package_link_or_special_member")
            if path.is_file():
                actual_package.add(str(path.relative_to(base)))
    backups = checked_package_sources(actual_package, expected, base, deadline)
    originals, ordinary, links = {}, {}, {}
    for name, row in expected.items():
        path = base / name
        actual, before = identity(path, deadline)
        originals[name] = {"path": str(path), "identity": actual, "stat": before}
        if name == "torch/__init__.py":
            require(actual == RUNTIME_ENTRY or actual == row, "only_known_entry_delta_is_repairable")
        elif row is not None:
            require(actual == row, "non_entry_provider_file_requires_official_bytes:" + name)
        if name in members:
            ordinary[name] = {"bytes": len(members[name]),
                              "sha256": hashlib.sha256(members[name]).hexdigest()}
            require(row is None or ordinary[name] == row, "official_selected_file_matches_record")
        else:
            links[name] = originals[name]
    write_new(evidence / "ORIGINAL_TORCH_RECORD", (base / DIST / "RECORD").read_bytes())
    output.mkdir()
    for name, raw in members.items():
        write_new(output / name, raw)
    for name, row in links.items():
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(row["path"])
    manifest = {"schema": "hepta.omni.r4.official-torch-overlay.v1",
                "overlay": str(output), "provider_root": str(base), "ordinary": ordinary,
                "links": links, "originals": originals, "original_backups": backups,
                "official_record_members": len(expected),
                "provider_files_written": 0, "whole_wheel_file_written": False,
                "pristine_install_claimed": False, "native_abi_pass_claimed": False}
    verify_reuse(manifest, deadline)
    write_new(evidence / "TORCH_OVERLAY.json",
              (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode())
    emit({"event": "official_torch_overlay_ready_before_import", "ordinary_files": len(ordinary),
          "ordinary_bytes": sum(x["bytes"] for x in ordinary.values()), "read_only_links": len(links),
          "original_record_members": len(originals), "verified_nonimported_backups": len(backups),
          "provider_files_written": 0})
    require(time.monotonic() < deadline, "overlay_completed_before_deadline")
    return manifest

def verify_reuse(manifest, deadline):
    output = Path(manifest["overlay"])
    require(output.is_dir() and not output.is_symlink(), "ordinary_overlay_root")
    expected_names = set(manifest["ordinary"]) | set(manifest["links"])
    require(set(manifest["original_backups"]).isdisjoint(expected_names),
            "verified_backups_not_in_overlay_contract")
    actual_names = set()
    for path in output.rglob("*"):
        if path.is_symlink() or path.is_file():
            actual_names.add(str(path.relative_to(output)))
        else:
            require(path.is_dir(), "overlay_has_no_special_member")
    require(actual_names == expected_names, "closed_overlay_exact_member_set")
    for name, item in [*manifest["originals"].items(), *manifest["original_backups"].items()]:
        actual, before = identity(Path(item["path"]), deadline)
        require(before == item["stat"] and actual == item["identity"], "provider_file_unchanged")
    for name, item in manifest["ordinary"].items():
        actual, _ = identity(output / name, deadline)
        require(actual == item, "ordinary_overlay_file_unchanged")
    for name, item in manifest["links"].items():
        p = output / name
        require(p.is_symlink() and os.readlink(p) == item["path"] and
                p.resolve(strict=True) == Path(item["path"]), "explicit_verified_reuse_link")
    require(not list(Path(sys.pycache_prefix).rglob("*")), "fresh_cache_stays_empty")
    require(time.monotonic() < deadline, "overlay_recheck_completed_before_deadline")
    return {"original_files": len(manifest["originals"]),
            "verified_nonimported_backups": len(manifest["original_backups"]),
            "overlay_files": len(expected_names),
            "originals_unchanged": True, "all_overlay_members_verified": True}
