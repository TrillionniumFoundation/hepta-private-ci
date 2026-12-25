"""Copy only fixed public dependency-cache roles into a new Cargo home."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import stat

from byte_inputs import (ROOT, SOURCE, require, check_time, read_file, raw_file,
                         write_new, file_identity, safe_relative, close_one)

REGISTRY = "index.crates.io-1949cf8c6b5b557f"
ASSETS = ROOT / "execution_assets_v1"
CACHE = ASSETS / "cargo_home"
CACHE_BYTES = 384 * 1024 ** 2
CACHE_FILES = 60000
STATE = {"started": False, "complete": False, "active_copy": None}


def index_relative(name):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", name) is not None, "registry_name")
    name = name.lower()
    if len(name) == 1:
        return "1/" + name
    if len(name) == 2:
        return "2/" + name
    if len(name) == 3:
        return "3/" + name[0] + "/" + name
    return name[:2] + "/" + name[2:4] + "/" + name


def prepare(deadline, git_command):
    plan = json.loads(raw_file(SOURCE / "CACHE_PLAN.json", deadline))
    require(plan["cargo_root"] == "/home/qian-qi/.cargo" and
            plan["registry_id"] == REGISTRY, "fixed_cache_source")
    old = Path(plan["cargo_root"])
    ASSETS.mkdir(mode=0o700)
    CACHE.mkdir(mode=0o700)
    copied, missing, total = {}, [], 0
    STATE.update({"started": True, "copied": copied, "missing": missing, "copied_bytes": 0})

    def copy(source, relative, checksum=None, limit=64 * 1024 ** 2):
        nonlocal total
        check_time(deadline)
        safe_relative(relative)
        require(relative not in copied and len(copied) < CACHE_FILES, "cache_unique_count")
        st = source.lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_size <= limit and
                st.st_size <= CACHE_BYTES - total, "cache_declared_budget")
        STATE["active_copy"] = {"source": str(source), "destination": relative}
        dest = CACHE / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        stream = dest.open("xb")
        primary = None
        try:
            pin, _, identity = read_file(source, deadline, limit, dest=stream, single=False)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException as exc:
            primary = exc
            raise
        finally:
            close_one(stream, primary)
        require(checksum is None or pin["sha256"] == checksum, "locked_archive_checksum")
        require(file_identity(dest, deadline) == pin, "cache_copy_full_bytecompare")
        total += pin["bytes"]
        copied[relative] = {"source": str(source), "pin": pin, "source_metadata": identity}
        STATE.update({"active_copy": None, "copied_bytes": total})

    config = old / "registry/index" / REGISTRY / "config.json"
    raw = raw_file(config, deadline, 65536)
    cfg = json.loads(raw)
    require(cfg.get("auth-required", False) is False and
            cfg.get("dl") == "https://static.crates.io/crates" and
            cfg.get("api") == "https://crates.io", "public_registry_config")
    copy(config, "registry/index/" + REGISTRY + "/config.json", sha256(raw).hexdigest(), 65536)
    for name in plan["index_names"]:
        rel = "registry/index/" + REGISTRY + "/.cache/" + index_relative(name)
        source = old / rel
        if not os.path.lexists(source):
            missing.append({"kind": "registry_index", "name": name})
            continue
        copy(source, rel, limit=8 * 1024 ** 2)
    for row in plan["archives"]:
        name = row["name"] + "-" + row["version"] + ".crate"
        require("/" not in name and len(row["sha256"]) == 64, "archive_role")
        rel = "registry/cache/" + REGISTRY + "/" + name
        source = old / rel
        if not os.path.lexists(source):
            missing.append({"kind": "archive", "name": name})
            continue
        copy(source, rel, row["sha256"])

    directory_count = 0
    for ident, url, commit in plan["git"]:
        source = old / "git/db" / ident
        dest = CACHE / "git/db" / ident
        require(source.resolve(strict=True) == source and source.is_dir(), "fixed_git_cache_root")
        require(not os.path.lexists(source / "objects/info/alternates") and
                not os.path.lexists(source / "objects/info/http-alternates"), "no_external_git_alternates")
        for name in ("HEAD", "packed-refs", "shallow"):
            if os.path.lexists(source / name):
                copy(source / name, "git/db/" + ident + "/" + name, limit=2 * 1024 ** 2)
        for area in ("objects", "refs"):
            area_root = source / area
            require(area_root.is_dir() and not area_root.is_symlink(), "git_cache_area")
            for directory, dirs, files in os.walk(area_root, followlinks=False):
                check_time(deadline)
                directory_count += 1
                require(directory_count <= 20000, "cache_directory_count")
                require(not any((Path(directory) / n).is_symlink() for n in dirs), "cache_directory_symlink")
                for name in sorted(files):
                    path = Path(directory) / name
                    rel = path.relative_to(source).as_posix()
                    allowed = (re.fullmatch(r"objects/[0-9a-f]{2}/[0-9a-f]{38}", rel) or
                               re.fullmatch(r"objects/pack/pack-[0-9a-f]{40}\.(pack|idx|rev|promisor)", rel) or
                               re.fullmatch(r"refs/[A-Za-z0-9_./-]+", rel))
                    require(allowed is not None, "only_git_objects_and_refs:" + rel)
                    if rel.endswith(".promisor"):
                        require(path.lstat().st_size == 0, "empty_promisor_marker")
                    copy(path, "git/db/" + ident + "/" + rel, limit=256 * 1024 ** 2)
        # Existing config/credentials/logs are neither opened nor copied.
        config_raw = ("[core]\nrepositoryformatversion = 0\nbare = true\n"
                      "[remote \"origin\"]\nurl = " + url + "\n").encode()
        write_new(dest / "config", config_raw)
        raw_commit = git_command("cache_commit_" + ident.split("-")[0],
                                 ["--git-dir=" + str(dest), "cat-file", "commit", commit], network=False)
        from hashlib import sha1
        require(sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest() == commit,
                "fixed_cached_git_commit")
    STATE["complete"] = True
    return {"schema": "ndu.owner.offline-cache-preparation.v1", "copied": copied,
            "copied_files": len(copied), "copied_bytes": total, "missing": missing,
            "cargo_resolution_executed": False, "no_dependency_download": True,
            "scope": "Archives, sparse index entries, exact five Git caches; not a Cargo feature-resolution claim."}


def check_original_copies(report, deadline):
    for relative, row in report["copied"].items():
        require(file_identity(CACHE / relative, deadline) == row["pin"], "copied_cache_unchanged")
        pin, _, stamp = read_file(row["source"], deadline, single=False)
        require(pin == row["pin"] and stamp == row["source_metadata"], "original_cache_input_unchanged")
