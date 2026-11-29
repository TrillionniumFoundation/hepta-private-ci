"""Create and measure one complete pinned input ZIP; no network or model code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import time
import zipfile
import zlib

PROFILE_LIMIT = 32 * 1024 * 1024
MAX_SOURCE_BYTES = 16 * 1024 * 1024
MAX_FILES = 200
MAX_TOTAL = 64 * 1024 * 1024

def require(condition, message):
    if not condition:
        raise ValueError(message)

def canonical(name):
    require(isinstance(name, str) and name and "\\" not in name and "\0" not in name,
            "invalid relative path")
    require(all(p not in ("", ".", "..") and ":" not in p for p in name.split("/")),
            "noncanonical relative path")
    return name

def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def create_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    sync_directory(path.parent)

def read_pinned(path, item, work):
    require(type(item["bytes"]) is int and 0 <= item["bytes"] <= MAX_SOURCE_BYTES,
            "source byte bound")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size == item["bytes"],
                "source regular-file size mismatch")
        data = handle.read(item["bytes"] + 1)
        work["source_bytes_read"] = work.get("source_bytes_read", 0) + len(data)
        after = os.fstat(handle.fileno())
    work["source_hash_checks_attempted"] = work.get("source_hash_checks_attempted", 0) + 1
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
            "source changed while reading")
    require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
            "source content mismatch")
    return data

def pack(bindings, output, provenance):
    started, cpu = time.monotonic(), time.process_time()
    work, owned = {}, None
    try:
        output.mkdir(mode=0o700, exist_ok=False)
        identity = output.stat(follow_symlinks=False)
        owned = (identity.st_dev, identity.st_ino)
        sync_directory(output.parent)
        require(0 < len(bindings) <= MAX_FILES, "member count bound")
        names = [canonical(item["path"]) for _, item in bindings]
        require(len(set(names)) == len(names), "duplicate member")
        require(sum(item["bytes"] for _, item in bindings) <= MAX_TOTAL, "total source bound")
        archive = output / "MINIMAL_INPUTS.zip"
        with archive.open("xb") as target:
            with zipfile.ZipFile(target, "w", allowZip64=False) as bundle:
                for source, item in bindings:
                    data = read_pinned(source, item, work)
                    entry = zipfile.ZipInfo(item["path"], (1980, 1, 1, 0, 0, 0))
                    entry.create_system = 3
                    entry.external_attr = (stat.S_IFREG | 0o600) << 16
                    bundle.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED,
                                    compresslevel=9)
                    work["members_written"] = work.get("members_written", 0) + 1
            target.flush()
            os.fsync(target.fileno())
        members = []
        with zipfile.ZipFile(archive) as bundle:
            require(bundle.namelist() == names, "roundtrip member order")
            for _, item in bindings:
                info = bundle.getinfo(item["path"])
                digest, count = hashlib.sha256(), 0
                with bundle.open(info) as handle:
                    for block in iter(lambda: handle.read(1 << 20), b""):
                        count += len(block)
                        work["roundtrip_bytes_read"] = work.get("roundtrip_bytes_read", 0) + len(block)
                        require(count <= item["bytes"], "roundtrip expansion bound")
                        digest.update(block)
                require(count == info.file_size == item["bytes"] and
                        digest.hexdigest() == item["sha256"], "roundtrip content mismatch")
                work["roundtrip_members_verified"] = work.get("roundtrip_members_verified", 0) + 1
                members.append(dict(item, compressed_bytes=info.compress_size))
        digest, count = hashlib.sha256(), 0
        with archive.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                count += len(block)
                work["archive_bytes_hashed"] = work.get("archive_bytes_hashed", 0) + len(block)
                digest.update(block)
        eligible = count <= PROFILE_LIMIT and all(x["bytes"] <= PROFILE_LIMIT for x in members)
        result = dict(schema="hepta-renewal-minimal-input-pack-result-v1",
            status="COMPLETE_WITHIN_CURRENT_FILE_LIMIT" if eligible else
                   "COMPLETE_EXCEEDS_CURRENT_FILE_LIMIT",
            current_profile_file_limit=PROFILE_LIMIT, file_limit_eligible=eligible,
            not_a_job_admission=True, archive=dict(path=archive.name, bytes=count,
                sha256=digest.hexdigest()), members=members, provenance=provenance,
            total_member_bytes=sum(x["bytes"] for x in members), work=work,
            python=platform.python_version(), zlib=zlib.ZLIB_RUNTIME_VERSION,
            cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-started,
            model_forwards=0, gradient_steps=0, solver_calls=0, allocations=0, network_calls=0)
        create_json(output / "PACK_MANIFEST.json", result)
        return result
    except BaseException as failure:
        if owned is not None:
            try:
                current = output.stat(follow_symlinks=False)
                if (current.st_dev, current.st_ino) == owned and stat.S_ISDIR(current.st_mode):
                    create_json(output / "PACK_FAILURE.json", dict(
                        status="FAILED_OWNED_ATTEMPT_PRESERVED", error=repr(failure), work=work,
                        cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-started))
            except Exception:
                pass
        raise

def frozen_bindings(args):
    spec_raw = (Path(__file__).parent / "PACK_SPEC.json").read_bytes()
    spec = json.loads(spec_raw)
    work = {}
    original_raw = read_pinned(args.recovery_spec, spec["original_recovery_spec"], work)
    original = json.loads(original_raw)
    proto_pin = spec["extras"][0]
    proto = json.loads(read_pinned(args.original_protocol, proto_pin, work))
    require(original["protocol"]["sha256"] == proto_pin["sha256"], "original protocol binding")
    require(proto["fit_ids"] == original["fit_ids"] == [11, 23, 37, 53, 71], "fit identities")
    expected = []
    for fit in proto["fit_ids"]:
        item = proto["fits"][str(fit)]
        require(len(item["graphs"]) == 32, "original GEN count")
        expected.extend([item["model"], item["hidden"]])
        expected.extend(g["graph"] for g in item["graphs"])
    expected = [{k: x[k] for k in ("path", "bytes", "sha256")} for x in expected]
    require(expected == original["files"], "original membership differs")
    require(len(expected) == spec["expected_original_count"] == 170 and
            sum(x["bytes"] for x in expected) == spec["expected_original_bytes"],
            "original membership totals")
    bindings = [(args.inputs / canonical(x["path"]), dict(x, path="inputs/"+x["path"]))
                for x in expected]
    sources = dict(original_protocol=args.original_protocol, numeric_control=args.numeric_control,
                   bank_result=args.bank_result)
    for item in spec["extras"]:
        source = (args.envelope_root / str(item["fit"]) / "ENVELOPE_ACTIONS.npz"
                  if item["role"] == "envelope_actions" else sources[item["role"]])
        bindings.append((source, {k:item[k] for k in ("path", "bytes", "sha256")}))
    require(len(bindings) == spec["expected_total_count"] == 178 and
            sum(x["bytes"] for _, x in bindings) == spec["expected_total_bytes"], "pack totals")
    return bindings, dict(pack_spec_sha256=hashlib.sha256(spec_raw).hexdigest(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        original_recovery_spec_sha256=spec["original_recovery_spec"]["sha256"],
        pre_pack_authentication_work=work)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "recovery-spec", "original-protocol", "numeric-control",
                 "bank-result", "envelope-root", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    bindings, provenance = frozen_bindings(args)
    provenance["pre_pack_cpu_seconds"] = time.process_time()-cpu
    provenance["pre_pack_wall_seconds"] = time.monotonic()-started
    result = pack(bindings, args.output, provenance)
    print(json.dumps({k:result[k] for k in ("status", "file_limit_eligible", "archive",
          "total_member_bytes", "work", "cpu_seconds", "wall_seconds")}, sort_keys=True))

if __name__ == "__main__":
    main()
