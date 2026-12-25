"""Pure byte packaging of saved S2 originals; imports no research source."""
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import resource
import stat
import sys
import tarfile
import time

def need(ok, label):
    if not ok:
        raise ValueError(label)

def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result

def parse(raw):
    def bad(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(raw, binary=False):
    return dict(bytes=len(raw), sha256=sha(raw),
                git_blob_sha1=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
                binary=binary, text_lines=None if binary else len(raw.decode("utf-8").splitlines()))

def read(path, limit=16 << 20):
    path = Path(path)
    for ancestor in reversed((path,) + tuple(path.parents)):
        need(not ancestor.is_symlink(), "no_input_symlink")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= limit, "bounded_regular_input")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        b = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(a, k) == getattr(b, k) for k in fields) and len(raw) == a.st_size,
             "complete_stable_input")
        return raw
    finally:
        os.close(fd)

def inventory(root):
    files = []
    for current, dirs, names in os.walk(root, followlinks=False):
        for name in dirs:
            need(not (Path(current) / name).is_symlink(), "no_input_directory_symlink")
        for name in names:
            files.append((Path(current) / name).relative_to(root).as_posix())
            need(len(files) <= 128, "bounded_original_inventory")
    return sorted(files)

def select(value, keys):
    return {key: value[key] for key in keys}

