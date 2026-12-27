"""Read-only actual-success admission; no old qualifier/model is called."""
import hashlib
import io
import json
from pathlib import Path
import stat
import zipfile
from integration_io import record, read_bound, write, save

def normal(status, logs, job):
    if (status.get("job_id") != job or logs.get("job_id") != job
        or status.get("state") != "succeeded" or status.get("exit_code") != 0
        or status.get("timed_out") is not False or status.get("cancelled") is not False
        or status.get("output_complete") is not True or status.get("output_durable") is not True):
        raise ValueError("Actual normal complete successful terminal required")
    for name in ("stdout", "stderr"):
        row = logs[name]; raw = bytes.fromhex(row["bytes_hex"])
        if (row["offset"] != 0 or row["next_offset"] != len(raw) or row["size"] != len(raw)
            or row["eof"] is not True or row["text"].encode() != raw
            or status["log_bytes"][name] != {"seen": len(raw), "stored": len(raw)}
            or status["log_synced"][name] is not True or status["log_truncated"][name] is not False
            or status["log_errors"][name] is not None):
            raise ValueError("Exact normal full stream/EOF/status binding")
    return {"passed": True, "job": job, "stdout": logs["stdout"]["size"], "stderr": logs["stderr"]["size"]}

def _tool(tool):
    if tool.get("isError") is True: raise ValueError("Original normal tool error")
    texts = [x["text"] for x in tool["content"] if x["type"] == "text"]
    if len(texts) != 1: raise ValueError("One exact original normal JSON")
    return json.loads(texts[0])

def inspect_zip(value, *, cap, members, extract, check):
    """Whole membership/CRC/SHA against the original manifest, no extraction."""
    kept = {}; rows = {}
    with zipfile.ZipFile(value) as z:
        infos = z.infolist(); names = [x.filename for x in infos]
        if len(names) != members or len(set(names)) != members: raise ValueError("Exact original ZIP member set")
        if sum(x.file_size for x in infos) > cap: raise ValueError("Original ZIP expansion cap")
        for item in infos:
            p = Path(item.filename)
            if (p.is_absolute() or p.as_posix() != item.filename or ".." in p.parts
                or item.is_dir() or item.flag_bits & 1
                or stat.S_ISLNK(item.external_attr >> 16) or item.file_size > cap):
                raise ValueError("Canonical regular original ZIP member")
            check(); h = hashlib.sha256(); count = 0; pieces = []
            with z.open(item) as stream:
                while True:
                    check(); block = stream.read(1 << 20)
                    if not block: break
                    h.update(block); count += len(block)
                    if item.filename in extract: pieces.append(block)
            if count != item.file_size: raise ValueError("Original ZIP EOF length")
            rows[item.filename] = {"bytes": count, "sha256": h.hexdigest()}
            if pieces or item.filename in extract: kept[item.filename] = b"".join(pieces)
        manifest = json.loads(z.read("FILE_MANIFEST.json"))
    # The actual old/new formats use files at this boundary. No fabricated
    # complete-success default is used for a malformed or partial manifest.
    files = manifest["files"]
    if manifest.get("inventory_errors", []) or set(files) | {"FILE_MANIFEST.json"} != set(rows):
        raise ValueError("Original manifest has gaps or inventory errors")
    if any(rows[k] != v for k, v in files.items()): raise ValueError("Original ZIP member SHA differs")
    return {"members": rows, "all_sha_crc_eof_checked": True}, kept

