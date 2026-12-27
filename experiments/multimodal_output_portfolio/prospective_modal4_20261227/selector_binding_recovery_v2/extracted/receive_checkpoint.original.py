"""One create-only byte transport admission. No model, media, or target APIs."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import zipfile
import zlib


START = time.monotonic()
WORK_SECONDS = 120
CHUNK = 1 << 20


def need(value, message):
    if not value:
        raise ValueError(message)


def tick():
    if time.monotonic() - START >= WORK_SECONDS:
        raise TimeoutError("Before-next-byte transport work boundary")


def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "Duplicate JSON key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def safe(path):
    p = Path(path)
    need(p.is_absolute() and all(not q.is_symlink() for q in (p, *p.parents)),
         "Absolute nonsymlink task path")
    return p


def relative(root, name):
    need(type(name) is str and name and "\\" not in name and not name.startswith("/")
         and all(x not in ("", ".", "..") for x in name.split("/"))
         and PurePosixPath(name).as_posix() == name, "Canonical archive member")
    return safe(Path(root) / name)


def token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)


def regular(s, cap):
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and 0 <= s.st_size <= cap,
         "Bounded single-link regular original")


def file_identity(path, cap):
    h = hashlib.sha256()
    count = 0
    p = safe(path)
    with p.open("rb") as f:
        before = os.fstat(f.fileno())
        regular(before, cap)
        while True:
            tick()
            block = f.read(CHUNK)
            if not block:
                break
            count += len(block)
            need(count <= cap, "Complete byte cap")
            h.update(block)
        after = os.fstat(f.fileno())
    need(token(before) == token(after) and count == before.st_size,
         "Original stable through whole SHA and EOF")
    return {"bytes": count, "sha256": h.hexdigest()}


def read(path, cap, expected=None):
    p = safe(path)
    with p.open("rb") as f:
        before = os.fstat(f.fileno())
        regular(before, cap)
        raw = f.read(cap + 1)
        after = os.fstat(f.fileno())
    need(token(before) == token(after) and len(raw) == before.st_size,
         "Complete bounded original read")
    if expected is not None:
        need(identity(raw) == {k: expected[k] for k in ("bytes", "sha256")},
             "Fixed original control bytes/SHA")
    return raw


def sync_dir(path):
    fd = os.open(safe(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def ensure_dirs(path):
    p = safe(path)
    missing = []
    q = p
    while not q.exists():
        missing.append(q)
        q = q.parent
    need(q.is_dir(), "Existing parent directory")
    for q in reversed(missing):
        q.mkdir(mode=0o700, exist_ok=False)
        sync_dir(q.parent)
        sync_dir(q)


def write_all(fd, block):
    view = memoryview(block)
    while view:
        n = os.write(fd, view)
        need(type(n) is int and 0 < n <= len(view), "Progressing original write")
        view = view[n:]


def write(path, raw):
    p = safe(path)
    ensure_dirs(p.parent)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        write_all(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_dir(p.parent)
    need(read(p, len(raw)) == raw, "New control whole byte readback")
    return {"path": str(p), **identity(raw)}


def save(path, value):
    return write(path, canonical(value))


def tool(raw):
    value = parse(raw)
    need(type(value) is dict, "Original normal object")
    if "content" in value:
        need(not value.get("isError"), "No normal tool error")
        if value.get("structuredContent") is not None:
            value = value["structuredContent"]
        else:
            texts = [x["text"] for x in value["content"] if x.get("type") == "text"]
            need(len(texts) == 1, "One raw normal JSON text")
            value = parse(texts[0])
    return value


def normal(originals, job, key):
    need(set(originals) == {"request", "start", "status", "logs"}, "Four original normal files")
    raw = {k: read(v["path"], 1 << 20, v) for k, v in originals.items()}
    request = parse(raw["request"])
    start, status, logs = [tool(raw[k]) for k in ("start", "status", "logs")]
    need(request["idempotency_key"] == key and start["job"]["id"] == job
         and status["job_id"] == job and logs["job_id"] == job
         and start["launch"]["ok"] is True and status["state"] == "succeeded"
         and status["exit_code"] == 0, "Actual original exporter normal success")
    for name in ("output_complete", "output_durable", "terminal_publication_confirmed"):
        need(status[name] is True, "Complete normal terminal publication")
    for name in ("automatic_retry", "timed_out", "cancelled"):
        need(status[name] is False, "No hidden normal retry, timeout or cancellation")
    for name in ("args", "cwd", "executable", "host", "idempotency_key"):
        need(start["job"][name] == request[name], "Original REQUEST/START equality")
    lengths = {}
    for name in ("stdout", "stderr"):
        row = logs[name]
        data = bytes.fromhex(row["bytes_hex"])
        need(row["offset"] == 0 and row["next_offset"] == row["size"] == len(data)
             and row["eof"] is True and row["text"].encode("utf8") == data
             and status["log_bytes"][name] == {"seen": len(data), "stored": len(data)}
             and status["log_errors"][name] is None and status["log_synced"][name] is True
             and status["log_truncated"][name] is False, "Full exact original normal stream")
        lengths[name] = len(data)
    return request, {"job_id": job, "key": key, "complete_stream_bytes": lengths,
                     "all_four_original_SHA_checked": True}


def decompress(gzip_path, partial_path, gzip_pin, zip_pin):
    """Reject concatenated gzip/trailing bytes; keep any failed prefix."""
    need(file_identity(gzip_path, gzip_pin["bytes"]) == gzip_pin, "Whole fixed compressed input")
    p = safe(partial_path)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    h = hashlib.sha256()
    count = 0
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        with safe(gzip_path).open("rb") as f:
            before = os.fstat(f.fileno())
            regular(before, gzip_pin["bytes"])
            while True:
                tick()
                data = f.read(CHUNK)
                if not data:
                    break
                need(not decoder.eof, "No concatenated gzip or trailing bytes")
                while True:
                    tick()
                    block = decoder.decompress(data, CHUNK)
                    data = decoder.unconsumed_tail
                    need(not decoder.unused_data, "No unused compressed tail")
                    count += len(block)
                    need(count <= zip_pin["bytes"], "Fixed decompressed byte cap")
                    if block:
                        h.update(block)
                        write_all(fd, block)
                    need(block or not data or decoder.eof, "Progressing bounded decompression")
                    if decoder.eof:
                        need(not data, "No compressed bytes after the sole member")
                        break
                    if not data and len(block) < CHUNK:
                        break
            after = os.fstat(f.fileno())
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
             "One complete gzip member including trailer CRC/length")
        need(token(before) == token(after), "Stable gzip across decompression")
        need({"bytes": count, "sha256": h.hexdigest()} == zip_pin,
             "Decompressed original ZIP exact whole identity")
        os.fsync(fd)
    finally:
        os.close(fd)
        sync_dir(p.parent)
    need(file_identity(p, zip_pin["bytes"]) == zip_pin, "Original ZIP complete destination readback")
    need(file_identity(gzip_path, gzip_pin["bytes"]) == gzip_pin, "Compressed input unchanged")


def member_bytes(z, info, cap):
    need(info.file_size <= cap, "Bounded small archived control")
    with z.open(info) as f:
        raw = f.read(cap + 1)
        need(not f.read(1), "Small member EOF")
    need(len(raw) == info.file_size and (zlib.crc32(raw) & 0xffffffff) == info.CRC,
         "Small member length and CRC")
    return raw


def verify_zip(path, plan, receipt):
    zip_pin = plan["original_archive_identity"]
    need(file_identity(path, zip_pin["bytes"]) == zip_pin, "Whole original ZIP before member validation")
    verified = {}
    total = 0
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        need(len(infos) == plan["archive_members"] and len({i.filename for i in infos}) == len(infos),
             "All fixed distinct archive members")
        for info in infos:
            relative(plan["staged_root"], info.filename)
            mode = (info.external_attr >> 16) & 0xffff
            need(not info.is_dir() and not info.flag_bits & 1
                 and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                 and info.compress_type == zipfile.ZIP_STORED
                 and info.file_size <= plan["expanded_bytes"], "Original regular stored member")
        manifest_raw = member_bytes(z, z.getinfo("FILE_MANIFEST.json"), 1 << 20)
        need(identity(manifest_raw) == plan["original_manifest_identity"]
             == receipt["archive"]["verification"]["manifest"], "Original archived manifest identity")
        manifest = parse(manifest_raw)
        need(set(manifest) == {"files", "inventory_errors"} and not manifest["inventory_errors"]
             and type(manifest["files"]) is dict, "Original complete exporter inventory")
        members = dict(manifest["files"])
        need("FILE_MANIFEST.json" not in members, "Manifest does not self-contain")
        members["FILE_MANIFEST.json"] = identity(manifest_raw)
        need(set(members) == {i.filename for i in infos}, "Exact all-member set")
        for info in infos:
            tick()
            expected = members[info.filename]
            need(set(expected) == {"bytes", "sha256"} and expected["bytes"] == info.file_size,
                 "Exact per-member descriptor")
            h = hashlib.sha256()
            n = crc = 0
            with z.open(info) as f:
                while True:
                    tick()
                    block = f.read(CHUNK)
                    if not block:
                        break
                    n += len(block)
                    total += len(block)
                    need(n <= info.file_size and total <= plan["expanded_bytes"], "Exact expansion budget")
                    h.update(block)
                    crc = zlib.crc32(block, crc)
            actual = {"bytes": n, "sha256": h.hexdigest()}
            need(actual == expected and (crc & 0xffffffff) == info.CRC, "Complete member SHA/CRC/EOF")
            verified[info.filename] = {**actual, "crc32": info.CRC, "EOF": True}
        need(total == plan["expanded_bytes"], "Original complete uncompressed bytes")
        for name, expected in plan["required_archived_originals"].items():
            need(members[name] == expected, "Fixed exported original inside ZIP")
        result = parse(member_bytes(z, z.getinfo("EXPORT_RESULT.json"), 1 << 20))
        frozen_raw = member_bytes(z, z.getinfo("MODEL_FREEZE.proposed.json"), 1 << 20)
        frozen = parse(frozen_raw)
        need(set(frozen) == {"identity", "value"}
             and hashlib.sha256(canonical(frozen["value"])[:-1]).hexdigest() == frozen["identity"]
             == plan["model_freeze_identity"], "Original canonical freeze identity")
        need(result["passed"] is True and result["model_freeze"] == frozen
             and result["new_model_native_solver_targets"] == 0
             and result["reserved_public_or_private_data_accesses"] == 0
             and result["automatic_scientific_followup"] is False, "Actual no-science export result")
        cp = frozen["value"]["checkpoint"]
        need(cp["path"] == str(Path(plan["original_root"]) / "CHECKPOINT_WORDS.npz")
             and {k: cp[k] for k in ("bytes", "sha256")} == members["CHECKPOINT_WORDS.npz"]
             and len(cp["arrays"]) == 58, "Original 58-array container identity without restoring model")
    need(file_identity(path, zip_pin["bytes"]) == zip_pin, "Whole ZIP unchanged after all members")
    return members, verified


def expand(zip_path, staged_root, members):
    root = safe(staged_root)
    root.mkdir(mode=0o700, exist_ok=False)
    sync_dir(root.parent)
    sync_dir(root)
    with zipfile.ZipFile(zip_path) as z:
        for name, expected in members.items():
            tick()
            dst = relative(root, name)
            ensure_dirs(dst.parent)
            fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            try:
                with z.open(name) as f:
                    n = 0
                    while True:
                        tick()
                        block = f.read(CHUNK)
                        if not block:
                            break
                        n += len(block)
                        need(n <= expected["bytes"], "Extracted member cap")
                        write_all(fd, block)
                    need(n == expected["bytes"], "Full extracted member EOF")
                os.fsync(fd)
            finally:
                os.close(fd)
            sync_dir(dst.parent)
            need(file_identity(dst, expected["bytes"]) == expected, "Original expanded file full readback")
    actual = set()
    for p in root.rglob("*"):
        need(not p.is_symlink(), "No expanded symlink")
        if p.is_file():
            actual.add(p.relative_to(root).as_posix())
    need(actual == set(members), "Exactly all 39 expanded originals, no added controls")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--plan-sha256", required=True)
    ap.add_argument("--source-sha256", required=True)
    args = ap.parse_args()
    source_pin = file_identity(Path(__file__).resolve(), 1 << 20)
    need(source_pin["sha256"] == args.source_sha256, "Exact receiver source")
    plan_raw = read(args.plan, 1 << 20)
    need(identity(plan_raw)["sha256"] == args.plan_sha256, "Exact frozen transport plan")
    plan = parse(plan_raw)
    output = safe(plan["output"])
    output.mkdir(mode=0o700, exist_ok=False)
    sync_dir(output.parent)
    job = os.environ.get("HEPTA_RUNTIME_JOB_ID")
    need(type(job) is str and job, "Actual normal parent job ID")
    state = {"schema": "ndu.modal4.checkpoint-destination-process.v1", "status": "RUNNING",
             "job_id": job, "error": None, "stage": "admit_originals",
             "model_media_target_native_calls": 0, "source_before": source_pin,
             "plan_identity": identity(plan_raw), "finalization_errors": []}
    result = None
    receipt_path = safe(plan["transport_receipt"])
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        need(plan["schema"] == "ndu.modal4.checkpoint-destination-plan.v1"
             and plan["source_host"] == "rog" and plan["destination_host"] == "desktop",
             "Fixed byte-only cross-host plan")
        need(file_identity(Path(sys.executable).resolve(), 16 << 20) == plan["resolved_python_identity"],
             "Previously observed desktop Python binary identity")
        write(output / "PLAN.original.json", plan_raw)
        save(output / "SOURCE_BEFORE.json", source_pin)
        request, normal_proof = normal(plan["normal_originals"], plan["export_job_id"], plan["export_normal_key"])
        argv = request["args"]
        need(argv[argv.index("--output") + 1] == plan["original_root"]
             and argv[argv.index("--published-commit") + 1] == plan["export_commit"]
             and argv[argv.index("--source-manifest") + 1] == plan["export_source_manifest_sha256"],
             "Original exporter command, commit and source")
        receipt_raw = read(plan["accepted_local_receipt"]["path"], 1 << 20, plan["accepted_local_receipt"])
        receipt = parse(receipt_raw)
        arc = receipt["archive"]
        need(receipt["passed"] is True and receipt["error"] is None
             and arc["preservation_passed"] is True and arc["full_member_sha_and_eof_crc_checked"] is True
             and arc["errors"] == [] and arc["archive_record"] == plan["original_archive_identity"]
             and arc["verification"]["archive_record"] == plan["original_archive_identity"]
             and arc["verification"]["members"] == plan["archive_members"]
             and arc["verification"]["expanded_bytes"] == plan["expanded_bytes"],
             "Original successful exporter archive receipt; not a replacement receipt")
        zip_path = safe(plan["staged_root"] + ".original.zip")
        partial = Path(str(zip_path) + ".partial")
        need(not zip_path.exists() and not Path(plan["staged_root"]).exists()
             and not receipt_path.exists(), "No overwrite, replay or added file in original staging")
        state["stage"] = "decompress_original_zip"
        decompress(plan["compressed_input"]["path"], partial,
                   {k: plan["compressed_input"][k] for k in ("bytes", "sha256")},
                   plan["original_archive_identity"])
        state["stage"] = "verify_all_original_zip_members"
        members, checked_members = verify_zip(partial, plan, receipt)
        save(output / "COMPLETE_ARCHIVE_READBACK.json", {
            "whole_original_archive_identity": plan["original_archive_identity"],
            "members": checked_members, "members_count": len(members),
            "expanded_bytes": plan["expanded_bytes"], "all_SHA_CRC_EOF": True})
        # link() is create-only; unlink only this freshly created temporary name.
        os.link(partial, zip_path)
        partial.unlink()
        sync_dir(zip_path.parent)
        need(file_identity(zip_path, plan["original_archive_identity"]["bytes"])
             == plan["original_archive_identity"], "Published single-link original ZIP")
        state["stage"] = "create_only_original_expansion"
        expand(zip_path, plan["staged_root"], members)
        state["stage"] = "whole_destination_final_readback"
        need(file_identity(zip_path, plan["original_archive_identity"]["bytes"])
             == plan["original_archive_identity"], "Final original ZIP unchanged")
        need(file_identity(plan["compressed_input"]["path"], plan["compressed_input"]["bytes"])
             == {k: plan["compressed_input"][k] for k in ("bytes", "sha256")}, "Final gzip unchanged")
        need(file_identity(Path(__file__).resolve(), 1 << 20) == source_pin, "Receiver source unchanged")
        save(output / "SOURCE_AFTER.json", {"identity": source_pin, "unchanged": True})
        admission = {"schema": "ndu.modal4.checkpoint-export-transport.v1",
            "source_host": "rog", "destination_host": "desktop", "original_root": plan["original_root"],
            "staged_root": plan["staged_root"], "whole_original_archive_identity": plan["original_archive_identity"],
            "accepted_local_receipt": plan["accepted_local_receipt"], "accepted_normal_originals": plan["normal_originals"],
            "no_model_replay_or_reserved_input_reads": True,
            "operator_actual_attempts_returns_and_destination_readbacks": {
                "destination_job_id": job, "source_plan": identity(plan_raw), "receiver_source": source_pin,
                "original_exporter_normal": normal_proof, "compressed_input": plan["compressed_input"],
                "original_archive_members": len(members), "all_member_SHA_CRC_EOF": True,
                "all_expanded_original_SHA_checked": True, "original_ROG_paths_in_freeze_unchanged": True,
                "normal_terminal_is_separate": True}}
        transport_pin = save(receipt_path, admission)
        binding = {"root": plan["original_root"], "staged_root": plan["staged_root"],
            "job_id": plan["export_job_id"], "normal_key": plan["export_normal_key"],
            "normal_originals": plan["normal_originals"], "source_manifest_sha256": plan["export_source_manifest_sha256"],
            "published_commit": plan["export_commit"], "receipt": plan["accepted_local_receipt"],
            "archive": {"path": str(zip_path), **plan["original_archive_identity"]},
            "result": {"path": str(Path(plan["staged_root"]) / "EXPORT_RESULT.json"), **members["EXPORT_RESULT.json"]},
            "model_freeze": {"path": str(Path(plan["staged_root"]) / "MODEL_FREEZE.proposed.json"), **members["MODEL_FREEZE.proposed.json"]},
            "transport_receipt": transport_pin}
        binding_pin = save(output / "CHECKPOINT_EXPORT_BINDING.proposed.json", binding)
        result = {"schema": "ndu.modal4.checkpoint-destination-result.v1", "passed": True,
            "original_exporter_normal": normal_proof, "transport_receipt": transport_pin,
            "checkpoint_export_binding": binding_pin, "model_freeze_identity": plan["model_freeze_identity"],
            "all_original_39_SHA_CRC_EOF_and_expanded_bytes": True,
            "new_model_media_target_native_calls": 0, "new_selection_or_encoder_calls": 0,
            "checkpoint_arrays_numerically_loaded": 0, "normal_terminal_is_separate": True}
        state["status"] = "PASSED"
        state["stage"] = "complete_original_byte_admission"
    except BaseException as exc:
        state["status"] = "FAILED"
        state["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        state["wall_seconds"] = time.monotonic() - START
        usage = resource.getrusage(resource.RUSAGE_SELF)
        state["usage"] = {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                          "max_rss_KiB": usage.ru_maxrss}
        if result is not None:
            try:
                save(output / "RESULT.json", result)
            except BaseException as exc:
                state["status"] = "FAILED"
                state["finalization_errors"].append({"stage": "result", "type": type(exc).__name__, "message": str(exc)})
        save(output / "PROCESS.json", state)
    print(json.dumps({"passed": state["status"] == "PASSED", "stage": state["stage"],
                      "new_scientific_calls": 0, "error": state["error"]}, sort_keys=True), flush=True)
    raise SystemExit(0 if state["status"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