def main():
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    payload = parse(sys.stdin.buffer.read((1 << 20) + 1))
    bindings, own_source = payload["bindings"], payload["package_source"].encode()
    root, out = Path(bindings["original_root"]), Path(bindings["delivery_root"])
    need(sha(own_source) == bindings["package_source_sha256"], "packager_source_identity")
    need(out.parent == root.parent.parent and out.name == "directions_delivery_v1", "fixed_sibling_delivery")
    original_manifest = read(root / "MANIFEST.json", 65536)
    need(len(original_manifest) == 5198 and sha(original_manifest) == bindings["original_manifest_sha256"],
         "original_manifest_identity")
    manifest = parse(original_manifest)
    names = sorted(["MANIFEST.json"] + list(manifest["files"]))
    need(len(names) == 44 and inventory(root) == names, "complete_44_original_inventory")
    originals = {}
    for name in names:
        need(not name.startswith("/") and ".." not in Path(name).parts, "relative_original_member")
        raw = read(root / name)
        pin = dict(bytes=len(original_manifest), sha256=sha(original_manifest)) if name == "MANIFEST.json" else manifest["files"][name]
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "original_pin:" + name)
        originals[name] = raw
    need(sum(len(v) for k, v in originals.items() if k != "MANIFEST.json") == manifest["actual_bytes"],
         "original_total_bytes")
    private_raw = read(bindings["actual_H_private_path"], 65536)
    need(sha(private_raw) == bindings["actual_H_private_sha256"], "actual_H_private_identity")
    actual = parse(private_raw)
    job, status, logs = actual["start"]["job"], actual["status"], actual["read"]
    need(job["id"] == status["job_id"] == logs["job_id"] == bindings["actual_H_job_id"]
         and job["request_digest"] == bindings["actual_H_request_digest"], "same_actual_S2_H")
    need(status["exit_code"] == 0 and status["state"] == "succeeded"
         and all(status[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed"))
         and status["timed_out"] is status["cancelled"] is status["automatic_retry"] is False, "actual_H_complete")
    for channel, expected in (("stdout", 88), ("stderr", 0)):
        row = logs[channel]
        need(row["eof"] is True and row["offset"] == 0 and row["size"] == row["next_offset"] == expected
             and len(bytes.fromhex(row["bytes_hex"])) == expected
             and bytes.fromhex(row["bytes_hex"]) == row["text"].encode()
             and status["log_bytes"][channel] == dict(seen=expected, stored=expected)
             and status["log_synced"][channel] is True
             and status["log_truncated"][channel] is False and status["log_errors"][channel] is None,
             "complete_S2_stream:" + channel)
    parent = parse(originals["PARENT_RESULT.json"])
    driver = parse(originals["worker/DRIVER_RESULT.json"])
    worker = parse(originals["worker/RESULT.json"])
    need(parent["passed"] is driver["passed"] is worker["passed"] is True
         and parent["first_error"] is driver["first_error"] is worker["failure"] is None
         and parent["child_exit_code"] == 0 and parent["adopted"]["final_waitid"] == "ECHILD"
         and parent["source_and_runtime_unchanged"] is driver["source_and_runtime_unchanged"] is True
         and parent["before"] == parent["after"] and driver["before"] == driver["after"], "saved_complete_parent_child")
    out.mkdir(exist_ok=False)
    written, public = {}, {}
    def put(name, raw, binary=False, publish=True):
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        need(read(path, 32 << 20) == raw, "written_full_readback:" + name)
        written[name] = raw
        if publish:
            public[name] = identity(raw, binary)
        return identity(raw, binary)
    def save(name, value):
        return put(name, encode(value))
    put("PACKAGE_SOURCE.py", own_source)
    save("PACKAGE_BINDINGS.json", bindings)
    put("originals/MANIFEST.json", original_manifest)
    put("originals/PARENT_RESULT.json", originals["PARENT_RESULT.json"])
    candidates, seeds, lp_costs = [], [], []
    for seed in (7103, 8207, 9301):
        cert_name = "worker/CERTIFICATE_" + str(seed) + ".json"
        cert = parse(originals[cert_name])
        put("originals/" + Path(cert_name).name, originals[cert_name])
        seed_name = "worker/SEED_" + str(seed) + ".json"
        summary = parse(originals[seed_name])
        put("originals/" + Path(seed_name).name, originals[seed_name])
        seeds.append(summary)
        lp_costs.append(dict(seed=seed, source=cert_name,
            **select(cert["LP"], ("profile", "complete", "cpu_ns", "wall_ns", "pivots", "model_calls", "reverse_api_calls"))))
        for k in range(8):
            name = "worker/CANDIDATE_" + str(seed) + "_" + str(k) + ".json"
            row = parse(originals[name])
            put("originals/" + Path(name).name, originals[name])
            candidates.append(dict(original=name, original_identity=manifest["files"][name],
                **select(row, ("seed", "k", "qualified", "algebraically_eligible", "algebraic_gates",
                    "changed_coordinates", "inward_adjustments", "candidate_bias_sha256",
                    "endpoint_evaluated", "new_gradient_calls", "quantized_success_guaranteed",
                    "no_positive_reference_direction"))))
    work = worker["work"]
    costs = dict(schema="hepta.hard-mac.S2-saved-cost-extraction.v1",
        extraction_only=True, parent=select(parent, ("parent_CPU_through_checks_ns",
            "wall_through_checks_ns", "kernel_parent_rusage", "cost_scope")),
        parent_verification=parent["verification"],
        child_driver=dict(**select(driver, ("cpu_through_final_checks_ns", "wall_through_final_checks_ns", "cost_scope")),
            output=select(driver["output"], ("files", "actual_file_bytes", "actual_total_bytes",
                "reserved_upper_bytes", "records_written", "raw_reserved_bytes", "open_streams", "errors", "caps")),
            IO_attempt_count=len(driver["output"]["attempts"]),
            complete_IO_attempts_source="worker/DRIVER_RESULT.json:output.attempts"),
        child_worker=select(worker, ("cpu_before_result_ns", "wall_before_result_ns", "new_model_calls",
            "new_reverse_API_calls", "new_gradient_extractions", "new_endpoint_calls",
            "LP_profile", "strict_margin_LP_executed", "no_finite_step_success_guarantee",
            "holdout_read", "production_adopted")),
        child_registered_work=select(work, ("actual", "registered_caps", "scope", "model_calls", "reverse_API_calls", "unknown_fields_allowed")),
        child_reservation_count=len(work["reservations"]), per_seed_LP=lp_costs,
        scope_notes=["Child worker includes its LPs; driver includes worker: do not add these nested scopes.",
            "Parent excludes child; parent saved verification is already inside parent CPU.",
            "Final terminal writes, kernel/H cleanup and packaging are outside the saved timing scopes.",
            "No complete end-to-end CPU or endpoint inference cost is inferred."])
    save("COST_SUMMARY.json", costs)
    save("CANDIDATE_SUMMARY.json", dict(schema="hepta.hard-mac.S2-saved-candidate-extraction.v1",
        extraction_only=True, seeds=seeds, slots=candidates, accepted_endpoint_count=None,
        scope="24 saved reference/F64 algebraic slots; endpoints not evaluated; all negative slots preserved."))
    h_public = dict(schema="hepta.hard-mac.S2-actual-H-public-projection.v1",
        projection="Explicit field allowlist; private envelope is not included in this delivery.",
        private_envelope_identity=dict(bytes=len(private_raw), sha256=sha(private_raw)),
        request=select(actual["request"], ("args", "cpu_quota_percent", "executable", "host",
            "idempotency_key", "memory_max_bytes", "nice", "timeout_seconds")),
        start=dict(job=select(job, ("id", "created_unix_ms", "request_digest", "idempotency_key",
            "host", "executable", "args", "execution_mode", "launch_state", "launch_error")),
            reused=actual["start"]["reused"], launch_ok=actual["start"]["launch"]["ok"]),
        status=select(status, ("at_unix_ms", "job_id", "state", "exit_code", "timed_out", "cancelled",
            "automatic_retry", "output_complete", "output_durable", "terminal_publication_confirmed",
            "terminal_publication_protocol", "log_bytes", "log_errors", "log_synced", "log_truncated")),
        read=dict(job_id=logs["job_id"], stdout=logs["stdout"], stderr=logs["stderr"]))
    save("ACTUAL_H_PUBLIC.json", h_public)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, raw in sorted(originals.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime, info.uid, info.gid = len(raw), 0o644, 0, 0, 0
            info.uname = info.gname = ""
            archive.addfile(info, io.BytesIO(raw))
    raw_tar = buffer.getvalue()
    compressed = lzma.compress(raw_tar, format=lzma.FORMAT_XZ, preset=6)
    archive_pin = put("FULL_ORIGINALS.tar.xz", compressed, binary=True, publish=False)
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128 << 20)
    unpacked = decoder.decompress(compressed, max_length=(16 << 20) + 1)
    need(decoder.eof and not decoder.unused_data and unpacked == raw_tar, "bounded_full_XZ_readback")
    member_rows = []
    with tarfile.open(fileobj=io.BytesIO(unpacked), mode="r:") as archive:
        members = archive.getmembers()
        need([v.name for v in members] == sorted(originals), "archive_exact_members")
        for member in members:
            need(member.isfile() and not member.islnk() and not member.issym(), "archive_regular_members")
            raw = archive.extractfile(member).read((16 << 20) + 1)
            need(raw == originals[member.name], "full_archive_member_equal:" + member.name)
            member_rows.append(dict(path=member.name, bytes=len(raw), sha256=sha(raw)))
    save("ARCHIVE_MEMBERS.json", dict(member_count=44, original_bytes=sum(map(len, originals.values())),
        archive=archive_pin, members=member_rows, full_member_bytes_equal=True))
    parts = []
    for index, offset in enumerate(range(0, len(compressed), 196608)):
        name = "parts/FULL_ORIGINALS.part" + str(index).zfill(4) + ".bin"
        raw = compressed[offset:offset + 196608]
        pin = put(name, raw, binary=True)
        parts.append(dict(sequence=index, offset=offset, path=name, **pin))
    rebuilt = b"".join(read(out / v["path"], 196608) for v in parts)
    need(rebuilt == compressed, "full_part_reassembly_equal")
    save("PARTS_MANIFEST.json", dict(schema="hepta.byte-parts.v1", part_bytes=196608,
        archive_name="FULL_ORIGINALS.tar.xz", archive=archive_pin,
        reassembled_bytes=len(rebuilt), reassembled_sha256=sha(rebuilt),
        order="ascending sequence starting at zero, no separators", parts=parts,
        full_reassembly_equal=True))
    for name, raw in originals.items():
        need(read(root / name) == raw, "original_unchanged_after:" + name)
    need(inventory(root) == names and read(bindings["actual_H_private_path"], 65536) == private_raw,
         "inventory_and_private_unchanged")
    save("READBACK.json", dict(all_44_original_members_equal=True, all_originals_unchanged=True,
        original_inventory_equal=True, all_copied_core_equal=True, all_part_bytes_reassembled_equal=True,
        all_created_files_fully_read=True, private_envelope_excluded_from_archive=True,
        scientific_modules_imported=0, new_models=0, new_cost_gradients=0, new_LP_solves=0,
        new_endpoints=0, archive=archive_pin))
    usage = resource.getrusage(resource.RUSAGE_SELF)
    save("PACKAGING_COST.json", dict(scope="Packager main entry through member/part/original readback; final metadata/writes/H excluded.",
        cpu_ns=time.process_time_ns()-cpu, wall_ns=time.perf_counter_ns()-wall,
        kernel_self=dict(maxrss_KiB=usage.ru_maxrss, inblock=usage.ru_inblock, oublock=usage.ru_oublock),
        originals_bytes=sum(map(len, originals.values())), archive_bytes=len(compressed),
        source_only_byte_operations=True, new_scientific_executions=0))
    report = payload["report"].replace("@@ARCHIVE_BYTES@@", str(len(compressed))).replace("@@ARCHIVE_SHA@@", sha(compressed))
    report = report.replace("@@PART_COUNT@@", str(len(parts)))
    report = report.replace("@@CHILD_CPU@@", str(driver["cpu_through_final_checks_ns"]))
    report = report.replace("@@CHILD_WALL@@", str(driver["wall_through_final_checks_ns"]))
    report = report.replace("@@WORKER_CPU@@", str(worker["cpu_before_result_ns"]))
    report = report.replace("@@WORKER_WALL@@", str(worker["wall_before_result_ns"]))
    report = report.replace("@@WORK_ACTUAL@@", json.dumps(work["actual"], sort_keys=True, separators=(",", ":")))
    put("REPORT_ZH.md", report.encode())
    save("MANIFEST.json", dict(schema="hepta.hard-mac.S2-byte-delivery.v1",
        files=public.copy(), archive_local_only=archive_pin,
        source_original_manifest_sha256=sha(original_manifest),
        publication_scope="All listed files plus MANIFEST.json and PATCH_GROUPS.json; local archive is reconstructed from parts.",
        private_raw_published=False))
    groups, pending, lines, amount = [], [], 0, 0
    for name in sorted(k for k in public if not public[k]["binary"]):
        row = public[name]
        if pending and (lines + row["text_lines"] > 450 or amount + row["bytes"] > 196608):
            groups.append(dict(files=pending, changed_text_lines=lines, bytes=amount))
            pending, lines, amount = [], 0, 0
        need(row["text_lines"] < 500, "each_text_file_below_500_lines")
        pending.append(name)
        lines, amount = lines + row["text_lines"], amount + row["bytes"]
    if pending:
        groups.append(dict(files=pending, changed_text_lines=lines, bytes=amount))
    groups.append(dict(files=["PATCH_GROUPS.json"], changed_text_lines=1, bytes=None))
    groups.extend(dict(files=[v["path"]], changed_text_lines=0, binary_file=True, bytes=v["bytes"]) for v in parts)
    save("PATCH_GROUPS.json", dict(groups=groups, every_group_text_lines_below_500=True,
        note="Binary parts use Git binary diffs; changed_text_lines is not a claim that binary bytes are free."))
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(dict(delivery_root=str(out), originals=44, archive=archive_pin, parts=len(parts),
        manifest=public["MANIFEST.json"], groups=public["PATCH_GROUPS.json"],
        candidate_counts=[v["qualified_count"] for v in seeds], new_scientific_executions=0), sort_keys=True))

if __name__ == "__main__":
    main()
