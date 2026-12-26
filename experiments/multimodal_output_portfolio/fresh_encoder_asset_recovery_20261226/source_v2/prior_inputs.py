"""Reuse only complete retained originals from the two failed v1 roles."""
from pathlib import Path,PurePosixPath
import zipfile
from recovery_common import stable,parse,sha,full_identity

def pinned(desc,cap):
    if type(desc) is not dict or not {"path","bytes","sha256"}<=set(desc):
        raise ValueError("prior exact descriptor")
    raw=stable(desc["path"],cap)
    if len(raw)!=desc["bytes"] or sha(raw)!=desc["sha256"]:
        raise ValueError("prior original identity")
    return raw

def tool_body(raw):
    obj=parse(raw)
    if obj.get("isError") is True:raise ValueError("prior normal tool error")
    if obj.get("structuredContent") is not None:return obj["structuredContent"]
    texts=[x["text"] for x in obj.get("content",[]) if x.get("type")=="text"]
    if len(texts)!=1:raise ValueError("one original normal response")
    return parse(texts[0].encode())

def admit(g,role):
    binding=parse(stable(g.source/"PRIOR_FAILURE_BINDING.json",65536))
    if binding.get("schema")!="hepta.encoder-recovery.completed-prefix-binding.v2":
        raise ValueError("prior binding schema")
    item=binding["roles"][role];root=Path(item["root"])
    if root!=Path(binding["root"])/(role+"_v1"):
        raise ValueError("one original failed role root")
    normal_raw=stable(g.source/item["normal_terminal_file"],65536)
    if sha(normal_raw)!=item["normal_terminal_sha256"]:
        raise ValueError("prior normal terminal identity")
    terminal=tool_body(normal_raw)
    if (terminal.get("job_id")!=item["job_id"] or terminal.get("state")!="failed"
        or terminal.get("exit_code")!=1 or terminal.get("output_complete") is not True
        or terminal.get("output_durable") is not True or terminal.get("timed_out") is not False
        or any(terminal.get("log_truncated",{}).values())):
        raise ValueError("original failed normal terminal")
    originals={name:pinned(desc,16777216) for name,desc in item["controls"].items()}
    process=parse(originals["PROCESS.json"]);receipt=parse(originals["RECEIPT.json"])
    mf=parse(originals["CONTROL_MANIFEST.json"])
    if (process.get("status")!="FAILED" or receipt.get("status")!="FAILED"
        or process.get("role")!=role or receipt.get("role")!=role
        or process.get("job_before")!=item["job_id"] or process.get("job_after")!=item["job_id"]
        or process.get("finalization_errors") or receipt.get("finalization_errors")
        or mf.get("finalization_errors")):
        raise ValueError("complete original failed controls")
    for name,row in mf["members"].items():
        parts=PurePosixPath(name).parts
        if not parts or PurePosixPath(name).is_absolute() or any(x in ("",".","..") for x in parts):
            raise ValueError("safe original archive member")
        raw=stable(root/name,16777216)
        if len(raw)!=row["bytes"] or sha(raw)!=row["sha256"]:
            raise ValueError("complete original control closure")
    ar=item["archive"]
    if full_identity(ar["path"],268435456)!={"bytes":ar["bytes"],"sha256":ar["sha256"]}:
        raise ValueError("original failure archive identity")
    if receipt["archive"]!={"bytes":ar["bytes"],"sha256":ar["sha256"]}:
        raise ValueError("original failure archive receipt")
    with zipfile.ZipFile(ar["path"]) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(mf["members"])|{"CONTROL_MANIFEST.json"}:
            raise ValueError("full original failure archive membership")
        for name in names:
            if z.read(name)!=stable(root/name,16777216):
                raise ValueError("original failure archive bytes")
    sm=stable(root/"source"/"SOURCE_MANIFEST.json",1048576)
    auth=parse(stable(root/"AUTHORIZATION.original.json",65536))
    if sha(sm)!=binding["source_manifest_sha256"] or auth["actual_source_commit"]!=binding["source_commit"]:
        raise ValueError("one frozen prior source publication")
    events=[parse(line) for line in originals["JOURNAL.jsonl"].splitlines()]
    if ([e["sequence"] for e in events]!=list(range(1,len(events)+1))
        or events[-1]["name"]!="role_finished" or events[-1]["data"]["passed"] is not False):
        raise ValueError("complete original failed journal")
    for name,raw in originals.items():g.put("prior_"+role+"/"+name,raw)
    g.put("prior_"+role+"/NORMAL_TERMINAL.original.json",normal_raw)
    metadata={};intent=None
    if role=="resolve":
        for e in events:
            if e["name"]=="metadata_request":intent=e["data"]
            elif e["name"]=="metadata_return_retained":
                d=e["data"];path=Path(d["path"])
                if intent is None or path.parent!=root/"metadata" or path.name in metadata:
                    raise ValueError("unique complete original metadata")
                raw=pinned(d,8388608)
                if d["headers"]["status"]!=200 or d["headers"]["content_encoding"] not in (None,"identity"):
                    raise ValueError("original complete metadata response")
                if d["headers"]["content_length"] is not None and int(d["headers"]["content_length"])!=len(raw):
                    raise ValueError("original complete metadata length")
                metadata[path.name]={"raw":raw,"request":intent,"return":d}
                intent=None
        if len(metadata)!=13 or intent is not None:
            raise ValueError("exact thirteen completed prior metadata returns")
    g.event("prior_failed_prefix_admitted",{"role":role,"original_job":item["job_id"],
        "archive_sha256":ar["sha256"],"metadata_returns":len(metadata),
        "original_status":"FAILED","originals_modified":0})
    return {"binding":binding,"item":item,"root":root,"events":events,"metadata":metadata}
