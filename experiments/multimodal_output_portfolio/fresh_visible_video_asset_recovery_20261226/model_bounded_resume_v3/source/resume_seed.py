"""Verify immutable failed-run parts before any new request; no network in this module."""
from copy import deepcopy
import io
from pathlib import Path
import re
import zipfile
from origin_io import canonical, digest, identity_key, parse, require, stable
from resume_admission import stream_identity

MODEL = "model.safetensors"
SHA = re.compile(r"[0-9a-f]{64}\Z")

def ident(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}

def bound(record):
    require(type(record) is dict and type(record.get("bytes")) is int
            and record["bytes"] >= 0 and type(record.get("sha256")) is str
            and SHA.fullmatch(record["sha256"]) is not None, "exact retained identity")
    return {k: record[k] for k in ("bytes", "sha256")}

def shape_attempt(record, index, start, end, attempt):
    require(type(record) is dict and record.get("asset") == MODEL
            and type(record.get("window")) is int and record["window"] == index
            and type(record.get("attempt")) is int and record["attempt"] == attempt
            and record.get("method") == "GET" and record.get("kind") == "range",
            "exact original attempt context")
    for key, expected in (("start", start), ("end", end)):
        require(type(record.get(key)) is int and record[key] == expected,
                "contiguous original attempt extent")
    size = record.get("bytes_durable")
    require(type(size) is int and 0 <= size <= end-start+1
            and type(record.get("bytes_returned")) is int
            and record["bytes_returned"] == size
            and record.get("seal_errors") == [], "complete actual prior preservation")
    name = "returns/%s/window_%06d_attempt_%d.raw" % (MODEL, index, attempt)
    require(record.get("path") == name and bound(record["actual_file"]) ==
            {"bytes": size, "sha256": record.get("sha256")}, "original raw-part identity")
    segments = record.get("segments")
    require(type(segments) is list and len(segments) <= 17, "bounded original read segments")
    offset = 0
    for segment in segments:
        require(type(segment) is dict and type(segment.get("offset")) is int
                and segment["offset"] == offset and type(segment.get("bytes")) is int
                and 0 < segment["bytes"] <= 262144
                and type(segment.get("exception_partial")) is bool
                and SHA.fullmatch(segment.get("sha256", "")) is not None,
                "contiguous preserved segment metadata")
        offset += segment["bytes"]
    require(offset == size, "all returned original bytes have recorded segments")
    if record.get("complete") is True:
        require(record.get("normal_function_return") is True and record.get("error") is None
                and record.get("private_error") is None and size == end-start+1,
                "complete original logical suffix")
    else:
        require(record.get("complete") is False and record.get("normal_function_return") is False
                and type(record.get("error")) is dict, "failed original attempt retained")
    return size

def shape_window(value, index, start, end):
    require(type(value) is dict and set(value) == {"asset", "index", "start", "end", "bytes", "attempts"}
            and value["asset"] == MODEL and type(value["index"]) is int and value["index"] == index
            and type(value["start"]) is int and value["start"] == start
            and type(value["end"]) is int and value["end"] == end
            and type(value["bytes"]) is int and value["bytes"] == end-start+1,
            "fixed complete original window")
    records = value["attempts"]
    require(type(records) is list and 1 <= len(records) <= 3, "original bounded attempts")
    progress = 0
    for number, record in enumerate(records, 1):
        require(number == len(records) or record.get("complete") is False,
                "no request after a completed original attempt")
        progress += shape_attempt(record, index, start+progress, end, number)
    require(progress == end-start+1 and records[-1]["complete"] is True,
            "original complete window covers its full interval")
    return progress

