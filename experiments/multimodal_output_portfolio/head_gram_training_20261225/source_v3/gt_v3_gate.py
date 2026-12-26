"""Explicit old-I/O inheritance and new exact-serialization admission."""
import json
from pathlib import Path
from gt_identity import log_qualified,manifest,qualified
from gt_retained import identity

SERIAL_CASES=("static_two_rows","query_four_rows","nested_exact_values",
              "unsupported_value","raw_event_refused","raw_finish_prefix")


def inherited_io(root,expected,runtime,source_root):
    source_root=Path(source_root).resolve()
    pin=json.loads((source_root/"INHERITED_IO.json").read_bytes())
    protocol=json.loads((source_root/"PROTOCOL.json").read_bytes())
    if (expected!=pin["science_file_manifest"]
            or protocol["roles"]["io"]!=pin["unchanged_io_profile"]
            or protocol["environment"]!=pin["unchanged_environment"]):
        raise ValueError("The actual inherited I/O identity or unchanged contract differs")
    result=log_qualified(root,expected,pin["source_manifest"],pin["source_commit"],runtime)
    admission=json.loads((Path(root)/"ADMISSION.json").read_bytes())
    for name,wanted in pin["unchanged_executable_modules"].items():
        if (identity((source_root/name).read_bytes())!=wanted
                or admission.get("source_files",{}).get(name)!=wanted):
            raise ValueError("An inherited I/O executable module differs: "+name)
    return {"inheritance":pin,"verified_gate":result,
            "is_current_source_reexecution":False,"new_IO_replays":0}


def serialization_qualified(root,expected,source_sha,commit,runtime,io_manifest):
    root=Path(root).resolve()
    files=manifest(root,"FILE_MANIFEST.json",expected,exact=True)
    value=json.loads((root/"data/RESULT.json").read_bytes())
    process=json.loads((root/"PROCESS.json").read_bytes())
    admission=json.loads((root/"ADMISSION.json").read_bytes())
    fm=json.loads((root/"FILE_MANIFEST.json").read_bytes())
    if (value.get("passed") is not True or value.get("role")!="serialization"
            or value.get("source_manifest")!=source_sha or value.get("source_commit")!=commit
            or value.get("fixed_cases")!=6 or value.get("passed_names")!=list(SERIAL_CASES)
            or any(value.get(k)!=0 for k in ("new_QP_solves","new_model_calls",
                    "old_scientific_input_reads","transcendental_calls","new_parameter_updates"))
            or value.get("inherited_IO_manifest")!=io_manifest
            or value.get("environment")!=runtime or admission.get("environment")!=runtime
            or process.get("status")!="PASSED" or process.get("finalization_errors")!=[]
            or fm.get("finalization_errors")!=[] or (root/"FAILURE.json").exists()):
        raise ValueError("Complete same-source six-case serialization qualification is required")
    return {"manifest_sha256":expected,"result":value,"files":files}


def new_assembly(root,expected,source_sha,commit,runtime,io_manifest,serialization_manifest):
    admitted=qualified(root,expected,source_sha,commit,runtime,io_manifest)
    admission=json.loads((Path(root)/"ADMISSION.json").read_bytes())
    if (admitted["result"].get("serialization_qualification_manifest")!=serialization_manifest
            or admission.get("serialization_qualification_manifest")!=serialization_manifest):
        raise ValueError("The assembly belongs to a different serialization gate")
    return admitted
