"""Retention-only export of complete raw group keys; no model or value execution."""
import gzip
import hashlib
import json
import resource
import struct
import time
import zipfile
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(protocol_path):
    started, cpu = time.monotonic(), time.process_time()
    protocol_path = Path(protocol_path)
    protocol = json.loads(protocol_path.read_bytes())
    output = Path(protocol["output"])
    output.mkdir(mode=0o700)
    inputs = {}
    for name, pin in protocol["inputs"].items():
        raw = Path(pin["path"]).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
        inputs[name] = raw
    with (output / "CLAIM.json").open("x") as stream:
        json.dump({"scientific_key": protocol["scientific_key"], "protocol_sha256": sha(protocol_path.read_bytes()),
                   "automatic_retry": False, "created_unix_ns": time.time_ns()}, stream)
    rows = json.loads(gzip.decompress(inputs["targets"]))
    prior = json.loads(inputs["alias_result"])
    assert prior["necessary_target_consistency_passed"] and prior["target_conflicting_groups"] == 0
    r3result = json.loads(inputs["r3_result"])
    r3pins = {p["path"]: p for p in r3result["fully_completed_artifacts"]}
    archive = zipfile.ZipFile(Path(protocol["inputs"]["e6_archive"]["path"]))
    result_raw = archive.read("scientific/RESULT.json")
    assert sha(result_raw) == protocol["e6_result_sha256"]
    actual = json.loads(result_raw)
    pins = {p["path"]: p for p in actual["fully_completed_artifacts"]}
    case_rows = {}
    for row in rows:
        case_rows.setdefault((row["ordinal"], row["case_id"]), []).append(row)
    allkeys, axes, off = [], [], 0
    bytes_read, artifact_reads = 0, []
    for (ordinal, cid), current in case_rows.items():
        prefix = "cases/%03d_%s/" % (ordinal, cid)
        blobs = {}
        for role, suffix in (("H48", "candidate_H48.f64le"), ("forward", "candidate_FORWARD.f64le"), ("actions", "candidate_ACTIONS.u8")):
            name = prefix + suffix
            b = archive.read("scientific/" + name)
            assert len(b) == pins[name]["bytes"] and sha(b) == pins[name]["sha256"]
            blobs[role] = b; bytes_read += len(b); artifact_reads.append(pins[name])
        n = len(current)
        assert len(blobs["H48"]) == 384*n and len(blobs["forward"]) == 400*n and len(blobs["actions"]) == n
        terminal = bytearray()
        for i, row in enumerate(current):
            assert row["state"] == i and blobs["actions"][i] == row["e6_action"]
            term = blobs["forward"][400*i+32:400*i+48]
            terminal.extend(term)
            allkeys.append(blobs["H48"][384*i:384*(i+1)] + bytes(row["legal_mask"]) + term)
        old_actions = bytes(row["old_action"] for row in current)
        r3pin = r3pins[prefix + "reference_r3_ACTIONS.u8"]
        assert len(old_actions) == r3pin["bytes"] and sha(old_actions) == r3pin["sha256"]
        axes.append(dict(ordinal=ordinal, case_id=cid, states=n, first_global_row=off,
                         H48=pins[prefix+"candidate_H48.f64le"], actions=pins[prefix+"candidate_ACTIONS.u8"],
                         reference_actions=r3pin, forward=pins[prefix+"candidate_FORWARD.f64le"],
                         projected_terminal_bytes=len(terminal), projected_terminal_sha256=sha(terminal)))
        off += n
    unique = sorted(set(allkeys))
    assert len(allkeys) == 76984 and len(unique) == prior["counts"]["full_decision_input_groups"] == 48139
    group_ids = {key: i for i, key in enumerate(unique)}
    raw_keys = b"".join(unique)
    raw_ids = b"".join(struct.pack("<I", group_ids[key]) for key in allkeys)
    def encoded(x):
        return (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode()
    payloads = {"GROUP_KEYS.raw406": raw_keys, "ROW_TO_GROUP.u32le": raw_ids,
                "CASE_AXIS.private.json": encoded(axes), "TARGET_ROWS.private.json.gz": inputs["targets"],
                "ORIGINAL_E6_RESULT.json": result_raw, "ORIGINAL_R3_RESULT.json": inputs["r3_result"],
                "PRIOR_ALIAS_RESULT.json": inputs["alias_result"], "CAPTURE_READ_PINS.private.json": encoded(artifact_reads),
                "LAYOUT.json": encoded(dict(group_record_bytes=406, groups=48139, rows=76984,
                    group_order="lexicographic raw bytes", row_order="ordinal then original state index",
                    H48=[0,384], mask=[384,390], terminal_scores=[390,406], ids_dtype="little endian u32")),
                "EXPORT_PROTOCOL_FROZEN.json": protocol_path.read_bytes(),
                "export_certificate.py": Path(__file__).read_bytes(),
                "verify_certificate.py": Path(protocol["verifier_path"]).read_bytes()}
    manifest = {name: {"bytes": len(b), "sha256": sha(b)} for name, b in payloads.items()}
    packed = output / "COMPLETE_RAW_GROUP_CERTIFICATE.private.zip"
    with zipfile.ZipFile(packed, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False) as z:
        for name, b in payloads.items():
            z.writestr(name, b)
        z.writestr("MANIFEST.json", encoded(manifest))
    for name, pin in protocol["inputs"].items():
        raw = Path(pin["path"]).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
    rb = packed.read_bytes()
    receipt = dict(schema="wsp.e6.raw-group-certificate-retention.v1", scientific_key=protocol["scientific_key"],
                   source_model_reexecuted=False, prior_alias_job_replayed=False, original_archive_modified=False,
                   Fresh6_read=False, blind_data_read=False, new_Actor_calls=0, new_argmax_calls=0,
                   new_value_DP_calls=0, new_training_steps=0, new_solver_calls=0, new_weight_candidates=0,
                   additional_saved_state_key_bindings=len(allkeys), additional_full_key_sort_and_unique=1,
                   additional_original_source_artifact_bytes_read=bytes_read,
                   groups=len(unique), group_key_bytes=len(raw_keys), row_group_bytes=len(raw_ids),
                   original_e6_archive=protocol["inputs"]["e6_archive"], full_original_archive_in_Library_claimed=False,
                   certificate={"bytes":len(rb), "sha256":sha(rb), "path":str(packed)},
                   cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-started,
                   maximum_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (output / "EXPORT_RECEIPT.json").write_bytes(encoded(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    import sys
    resource.setrlimit(resource.RLIMIT_CPU, (120,121))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824,1073741824))
    run(sys.argv[1])
