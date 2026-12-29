"""Admit one fixed FAILED encoder prefix, without replaying any numerical operation."""
from hashlib import sha256
import importlib.util
import os
from pathlib import Path
import re
import stat
import sys
import zipfile
from fresh_io import parse, stable, relative
from range_encode_common import plain_json
from erp_words import need, identity, decode_capture, exact_tensor_words

ROLES = ("processor", "model_forward", "pooling")

def stream_identity(path, cap, check):
    path = Path(path)
    need(path.is_absolute() and not any(p.is_symlink() for p in (path, *path.parents)),
         "Absolute nonsymlink original")
    h, size = sha256(), 0
    with path.open("rb") as handle:
        a = os.fstat(handle.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap,
             "Bounded single-link original")
        for raw in iter(lambda: handle.read(1048576), b""):
            check()
            size += len(raw)
            h.update(raw)
        b = os.fstat(handle.fileno())
    token = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    need(token(a) == token(b) and size == a.st_size, "Original changed while hashing")
    return {"bytes": size, "sha256": h.hexdigest()}

def read_pinned(record, name, output, cap=2*1024**2):
    need(type(record) is dict and set(record) == {"path", "bytes", "sha256"},
         "Exact original path identity")
    output.check()
    raw = stable(record["path"], cap)
    output.put("prior/" + name, raw)
    need(identity(raw) == {k: record[k] for k in ("bytes", "sha256")},
         "Pinned original differs: " + name)
    return raw

def normal(record, job_id, exit_code, label, output):
    status_raw = read_pinned(record["status"], label + "_STATUS.original.json", output)
    logs_raw = read_pinned(record["logs"], label + "_LOGS.original.json", output, 4*1024**2)
    status, logs = plain_json(status_raw), plain_json(logs_raw)
    need(status.get("job_id") == logs.get("job_id") == job_id
         and type(status.get("exit_code")) is int and status["exit_code"] == exit_code
         and status.get("state") == ("succeeded" if exit_code == 0 else "failed")
         and status.get("timed_out") is False and status.get("cancelled") is False
         and status.get("automatic_retry") is False and status.get("output_complete") is True
         and status.get("output_durable") is True and status.get("terminal_publication_confirmed") is True,
         "Actual fixed normal terminal")
    streams = {}
    for name in ("stdout", "stderr"):
        row = logs[name]
        need(type(row) is dict and row.get("offset") == 0 and row.get("eof") is True
             and type(row.get("size")) is int and 0 <= row["size"] <= 1048576
             and type(row.get("bytes_hex")) is str
             and re.fullmatch(r"(?:[0-9a-f]{2})*", row["bytes_hex"]) is not None,
             "Complete original bounded normal stream")
        raw = bytes.fromhex(row["bytes_hex"])
        need(len(raw) == row["size"] == row["next_offset"]
             and raw.decode("utf8") == row["text"]
             and status["log_bytes"][name] == {"seen": len(raw), "stored": len(raw)}
             and status["log_synced"][name] is True and status["log_truncated"][name] is False
             and status["log_errors"][name] is None, "No missing normal stream bytes")
        streams[name] = identity(raw)
    return {"job_id": job_id, "exit_code": exit_code, "status": identity(status_raw),
            "logs": identity(logs_raw), "streams": streams}

def legacy_modules(source_root, pins):
    """Load the three exact legacy files under separate module identities.

    Their original flat imports are scoped only while loading; new group modules
    are restored immediately. Neither legacy source bytes nor the new writer are
    rewritten. This is an isolated-process Python module alias, not an owner or
    external-runtime identity override.
    """
    source_root = Path(source_root)
    names = ("n4_fraction", "n4_return_pack", "n4_return_reader")
    saved = {name: sys.modules.get(name) for name in names}
    loaded = {}
    try:
        for name in names:
            filename = name + ".py"
            raw = stable(source_root/filename, 1024**2)
            need(identity(raw) == pins[filename], "Exact legacy reader closure")
            alias = "_encoder_v3_legacy_" + name
            need(alias not in sys.modules, "Legacy reader is admitted exactly once")
            spec = importlib.util.spec_from_file_location(alias, source_root/filename)
            need(spec is not None and spec.loader is not None, "Exact local Python source loader")
            module = importlib.util.module_from_spec(spec)
            sys.modules[alias] = module
            sys.modules[name] = module
            spec.loader.exec_module(module)
            loaded[name] = module
    finally:
        for name, original in saved.items():
            if original is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = original
    return loaded["n4_return_pack"], loaded["n4_return_reader"]

