"""Exact source, runtime and new assembly admission before numerical imports."""
import hashlib
import json
from pathlib import Path
import sys
from gt_retained import identity, safe_name


def hex_id(value,n):
    if type(value) is not str or len(value)!=n or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("Immutable lowercase identity required")
    return value


def manifest(root,name,sha,exact=False):
    root=Path(root).resolve()
    raw=(root/name).read_bytes()
    if identity(raw)["sha256"]!=hex_id(sha,64):
        raise ValueError("The complete manifest identity differs")
    files=json.loads(raw)["files"]
    for rel,wanted in files.items():
        path=root/rel
        if (not safe_name(rel) or path.is_symlink() or not path.resolve().is_relative_to(root)
                or identity(path.read_bytes())!=wanted):
            raise ValueError("Frozen source/original mismatch: "+rel)
    if exact and {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}!=set(files)|{name}:
        raise ValueError("Unexpected source/original members")
    return files


def install(root,source_sha):
    root=Path(root).resolve()
    files=manifest(root,"SOURCE_MANIFEST.json",source_sha,exact=True)
    for folder in ("head_source","gram_source"):
        target=root/folder
        for path in target.glob("*.py"):
            if path.stem in sys.modules:
                current=Path(sys.modules[path.stem].__file__).resolve()
                if path.stem=="checked_io" and current==root/"checked_io.py":
                    if path.read_bytes()!=(root/"checked_io.py").read_bytes():
                        raise ValueError("Shared checked_io bytes differ")
                elif current!=path.resolve():
                    raise ValueError("Occupied immutable module namespace: "+path.stem)
        sys.path.insert(0,str(target))
    return files


def qualified(root,expected,source_sha,commit,runtime,io_manifest):
    root=Path(root).resolve()
    files=manifest(root,"FILE_MANIFEST.json",expected,exact=True)
    result=json.loads((root/"data/RESULT.json").read_bytes())
    process=json.loads((root/"PROCESS.json").read_bytes())
    admission=json.loads((root/"ADMISSION.json").read_bytes())
    final_qp=json.loads((root/"QP_FINAL_COUNTERS.json").read_bytes())
    if (result.get("passed") is not True or result.get("role")!="assembly"
            or result.get("source_manifest")!=source_sha or result.get("source_commit")!=commit
            or result.get("new_parameter_updates")!=0
            or [r.get("visible_rows") for r in result.get("assembly_cases",[])]!=[2,4]
            or result["qp"]["work_counts"]["columns_completed"]!=84
            or result["qp"]["completed_head_consumers"]!=2
            or final_qp.get("work_counts")!=result["qp"]["work_counts"]
            or final_qp.get("role_log",{}).get("close_succeeded") is not True
            or final_qp.get("close_errors")!=[]
            or process.get("status")!="PASSED" or process.get("finalization_errors")!=[]
            or admission.get("environment")!=runtime
            or admission.get("io_qualification_manifest")!=io_manifest or (root/"FAILURE.json").exists()):
        raise ValueError("A successful same-source/env actual two/four-row assembly gate is required")
    return {"manifest_sha256":expected,"result":result,"files":files}



def log_qualified(root,expected,source_sha,commit,runtime):
    root=Path(root).resolve()
    files=manifest(root,"FILE_MANIFEST.json",expected,exact=True)
    result=json.loads((root/"data/RESULT.json").read_bytes())
    process=json.loads((root/"PROCESS.json").read_bytes())
    fm=json.loads((root/"FILE_MANIFEST.json").read_bytes())
    names=("outside_deadline","after_end_deadline","inside_deadline","outside_arithmetic_cap",
        "channels_and_aggregate_cap","request_close_failure","role_close_failure",
        "both_close_failures","outside_partial_write","immutable_refusal_snapshot")
    if (result.get("passed") is not True or result.get("role")!="io"
            or result.get("source_manifest")!=source_sha or result.get("source_commit")!=commit
            or result.get("fixed_cases")!=10 or result.get("passed_names")!=list(names)
            or any(result.get(k)!=0 for k in ("new_QP_solves","new_model_calls","old_input_reads",
                                             "transcendental_calls","new_parameter_updates"))
            or result.get("environment",{}).get("python_sha256")!=runtime["executable_sha256"]
            or process.get("status")!="PASSED" or process.get("finalization_errors")!=[]
            or fm.get("finalization_errors")!=[] or (root/"FAILURE.json").exists()):
        raise ValueError("Complete successful same-source ten-case I/O gate is required")
    return {"manifest_sha256":expected,"result":result,"files":files}
