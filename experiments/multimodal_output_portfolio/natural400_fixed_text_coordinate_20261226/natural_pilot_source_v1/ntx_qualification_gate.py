"""Read-only original pure7 and interval18 gates; never re-execute either."""
from hashlib import sha256
import json
from pathlib import Path
import zipfile
from natural400_identity import hex_id
from outer_support import record, checked_manifest, stream_record
import text_success
import interval_success

def _json(path,cap=1<<20):
    raw=Path(path).read_bytes()
    if len(raw)>cap:raise ValueError("Bounded original admission JSON")
    return json.loads(raw)

def admit(path,expected_sha,source):
    path=Path(path);source=Path(source)
    hex_id(expected_sha,64)
    binding_record=record(path)
    if binding_record["bytes"]>1<<20 or binding_record["sha256"]!=expected_sha:
        raise ValueError("Root-frozen bounded qualification-binding bytes")
    binding_raw=path.read_bytes()
    if {"bytes":len(binding_raw),"sha256":sha256(binding_raw).hexdigest()}!=binding_record:
        raise ValueError("Qualification binding changed before parsing")
    binding=json.loads(binding_raw)
    if set(binding)!={"schema","text","interval"} or binding["schema"]!="natural400.text.pure-gates.binding.v1":
        raise ValueError("Two exact prior successful qualification bindings")
    results={}
    for key,plan_name,verifier in (("text","TEXT_QUALIFICATION_PLAN_original.json",text_success.verify),
                                   ("interval","INTERVAL_QUALIFICATION_PLAN_original.json",interval_success.verify)):
        row=binding[key];plan=_json(source/plan_name)
        required={"root","commit","outer_file_manifest","science_file_manifest",
                  "outer_receipt","outer_archive","normal_terminal_path","normal_terminal_file"}
        if type(row) is not dict or set(row)!=required:
            raise ValueError("Exact original qualification binding fields")
        root=Path(row["root"])
        if str(root)!=plan["owned_work_root"]+"/"+plan["output_name"]:
            raise ValueError("Exact owned original qualification output")
        hex_id(row["commit"],40)
        if record(root/"FILE_MANIFEST.json")!=row["outer_file_manifest"]:
            raise ValueError("Original outer manifest binding")
        files=checked_manifest(root,"FILE_MANIFEST.json",row["outer_file_manifest"]["sha256"])
        mf=_json(root/"FILE_MANIFEST.json")
        actual_files={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
        if actual_files!=set(files)|{"FILE_MANIFEST.json"}:
            raise ValueError("Original complete outer membership")
        if mf.get("inventory_errors")!=[] or (root/"OUTER_FAILURE.json").exists():
            raise ValueError("Original outer failure")
        if record(root/"science/FILE_MANIFEST.json")!=row["science_file_manifest"]:
            raise ValueError("Original science prefix binding")
        returned=verifier(root,plan,row["commit"])
        receipt_path=root.parent/(root.name+".RECEIPT.json")
        if record(receipt_path)!=row["outer_receipt"]:raise ValueError("Original outer receipt binding")
        receipt=_json(receipt_path);execution=_json(root/"EXECUTION.json")
        archive=root.parent/(root.name+".original.zip")
        if (receipt.get("passed") is not True or receipt.get("finalization_errors")!=[]
                or receipt.get("execution")!=execution or execution.get("child_returncode")!=0
                or execution.get("child_terminal") is not True or execution.get("timed_out") is not False
                or execution.get("science_passed") is not True or execution.get("error","missing") is not None
                or receipt.get("archive",{}).get("preservation_passed") is not True
                or receipt["archive"].get("within_fixed_cap") is not True
                or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True
                or receipt["archive"].get("archive_record")!=row["outer_archive"]
                or record(archive)!=row["outer_archive"]):
            raise ValueError("Original successful complete outer archive/exit gate")
        if row["outer_archive"]["bytes"]>plan["resources"]["outer_archive_cap"]:
            raise ValueError("Original declared archive bound")
        with zipfile.ZipFile(archive) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or set(names)!=set(files)|{"FILE_MANIFEST.json"}:
                raise ValueError("Original complete ZIP membership")
            for name,wanted in {**files,"FILE_MANIFEST.json":row["outer_file_manifest"]}.items():
                with z.open(name) as stream:
                    if stream_record(stream)!=wanted:raise ValueError("Original ZIP SHA/EOF CRC")
        terminal_path=Path(row["normal_terminal_path"])
        if not terminal_path.is_absolute() or terminal_path.is_symlink():
            raise ValueError("Exact explicit original normal terminal file")
        if record(terminal_path)!=row["normal_terminal_file"]:
            raise ValueError("Root-frozen normal operator terminal bytes")
        terminal=_json(terminal_path)
        if (terminal.get("exit_code")!=0 or terminal.get("state")!="succeeded"
                or terminal.get("output_complete") is not True or terminal.get("output_durable") is not True
                or terminal.get("timed_out") is not False or terminal.get("cancelled") is not False
                or terminal.get("job_id")!=returned["admission"]["runtime_job_id"]
                or terminal.get("log_truncated")!={"stdout":False,"stderr":False}
                or terminal.get("log_errors")!={"stdout":None,"stderr":None}):
            raise ValueError("Original normal process success and complete streams")
        for stream in ("stdout","stderr"):
            if terminal["log_bytes"][stream]["seen"]!=terminal["log_bytes"][stream]["stored"]:
                raise ValueError("Original normal stream count")
        results[key]={"source_manifest":plan["source_manifest"],"commit":row["commit"],
          "science_file_manifest":row["science_file_manifest"],
          "outer_file_manifest":row["outer_file_manifest"],"outer_archive":row["outer_archive"],
          "outer_receipt":row["outer_receipt"],"normal_terminal_file":row["normal_terminal_file"],
          "normal_job_id":terminal["job_id"],"complete_zip_rechecked":True,
          "source_pinned_plan":record(source/plan_name),"new_qualification_calls":0}
    return {"schema":"natural400.text.pure-gates.admitted.v1","passed":True,
      "binding":binding_record,"gates":results,"no_numeric_or_bank_replay":True,
      "root_binding_file_is_authorization_not_a_cryptographic_attestation":True}