def admit_fixed(fixed, source_originals, output):
    """Full original archive/files and the successful read-only audit are separate gates."""
    need(fixed["schema"] == "natural400.encoder-prefix-recovery.prior-fixed.v1"
         and fixed["previous_failure_relabelled"] is False, "Explicit failed-prefix profile")
    root = Path(fixed["output"])
    controls = {}
    for name, record in sorted(fixed["controls"].items()):
        need(record["path"] == str(root/name), "Fixed original control path")
        controls[name] = parse(read_pinned(record, "original_" + name, output))
    launches = {}
    for record in fixed["original_launch"]:
        name = Path(record["path"]).name
        launches[name] = parse(read_pinned(record, "launch_" + name, output))
    old_normal = normal(fixed["normal"], fixed["normal_job"], 1, "original", output)
    failure, process, receipt = (controls[n] for n in ("FAILURE.json", "PROCESS.json", "RECEIPT.json"))
    need(failure.get("type") == "RuntimeError"
         and failure.get("message") == "Before-next-operation resource boundary"
         and process.get("status") == receipt.get("status") == "FAILED"
         and process.get("finalization_errors") == []
         and receipt.get("normal_job_before") == receipt.get("normal_job_after") == fixed["normal_job"]
         and receipt.get("target_reads") == 0 and receipt.get("automatic_retry") is False
         and controls["SOURCE_AFTER.json"].get("same") is True,
         "Exactly the preserved cooperative failure, not an arbitrary unsuccessful run")
    need(receipt["original_archive"] == fixed["archive"]
         and receipt["actual_source_commit"] == fixed["source_commit"]
         and receipt["source_manifest_sha256"] == fixed["source_manifest_sha256"],
         "Original source/job/archive provenance")
    original_inputs = stable(root/"INPUT_BINDING.original.json", 2*1024**2)
    output.put("prior/INPUT_BINDING.original.json", original_inputs)
    need(identity(original_inputs)["sha256"] == receipt["input_binding_sha256"]
         and parse(original_inputs) == launches["INPUT_BINDING.root.json"],
         "The original complete public cohort binding")
    source_mf = source_originals["vendor_encoder_v3/SOURCE_MANIFEST.json"]
    need(sha256(source_mf).hexdigest() == fixed["source_manifest_sha256"],
         "Vendor closure is the actually executed old source")
    original_source_map = {"SOURCE_MANIFEST.json": identity(source_mf)}
    for row in parse(source_mf)["members"]:
        name = row["path"]
        record = {k: row[k] for k in ("bytes", "sha256")}
        need(identity(source_originals["vendor_encoder_v3/" + name]) == record,
             "Every original vendor source byte")
        original_source_map[name] = record
    need(controls["SOURCE_AFTER.json"]["files"] == original_source_map
         and len(original_source_map) == 30, "All thirty old source identities")

    members = dict(controls["FULL_PREFIX_MANIFEST.json"]["members"])
    mfpin = {k: fixed["controls"]["FULL_PREFIX_MANIFEST.json"][k] for k in ("bytes", "sha256")}
    members["FULL_PREFIX_MANIFEST.json"] = mfpin
    archive = Path(fixed["archive"]["path"])
    need(stream_identity(archive, 96*1024**2, output.check)
         == {k: fixed["archive"][k] for k in ("bytes", "sha256")}, "Whole original archive rehash")
    observed_members = []
    with zipfile.ZipFile(archive) as zipped:
        need(len(zipped.infolist()) == len(members) == 360
             and set(zipped.namelist()) == set(members), "All original archive members exactly once")
        for name in sorted(members):
            output.check()
            path = relative(root, name)
            record = members[name]
            info = zipped.getinfo(name)
            need(not info.is_dir() and info.file_size == record["bytes"], "Original archive member extent")
            h, size = sha256(), 0
            with zipped.open(name) as handle:
                for raw in iter(lambda: handle.read(1048576), b""):
                    output.check()
                    size += len(raw)
                    h.update(raw)
            got = {"bytes": size, "sha256": h.hexdigest()}
            need(got == record == stream_identity(path, 96*1024**2, output.check),
                 "Original archive SHA/CRC/EOF and unpacked bytes: " + name)
            observed_members.append({"name": name, **got})
    files = []
    for path in root.rglob("*"):
        need(not path.is_symlink(), "No original-prefix symlink")
        if path.is_file():
            files.append(path.relative_to(root).as_posix())
    need(set(files) == set(members) | {"RECEIPT.json"},
         "Only the fixed archive members plus post-archive receipt")
    output.json("PRIOR_ARCHIVE_READBACK.json", {"archive": fixed["archive"], "members": observed_members,
        "all_member_SHA_CRC_EOF": True, "original_job_status": "FAILED"})

    audit = fixed["readback"]
    audit_normal = normal(audit["normal"], audit["normal_job"], 0, "readback_v2", output)
    mfraw = read_pinned(audit["manifest"], "readback_FILE_MANIFEST.original.json", output)
    m = parse(mfraw)
    need(m.get("status") == "PASSED" and m.get("original_job_stays_failed") is True
         and len(m["members"]) == 20, "Original successful read-only audit")
    read_pinned(audit["script"], "readback_SCRIPT.original.py", output)
    audit_values = {}
    seen = set()
    for row in m["members"]:
        name = row["name"]
        need(name not in seen, "Unique audit member")
        seen.add(name)
        raw = stable(relative(audit["output"], name), 1024**2)
        output.put("prior/readback/" + name, raw)
        need(identity(raw) == {k: row[k] for k in ("bytes", "sha256")}, "Full actual audit member")
        audit_values[name] = parse(raw)
    result = audit_values["RESULT.json"]
    audit_process = audit_values["PROCESS.json"]
    need(result.get("status") == "PASSED_READ_ONLY_VERIFICATION_OF_FAILED_ORIGINAL"
         and result.get("original_job") == fixed["normal_job"] and result.get("original_status") == "FAILED"
         and result.get("complete_call_counts") == fixed["expected_counts"]
         and result.get("f32_pairs") == 29 and result.get("new_pooling") == 0
         and result.get("new_foundation_calls") == 0 and result.get("new_target_reads") == 0
         and result.get("original_success_relabelled") is False
         and audit_process.get("status") == "PASSED" and audit_process.get("error") is None
         and audit_process.get("normal_job_before") == audit_process.get("normal_job_after") == audit["normal_job"],
         "Real read-only verification did not replay science")
    need(members["returns/RETURNS.frames"] == fixed["frames"],
         "Fixed actual complete frame identity")
    observed_raw = stable(root/"OBSERVED_MANIFEST.json", 1024**2)
    output.put("prior/OBSERVED_MANIFEST.original.json", observed_raw)
    need(identity(observed_raw) == members["OBSERVED_MANIFEST.json"], "Original aggregate public observations")
    return {"root": root, "archive": archive, "members": members,
            "observed_raw": observed_raw, "inputs": parse(original_inputs),
            "audit_values": audit_values, "normal": old_normal, "readback_normal": audit_normal}