def admit_pure8(source, binding, output, check):
    source = Path(source); output = Path(output)
    prior = json.loads((source/"bindings/PURE8_ACTUAL_SUCCESS_BINDING.json").read_bytes())
    status = json.loads((source/"bindings/PURE8_NORMAL_STATUS.json").read_bytes())
    logs = json.loads((source/"bindings/PURE8_NORMAL_LOGS.json").read_bytes())
    result_frozen = (source/"bindings/PURE8_RESULT.json").read_bytes()
    gate = normal(status, logs, prior["job_id"])
    wanted = {"bytes": 4540890, "sha256": "e09f39abec1896d462d25945235fc8e985728f070ce6b5088876733b0053301c"}
    supplied = binding["pure8_outer_archive"]
    if {k: supplied[k] for k in wanted} != wanted: raise ValueError("Exact successful pure8 archive")
    check(); raw = read_bound(Path(supplied["path"]), wanted, cap=8 << 20)
    write(output/"PURE8_OUTER.original.zip", raw)
    needed = {"OUTER_RESULT.json", "science/RESULT.json", "science/PROCESS.json", "science/records/GROUP_CLOSE.json",
              "science/records/RETURNS.frames", "science.original.zip", "science.RECEIPT.json",
              "science/SOURCE_AFTER.json", "SOURCE_AFTER.json"}
    modules = ("n4_return_pack.py", "n4_retention.py", "n4_return_reader.py", "n4_meter.py", "n4_fraction.py")
    candidate = ("learned_mass_readout.py", "readout_fraction_reference.py", "readout_pure_cases.py")
    needed |= {"source/"+n for n in (*modules, *candidate)}
    zip_report, values = inspect_zip(io.BytesIO(raw), cap=8 << 20, members=109, extract=needed, check=check)
    save(output/"PURE8_OUTER_READBACK_BEFORE_ASSERT.json", zip_report)
    for name in modules:
        if values["source/"+name] != (source/"group"/name).read_bytes(): raise ValueError("Same qualified group core")
    for name in candidate:
        if values["source/"+name] != (source/"candidate"/name).read_bytes(): raise ValueError("Same original readout qualification source")
    if values["science/RESULT.json"] != result_frozen: raise ValueError("Original root-admitted pure8 result")
    result = json.loads(result_frozen); process = json.loads(values["science/PROCESS.json"])
    outer = json.loads(values["OUTER_RESULT.json"]); close = json.loads(values["science/records/GROUP_CLOSE.json"])
    if (result.get("passed") is not True or result.get("all_49_typed_originals_verified") is not True
        or result["candidate_result"]["counts"] != {"attempted":20,"returned":16,"expected_rejections":4}
        or process.get("status") != "PASSED" or process.get("error") is not None
        or process.get("finalization_errors") != [] or process.get("complete_qualification_verified") is not True
        or outer.get("passed_before_archive") is not True or outer["child"]["exit_code"] != 0
        or outer["child"]["timed_out"] is not False or outer.get("error") is not None
        or outer.get("finalization_errors") != [] or close.get("status") != "ACKNOWLEDGED_COMPLETE"
        or close.get("storage_failed") is not False or close.get("error") is not None
        or close["frontier"]["durable_frames"] != 49 or close["frontier"]["pending_complete_frames"]):
        raise ValueError("Original pure8 science/outer/close success conjunction")
    frames = values["science/records/RETURNS.frames"]
    if close["file"] != {"name":"RETURNS.frames", "bytes":len(frames),"sha256":hashlib.sha256(frames).hexdigest()}:
        raise ValueError("Original close binds exact whole journal")
    inner = values["science.original.zip"]
    inner_pin = {"bytes":len(inner),"sha256":hashlib.sha256(inner).hexdigest()}
    if inner_pin != {"bytes":2088586,"sha256":"f510f0f76ea4262b8fb4617421fd67ae0ad687a8705adb3b131186e572c86a1f"}:
        raise ValueError("Original independent science archive")
    inner_report, _ = inspect_zip(io.BytesIO(inner), cap=4 << 20, members=57, extract=set(), check=check)
    save(output/"PURE8_SCIENCE_READBACK_BEFORE_ASSERT.json", inner_report)
    gate.update(schema="ndu.learned8.pure8-prior.v1", outer_archive=wanted,
        science_archive=inner_pin, source_commit=prior["source_commit"],
        same_group_modules=list(modules), same_readout_modules=list(candidate),
        source_scope="Original local readout qualification; new full-tree environment is separately locked.",
        new_pure8_calls=0, new_storage_qualification_calls=0)
    save(output/"PURE8_ADMISSION.json", gate)
    return gate

