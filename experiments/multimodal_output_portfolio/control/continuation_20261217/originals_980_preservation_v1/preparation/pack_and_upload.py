#!/usr/bin/python3
"""Frozen data-only preservation of two training runs; no scientific execution."""
import base64
import hashlib
import json
import os
import re
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile
from pathlib import PurePosixPath

TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-training-originals-980-20261218-v1"
SOURCE = TASK + "/pack_and_upload.py"
OUT = TASK + "/output_01"
REPO = "TrillionniumFoundation/hepta-private-ci"
MIB = 1 << 20
ZIP_CAP, FILE_CAP, INDEX_CAP = 64*MIB, 4*MIB, 2*MIB
INPUT_BYTES, CP_BYTES = 149903260, 3308492
BASE_SHA = "d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348"
RUNS = (
    ("typed_v2", "/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-typed-v2-train-pyav11-v2/run_01",
     73126, "db4123b1089bc401c197baf2f8df2ac7a38b98d1fc1dff754eda485acfa1fee5",
     "67200badc908a2a83c1e7012fbfd2b0eec849225",
     "hepta.neural-media.typed-v2.parent-artifacts.v1", 74105304),
    ("completion_v1", "/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-completion-20261218-v1/run_01",
     73144, "e518a88061a132fa947806bc4437a9145a8f7ba5bb6b7e3a4a8c993de103c4c6",
     "cc78e2e454c019b8eab5ccfdee802baafb94dcbe",
     "hepta.neural-media.completion.parent-artifacts.v1", 75797956),
)
START = time.monotonic()
DEADLINE = START + 170.0
OUT_FD = None
ROOTS = {}
PROGRESS = {"entries": [], "objects": {}}
RESULT = {"schema": "hepta.training-originals-980.delivery.v1", "passed": False,
          "scientific_execution": False, "tree_commit_ref_mutation": False,
          "upload_invocations": 0, "upload_outcome": "not_attempted",
          "archive_retained_path": None, "verified_originals": 0, "input_bytes": 0}

class Rejected(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def need(condition, code):
    if not condition:
        raise Rejected(code)

def checkpoint():
    need(time.monotonic() < DEADLINE, "DEADLINE")

def alarm_handler(_signum, _frame):
    raise Rejected("ALARM_170_SECONDS")

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def stat7(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result

def parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=lambda _x: (_ for _ in ()).throw(Rejected("NONFINITE_JSON")))

def encoded(value, cap):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False) + "\n").encode()
    need(len(raw) <= cap, "JSON_CAP")
    return raw

def relative(path):
    need(type(path) is str and len(path) <= 256 and
         re.fullmatch(r"[A-Za-z0-9_./-]+", path) is not None, "PATH_SYNTAX")
    parts = path.split("/")
    need(all(p not in ("", ".", "..") for p in parts) and
         str(PurePosixPath(path)) == path, "PATH_COMPONENT")
    return parts

def directory(path):
    need(path.startswith("/") and str(PurePosixPath(path)) == path, "ABSOLUTE_DIRECTORY")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.split("/")[1:]:
            need(part not in ("", ".", ".."), "DIRECTORY_COMPONENT")
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise

def original(root_fd, path, size, sha, cap=FILE_CAP):
    checkpoint()
    need(type(size) is int and 0 <= size <= cap and
         type(sha) is str and re.fullmatch(r"[0-9a-f]{64}", sha), "ORIGINAL_PIN")
    parts = relative(path)
    parent = os.dup(root_fd)
    fd = None
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = nxt
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == size, "REGULAR_NLINK_SIZE")
        version = stat7(before)
        need(stat7(os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)) == version, "PATH_BEFORE")
        chunks, total = [], 0
        while True:
            checkpoint()
            block = os.read(fd, min(MIB, size-total+1))
            if not block:
                break
            chunks.append(block)
            total += len(block)
            need(total <= size, "ORIGINAL_GREW")
        raw = b"".join(chunks)
        need(total == size and digest(raw) == sha, "ORIGINAL_BYTES_SHA")
        need(stat7(os.fstat(fd)) == version and
             stat7(os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)) == version, "PATH_AFTER")
        return raw, version
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)

