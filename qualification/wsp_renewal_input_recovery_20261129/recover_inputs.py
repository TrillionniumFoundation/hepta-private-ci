"""Restore only authenticated original GEN inputs; never execute model code."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import zipfile

def require(condition, message):
    if not condition:
        raise ValueError(message)

def safe_name(name):
    require(isinstance(name, str) and name and "\\" not in name and "\0" not in name,
            "invalid archive/output name")
    require(all(x not in ("", ".", "..") and ":" not in x for x in name.split("/")),
            "noncanonical or escaping archive/output name")
    return name

def stream_hash(handle, work, counter):
    digest = hashlib.sha256()
    size = 0
    for chunk in iter(lambda: handle.read(1 << 20), b""):
        size += len(chunk)
        work[counter] = work.get(counter, 0) + len(chunk)
        digest.update(chunk)
    return size, digest.hexdigest()

def load_profile(spec_path, protocol_path):
    raw = spec_path.read_bytes()
    spec = json.loads(raw)
    require(spec["schema"] == "hepta-renewal-input-recovery-spec-v1", "spec schema")
    protocol_raw = protocol_path.read_bytes()
    require(hashlib.sha256(protocol_raw).hexdigest() == spec["protocol"]["sha256"],
            "original protocol hash mismatch")
    protocol = json.loads(protocol_raw)
    require(protocol["fit_ids"] == spec["fit_ids"], "fit selection mismatch")
    expected = []
    for fit in protocol["fit_ids"]:
        item = protocol["fits"][str(fit)]
        require(len(item["graphs"]) == 32, "original GEN count mismatch")
        expected.extend([item["model"], item["hidden"]])
        expected.extend(g["graph"] for g in item["graphs"])
    expected = [{k: s[k] for k in ("path", "bytes", "sha256")} for s in expected]
    require(expected == spec["files"], "input whitelist differs from pinned protocol")
    require(len(expected) == spec["expected_count"] == 170, "expected 170 files")
    require(sum(s["bytes"] for s in expected) == spec["expected_total_bytes"] == 49906528,
            "total bytes mismatch")
    require(len({s["path"] for s in expected}) == len(expected), "duplicate output path")
    for item in expected:
        safe_name(item["path"])
    return spec, hashlib.sha256(raw).hexdigest()

@contextmanager
def checked_zip(archive, profile, work):
    with archive.open("rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size == profile["archive"]["bytes"],
                "regular archive with exact pinned size required")
        size, digest = stream_hash(handle, work, "archive_hashed_bytes")
        require(size == profile["archive"]["bytes"], "archive byte count mismatch")
        require(digest == profile["archive"]["sha256"], "archive SHA256 mismatch")
        handle.seek(0)
        with zipfile.ZipFile(handle) as bundle:
            names = set()
            for info in bundle.infolist():
                name = safe_name(info.filename[:-1] if info.is_dir() else info.filename)
                require(name not in names, "duplicate archive path: " + name)
                require(not stat.S_ISLNK(info.external_attr >> 16), "archive symlink")
                require(not info.flag_bits & 1, "encrypted archive member")
                names.add(name)
            work["archive_members_checked"] = len(names)
            yield bundle

def bind_members(bundle, profile, spec_sha):
    files = []
    entries = [i for i in bundle.infolist() if not i.is_dir()]
    for item in profile["files"]:
        path = item["path"]
        candidates = [i for i in entries if i.filename == path or i.filename.endswith("/" + path)]
        require(len(candidates) == 1, "no unique whole-path member for " + path +
                "; matched=" + repr([i.filename for i in candidates[:8]]))
        info = candidates[0]
        require(info.file_size == item["bytes"], "member size mismatch: " + path)
        files.append(dict(item, member=info.filename))
    require(len({f["member"] for f in files}) == len(files), "member selected twice")
    return {"schema": "hepta-renewal-exact-member-binding-v1", "spec_sha256": spec_sha,
            "archive": profile["archive"], "protocol_sha256": profile["protocol"]["sha256"],
            "files": files}

def create_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())

def recover(archive, profile, spec_sha, bound, output):
    started, cpu = time.monotonic(), time.process_time()
    work, receipt, owned = {}, [], None
    try:
        with checked_zip(archive, profile, work) as bundle:
            expected = bind_members(bundle, profile, spec_sha)
            require(bound == expected, "bound manifest differs from authenticated inventory")
            output.mkdir(mode=0o700, exist_ok=False)
            identity = output.stat(follow_symlinks=False)
            owned = (identity.st_dev, identity.st_ino)
            for index, item in enumerate(bound["files"]):
                current = output.stat(follow_symlinks=False)
                require((current.st_dev, current.st_ino) == owned and stat.S_ISDIR(current.st_mode),
                        "owned output directory replaced")
                temporary = output / (".member-" + str(index) + ".part")
                digest, size = hashlib.sha256(), 0
                with bundle.open(item["member"]) as source, temporary.open("xb") as target:
                    for chunk in iter(lambda: source.read(1 << 20), b""):
                        size += len(chunk)
                        work["member_bytes_read"] = work.get("member_bytes_read", 0) + len(chunk)
                        require(size <= item["bytes"], "member exceeds its pinned size")
                        digest.update(chunk)
                        target.write(chunk)
                    target.flush()
                    os.fsync(target.fileno())
                work["member_sha_checks"] = work.get("member_sha_checks", 0) + 1
                require(size == item["bytes"] and digest.hexdigest() == item["sha256"],
                        "member content mismatch: " + item["path"])
                target = output / safe_name(item["path"])
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                os.link(temporary, target)  # create-only install; never replace an existing target.
                temporary.unlink()
                receipt.append(item)
                work["installed_files"] = len(receipt)
            result = {"status": "ALL_WHITELIST_INPUTS_RECOVERED", "spec_sha256": spec_sha,
                      "helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      "archive": profile["archive"], "files": receipt, "work": work,
                      "wall_seconds": time.monotonic() - started,
                      "cpu_seconds": time.process_time() - cpu, "model_forwards": 0}
            create_json(output / "INPUT_RECOVERY.json", result)
            return result
    except BaseException as failure:
        if owned is not None:
            try:
                current = output.stat(follow_symlinks=False)
                if (current.st_dev, current.st_ino) == owned and stat.S_ISDIR(current.st_mode):
                    create_json(output / "RECOVERY_FAILURE.json",
                        {"status": "FAILED_OWNED_ATTEMPT_PRESERVED", "error": repr(failure),
                         "installed": receipt, "work": work,
                         "wall_seconds": time.monotonic() - started,
                         "cpu_seconds": time.process_time() - cpu})
            except Exception:
                pass  # Failure-record I/O must not replace the original recovery error.
        raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("bind", "extract"))
    for flag in ("archive", "spec", "protocol", "bound"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    profile, spec_sha = load_profile(args.spec, args.protocol)
    if args.mode == "bind":
        work = {}
        with checked_zip(args.archive, profile, work) as bundle:
            manifest = bind_members(bundle, profile, spec_sha)
        create_json(args.bound, manifest)
        print(json.dumps({"status": "EXACT_MEMBERS_BOUND_NOT_EXTRACTED",
                          "files": len(manifest["files"]), "work": work}))
    else:
        require(args.output is not None, "--output is required for extract")
        result = recover(args.archive, profile, spec_sha,
                         json.loads(args.bound.read_text()), args.output)
        print(json.dumps({"status": result["status"], "files": len(result["files"]),
                          "work": result["work"], "cpu_seconds": result["cpu_seconds"]}))

if __name__ == "__main__":
    main()