def admit_old428(source, output, check):
    source = Path(source); output = Path(output)
    hand = json.loads((source/"bindings/OLD428_FIRST_ACTUAL_HANDOFF_V2.json").read_bytes())
    controls = json.loads((source/"bindings/OLD428_FIRST_ACTUAL_CONTROLS_V2.json").read_bytes())
    locator = json.loads((source/"bindings/OLD428_ACTUAL_RETURN_LOCATORS.original.json").read_bytes())
    normal_gate = normal(_tool(controls["terminal"]), _tool(controls["logs"]), hand["normal"]["job"])
    originals = {}; copied = {}
    for row in hand["original_files"]:
        check(); pin = {k: row[k] for k in ("bytes", "sha256")}
        raw = read_bound(Path(row["path"]), pin, cap=64 << 10)
        name = "%02d_%s" % (len(copied), Path(row["path"]).name)
        write(output/"old428_controls"/name, raw)
        originals[row["path"]] = pin; copied[row["path"]] = raw
    root = Path(hand["root"]); out = root/"first_qualification_q1"
    process = json.loads(copied[str(out/"science/PROCESS.json")])
    receipt = json.loads(copied[str(root/"first_qualification_q1.RECEIPT.json")])
    child = json.loads(copied[str(out/"SCIENCE_RETURN.json")])
    if (process.get("status") != "PASSED" or process.get("study_returned_passed") is not True
        or process.get("error") is not None or process.get("finalization_errors") != []
        or receipt.get("status") != "PASSED" or receipt.get("error") is not None
        or receipt.get("finalization_errors") != [] or child.get("actual_exit_code") != 0
        or child.get("timed_out") is not False or child.get("error") is not None):
        raise ValueError("Original428 science and outer terminal")
    if receipt["source_manifest_sha256"] != hand["source_manifest_sha256"] or receipt["commit"] != hand["commit"]:
        raise ValueError("Original428 publication binding")
    original_result = read_bound(out/"science/RESULT.json", {"bytes":248128,
        "sha256":"c753e2d2f30ea75426e1e36b0afa591253b7a07e468ebde01f4f5d9543579c58"}, cap=512 << 10)
    write(output/"OLD428_RESULT.original.json", original_result)
    if original_result != (source/"bindings/OLD428_RESULT.json").read_bytes(): raise ValueError("Exact published original result")
    result = json.loads(original_result)
    if result.get("passed") is not True or result["complete_counts"]["passed"] is not True:
        raise ValueError("Actual original428 matrix complete")
    expected_source = json.loads((source/"prior427/SOURCE_MANIFEST.json").read_bytes())["files"]
    for name, pin in expected_source.items():
        check()
        if record(root/"source"/name, cap=1 << 20) != pin: raise ValueError("Old frozen source changed")
    archive_pin = {k: hand["archive"][k] for k in ("bytes", "sha256")}
    check(); actual_archive = record(Path(hand["archive"]["path"]), cap=512 << 20)
    save(output/"OLD428_ARCHIVE_IDENTITY_BEFORE_ASSERT.json", actual_archive)
    if actual_archive != archive_pin or receipt["archive"] != hand["archive"]:
        raise ValueError("Actual old archive identity")
    # Complete ZIP member SHA/CRC verification is inherited from the exact
    # actual428 receipt; this new read verifies its whole byte identity only.
    frames = {"bytes":locator["before"][0],"sha256":locator["before"][1]}
    check(); actual_frames = record(Path(locator["frame_path"]), cap=512 << 20)
    save(output/"OLD428_FRAME_IDENTITY_BEFORE_ASSERT.json", actual_frames)
    if (actual_frames != frames or locator.get("passed") is not True
        or locator["before"] != locator["after"] or locator["frame_count"] != 5829
        or locator["captures"] != 3560 or locator["completed_calls"] != 2267):
        raise ValueError("Actual old journal/locator binding")
    gate = {"schema":"ndu.learned8.old428.admitted.v1","passed":True,
        "normal":normal_gate,"source_manifest_sha256":hand["source_manifest_sha256"],
        "source_commit":hand["commit"],"frames_path":locator["frame_path"],"frames":frames,
        "selected":locator["selected"],"tree_identity":result["scope"]["base_tree"],
        "objective_identity":result["scope"]["base_objective"],"original_controls":originals,
        "archive":archive_pin,"archive_member_verification_inherited_from_exact_receipt":True,
        "new_old_qualifier_model_or_C0_calls":0}
    save(output/"OLD428_ADMISSION.json", gate)
    return gate
