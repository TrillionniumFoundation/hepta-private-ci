"""Recover only the pinned original fit11 affine model; no model import or execution."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import signal
import ssl
import stat
import sys
import tarfile
import time
import urllib.error
import urllib.request

ROOT = Path("/home/qian-qi/.cache/ndu-joint-affine-golden-282018167c22-v1")
SOURCE = ROOT / "model_extract_source_v1"
OUT = ROOT / "model_extract_run_v1"
AUTH = ROOT / "AUTH_model_extract_v1.json"
TARGET = ROOT / "inputs/fit_11/model_affine_markov/model.json"
PYTHON = Path("/usr/bin/python3.14")
PY_PIN = (7477160, "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
REF = "8977e83d89fc0b2e7e74c2ed6f025adb096f5dfc"
MEMBER = "fit_11/model_affine_markov/model.json"
ARCHIVE_PIN = (14316376, "87173e7699117f9870393832f428b9f3e0046efe7f92035be7b37f5348ad9124")
MODEL_PIN = (413193, "18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d")
NAMES = ("recover_affine_model.py", "EXTRACT_PLAN.json", "JOINT_TRAINING_PARTS.json",
         "JOINT_TRAINING_ARCHIVE.json", "JOINT_MODEL_FREEZE.json")
CHUNK = 65536
START = time.monotonic()
WORK_END = START + 240
FINAL_END = START + 280
FINAL = False
COUNTS = dict(file_opens=0, read_calls=0, read_reserved=0, read_returned=0,
              write_calls=0, write_bytes=0, dir_fsync=0, network_attempts=0,
              network_calls=0, network_reserved=0, network_returned=0,
              decoded_calls=0, decoded_reserved=0, decoded_returned=0)
RESULT = dict(schema="hepta.joint.fit11.affine-member-recovery.v1", passed=False,
              first_error=None, cleanup_errors=[], parts=[], source_before={},
              source_after={}, archive=None, members=None, target=None,
              model_forwards=0, training_steps=0, decoder_predictions=0)
CREATED_OUT = False


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def tick():
    need(time.monotonic() <= (FINAL_END if FINAL else WORK_END), "absolute_deadline")


def charge(key, amount, cap):
    need(type(amount) is int and amount >= 0, "nonnegative_charge")
    need(COUNTS[key] + amount <= cap, "cap:" + key)
    COUNTS[key] += amount


def expired(signum, frame):
    raise TimeoutError("absolute_deadline")


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid, s.st_gid,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def parents(path):
    need(path.is_absolute(), "absolute_path")
    for p in reversed(path.parents):
        s = os.lstat(p)
        need(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode), "ordinary_parent")


def open_file(path, flags, mode=0o600):
    tick()
    parents(path)
    charge("file_opens", 1, 64)
    return os.open(path, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode)


def local_read(fd, n):
    tick()
    need(0 < n <= CHUNK, "bounded_local_read")
    charge("read_calls", 1, 8192)
    charge("read_reserved", n, 64 << 20)
    raw = os.read(fd, n)
    COUNTS["read_returned"] += len(raw)
    return raw


def close_fd(fd, stage):
    try:
        os.close(fd)
    except BaseException as exc:
        RESULT["cleanup_errors"].append(dict(stage=stage, type=type(exc).__name__, message=str(exc)[:1024]))


def read_fd(fd, size):
    raw = bytearray()
    while True:
        b = local_read(fd, min(CHUNK, size + 1 - len(raw)))
        raw.extend(b)
        need(len(raw) <= size, "file_grew")
        if not b:
            return bytes(raw)


def read_file(path, cap, pin=None):
    fd = open_file(path, os.O_RDONLY)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular_single_file")
        need(before.st_size <= cap, "file_size_cap")
        raw = read_fd(fd, before.st_size)
        after = os.fstat(fd)
        need(stamp(before) == stamp(after) == stamp(os.lstat(path)), "stable_file_identity")
        row = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), stamp=stamp(after))
        need(pin is None or (row["bytes"], row["sha256"]) == tuple(pin), "file_pin")
        return raw, row
    finally:
        close_fd(fd, "input_close")


def write_fd(fd, raw):
    view = memoryview(raw)
    while view:
        tick()
        n = min(CHUNK, len(view))
        charge("write_calls", 1, 1024)
        need(COUNTS["write_bytes"] + n <= 16 << 20, "write_bytes_cap")
        done = os.write(fd, view[:n])
        need(done > 0, "positive_write")
        COUNTS["write_bytes"] += done
        view = view[done:]


def sync_dir(path):
    prior_errors = len(RESULT["cleanup_errors"])
    tick()
    parents(path)
    charge("dir_fsync", 1, 16)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        close_fd(fd, "directory_close")
    need(len(RESULT["cleanup_errors"]) == prior_errors, "directory_close_failed")


def put(path, raw, cap):
    prior_errors = len(RESULT["cleanup_errors"])
    need(len(raw) <= cap, "output_member_cap")
    fd = open_file(path, os.O_RDWR | os.O_CREAT | os.O_EXCL)
    try:
        write_fd(fd, raw)
        os.fsync(fd)
        frozen = stamp(os.fstat(fd))
        os.lseek(fd, 0, os.SEEK_SET)
        back = read_fd(fd, len(raw))
        need(back == raw and stamp(os.fstat(fd)) == frozen == stamp(os.lstat(path)), "whole_output_readback")
    finally:
        close_fd(fd, "output_close")
    sync_dir(path.parent)
    need(len(RESULT["cleanup_errors"]) == prior_errors, "output_close_failed")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode("utf-8")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect_forbidden", headers, fp)


def fetch_parts(parts, fd):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
              urllib.request.HTTPSHandler(context=ssl.create_default_context()), NoRedirect())
    whole = hashlib.sha256()
    written = 0
    for i, item in enumerate(parts):
        tick()
        url = ("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
               + REF + "/" + item["path"])
        row = dict(index=i, url=url, expected_bytes=item["bytes"], blob_sha=item["git_blob_sha"],
                   attempted=True, returned_bytes=0, complete=False, status=None, sha256=None)
        RESULT["parts"].append(row)
        charge("network_attempts", 1, 10)
        response = None
        part_sha = hashlib.sha256()
        git_sha = hashlib.sha1(b"blob " + str(item["bytes"]).encode("ascii") + b"\0")
        try:
            request = urllib.request.Request(url, headers={"Accept-Encoding": "identity",
                "Accept": "application/octet-stream", "User-Agent": "hepta-fixed-affine-member-v1"})
            response = opener.open(request, timeout=min(20, max(0.001, WORK_END-time.monotonic())))
            row["status"] = response.status
            need(response.status == 200 and response.geturl() == url, "exact_https_response")
            need(response.headers.get("Content-Encoding", "identity") == "identity", "identity_encoding")
            length = response.headers.get("Content-Length")
            need(length is None or length == str(item["bytes"]), "content_length")
            while True:
                tick()
                n = min(CHUNK, item["bytes"] + 1 - row["returned_bytes"])
                charge("network_calls", 1, 1024)
                charge("network_reserved", n, 32 << 20)
                raw = response.read(n)
                COUNTS["network_returned"] += len(raw)
                row["returned_bytes"] += len(raw)
                need(COUNTS["network_returned"] <= ARCHIVE_PIN[0] + 10, "network_returned_cap")
                if raw:
                    write_fd(fd, raw)
                    written += len(raw)
                    whole.update(raw)
                    part_sha.update(raw)
                    git_sha.update(raw)
                row["sha256"] = part_sha.hexdigest()
                RESULT["archive"] = dict(bytes=written, sha256=whole.hexdigest(), complete=False)
                need(row["returned_bytes"] <= item["bytes"], "part_too_long")
                if not raw:
                    break
            need(row["returned_bytes"] == item["bytes"] and git_sha.hexdigest() == item["git_blob_sha"],
                 "original_part_identity")
            row["complete"] = True
        except BaseException as exc:
            row["error"] = dict(type=type(exc).__name__, message=str(exc)[:2048])
            if isinstance(exc, urllib.error.HTTPError):
                response = exc
                row["status"] = exc.code
            raise
        finally:
            if response is not None:
                try:
                    response.close()
                except BaseException as exc:
                    RESULT["cleanup_errors"].append(dict(stage="response_close", index=i,
                        type=type(exc).__name__, message=str(exc)[:1024]))
                    if "error" not in row:
                        raise
    need((written, whole.hexdigest()) == ARCHIVE_PIN, "complete_archive_identity")
    RESULT["archive"]["complete"] = True


class ArchiveReader:
    def __init__(self, fd):
        self.fd, self.digest, self.count = fd, hashlib.sha256(), 0
        self.requested, self.calls = 0, 0

    def read(self, n):
        need(type(n) is int and n >= 0, "bounded_compressed_request")
        if not n:
            return b""
        n = min(CHUNK, n)
        need(self.requested + n <= 16 << 20 and self.calls < 512, "compressed_reader_budget")
        self.requested += n
        self.calls += 1
        raw = local_read(self.fd, n)
        self.count += len(raw)
        self.digest.update(raw)
        need(self.count <= ARCHIVE_PIN[0], "compressed_length")
        return raw


class DecodedReader:
    def __init__(self, stream):
        self.stream = stream

    def read(self, n):
        tick()
        need(type(n) is int and 0 <= n <= CHUNK, "bounded_decoded_request")
        if not n:
            return b""
        charge("decoded_calls", 1, 32768)
        charge("decoded_reserved", n, 64 << 20)
        raw = self.stream.read(n)
        COUNTS["decoded_returned"] += len(raw)
        need(COUNTS["decoded_returned"] <= 64 << 20, "decoded_bytes")
        return raw


def recover_member(fd, inventory):
    rows = inventory["member_files"]
    want = {r["path"]: r for r in rows}
    need(len(rows) == len(want) == 3550 and sum(r["bytes"] for r in rows) == 33750980,
         "fixed_member_inventory")
    directories = {"."}
    for name in want:
        pieces = name.split("/")
        need(not name.startswith("/") and all(p not in ("", ".", "..") for p in pieces),
             "inventory_relative_paths")
        directories.update("/".join(pieces[:i]) for i in range(1, len(pieces)))
    os.lseek(fd, 0, os.SEEK_SET)
    frozen = stamp(os.fstat(fd))
    compressed = ArchiveReader(fd)
    selected = None
    counts = dict(entries=0, regular=0, directories=0, bytes=0, selected=0)
    with gzip.GzipFile(fileobj=compressed, mode="rb") as gz:
        decoded = DecodedReader(gz)
        with tarfile.open(fileobj=decoded, mode="r|") as archive:
            for member in archive:
                tick()
                counts["entries"] += 1
                need(counts["entries"] <= 4096 and len(member.name.encode("utf-8")) <= 256,
                     "bounded_tar_entries")
                name = member.name.removeprefix("./")
                if member.isdir():
                    name = name.rstrip("/") or "."
                    need(name in directories and member.size == 0, "known_directory")
                    counts["directories"] += 1
                    continue
                need(member.isfile() and name in want, "unique_original_regular_member")
                row = want.pop(name)
                need(member.size == row["bytes"], "original_member_length")
                digest, size, kept = hashlib.sha256(), 0, bytearray()
                stream = archive.extractfile(member)
                need(stream is not None, "regular_member_stream")
                with stream:
                    while size < member.size:
                        tick()
                        raw = stream.read(min(CHUNK, member.size - size))
                        need(raw, "complete_member_body")
                        size += len(raw)
                        digest.update(raw)
                        if name == MEMBER:
                            kept.extend(raw)
                            need(len(kept) <= MODEL_PIN[0], "selected_member_bound")
                need((size, digest.hexdigest()) == (row["bytes"], row["sha256"]), "member_sha256")
                counts["regular"] += 1
                counts["bytes"] += size
                RESULT["members"] = dict(counts, last_verified=name)
                if name == MEMBER:
                    selected = bytes(kept)
                    counts["selected"] += 1
        while decoded.read(CHUNK):
            pass
    need(not want and counts["regular"] == 3550 and counts["selected"] == 1, "all_original_members")
    need((compressed.count, compressed.digest.hexdigest()) == ARCHIVE_PIN, "gzip_complete_original_bytes")
    need(stamp(os.fstat(fd)) == frozen, "archive_unchanged_during_decode")
    need(selected is not None and (len(selected), hashlib.sha256(selected).hexdigest()) == MODEL_PIN,
         "selected_original_identity")
    RESULT["members"] = dict(counts, all_regular_sha256_verified=True, gzip_eof_crc_checked=True)
    return selected


def main():
    global FINAL, CREATED_OUT
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, WORK_END-time.monotonic()))
    fd = None
    before = RESULT["source_before"]
    try:
        need(Path(__file__) == SOURCE / NAMES[0], "fixed_source_entry")
        need(len(sys.argv) == 3 and sys.argv[1] == "--authorization-sha256"
             and len(sys.argv[2]) == 64 and all(c in "0123456789abcdef" for c in sys.argv[2]),
             "fixed_authorization_argument")
        raw, before[str(AUTH)] = read_file(AUTH, 16384)
        need(before[str(AUTH)]["sha256"] == sys.argv[2], "authorization_sha256")
        auth = json.loads(raw)
        need(auth["schema"] == "hepta.joint.affine-member.auth.v1"
             and auth["approved"] is True and auth["root_owns_dispatch"] is True
             and auth["request_key"] == "ndu-joint-affine-member-282018167c22-v1", "explicit_root_auth")
        raw, before[str(SOURCE / "SOURCE_MANIFEST.json")] = read_file(
            SOURCE / "SOURCE_MANIFEST.json", 16384,
            (auth["source_manifest"]["bytes"], auth["source_manifest"]["sha256"]))
        manifest = json.loads(raw)
        need(manifest["schema"] == "hepta.joint.affine-member.source.v1"
             and set(manifest["files"]) == set(NAMES), "exact_five_source_members")
        loaded = {}
        for name in NAMES:
            pin = manifest["files"][name]
            loaded[name], before[str(SOURCE/name)] = read_file(SOURCE/name, 1 << 20,
                                                              (pin["bytes"], pin["sha256"]))
        _, before[str(PYTHON)] = read_file(PYTHON, PY_PIN[0], PY_PIN)
        plan = json.loads(loaded["EXTRACT_PLAN.json"])
        parts = json.loads(loaded["JOINT_TRAINING_PARTS.json"])
        inventory = json.loads(loaded["JOINT_TRAINING_ARCHIVE.json"])
        freeze = json.loads(loaded["JOINT_MODEL_FREEZE.json"])
        need(plan["source_ref"] == REF and plan["selected_member"] == {
            "path": MEMBER, "bytes": MODEL_PIN[0], "sha256": MODEL_PIN[1]}, "fixed_plan")
        need(parts["archive_bytes"] == inventory["bytes"] == ARCHIVE_PIN[0]
             and parts["archive_sha256"] == inventory["sha256"] == ARCHIVE_PIN[1], "original_archive_join")
        need(parts["parts"] == plan["parts"] and len(parts["parts"]) == 10, "exact_ten_parts")
        for i, part in enumerate(parts["parts"]):
            need(part["path"] == ("tools/hcsn/digital_joint_20261102/evidence/"
                "joint_formal_attempt2_training.tar.gz.part-" + format(i, "03d")), "fixed_part_path")
        need(parts["model_freeze_sha256"] == inventory["model_freeze_sha256"]
             == before[str(SOURCE/"JOINT_MODEL_FREEZE.json")]["sha256"], "freeze_source_pin")
        original = freeze["admissions"]["11"]["models"]["affine_markov"]["model"]
        need((original["bytes"], original["sha256"]) == MODEL_PIN
             and freeze["models"][MEMBER] == MODEL_PIN[1], "original_model_freeze_join")
        need(not RESULT["cleanup_errors"], "preflight_cleanup_failed")
        for path in (OUT, ROOT/"inputs"):
            need(not os.path.lexists(path), "create_only_destination")
        parents(OUT)
        os.mkdir(OUT, 0o700)
        CREATED_OUT = True
        sync_dir(ROOT)
        archive_path = OUT/"joint_formal_attempt2_training.tar.gz"
        fd = open_file(archive_path, os.O_RDWR | os.O_CREAT | os.O_EXCL)
        fetch_parts(parts["parts"], fd)
        os.fsync(fd)
        os.lseek(fd, 0, os.SEEK_SET)
        digest, count = hashlib.sha256(), 0
        while True:
            raw = local_read(fd, CHUNK)
            if not raw:
                break
            count += len(raw)
            digest.update(raw)
        need((count, digest.hexdigest()) == ARCHIVE_PIN, "archive_full_readback")
        model = recover_member(fd, inventory)
        need(stamp(os.fstat(fd)) == stamp(os.lstat(archive_path)), "archive_path_identity")
        close_fd(fd, "archive_close")
        fd = None
        need(not RESULT["cleanup_errors"], "archive_close_failed")
        sync_dir(OUT)
        for directory in (ROOT/"inputs", ROOT/"inputs/fit_11", TARGET.parent):
            os.mkdir(directory, 0o700)
            sync_dir(directory.parent)
        RESULT["target"] = dict(path=str(TARGET), **put(TARGET, model, MODEL_PIN[0]))
    except BaseException as exc:
        RESULT["first_error"] = dict(type=type(exc).__name__, message=str(exc)[:4096])
    finally:
        FINAL = True
        signal.setitimer(signal.ITIMER_REAL, max(0.001, FINAL_END-time.monotonic()))
        if fd is not None:
            try:
                os.fsync(fd)
                observed = os.fstat(fd)
                need(observed.st_size <= ARCHIVE_PIN[0]+10, "partial_archive_cap")
                os.lseek(fd, 0, os.SEEK_SET)
                h, n = hashlib.sha256(), 0
                while True:
                    raw = local_read(fd, CHUNK)
                    if not raw:
                        break
                    n += len(raw)
                    h.update(raw)
                need(stamp(observed) == stamp(os.fstat(fd)), "stable_partial_archive")
                RESULT["archive"] = dict(bytes=n, sha256=h.hexdigest(),
                    complete=(n, h.hexdigest()) == ARCHIVE_PIN, partial_readback_verified=True)
            except BaseException as exc:
                RESULT["cleanup_errors"].append(dict(stage="partial_archive_readback",
                    type=type(exc).__name__, message=str(exc)[:1024]))
            finally:
                close_fd(fd, "archive_close")
        for path, old in before.items():
            try:
                _, current = read_file(Path(path), old["bytes"], (old["bytes"], old["sha256"]))
                RESULT["source_after"][path] = current
                need(current == old, "source_before_after_identical")
            except BaseException as exc:
                RESULT["cleanup_errors"].append(dict(stage="source_after", path=path,
                    type=type(exc).__name__, message=str(exc)[:1024]))
        RESULT["passed"] = (RESULT["first_error"] is None and not RESULT["cleanup_errors"]
                            and RESULT["target"] is not None and len(before) == 8)
        RESULT["io_before_result"] = dict(COUNTS)
        RESULT["wall_before_result_ns"] = int((time.monotonic()-START)*1000000000)
        try:
            need(CREATED_OUT, "output_root_not_owned")
            result_pin = put(OUT/"RESULT.json", json_bytes(RESULT), 256 << 10)
            files = {"RESULT.json": result_pin}
            if RESULT["archive"] is not None:
                files["joint_formal_attempt2_training.tar.gz"] = RESULT["archive"]
            if RESULT["target"] is not None:
                files[str(TARGET)] = RESULT["target"]
            put(OUT/"MANIFEST.json", json_bytes(dict(schema="hepta.joint.affine-member.output.v1",
                files=files, io_before_manifest=dict(COUNTS))), 65536)
        except BaseException as exc:
            RESULT["passed"] = False
            failure = dict(schema="hepta.joint.affine-member.finalization-failed.v1",
                first_error=RESULT["first_error"], final_error=dict(type=type(exc).__name__, message=str(exc)[:4096]),
                io=dict(COUNTS), source_result_passed_does_not_override_this_failure=True)
            if CREATED_OUT:
                try:
                    put(OUT/"FINALIZATION_FAILED.json", json_bytes(failure), 65536)
                except BaseException as last:
                    failure["failure_record_error"] = dict(type=type(last).__name__, message=str(last)[:1024])
            print(json.dumps(failure, sort_keys=True), flush=True)
        signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps(dict(passed=RESULT["passed"], output=str(OUT), target=RESULT["target"],
                          first_error=RESULT["first_error"], io=COUNTS), sort_keys=True), flush=True)
    return 0 if RESULT["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
