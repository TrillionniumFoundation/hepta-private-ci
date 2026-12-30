"""Read existing B07 artifacts only; no network, decompression, pixel decode or model."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zlib


def raw_pin(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("single-link regular original")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(65536):
            digest.update(block)
    after = path.lstat()
    if (info.st_ino, info.st_size, info.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("original changed during read")
    return {"bytes": info.st_size, "sha256": digest.hexdigest()}


def main(config):
    root, source_root, output = map(Path, (config["actual"], config["source_root"], config["output"]))
    output.mkdir(mode=0o700, exist_ok=False)
    checks = []
    def require(value, name):
        checks.append({"name": name, "passed": bool(value)})
        if not value:
            raise AssertionError(name)
    def put(name, data):
        path = output / name
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        return {"path": str(path), **raw_pin(path)}
    def json_put(name, value):
        return put(name, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
    put("COLLECT_READONLY_V1.py", config["collector_source"].encode())
    outer = {}
    for role in ("stdout", "stderr"):
        outer[role] = put("ACQUISITION_" + role.upper() + ".log", config[role].encode())
    terminal = json.loads(config["stdout"])
    require(config["job"]["state"] == "succeeded" and config["job"]["exit_code"] == 0
            and config["job"]["timed_out"] is False, "authoritative H succeeded exit 0")
    require(terminal["passed"] is True and terminal["written_members"] == 240
            and terminal["expected_members"] == 240, "terminal passed and complete fixed members")
    receipt_path = root / "ACQUISITION_RECEIPT.json"
    require(raw_pin(receipt_path) == {k: terminal["receipt"][k] for k in ("bytes", "sha256")},
            "terminal exact final receipt")
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["passed"] is True and receipt["status"] == "ACQUIRED"
            and receipt["complete_captures"] == 30 and receipt["written_members"] == 240,
            "receipt acquired all 30 captures and 240 files")
    require(receipt["primary_failure"] is None and receipt["secondary_errors"] == []
            and receipt["writer_retention_errors"] == [], "no hidden acquisition or retention failure")
    require(receipt["source_before"] == receipt["source_after"], "source before and after exact")
    require(receipt["metadata_before"] == receipt["metadata_after"], "metadata before and after exact")
    require(receipt["plan_before"] == receipt["plan_after"], "plan before and after exact")
    for row in receipt["source_before"]["files"] + [receipt["source_before"]["freeze"]]:
        require(raw_pin(source_root / row["relative_path"]) == {k: row[k] for k in ("bytes", "sha256")},
                "current exact source " + row["relative_path"])
    for row in receipt["metadata_before"]:
        require(raw_pin(Path(row["path"])) == {k: row[k] for k in ("bytes", "sha256")},
                "current exact metadata " + row["role"])
    rows, directory_count = {}, 1
    for path in sorted(root.rglob("*")):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            directory_count += 1
        else:
            rows[str(path.relative_to(root))] = raw_pin(path)
    expected = receipt["retained_files_before_this_receipt"] + [terminal["receipt"]]
    require(len(expected) == len(rows) == len({x["relative_path"] for x in expected}),
            "retained inventory includes every original and final receipt exactly once")
    for row in expected:
        require(rows.get(row["relative_path"]) == {k: row[k] for k in ("bytes", "sha256")}
                and row["complete_write"] is True and row["fsync_succeeded"] is True,
                "retained exact " + row["relative_path"])
    total = sum(x["bytes"] for x in rows.values())
    require(total == terminal["storage_after_receipt"]["file_bytes"]
            and len(rows) == terminal["storage_after_receipt"]["regular_files"]
            and directory_count == terminal["storage_after_receipt"]["directories_including_root"],
            "independent actual directory totals equal terminal")
    limit = receipt["fixed_limits"]
    require(total <= limit["retained_bytes"] and len(rows) <= limit["retained_files"]
            and directory_count <= limit["retained_directories"], "actual inclusive capacity")
    require(total + sum(x["bytes"] for x in outer.values()) <= limit["retained_bytes"],
            "conservative capacity including outer stdout and stderr")
    plan = json.loads((source_root / "RANGE_PLAN_V1.json").read_bytes())
    role_summary, members = {}, []
    raw_ranges = {v["sha256"]: root / k for k, v in rows.items() if k.endswith(".range")}
    require(len(raw_ranges) == 30, "30 retained unique raw ranges")
    for role, frames in (("past", [0,1,2,3]), ("future", [4,5,6,7])):
        name = role.upper() + "_MANIFEST.json"
        m = json.loads((root / name).read_bytes())
        require(m["role"] == role and m["status"] == "MEMBERS_COMPLETE"
                and m["finite_denominator"] == 30 and len(m["rows"]) == 30,
                role + " manifest complete")
        require([x["capture_id"] for x in m["rows"]] == [x["capture_id"] for x in plan["ranges"]],
                role + " original fixed ordered capture set")
        require(m["jpeg_pixel_decode_performed"] is False and m["future_scoring_performed"] is False,
                role + " no decode or scoring")
        local = []
        for row, planned in zip(m["rows"], plan["ranges"]):
            require(row["weight"] == {"numerator": 1, "denominator": 30}
                    and row["window_start"] == 0 and row["available_frames"] == frames
                    and row["expected_frames"] == frames and row["status"] == "complete",
                    role + " fixed census row " + row["capture_id"])
            for member in row["members"]:
                rel = member["relative_path"]
                require(rel == role + "/" + row["capture_id"] + "/" + ("%05d.jpg" % member["frame_index"])
                        and member["frame_index"] in frames and member["role"] == role
                        and rows[rel] == {k: member[k] for k in ("bytes", "sha256")}
                        and member["complete_write"] is True and member["fsync_succeeded"] is True
                        and member["jpeg_pixel_decode_performed"] is False, "exact JPEG bytes " + rel)
                jpeg = (root / rel).read_bytes()
                require(zlib.crc32(jpeg) & 0xffffffff == member["crc32"], "JPEG CRC without pixel decode " + rel)
                raw = raw_ranges[member["range_sha256"]].read_bytes()
                start = member["range_offset"] + member["local_header_bytes"]
                compressed = raw[start:start + member["compressed_bytes"]]
                require(len(compressed) == member["compressed_bytes"]
                        and hashlib.sha256(compressed).hexdigest() == member["compressed_sha256"],
                        "retained compressed slice identity " + rel)
                local.append(member)
        require(len(local) == 120 and len({x["relative_path"] for x in local}) == 120, role + " exact 120 members")
        role_summary[role] = {"manifest": {"path": str(root/name), **rows[name]},
            "members": len(local), "jpeg_bytes": sum(x["bytes"] for x in local),
            "captures": 30, "frames": frames}
        members.extend(local)
    require(len(members) == 240 and sum(x["bytes"] for x in members) == 35286492, "all JPEG byte total")
    http = receipt["http"]
    require(http["logical_open_attempts"] == 31 and http["get_attempts"] == 30
            and http["automatic_retries"] == http["automatic_redirect_followups"] == 0,
            "one HEAD plus 30 GET with no retries or redirects")
    require(http["application_body_bytes_read"] == 35219964
            and http["application_body_plus_rendered_headers"] <= limit["all_response_body_and_header_bytes"],
            "measured application body plus headers bounded")
    require(all(receipt[k] == 0 for k in ("jpeg_pixel_decodes","model_calls","native_calls","training_updates")),
            "zero pixel decoding models native and training")
    require(len(receipt["resources"]["actual_affinity"]) == 1
            and receipt["resources"]["address_space_soft_hard"][0] == 268435456
            and receipt["resources"]["aggregate_memory_enforcement_proven"] is False,
            "actual resource observation without inferred aggregate proof")
    inventory = json_put("ACTUAL_DIRECTORY_READBACK_V1.json", {
        "schema":"hepta.b07-existing-acquisition-byte-readback.v1", "passed":True,
        "original_root":str(root), "files":[{"relative_path":k,**v} for k,v in rows.items()],
        "file_bytes":total, "directories_including_root":directory_count,
        "checks":checks, "additional_network_requests":0, "jpeg_pixel_decodes":0,
        "zip_decompression_calls":0, "model_calls":0})
    summary = {
        "schema":"hepta.b07-acquisition-safe-summary.v2", "passed":True,
        "actual_job":config["job"], "unique_invocation_key":config["invocation_key"],
        "actual_directory":str(root), "source_root":str(source_root),
        "receipt":{"path":str(receipt_path),**raw_pin(receipt_path)}, "terminal":terminal,
        "complete_captures":30, "members":240, "roles":role_summary,
        "source_and_metadata_before_after_and_current_exact":True,
        "http":http, "original_directory_files":len(rows), "original_directory_bytes":total,
        "original_directory_directories_including_root":directory_count,
        "outer_streams":outer, "original_directory_plus_outer_stream_bytes":total+sum(x["bytes"] for x in outer.values()),
        "retained_limit_bytes":limit["retained_bytes"], "readback":inventory,
        "resources":receipt["resources"], "checks_passed":len(checks),
        "additional_network_requests":0, "jpeg_pixel_decodes":0,
        "zip_decompression_calls":0, "model_calls":0, "training_updates":0,
        "private_boundary":"Original JPEGs, compressed ranges and HTTP material stay private; no pixels in this summary.",
        "license_scope":receipt["license_scope"],
        "scope":"Completed fixed 30-capture acquisition only; no IID, calibration or generation-quality result."}
    result = json_put("SAFE_SUMMARY_V2.json",summary)
    print(json.dumps({"passed":True,"summary":result,"inventory":inventory,
        "checks":len(checks),"actual_bytes":total,"inclusive_bytes":summary["original_directory_plus_outer_stream_bytes"]}))


if __name__ == "__main__":
    main(json.load(sys.stdin))
