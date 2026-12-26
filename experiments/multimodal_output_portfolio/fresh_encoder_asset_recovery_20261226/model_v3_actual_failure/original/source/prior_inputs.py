"""Reuse only pinned complete originals from the failed V2 model/environment roles."""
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
    if binding.get("schema")!="hepta.encoder-recovery.completed-prefix-binding.v3":
        raise ValueError("prior binding schema")
    item=binding["roles"][role];root=Path(item["root"])
    if root!=Path(binding["root"])/(role+"_v2"):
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
    prefix=binding["prefixes"][role]
    if full_identity(prefix["path"],prefix["bytes"])!={"bytes":prefix["bytes"],"sha256":prefix["sha256"]}:
        raise ValueError("exact actual prior partial bytes")
    complete_wheels={}
    if role=="model":
        if Path(prefix["path"])!=root/"assets"/"model.safetensors.partial":
            raise ValueError("one prior model partial")
        returned=[e["data"] for e in events if e["name"]=="range_return_prefix_retained"]
        failed=[e["data"] for e in events if e["name"]=="ranged_asset_failure_prefix"]
        if len(returned)!=3 or len(failed)!=1 or failed[0]["actual"]!={"bytes":prefix["bytes"],"sha256":prefix["sha256"]}:
            raise ValueError("three actual prior range prefixes")
        expected=5837074
        for i,r in enumerate(returned):
            if r["start"]!=expected or r["written_bytes"]!=r["returned_bytes"] or r["last_written_offset"]!=expected+r["written_bytes"]-1:
                raise ValueError("contiguous original retained ranges")
            expected+=r["written_bytes"]
            if i<2 and (r["requested_span_complete"] is not True or r["written_bytes"]!=8388608 or r["error"] is not None):
                raise ValueError("two complete prior ranges")
        if expected!=prefix["bytes"] or returned[-1]["error"]["type"]!="builtins.TimeoutError":
            raise ValueError("actual terminal transient model prefix")
        headers=[e["data"]["record"] for e in events if e["name"]=="range_headers_retained"]
        if len(headers)!=4:raise ValueError("actual prior HEAD and three response headers")
        for i,d in enumerate(headers):
            obj=parse(pinned(d,65536))
            if obj["status"]!=(200 if i==0 else 206) or obj["headers"]["ETag"]!=[prefix["expected_etag"]]:
                raise ValueError("prior actual ETag source")
        old=binding["legacy_model_prefix"]
        if full_identity(old["path"],old["bytes"])!={"bytes":old["bytes"],"sha256":old["sha256"]}:
            raise ValueError("legacy immutable model prefix")
    elif role=="environment":
        for e in events:
            if e["name"] in ("old_wheel_copied","asset_return_retained"):
                d=e["data"];p=Path(d["path"])
                if p.parent!=root/"wheelhouse" or p.name in complete_wheels:
                    raise ValueError("unique complete original wheel")
                identity=full_identity(p,536870912)
                if identity!={"bytes":d["bytes"],"sha256":d["sha256"]}:
                    raise ValueError("complete original wheel bytes")
                complete_wheels[p.name]={"path":str(p),**identity}
        failed=[e["data"] for e in events if e["name"]=="asset_failure_prefix"]
        if len(complete_wheels)!=21 or len(failed)!=1 or failed[0]["partial"]!=prefix["path"] or failed[0]["returned_bytes"]!=prefix["bytes"] or failed[0]["sha256"]!=prefix["sha256"]:
            raise ValueError("twenty-one whole wheels and one actual partial")
        if Path(prefix["path"])!=root/"wheelhouse"/(prefix["filename"]+".partial"):
            raise ValueError("one exact original partial wheel")
    else:raise ValueError("only declared prior failed roles")
    g.event("prior_failed_prefix_admitted",{"role":role,"original_job":item["job_id"],
        "archive_sha256":ar["sha256"],"complete_wheels":len(complete_wheels),
        "original_status":"FAILED","originals_modified":0})
    return {"binding":binding,"item":item,"root":root,"events":events,"prefix":prefix,"complete_wheels":complete_wheels}
