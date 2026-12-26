"""Read only the separately successful ten-case shared recorder qualification."""
from hashlib import sha256
from pathlib import Path
import re
import zipfile
from fresh_io import parse, relative, stable
from erp_words import need, identity
from erp_prior import normal, stream_identity

HEX = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")

def _pin(value):
    need(type(value) is dict and set(value) == {"bytes","sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= 256*1024**2
         and type(value["sha256"]) is str and HEX.fullmatch(value["sha256"]) is not None,
         "Exact bounded recorder original identity")
    return value

def _read(root,name,pin,output,limit=4*1024**2):
    raw = stable(relative(root,name),limit)
    output.put("group_qualification/"+name,raw)
    need(identity(raw) == _pin(pin), "Complete recorder control: "+name)
    return parse(raw),raw

def _members(root,manifest,output,label):
    need(type(manifest) is dict and set(manifest) == {"files","inventory_errors"}
         and manifest["inventory_errors"] == [] and type(manifest["files"]) is dict
         and len(manifest["files"]) <= 10000, "Complete successful recorder inventory")
    files = manifest["files"]
    total = 0
    for name,pin in files.items():
        output.check()
        path = relative(root,name)
        _pin(pin);total += pin["bytes"]
        need(total <= 256*1024**2 and stream_identity(path,256*1024**2,output.check) == pin,
             "Recorder original member bytes: "+label+"/"+name)
    actual = set()
    for path in Path(root).rglob("*"):
        need(not path.is_symlink(),"Recorder original tree has no symlink")
        if path.is_file():actual.add(path.relative_to(root).as_posix())
    need(actual == set(files)|{"FILE_MANIFEST.json"}, "Exact recorder original directory membership")
    return files

def _archive(path,pin,root,members,mfpin,output):
    need(stream_identity(path,256*1024**2,output.check) == _pin(pin), "Complete recorder ZIP bytes")
    expected = dict(members)
    expected["FILE_MANIFEST.json"] = _pin(mfpin)
    with zipfile.ZipFile(path) as archive:
        need(len(archive.infolist()) == len(expected)
             and set(archive.namelist()) == set(expected), "Exact recorder ZIP member set")
        for name,p in expected.items():
            info = archive.getinfo(name)
            need(not info.is_dir() and info.file_size == p["bytes"], "Recorder ZIP member extent")
            h,n = sha256(),0
            with archive.open(name) as handle:
                for raw in iter(lambda:handle.read(1048576),b""):
                    output.check();n += len(raw);h.update(raw)
            need({"bytes":n,"sha256":h.hexdigest()} == p, "Recorder ZIP member SHA/CRC/EOF")
    return {"path":str(path),**pin,"members":len(expected),"all_member_SHA_CRC_EOF":True}

def _archive_receipt(value,path,pin):
    need(type(value) is dict and value.get("preservation_passed") is True
         and value.get("within_fixed_cap") is True
         and value.get("full_member_sha_and_eof_crc_checked") is True
         and value.get("errors") == [] and value.get("archive") == str(path)
         and value.get("archive_record") == pin, "Successful original recorder archive receipt")

def _independent_originals(root,case,evidence,outer_files,output):
    """Read the V2 independent append evidence, without executing the recorder.

    The entire original files have already been checked against the outer
    manifest. This also checks every segment and JSON record, not just a saved
    assertion that the independent channel was acknowledged.
    """
    files=evidence.get("files")
    need(evidence.get("schema") == "hepta.independent-case-originals.v2"
         and evidence.get("acknowledged_complete") is True
         and evidence.get("close_attempted") is True and evidence.get("errors") == []
         and evidence.get("pending_return") is None
         and type(files) is list and len(files) == 2
         and {f.get("name") for f in files} == {"BYTES.raw","RETURNS.jsonl"},
         "Closed and acknowledged independent two-file original channel")
    content={}
    for item in files:
        need(type(item) is dict and set(item) == {"name","bytes","sha256"}
             and type(item["bytes"]) is int and 0 <= item["bytes"] <= 32*1024**2,
             "Exact bounded independent-file descriptor")
        relative_name=case+"/original_returns/"+item["name"]
        pin={k:item[k] for k in ("bytes","sha256")}
        need(outer_files.get(relative_name) == _pin(pin),
             "Independent bytes belong to the fully verified original archive")
        output.check()
        raw=stable(relative(root,relative_name),32*1024**2)
        need(identity(raw) == pin,"Independent original bytes still match")
        content[item["name"]]=raw
    need(type(evidence.get("bytes")) is int
         and sum(len(v) for v in content.values()) == evidence["bytes"] <= 32*1024**2,
         "Independent aggregate raw-byte bound")
    blobs=evidence.get("blobs");records=evidence.get("records")
    need(type(blobs) is list and type(records) is list
         and len(blobs) <= 10000 and len(records) <= 10000,
         "Complete bounded independent byte/return indices")
    cursor=0;descriptors={}
    for blob in blobs:
        output.check()
        need(type(blob) is dict and set(blob) == {"name","offset","bytes","sha256"}
             and blob["name"] == "BYTES.raw" and type(blob["offset"]) is int
             and blob["offset"] == cursor and type(blob["bytes"]) is int
             and 0 <= blob["bytes"] <= len(content["BYTES.raw"])-cursor
             and type(blob["sha256"]) is str and blob["sha256"] not in descriptors,
             "Contiguous unique original byte index")
        part=content["BYTES.raw"][cursor:cursor+blob["bytes"]]
        need(identity(part) == {k:blob[k] for k in ("bytes","sha256")},
             "Each complete immutable original byte segment")
        descriptors[blob["sha256"]]=blob;cursor+=blob["bytes"]
    need(cursor == len(content["BYTES.raw"]),"No unindexed byte tail")
    def references(value,depth=0):
        need(depth <= 256,"Bounded independent metadata graph")
        if type(value) is dict:
            if value.get("name") == "BYTES.raw":
                need(descriptors.get(value.get("sha256")) == value,
                     "Every metadata byte reference resolves exactly")
            for child in value.values():references(child,depth+1)
        elif type(value) is list:
            for child in value:references(child,depth+1)
    cursor=0
    for sequence,item in enumerate(records,1):
        output.check()
        need(type(item) is dict
             and set(item) == {"sequence","label","name","offset","bytes","sha256"}
             and item["name"] == "RETURNS.jsonl" and type(item["sequence"]) is int
             and item["sequence"] == sequence and type(item["label"]) is str
             and type(item["offset"]) is int and item["offset"] == cursor
             and type(item["bytes"]) is int and 0 < item["bytes"] <= 1024**2,
             "Ordered complete independent-return descriptor")
        part=content["RETURNS.jsonl"][cursor:cursor+item["bytes"]]
        need(part.endswith(b"\n")
             and identity(part) == {k:item[k] for k in ("bytes","sha256")},
             "Whole independent returned metadata including newline")
        value=parse(part)
        need(type(value) is dict and set(value) == {"sequence","label","value"}
             and value["sequence"] == sequence and value["label"] == item["label"],
             "Original metadata sequence/label")
        references(value["value"]);cursor+=item["bytes"]
    need(cursor == len(content["RETURNS.jsonl"])
         and len(records) == evidence.get("sequence") == evidence.get("recorded_returns")
             == evidence.get("durably_retained_returns"),
         "No partial return tail or unacknowledged independent return")

def admit(entry,contract,source_originals,output):
    expected_fields = {"schema","output","source_commit","source_manifest_sha256",
        "executor_manifest_sha256","normal_job_id","normal","outer_manifest",
        "science_manifest","outer_receipt","input_binding","accepted_by_root"}
    need(type(entry) is dict and set(entry) == expected_fields
         and entry["schema"] == "natural400.encoder-prefix-recovery.group-success.v1"
         and entry["accepted_by_root"] is True, "Root-admitted real pure10 binding; no template")
    need(entry["source_manifest_sha256"] == contract["qualification_source_manifest_sha256"]
         and entry["executor_manifest_sha256"] == contract["qualification_executor_manifest_sha256"],
         "The exact separately frozen ten-case qualification source")
    commit = entry["source_commit"]
    need(type(commit) is str and COMMIT.fullmatch(commit) is not None
         and all(type(entry[k]) is str and HEX.fullmatch(entry[k]) is not None
                 for k in ("source_manifest_sha256","executor_manifest_sha256")),
         "Actual published recorder source and executor")
    root = Path(entry["output"])
    need(root.is_absolute() and root.resolve() == root and root.is_dir(),
         "Exact existing successful recorder output")
    actual_normal = normal(entry["normal"],entry["normal_job_id"],0,"storage_pure10",output)
    need(type(entry["outer_receipt"]) is dict
         and set(entry["outer_receipt"]) == {"path","bytes","sha256"}
         and entry["outer_receipt"]["path"] == str(root.parent/(root.name+".OUTER_RECEIPT.json")),
         "Exact post-archive outer receipt path")
    receipt_raw = stable(entry["outer_receipt"]["path"],262144)
    output.put("group_qualification/OUTER_RECEIPT.original.json",receipt_raw)
    need(identity(receipt_raw) == {k:entry["outer_receipt"][k] for k in ("bytes","sha256")},
         "Actual outer receipt original")
    receipt = parse(receipt_raw)
    need(receipt.get("passed") is True and receipt.get("error") is None
         and receipt.get("finalization_errors") == [], "Recorder outer success, no finalization error")
    outer_manifest,_ = _read(root,"FILE_MANIFEST.json",entry["outer_manifest"],output)
    outer_files = _members(root,outer_manifest,output,"outer")
    need(not (root/"FAILURE.json").exists() and not (root/"science/FAILURE.json").exists(),
         "No unexpected outer or child failure")
    def control(name,limit=4*1024**2):
        need(name in outer_files,"Original recorder control is inventoried")
        return _read(root,name,outer_files[name],output,limit)[0]
    outer = control("OUTER_RESULT.json")
    child = control("CHILD_PROCESS.original.json")
    readback = control("READBACK_RETURN_BEFORE_ASSERT.json")
    inner_receipt = control("science.RECEIPT.json")
    need(outer.get("passed_before_archive") is True and outer.get("error") is None
         and outer.get("finalization_errors") == [] and outer.get("child") == child
         and outer.get("validation") == readback and readback.get("passed") is True
         and outer.get("child_complete_archive") == inner_receipt
         and child.get("exit_code") == 0 and type(child.get("exit_code")) is int
         and child.get("timed_out") is False, "Actual child exit and retained independent readback")
    for name in ("stdout","stderr"):
        need(child[name] == outer_files[name+".original"],"Whole actual child stream identity")
    need(inner_receipt.get("passed") is True and inner_receipt.get("finalization_errors") == [],
         "Recorder inner archive finalized")
    science = root/"science"
    need(outer_files["science/FILE_MANIFEST.json"] == _pin(entry["science_manifest"]),
         "Inner manifest is bound in the outer archive")
    science_manifest = control("science/FILE_MANIFEST.json")
    science_files = _members(science,science_manifest,output,"science")
    smf = control("source/SOURCE_MANIFEST.json")
    emf = control("executor/EXECUTOR_MANIFEST.json")
    need(outer_files["source/SOURCE_MANIFEST.json"]["sha256"] == entry["source_manifest_sha256"]
         and outer_files["executor/EXECUTOR_MANIFEST.json"]["sha256"] == entry["executor_manifest_sha256"]
         and type(smf.get("files")) is dict and type(emf.get("files")) is dict,
         "Whole qualification source/executor manifests")
    source_files,executor_files = smf["files"],emf["files"]
    for group,members in (("source",source_files),("executor",executor_files)):
        for name,p in members.items():
            need(outer_files.get(group+"/"+name) == _pin(p), "Qualification source closure binding")
    for name,pin in contract["shared_modules"].items():
        need(source_files.get(name) == pin == identity(source_originals[name]),
             "Exactly the same five shared recorder/helper source bytes")
    protocol = control("source/PROTOCOL.json")
    result = control("science/RESULT.json")
    process = control("science/PROCESS.json")
    after = control("science/SOURCE_AFTER.json")
    outer_after = control("SOURCE_AFTER.json")
    need(readback.get("RESULT") == outer_files["science/RESULT.json"]
         and readback.get("PROCESS") == outer_files["science/PROCESS.json"]
         and readback.get("source_manifest_sha256") == entry["source_manifest_sha256"]
         and readback.get("published_commit") == commit
         and readback.get("case_reports_verified") == 10,
         "Readback is bound to these complete source/result/process originals")
    input_pin = _pin(entry["input_binding"])
    need(outer_files["INPUT_BINDING.original.json"] == input_pin
         and result.get("input_binding") == input_pin
         and result.get("source_manifest_sha256") == entry["source_manifest_sha256"]
         and result.get("published_commit") == commit
         and result.get("schema") == "hepta.initial-law.group-commit-pure-qualification.v4r2"
         and result.get("passed") is True and result.get("new_model_calls") == 0
         and result.get("old_pure8_replayed") is False
         and result.get("original_partial_cases_reexecuted") == 6
         and result.get("new_case_executions") == 10
         and result.get("two_producer_case_executions") == 16
         and result.get("old_per_tick_durable_semantics_inherited") is False
         and process.get("status") == "PASSED" and process.get("science_returned_passed") is True
         and process.get("error") is None and process.get("finalization_errors") == []
         and inner_receipt.get("process") == process
         and after == {"files":source_files,"unchanged":True}
         and outer_after == {"science":source_files,"executor":executor_files,"unchanged":True},
         "Real matching successful pure10 result and unchanged complete source")
    names = contract["case_names"]
    rows = result.get("cases")
    need(protocol.get("schema") == "hepta.initial-law.group-storage-protocol.v2"
         and protocol.get("cases") == names and type(rows) is list
         and [row.get("case") for row in rows] == names and len(rows) == 10
         and result.get("group_frame_limit") == 32 and result.get("group_byte_limit") == 8*1024**2
         and result.get("original_maximum_frame_bytes") == 64*1024**2-1,
         "Exactly the reviewed ten-case profile and grouping limits")
    case_index = control("science/CASE_REPORT_INDEX.json")
    expected_index = [{"case":name,"name":"cases/"+name+"/RETURN_BEFORE_ASSERT.json",
        **outer_files["science/cases/"+name+"/RETURN_BEFORE_ASSERT.json"]} for name in names]
    need(case_index == {"schema":"hepta.single-case-report-index.v2","reports":expected_index},
         "Exact single-report index for all ten actual cases")
    timing = control("science/HARNESS_TIMING.json")
    need(type(timing.get("case_reports")) is dict and set(timing["case_reports"]) == set(names),
         "Actual timing entry for every retained canonical case report")
    for row in rows:
        name = row["case"]
        wanted = contract["expected_case_counts"][name]
        need(row.get("candidate_pass") is True and row.get("unexpected_error") is None
             and row.get("no_model_import_or_call") is True and row.get("old_pure8_replayed") is False
             and row.get("actual_counts") == row.get("expected_counts") == wanted
             and protocol["expected_case_counts"][name] == wanted
             and set(row.get("checks",{})) == set(protocol["required_checks"][name])
             and all(type(v) is bool and v for v in row["checks"].values())
             and row.get("expected_error") == protocol["expected_case_errors"][name],
             "Every retained actual fixed-case answer and check")
        need(control("science/cases/"+name+"/RETURN_BEFORE_ASSERT.json") == row,
             "One complete canonical case return-before-assert original")
        case = "science/cases/"+name
        need(row.get("independent_evidence_error") is None,
             "No independent original-retention failure")
        _independent_originals(root,case,row["independent_originals"],outer_files,output)
        if name in contract["expected_failed_closes"]:
            need(row.get("close_error",{}).get("type") == "OSError"
                 and case+"/records/STORAGE_FAILURE.json" in outer_files,
                 "Expected injected close failure remains an original")
        else:
            need(row.get("close_error") is None,"Normal case close succeeded")
            close = control(case+"/records/GROUP_CLOSE.json")
            need(close.get("status") == "ACKNOWLEDGED_COMPLETE" and close.get("error") is None
                 and close.get("storage_failed") is False
                 and close["file"] == {"name":"RETURNS.frames",**outer_files[case+"/records/RETURNS.frames"]}
                 and close["frontier"]["pending_complete_frames"] == []
                 and close["frontier"]["open_frame"] is None
                 and close["frontier"]["durable_frames"] == wanted["frames_durable"],
                 "Normal-case durable frontier and exact whole original file")
        need(row["actual_final_state"]["frontier"]["closed"] is True,
             "Every actual fixture writer was closed")
    totals = {k:sum(row["actual_counts"][k] for row in rows) for k in contract["count_fields"]}
    need(result.get("actual_count_totals") == protocol["expected_count_totals"] == totals
         and result.get("actual_literal_call_totals") == protocol["expected_literal_call_totals"]
         and process["setup"].get("pure_case_reports_retained") == 10
         and control("science/ENVIRONMENT_AFTER.json").get("all_bound_to_original_or_explicit_three") is True,
         "Pure actual counts and environment closure")
    inner_archive = root/"science.original.zip"
    _archive_receipt(inner_receipt["archive"],inner_archive,outer_files["science.original.zip"])
    inner_zip = _archive(inner_archive,outer_files["science.original.zip"],science,science_files,
                         entry["science_manifest"],output)
    outer_archive = root.parent/(root.name+".original.zip")
    _archive_receipt(receipt["archive"],outer_archive,receipt["archive"]["archive_record"])
    outer_zip = _archive(outer_archive,receipt["archive"]["archive_record"],root,outer_files,
                         entry["outer_manifest"],output)
    accepted = {"schema":"natural400.encoder-prefix-recovery.storage-admission.v1","passed":True,
        "source_commit":commit,"source_manifest_sha256":entry["source_manifest_sha256"],
        "executor_manifest_sha256":entry["executor_manifest_sha256"],"normal":actual_normal,
        "inner_archive":inner_zip,"outer_archive":outer_zip,"case_names":names,
        "shared_modules":contract["shared_modules"],"cases_replayed":0,"new_model_calls":0}
    output.json("STORAGE_QUALIFICATION_ADMISSION.json",accepted)
    return accepted