def expand_prefix(fixed, admitted, vendor_root, output):
    """Expand the existing 212 captures once; keep only bytes needed by this recovery."""
    pack, reader = legacy_modules(vendor_root, fixed["reader_sources"])
    frame_path = admitted["root"]/"returns"/pack.FILE
    frame_stat_token = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    frame_stat_before = frame_stat_token(frame_path.stat())
    frame_identity_before = stream_identity(frame_path, 96*1024**2, output.check)
    need(frame_identity_before == fixed["frames"], "Fixed original complete bytes before legacy scan")
    index = pack.scan_log(frame_path)
    frame_identity_after_scan = stream_identity(frame_path, 96*1024**2, output.check)
    need(frame_identity_before == frame_identity_after_scan == fixed["frames"]
         and frame_stat_token(frame_path.stat()) == frame_stat_before,
         "Original complete bytes and file identity unchanged across legacy scan")
    # The frozen legacy scanner has no whole-file SHA field. Keep its ABI exact;
    # whole-file identity is established by the independent streaming reads above.
    need(set(index) == {"path", "records", "captures", "events", "bytes", "frame_count",
                        "last_frame_sha256"} and index["path"] == frame_path
         and index["bytes"] == frame_identity_before["bytes"]
         and index["frame_count"] == 303 and len(index["captures"]) == 212
         and len(index["events"]) == 91 and len(index["records"]) == 1000,
         "Exactly the retained old complete prefix")
    expected = admitted["audit_values"]["COMPLETE_CAPTURE_MANIFESTS.json"]
    need(index["captures"] == expected["captures"]
         and index["last_frame_sha256"] == expected["last_frame_sha256"],
         "Independent actual capture inventory")
    obs = parse(admitted["observed_raw"])
    requests, returns, pairs, named, events = {}, {}, [], [], []
    pending_request = pending_return = None
    rr = pack.RecordReader(index["path"])
    try:
        need(frame_stat_token(os.fstat(rr.fd)) == frame_stat_before,
             "Legacy RecordReader opened the same immutable file snapshot")
        for locator in index["events"]:
            output.check()
            events.append(pack.parse_json(rr.raw(locator, locator["sha256"])))
        need(events == admitted["audit_values"]["ORIGINAL_FRAME_EVENTS.json"], "Original event words")
        for name, capture in index["captures"].items():
            output.check()
            got = reader._expand_capture(capture, index, rr)
            # Expand every actual capture before any subset is consumed.
            if name == "fresh_encoder_observed_manifest":
                need(decode_capture(got) == admitted["observed_raw"], "Original observed manifest capture")
                continue
            match = re.fullmatch(r"encoder_return_([0-9]{6})_(processor|model_forward|pooling)", name)
            if match:
                n, role = int(match[1]), match[2]
                data = decode_capture(got)
                need(type(data) is dict and set(data) == {"id", "role", "value"}
                     and data["id"] == n and data["role"] == role and n not in returns
                     and role == ROLES[(n-1) % 3], "Original actual stage return")
                row = {"logical_id": n, "role": role, "name": name,
                       "capture_sequence": capture["capture_sequence"], "frame": capture["frame"],
                       "producer": "original_failed_v3", "normal_job": fixed["normal_job"]}
                returns[n] = row
                named.append(row)
                if name == fixed["pending"]["model_capture"]:
                    pending_return = data
            elif re.fullmatch(r"encoder_request_[0-9]{6}", name):
                n = int(name.rsplit("_", 1)[1])
                need(n not in requests, "Unique old request")
                requests[n] = {"name": name, "frame": capture["frame"]}
                if name == fixed["pending"]["request_capture"]:
                    pending_request = decode_capture(got)
            elif re.fullmatch(r"encoder_f32_return_[0-9]{3}", name):
                n = int(name.rsplit("_", 1)[1]); ordinal, mode = divmod(n, 4)
                data = decode_capture(got)
                need(type(data) is dict and set(data) == {"mode", "input_sha256", "raw_and_unit_f32le",
                    "shape", "towers_before", "towers_after"} and data["mode"] == mode
                    and data["shape"] == (2, 768)
                    and data["input_sha256"] == obs["rows"][ordinal]["inputs"][mode]["sha256"],
                    "Original F32 modality and visible input")
                raw = data["raw_and_unit_f32le"]
                old = admitted["audit_values"]["ORIGINAL_F32_PAIRS.json"][n]
                need(n == len(pairs) and len(raw) == 6144 and identity(raw) == old["identity"]
                     and stable(admitted["root"]/("embeddings/%02d_%d.f32" % (ordinal, mode)), 6144) == raw,
                     "Original F32 pair copied without recomputation")
                before, after = data["towers_before"], data["towers_after"]
                need(set(before) == set(after) == {"vision", "audio", "language"}
                     and all(type(v) is int and v >= 0 for v in (*before.values(), *after.values())),
                     "Only actually saved tower counters")
                delta = {k: after[k]-before[k] for k in before}
                need(delta == {"vision": int(mode in (1,3)), "audio": int(mode == 2), "language": 1},
                     "Saved old pair hook evidence")
                origin = {"producer": "original_failed_v3", "normal_job": fixed["normal_job"],
                          "name": name, "capture_sequence": capture["capture_sequence"], "frame": capture["frame"]}
                pairs.append({"raw": raw, "index": n, "mode": mode, "input_sha256": data["input_sha256"],
                    "raw_f32_sha256": sha256(raw[:3072]).hexdigest(),
                    "unit_f32_sha256": sha256(raw[3072:]).hexdigest(),
                    "towers": delta, "towers_before": before, "towers_after": after, "origin": origin})
                named.append(origin)
            else:
                need(not name.startswith("encoder_exception_"), "No hidden prior invocation failure")
        need(set(requests) == set(returns) == set(range(1,90)) and len(pairs) == 29
             and [row["index"] for row in pairs] == list(range(29)), "Fixed complete old prefix only")
        intents = [event for event in events if event["tag"] == "encoder_call_intent"]
        need(len(intents) == 89, "Every old completed call has one actual intent")
        for event in intents:
            row = event["data"]; n = row["id"]
            need(returns[n]["role"] == row["role"] and requests[n]["name"] == row["request_capture"],
                 "Original intent/request/return identity")
        need({role: sum(v["role"] == role for v in returns.values()) for role in ROLES}
             == fixed["expected_counts"], "Old actual counts, not planned counts")
        p = fixed["pending"]
        need(pending_return["id"] == p["model_call_id"] and pending_request["mode"] == p["mode"]
             and pending_request["input_sha256"] == p["input_sha256"]
             and pending_request["model_revision"] == "f9972ac22e696a105c482202646979e33e4b5a1e"
             and pending_request["explicit_extra_model_kwargs"] == {}, "Exact pending pooling source")
        value = pending_return["value"]
        need(value["kind"] == "transformers.models.embedding_gemma2.modeling_embedding_gemma2.EmbeddingGemma2ModelOutput"
             and set(value["fields"]) == {"last_hidden_state", "hidden_states", "attentions",
                 "image_hidden_states", "audio_hidden_states"}, "Original complete model return class snapshot")
        hidden_raw = exact_tensor_words(value["fields"]["last_hidden_state"], p["hidden"])
        mask_raw = exact_tensor_words(pending_request["input_tensors"]["attention_mask"], p["mask"])
    finally:
        rr.close()
    frame_identity_after_expansion = stream_identity(frame_path, 96*1024**2, output.check)
    need(frame_identity_after_expansion == frame_identity_before
         and frame_stat_token(frame_path.stat()) == frame_stat_before,
         "All original bytes and file identity unchanged after complete typed expansion")
    output.json("PRIOR_PREFIX_ACCEPTANCE.json", {"original_status": "FAILED", "frame_count": 303,
        "original_frames_before_scan": frame_identity_before, "original_frames_after_scan": frame_identity_after_scan,
        "original_frames_after_expansion": frame_identity_after_expansion, "legacy_scan_fields": sorted(index),
        "legacy_reader_or_index_rewritten": False,
        "captures_expanded": 212, "complete_stage_counts": fixed["expected_counts"], "old_f32_pairs": 29,
        "pending_pooling_model_call_id": 89, "hidden": fixed["pending"]["hidden"],
        "attention_mask": fixed["pending"]["mask"], "normal": admitted["normal"],
        "readback_normal": admitted["readback_normal"], "new_numerical_operations": 0,
        "last_directly_saved_hook_counts": pairs[-1]["towers_after"],
        "old_thirtieth_hook_delta": None, "named_completed_returns": named,
        "original_success_relabelled": False})
    return {"pairs": pairs, "hidden_raw": hidden_raw, "mask_raw": mask_raw,
            "named_returns": named, "old_stage_returns": returns, "old_requests": requests,
            "frames": dict(fixed["frames"]), "observed_raw": admitted["observed_raw"],
            "last_saved_hooks": pairs[-1]["towers_after"]}

def copy_public_inputs(admitted, output):
    """Only the prior already-admitted public files; never a target/annotation validator."""
    observed_raw = admitted["observed_raw"]
    obs = parse(observed_raw)
    need(len(obs["rows"]) == 16, "All sixteen original public rows")
    count = total = 0
    for ordinal, row in enumerate(obs["rows"]):
        need(row["ordinal"] == ordinal and len(row["inputs"]) == 4, "Original row/modality order")
        for mode, record in enumerate(row["inputs"]):
            name = record["name"]
            need(name == "observed/%02d/%d.raw" % (ordinal, mode), "Fixed public copied payload path")
            output.check()
            raw = stable(relative(admitted["root"], name), 2*1024**2)
            output.put(name, raw)
            need(identity(raw) == {k: record[k] for k in ("bytes", "sha256")}
                 and admitted["members"][name] == identity(raw), "Actual original public payload")
            count += 1; total += len(raw)
    need(count == 64 and total <= 128*1024**2, "Original bounded public cohort")
    result = output.put("OBSERVED_MANIFEST.json", observed_raw)
    return observed_raw, result, {"public_files": count, "bytes": total, "target_reads": 0}