def pending_geometry(size, base, width, complete, partial):
    require(all(type(v) is int for v in (size, base, width))
            and 0 <= base < size and width > 0, "positive exact asset geometry")
    total = (size-base+width-1)//width
    require(type(complete) in (list,tuple) and len(set(complete)) == len(complete)
            and all(type(i) is int and 0 <= i < total for i in complete),
            "unique complete original indices")
    require(type(partial) is dict and all(type(i) is int and 0 <= i < total
            and i not in complete and type(n) is int and 0 < n <
            min(width,size-(base+i*width)) for i,n in partial.items()),
            "strict original prefixes only")
    return tuple((i,base+i*width+partial.get(i,0),min(base+(i+1)*width,size)-1)
                 for i in range(total) if i not in complete)

def normal_failure(handoff, p):
    status = parse(handoff["normal_status_original"])
    logs = parse(handoff["normal_logs_original"])
    start = parse(handoff["normal_start_original"])
    require(status.get("job_id") == p["job_id"] == logs.get("job_id")
            and status.get("state") == "failed" and type(status.get("exit_code")) is int
            and status["exit_code"] == 1 and status.get("timed_out") is False
            and status.get("automatic_retry") is False and status.get("cancelled") is False
            and status.get("output_complete") is True and status.get("output_durable") is True
            and status.get("terminal_publication_confirmed") is True,
            "actual original failed normal terminal")
    require(start["job"]["id"] == p["job_id"] and start["reused"] is False,
            "original launch is unique")
    for name in ("stdout", "stderr"):
        row = logs[name]
        raw = bytes.fromhex(row["bytes_hex"])
        require(row["offset"] == 0 and row["eof"] is True
                and row["next_offset"] == row["size"] == len(raw)
                and raw.decode("utf8") == row["text"]
                and status["log_bytes"][name] == {"seen": len(raw), "stored": len(raw)}
                and status["log_synced"][name] is True
                and status["log_truncated"][name] is False
                and status["log_errors"][name] is None, "complete original failed-job streams")
    return {"job_id": p["job_id"], "state": "failed", "exit_code": 1,
            "complete": True, "durable": True, "relabelled": False}