def put(name, raw):
    need(OUT_FD is not None and "/" not in name and len(raw) <= INDEX_CAP, "OUTPUT_MEMBER")
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=OUT_FD)
    try:
        view = memoryview(raw)
        while view:
            written = os.write(fd, view)
            need(written > 0, "OUTPUT_WRITE")
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)
    os.fsync(OUT_FD)

class CappedZip:
    def __init__(self, file):
        self.file = file
    def write(self, raw):
        checkpoint()
        need(self.file.tell() + len(raw) <= ZIP_CAP, "ZIP_WRITE_CAP")
        return self.file.write(raw)
    def tell(self):
        return self.file.tell()
    def seek(self, offset, whence=0):
        result = self.file.seek(offset, whence)
        need(0 <= result <= ZIP_CAP, "ZIP_SEEK_CAP")
        return result
    def flush(self):
        return self.file.flush()

def zip_member(z, name, raw):
    checkpoint()
    info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100600 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)

def xor(raw, base):
    need(len(raw) == len(base) == CP_BYTES, "XOR_SIZE")
    return (int.from_bytes(raw, "little") ^ int.from_bytes(base, "little")).to_bytes(CP_BYTES, "little")

def collect_rows():
    rows, cached, run_rows = [], {}, []
    expected_cp = {"calculation/checkpoints/initial.f32le"} | {
        "calculation/checkpoints/" + arm + "_proposal_%02d.f32le" % k
        for arm in ("factorized_gated", "joint_gated", "joint_ungated", "static_gated")
        for k in range(1, 5)}
    for run, root, size, sha, blob, schema, expected_bytes in RUNS:
        root_fd = directory(root)
        ROOTS[run] = (root_fd, stat7(os.fstat(root_fd)), root)
        raw, version = original(root_fd, "ARTIFACT_MANIFEST.json", size, sha)
        need(git_blob(raw) == blob, "MANIFEST_GIT")
        m = parse(raw)
        need(type(m) is dict and set(m) == {"schema", "files", "manifest_excludes_itself",
             "external_input_and_source_originals_excluded"} and m["schema"] == schema and
             m["manifest_excludes_itself"] is True and
             m["external_input_and_source_originals_excluded"] is True, "MANIFEST_SCHEMA")
        files = m["files"]
        need(type(files) is dict and len(files) == 489 and "ARTIFACT_MANIFEST.json" not in files,
             "MANIFEST_COUNT")
        for path, pin in files.items():
            relative(path)
            need(type(pin) is dict and set(pin) == {"bytes", "sha256"} and
                 type(pin["bytes"]) is int and 0 <= pin["bytes"] <= FILE_CAP and
                 type(pin["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]), "FILE_PIN")
        cps = {p for p in files if p.endswith(".f32le")}
        need(cps == expected_cp and all(files[p]["bytes"] == CP_BYTES for p in cps) and
             files["calculation/checkpoints/initial.f32le"]["sha256"] == BASE_SHA, "CHECKPOINT_SET")
        need(sum(p["bytes"] for p in files.values()) + size == expected_bytes, "RUN_BYTE_TOTAL")
        with_manifest = dict(files)
        with_manifest["ARTIFACT_MANIFEST.json"] = {"bytes": size, "sha256": sha}
        rows += [{"run": run, "path": p, **pin} for p, pin in with_manifest.items()]
        cached[(run, "ARTIFACT_MANIFEST.json")] = (raw, version)
        run_rows.append({"run": run, "root": root, "manifest_bytes": size,
                         "manifest_sha256": sha, "manifest_git_blob": blob, "files": 490,
                         "original_bytes": expected_bytes})
    need(len(rows) == 980 and sum(r["bytes"] for r in rows) == INPUT_BYTES, "ALL_ORIGINAL_TOTAL")
    unique = {(r["sha256"], r["bytes"]) for r in rows}
    need(len(unique) == 405 and sum(size for sha, size in unique) == 59739360, "UNIQUE_TOTAL")
    return sorted(rows, key=lambda r: (r["sha256"] != BASE_SHA, r["run"], r["path"])), cached, run_rows

def verify_zip(path, index_raw, source_raw, readme_raw):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=OUT_FD)
    before = os.fstat(fd)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= ZIP_CAP, "ZIP_STAT")
    with os.fdopen(fd, "rb") as f, zipfile.ZipFile(f) as z:
        expected = {o["member"]: o["encoded_bytes"] for o in PROGRESS["objects"].values()}
        expected.update({"INDEX.json": len(index_raw), "packer.original.py": len(source_raw),
                         "RESTORE.txt": len(readme_raw)})
        infos = z.infolist()
        need(len(infos) == len(expected) == 408 and len({i.filename for i in infos}) == len(infos), "ZIP_MEMBERS")
        need(all(i.filename in expected and i.file_size == expected[i.filename] and
                 i.compress_type == zipfile.ZIP_DEFLATED and not i.flag_bits & 1 for i in infos), "ZIP_METADATA")
        need(z.read("INDEX.json") == index_raw and z.read("packer.original.py") == source_raw and
             z.read("RESTORE.txt") == readme_raw, "ZIP_METADATA_BYTES_CRC")
        need(parse(index_raw)["entries"] == PROGRESS["entries"], "ZIP_INDEX_MAPPING")
        base_obj = PROGRESS["objects"][BASE_SHA + ":" + str(CP_BYTES)]
        base = z.read(base_obj["member"])
        need(len(base) == CP_BYTES and digest(base) == BASE_SHA and base_obj["kind"] == "raw", "ZIP_BASE")
        verified = {}
        for key, obj in sorted(PROGRESS["objects"].items()):
            checkpoint()
            raw = base if key == BASE_SHA + ":" + str(CP_BYTES) else z.read(obj["member"])
            need(len(raw) == obj["encoded_bytes"] and digest(raw) == obj["encoded_sha256"], "ZIP_STORED_BYTES_CRC")
            restored = xor(raw, base) if obj["kind"] == "xor-initial-v1" else raw
            need(len(restored) == obj["bytes"] and digest(restored) == obj["sha256"], "RESTORED_FULL_SHA")
            verified[key] = {"bytes": len(restored), "sha256": digest(restored), "crc_checked": True}
        need(all(verified[r["object_key"]]["bytes"] == r["bytes"] and
                 verified[r["object_key"]]["sha256"] == r["sha256"] and
                 r["representation"] == PROGRESS["objects"][r["object_key"]]["kind"]
                 for r in PROGRESS["entries"]), "ALL_980_RESTORED")
        f.seek(0)
        sha, git, count = hashlib.sha256(), hashlib.sha1(), 0
        git.update(b"blob " + str(before.st_size).encode() + b"\0")
        while True:
            checkpoint()
            block = f.read(MIB)
            if not block:
                break
            count += len(block)
            sha.update(block)
            git.update(block)
        need(count == before.st_size and stat7(os.fstat(f.fileno())) == stat7(before) and
             stat7(os.stat(path, dir_fd=OUT_FD, follow_symlinks=False)) == stat7(before), "ZIP_READBACK_STAT")
    return {"bytes": count, "sha256": sha.hexdigest(), "git_blob": git.hexdigest(),
            "members": 408, "restored_paths": 980, "verified_unique_objects": len(verified),
            "verified_original_bytes": INPUT_BYTES, "all_crc_and_restored_sha": True}

def group_absent(pid):
    try:
        os.killpg(pid, 0)
        return False
    except ProcessLookupError:
        return True

def stop_group(p):
    for sig, seconds in ((signal.SIGTERM, 1.0), (signal.SIGKILL, 2.0)):
        if group_absent(p.pid):
            break
        try:
            os.killpg(p.pid, sig)
        except ProcessLookupError:
            pass
        end = time.monotonic() + seconds
        while time.monotonic() < end and not group_absent(p.pid):
            p.poll()
            time.sleep(0.02)
    p.poll()
    return group_absent(p.pid)

def child_limits():
    resource.setrlimit(resource.RLIMIT_FSIZE, (MIB, MIB))

def upload(archive):
    checkpoint()
    raw, _ = original(OUT_FD, "originals.zip", archive["bytes"], archive["sha256"], ZIP_CAP)
    request = encoded({"encoding": "base64", "content": base64.b64encode(raw).decode("ascii")},
                      4*((ZIP_CAP+2)//3)+128)
    need(git_blob(raw) == archive["git_blob"], "UPLOAD_RAW_GIT")
    del raw
    put("upload_intent.json", encoded({"expected_git_blob": archive["git_blob"],
        "endpoint": "repos/"+REPO+"/git/blobs", "method": "POST", "caller_retries": 0}, 65536))
    env = dict(os.environ)
    for key in list(env):
        if key == "GH_DEBUG" or key == "GIT_CURL_VERBOSE" or key.startswith("GIT_TRACE"):
            env.pop(key)
    env["GH_PROMPT_DISABLED"] = "1"
    logs = [os.open(n, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=OUT_FD)
            for n in ("gh.stdout", "gh.stderr")]
    p = None
    try:
        checkpoint()
        remaining = DEADLINE - time.monotonic()
        need(remaining > 0, "NO_UPLOAD_TIME")
        RESULT["upload_outcome"] = "unknown"
        RESULT["upload_start_attempted"] = True
        p = subprocess.Popen(["/usr/bin/gh", "api", "--hostname", "github.com", "--method", "POST",
                              "repos/"+REPO+"/git/blobs", "--input", "-"],
                             stdin=subprocess.PIPE, stdout=logs[0], stderr=logs[1],
                             cwd=OUT, env=env, start_new_session=True, preexec_fn=child_limits)
        RESULT["upload_invocations"] = 1
        remaining = DEADLINE - time.monotonic()
        need(remaining > 0, "NO_COMMUNICATE_TIME")
        p.communicate(input=request, timeout=remaining)
        RESULT["gh_exit_code"] = p.returncode
        need(p.returncode == 0, "GH_NONZERO_OUTCOME_UNKNOWN")
        need(group_absent(p.pid), "GH_GROUP_REMAINS")
    finally:
        if p is not None:
            RESULT["gh_group_absent"] = stop_group(p)
        for fd in logs:
            os.fsync(fd)
            os.close(fd)
    logs_meta = {}
    for name in ("gh.stdout", "gh.stderr"):
        size = os.stat(name, dir_fd=OUT_FD, follow_symlinks=False).st_size
        need(size <= MIB, "GH_LOG_CAP")
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=OUT_FD)
        with os.fdopen(fd, "rb") as f:
            body = f.read(MIB+1)
        need(len(body) == size, "GH_LOG_SIZE")
        logs_meta[name] = {"bytes": size, "sha256": digest(body)}
        if name == "gh.stdout":
            response = parse(body)
    RESULT["gh_logs"] = logs_meta
    need(type(response) is dict and response.get("sha") == archive["git_blob"], "GH_SHA_OUTCOME_UNKNOWN")
    RESULT["upload_outcome"] = "acknowledged_same_git_blob"
    RESULT["uploaded_git_blob"] = response["sha"]

def main():
    global OUT_FD
    need(sys.platform == "linux" and len(sys.argv) == 3 and sys.argv[0] == SOURCE and
         sys.argv[1] == "--source-sha256" and re.fullmatch(r"[0-9a-f]{64}", sys.argv[2]), "INVOCATION")
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(170)
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    need((soft == resource.RLIM_INFINITY or soft >= ZIP_CAP) and
         (hard == resource.RLIM_INFINITY or hard >= ZIP_CAP), "FSIZE_PREEXISTING_LIMIT")
    resource.setrlimit(resource.RLIMIT_FSIZE, (ZIP_CAP, ZIP_CAP))
    task_fd = directory(TASK)
    try:
        size = os.stat("pack_and_upload.py", dir_fd=task_fd, follow_symlinks=False).st_size
        source_raw, source_stat = original(task_fd, "pack_and_upload.py", size, sys.argv[2], 65536)
        os.mkdir("output_01", 0o700, dir_fd=task_fd)
        OUT_FD = os.open("output_01", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=task_fd)
    finally:
        os.close(task_fd)
    RESULT["source"] = {"bytes": size, "sha256": digest(source_raw), "git_blob": git_blob(source_raw),
                        "stat7": source_stat, "python_executable": sys.executable, "python_version": sys.version}
    rows, cached, run_rows = collect_rows()
    partial = "originals.partial.zip"
    RESULT["archive_retained_path"] = OUT + "/" + partial
    fd = os.open(partial, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=OUT_FD)
    base = None
    with os.fdopen(fd, "w+b") as f:
        with zipfile.ZipFile(CappedZip(f), "w", allowZip64=False) as z:
            for row in rows:
                checkpoint()
                RESULT["current_original"] = {"run": row["run"], "path": row["path"]}
                pair = cached.pop((row["run"], row["path"]), None)
                raw, version = pair if pair is not None else original(
                    ROOTS[row["run"]][0], row["path"], row["bytes"], row["sha256"])
                RESULT["verified_originals"] += 1
                RESULT["input_bytes"] += len(raw)
                key = row["sha256"] + ":" + str(row["bytes"])
                if row["sha256"] == BASE_SHA:
                    need(len(raw) == CP_BYTES, "BASE_LENGTH")
                    base = raw
                if key not in PROGRESS["objects"]:
                    is_xor = row["path"].startswith("calculation/checkpoints/") and row["path"].endswith(".f32le") and row["sha256"] != BASE_SHA
                    payload = xor(raw, base) if is_xor else raw
                    member = "objects/" + row["sha256"] + "." + str(row["bytes"]) + (".xor" if is_xor else ".raw")
                    zip_member(z, member, payload)
                    PROGRESS["objects"][key] = {"member": member, "kind": "xor-initial-v1" if is_xor else "raw",
                        "bytes": row["bytes"], "sha256": row["sha256"], "encoded_bytes": len(payload),
                        "encoded_sha256": digest(payload), "base_sha256": BASE_SHA if is_xor else None}
                PROGRESS["entries"].append({**row, "stat7": version, "object_key": key,
                    "representation": PROGRESS["objects"][key]["kind"]})
            need(RESULT["verified_originals"] == 980 and RESULT["input_bytes"] == INPUT_BYTES and
                 len(PROGRESS["objects"]) == 405 and
                 sum(o["kind"] == "xor-initial-v1" for o in PROGRESS["objects"].values()) == 12, "FINAL_INPUT_COUNTS")
            index = {"schema": "hepta.training-originals-980.xor-index.v1", "runs": run_rows,
                     "stat7_fields": ["dev", "ino", "mode", "nlink", "size", "mtime_ns", "ctime_ns"],
                     "base_sha256": BASE_SHA, "base_bytes": CP_BYTES, **PROGRESS,
                     "external_inputs_or_unsaved_counterfactual_payloads_included": False}
            index_raw = encoded(index, INDEX_CAP)
            readme_raw = b"INDEX.json maps all 980 saved paths to original SHA256/size and stored object. Raw objects restore directly. xor-initial-v1 objects restore by bytewise XOR with the raw initial object whose SHA256 is base_sha256. Check every restored SHA256 and length before use. No float parsing, model execution, or scientific replay is required. External source/input originals and unsaved counterfactual payloads are not added.\n"
            zip_member(z, "INDEX.json", index_raw)
            zip_member(z, "packer.original.py", source_raw)
            zip_member(z, "RESTORE.txt", readme_raw)
        f.flush()
        os.fsync(f.fileno())
    put("INDEX.json", index_raw)
    for fd, before, path in ROOTS.values():
        current = directory(path)
        try:
            need(stat7(os.fstat(fd)) == before == stat7(os.fstat(current)), "ROOT_AFTER")
        finally:
            os.close(current)
    archive = verify_zip(partial, index_raw, source_raw, readme_raw)
    need(not os.path.lexists(OUT+"/originals.zip"), "FINAL_ARCHIVE_EXISTS")
    os.rename(partial, "originals.zip", src_dir_fd=OUT_FD, dst_dir_fd=OUT_FD)
    RESULT["archive_retained_path"] = OUT + "/originals.zip"
    os.fsync(OUT_FD)
    RESULT["archive"] = archive
    put("verification.json", encoded(archive, 65536))
    upload(archive)
    RESULT["passed"] = True

if __name__ == "__main__":
    code = 1
    try:
        main()
        code = 0
    except BaseException as error:
        RESULT["error"] = {"type": type(error).__name__,
                           "code": error.code if isinstance(error, Rejected) else "UNCLASSIFIED_DATA_OR_IO_ERROR"}
    finally:
        signal.alarm(0)
        RESULT["wall_seconds"] = time.monotonic() - START
        RESULT["parent_cpu_seconds"] = resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime
        RESULT["children_cpu_seconds"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
        RESULT["parent_ru_maxrss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if OUT_FD is not None:
            try:
                if code:
                    put("partial_index.json", encoded(PROGRESS, INDEX_CAP))
                put("receipt.json", encoded(RESULT, 65536))
            except BaseException:
                code = 1
                RESULT["passed"] = False
                RESULT["receipt_publication_failed"] = True
            os.close(OUT_FD)
        for fd, _before, _path in ROOTS.values():
            os.close(fd)
        print(json.dumps(RESULT, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    sys.exit(code)
