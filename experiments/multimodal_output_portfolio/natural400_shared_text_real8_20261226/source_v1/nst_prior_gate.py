"""Original pure8 success evidence; no old qualification is replayed."""
import json
from pathlib import Path
from hashlib import sha256

FILES=("PRIOR_PURE8_ROOT_READBACK.json","PRIOR_PURE8_OPERATOR_STATUS.json",
       "PRIOR_PURE8_OUTER_RECEIPT.json","PRIOR_PURE8_SCIENCE_RECEIPT.json","PRIOR_PURE8_RESULT.json",
       "PRIOR_PURE8_SOURCE_MANIFEST.json")
SOURCE="5d51d12de1cea8e5b6b2d4135ca0529b570d6a5da964cdec4f4795c72cfde23c"
EXECUTOR="6f604357224005e4b1fedecb5e7b403226d7599d057ff76edbc0fbdff5a38246"
COMMIT="2ce700672101a223e5ce7bff91a6f57239b91ff5"
JOB="1a2b1fb1f5a-d253-2ebc1"

def admit(source,expected):
    source=Path(source);values={};actual={}
    if set(expected)!=set(FILES):raise ValueError("Complete frozen pure8 evidence")
    for name in FILES:
        raw=(source/name).read_bytes()
        row={"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
        if row!=expected[name]:raise ValueError("Original pure8 bytes differ: "+name)
        actual[name]=row;values[name]=json.loads(raw)
    if actual["PRIOR_PURE8_SOURCE_MANIFEST.json"]["sha256"]!=SOURCE:
        raise ValueError("Original qualified complete source manifest")
    original_code=values["PRIOR_PURE8_SOURCE_MANIFEST.json"]["files"]["text_interpolation_candidate.py"]
    code=(source/"text_interpolation_candidate.py").read_bytes()
    if {"bytes":len(code),"sha256":sha256(code).hexdigest()}!=original_code:
        raise ValueError("Previously qualified constructor code must be byte-identical")
    normal=values["PRIOR_PURE8_OPERATOR_STATUS.json"]
    if "content" in normal:
        normal=normal.get("structuredContent") or json.loads(next(
            x["text"] for x in normal["content"] if x.get("type")=="text"))
    root=values["PRIOR_PURE8_ROOT_READBACK.json"]
    outer=values["PRIOR_PURE8_OUTER_RECEIPT.json"]
    result=values["PRIOR_PURE8_RESULT.json"]
    receipt=values["PRIOR_PURE8_SCIENCE_RECEIPT.json"]
    if (normal.get("job_id")!=JOB or normal.get("state")!="succeeded"
            or normal.get("exit_code")!=0 or normal.get("output_complete") is not True
            or normal.get("output_durable") is not True or normal.get("timed_out") is not False
            or normal.get("cancelled") is not False or normal.get("terminal_publication_confirmed") is not True):
        raise ValueError("Actual original normal success required")
    for stream,size in (("stdout",1027),("stderr",0)):
        if (normal["log_bytes"][stream]!={"seen":size,"stored":size}
                or normal["log_errors"][stream] is not None
                or normal["log_synced"][stream] is not True or normal["log_truncated"][stream] is not False):
            raise ValueError("Original normal complete durable log identity")
    if (outer.get("passed") is not True or outer.get("child_exit_code")!=0
            or outer.get("child_timed_out") is not False or outer.get("finalization_errors")!=[]
            or outer.get("source_manifest")!=SOURCE or outer.get("executor_manifest")!=EXECUTOR
            or outer.get("published_commit")!=COMMIT or outer.get("runtime_job_id")!=JOB
            or result.get("passed") is not True or result.get("source_manifest")!=SOURCE
            or result.get("executor_manifest")!=EXECUTOR or result.get("published_commit")!=COMMIT
            or receipt.get("passed") is not True):
        raise ValueError("Original source/child/outer completion evidence")
    if (root.get("job")!=JOB or root.get("source_commit")!=COMMIT
            or not root.get("checks") or not all(root["checks"].values())
            or root.get("actual_counts",{}).get("groups")!=8
            or root.get("records")!={"count":119,"bytes":4809272}
            or root.get("named_arithmetic",{}).get("completed")!=405222
            or root.get("named_arithmetic",{}).get("attempted")!=405223
            or root.get("result_identity",{}).get("sha256")!=actual["PRIOR_PURE8_RESULT.json"]["sha256"]):
        raise ValueError("Root-read original eight groups and full retained result")
    return {"passed":True,"source_manifest":SOURCE,"executor_manifest":EXECUTOR,
            "source_commit":COMMIT,"result_publication_commit":"1ca53cb27d406ca505bfdbda9f9963202d7def6d",
            "normal_job":JOB,"evidence":actual,"old_qualification_calls":0,
            "original_ZIP_bytes_not_downloaded_or_reexecuted":True,
            "original_full_ZIP_check_inherited_from_root_readback":True}