def admit_prior(g):
    p, model = g.plan["prior"], g.plan["model"]
    root = canonical(p["root"])
    handoff_raw = g.original_source["PRIOR_ACTUAL_FAILURE.original.json"]
    require(ident(handoff_raw) == p["public_handoff"], "fixed safe prior handoff")
    handoff = parse(handoff_raw)
    normal = normal_failure(handoff, p)
    require(handoff["source_commit"] == p["source_commit"]
            and handoff["source_manifest_sha256"] == p["source_manifest_sha256"],
            "original failed source identity")
    manifest_raw = stable(root/"CONTROL_MANIFEST.json", p["manifest"]["bytes"])
    g.put_raw("inputs/prior/CONTROL_MANIFEST.original.json", manifest_raw)
    require(ident(manifest_raw) == p["manifest"], "complete actual failed-run inventory")
    manifest = parse(manifest_raw)
    require(manifest["finalization_errors"] == []
            and manifest["public_archive_excludes_private_and_asset_payloads"] is True,
            "original inventory finalized")
    members = manifest["members"]
    archive_raw = stable(root/"PUBLIC_CONTROL_ARCHIVE.original.zip", p["public_archive"]["bytes"])
    g.put_raw("inputs/prior/PUBLIC_CONTROL_ARCHIVE.original.zip", archive_raw)
    require(ident(archive_raw) == p["public_archive"], "whole original public archive SHA")
    controls = {}
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        expected = sorted(n for n, v in members.items()
                          if not v["private"] and not v["asset_payload"])
        expected.append("CONTROL_MANIFEST.json")
        names = archive.namelist()
        require(sorted(names) == sorted(expected) and len(names) == len(set(names))
                and archive.testzip() is None, "full original public closure and CRC")
        for name in names:
            require(not name.startswith("/") and ".." not in Path(name).parts
                    and not name.startswith(("private/", "returns/", "assets/")),
                    "only public prior archive controls")
            raw = archive.read(name)
            wanted = p["manifest"] if name == "CONTROL_MANIFEST.json" else bound(members[name])
            require(ident(raw) == wanted, "every original public member SHA")
            controls[name] = raw
    require(digest(controls["source/SOURCE_MANIFEST.json"]) == p["source_manifest_sha256"],
            "original frozen prior source manifest")
    prior_source = parse(controls["source/SOURCE_MANIFEST.json"])
    for item in prior_source["members"]:
        require(ident(controls["source/"+item["path"]]) == bound(item),
                "all original prior source members")
    receipt_raw = stable(root/"RECEIPT.json", p["receipt"]["bytes"])
    g.put_raw("inputs/prior/RECEIPT.original.json", receipt_raw)
    require(ident(receipt_raw) == p["receipt"], "actual original failed receipt")
    receipt, process = parse(receipt_raw), parse(controls["PROCESS.json"])
    require(receipt["status"] == process["status"] == "FAILED"
            and receipt["finalization_errors"] == process["finalization_errors"] == []
            and receipt["actual_source_commit"] == p["source_commit"]
            and receipt["source_manifest_sha256"] == p["source_manifest_sha256"]
            and receipt["public_archive"] == p["public_archive"]
            and receipt["job_before"] == receipt["job_after"] == p["job_id"]
            and process["job_before"] == process["job_after"] == p["job_id"],
            "failed operation remains failed and fully preserved")
    require(process["first_fatal"]["error"]["type"] == "urllib.error.URLError"
            and process["first_fatal"]["error"]["message_sha256"] == p["first_fatal_message_sha256"]
            and process["error"]["type"] == receipt["error"]["type"] == p["record_final_error"],
            "first fatal and final propagated timeout are distinct original evidence")
    require(receipt["counts"] == process["counts"]
            and process["counts"]["body_bytes_returned"] == p["returned_body_bytes"]
            and process["counts"]["body_bytes_durable"] == p["returned_body_bytes"]
            and process["counts"]["range_windows_completed"] == len(p["complete_indices"]),
            "actual paid byte and window counts")
    close = parse(controls["JOURNAL_CLOSE.json"])
    journal = controls["JOURNAL.jsonl"]
    events = [parse(line) for line in journal.splitlines()]
    require(ident(journal) == {k:close[k] for k in ("bytes","sha256")}
            and close["events"] == len(events) == 3191
            and [e["sequence"] for e in events] == list(range(1,3192))
            and events[-1]["tag"] == close["last_tag"] == "ROLE_FINISHED",
            "complete original journal")
    base, width, extent = g.plan["prefix"]["bytes"], g.plan["network"]["window_bytes"], model["model_bytes"]
    prior_raw_names = {n for n in members if n.startswith("returns/"+MODEL+"/")}
    require(len(prior_raw_names) == p["raw_part_files"]
            and sum(members[n]["bytes"] for n in prior_raw_names) == p["returned_body_bytes"],
            "complete original returned-part inventory")
    verified, completed, partials, used_names = {}, {}, {}, set()
    def actual_part(record):
        name = record["path"]
        require(name in prior_raw_names and name not in used_names
                and bound(members[name]) == record["actual_file"], "one original retained part")
        path = canonical(root/name)
        before_stat = identity_key(path.stat())
        actual = stream_identity(path, width, exact=record["bytes_durable"])
        g.put("seed_checks/%s.json" % name.replace("/", "_"),
              {"original_path":str(path),"actual":actual,"original_manifest":p["manifest"]})
        after_stat = identity_key(path.stat())
        require(actual == record["actual_file"] and before_stat == after_stat,
                "actual whole stable old part hash before any new request")
        verified[name] = {"path":str(path),"identity":actual,"stat":after_stat}
        used_names.add(name)
        g.increment("prior_part_files_verified")
        g.increment("prior_body_bytes_verified", actual["bytes"])
        return {**deepcopy(record), "imported_prior": True}
    for index in p["complete_indices"]:
        g.gate()
        name = "windows/%s/window_%06d.json" % (MODEL,index)
        raw = controls[name]
        value = parse(raw)
        start, end = base+index*width, min(base+(index+1)*width,extent)-1
        shape_window(value,index,start,end)
        g.put_raw("inputs/prior/"+name,raw)
        out = deepcopy(value)
        out["attempts"] = [actual_part(record) for record in value["attempts"]]
        completed[index] = out
        g.increment("prior_complete_windows_verified")
    for index in p["failed_indices"]:
        name = "attempts/%s/window_%06d_attempt_1.json" % (MODEL,index)
        raw = controls[name]; record = parse(raw)
        start, end = base+index*width, min(base+(index+1)*width,extent)-1
        size = shape_attempt(record,index,start,end,1)
        require(record["complete"] is False, "known unfinished original window")
        g.put_raw("inputs/prior/"+name,raw)
        imported = actual_part(record)
        expected = p["strict_partials"].get(str(index))
        if expected is None:
            require(size == 0, "zero-byte failed attempt is not a seed")
        else:
            require(record["actual_file"] == expected and 0 < size < end-start+1,
                    "exact positive unfinished prefix")
            partials[index] = [imported]
            g.increment("prior_strict_partial_windows_verified")
    require(used_names == prior_raw_names and g.counts["prior_body_bytes_verified"] == p["returned_body_bytes"]
            and set(completed) == set(range(385)) and set(partials) == {385,387},
            "all prior returned parts accounted for")
    require(bound(members["assets/"+MODEL+".partial"]) ==
            {k:g.plan["prefix"][k] for k in ("bytes","sha256")},
            "verified original prefix also belongs to this failed inventory")
    for row in model["small_reused"]:
        require(bound(members["assets/"+row["name"]]) == bound(row),
                "seven unchanged complete small assets in failed inventory")
    pending = pending_geometry(extent,base,width,sorted(completed),
                               {i:sum(r["bytes_durable"] for r in rows) for i,rows in partials.items()})
    remaining_model_bytes = sum(end-start+1 for _,start,end in pending)
    api = parse(g.original_source["MODEL_API.original.json"])
    reused = {row["name"] for row in model["small_reused"]}
    other_bytes = sum(row["size"] for row in api["siblings"]
                      if row["rfilename"] != MODEL and row["rfilename"] not in reused)
    require(len(pending) == 98 and remaining_model_bytes == 202701382
            and other_bytes == 36864581
            and remaining_model_bytes+other_bytes == model["remaining_bytes"],
            "exact remaining request bytes exclude all imported words")
    answer = {"schema":"hepta.model-bounded-resume.prior-admission.v1",
        "prior_operation":normal, "prior_source_commit":p["source_commit"],
        "prior_manifest":p["manifest"], "prior_public_archive":p["public_archive"],
        "complete_windows":len(completed),"strict_partial_windows":len(partials),
        "old_body_bytes_verified":g.counts["prior_body_bytes_verified"],
        "all_old_part_files_verified":len(verified),"old_status":"FAILED",
        "new_network_calls_so_far":g.counts["range_open_admissions"]+g.counts["small_open_admissions"]+g.counts["head_open_admissions"],
        "remaining_locked_network_bytes":model["remaining_bytes"],"no_old_body_byte_requested_again":True}
    g.put("PRIOR_RESUME_ADMISSION.json",answer)
    require(answer["new_network_calls_so_far"] == 0, "all prior bytes verified before any network")
    g.prior_windows, g.prior_partials, g.prior_parts = completed, partials, verified
    g.prior_verified = True
    return answer

def original_part_path(g, record):
    if record.get("imported_prior") is True:
        known = g.prior_parts.get(record["path"])
        require(known is not None and known["identity"] ==
                {"bytes":record["bytes_durable"],"sha256":record["sha256"]},
                "only admitted original parts may be reused")
        path = canonical(known["path"])
        require(identity_key(path.stat()) == known["stat"], "original part unchanged before assembly")
        return path
    require("imported_prior" not in record, "explicit original-part marker")
    return canonical(g.root/record["path"])
