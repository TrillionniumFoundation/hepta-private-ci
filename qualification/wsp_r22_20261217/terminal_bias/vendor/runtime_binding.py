"""Prebound existing runtime metadata/support, not a new environment discovery."""
from pathlib import Path
from common import need,read,parse,identity,canonical

def verify(here,request,cost):
    b=parse((here/"RUNTIME_BINDING.json").read_bytes())
    for k in ("python","cpu_affinity","dependency_paths","actor_source_paths","numeric_profile"):
        need(request[k]==b[k],"exact existing runtime binding: "+k)
    rows=(("profile_file","profile"),("profile_receipt","receipt"))
    result={}
    for key,label in rows:
        p=b[key];raw=read(p["path"],{k:p[k] for k in ("bytes","sha256")},1024*1024)
        result[label]=parse(raw);cost["runtime_metadata_file_reads"]=cost.get("runtime_metadata_file_reads",0)+1
    need(result["profile"]==b["numeric_profile"] and result["receipt"]["profile"]==
         {k:b["profile_file"][k] for k in ("bytes","sha256")}
         and result["receipt"]["status"]=="COMPLETE_OFFICIAL_ISOLATED_METADATA",
         "complete original observed profile and source receipt")
    support=b["official_support"]
    need(result["receipt"]["support_files"]==support["files"]
         and result["receipt"]["new_support_directory"]==support["directory"]
         and result["receipt"]["upstream_commit"]==support["upstream_commit"],
         "same official isolated support provenance")
    for name,pin in support["files"].items():
        read(str(Path(support["directory"])/name),pin,1024*1024)
        cost["runtime_support_file_reads"]=cost.get("runtime_support_file_reads",0)+1
    return {"binding":identity((here/"RUNTIME_BINDING.json").read_bytes()),
            "profile_file":b["profile_file"],"profile_receipt":b["profile_receipt"],
            "support_files":support["files"],"numeric_forward_performed":False}
