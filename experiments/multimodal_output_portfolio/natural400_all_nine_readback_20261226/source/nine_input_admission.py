"""Admit a root-pinned successful joint v2 without opening RESULT, frames or eval."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
from nine_normal_evidence import validate as validate_normal

ROOT="/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v2/first_training_v2"
JOB="1a2b1a81fc4-d253-2e1af"
COMMIT="dbb8b5f09485f418a54ef21cbf6ee6f6b41898de"
SUCCESS_HANDOFF={"bytes":7360,"sha256":"9beaa9ea1110ebf0a55517424f4ecf5ee41af565c58e31567a4b28793936ff56"}
SCIENCE="6f19e6511b235f2c2456422f8c475a6e346afcb8c2c35acac2b25d2a4aad6a39"
EXECUTOR="a854ae11ef50fe11f9ea2a34f5cf3d435cfbdf2980d23a4c0b946276e6a5ed6d"
C_BINDING="5516586bce8c6c27b1e13f283e8368c931e3500b63fd4b8aa063abe920ec9953"
C_COMMIT="2f9a47404ce8076a1ac7924a3a02bbf9fb8a98e7"
C_SOURCE="700b399fcf9d99fb59ea0511bba01151e2c8014869a3c1c7495e08627997caec"
C_EXECUTOR="5284b2fd715114c20720469e7ef63d9fd0435313fcb7ca2957800b3ff7d51ed5"
CHECKPOINTS=("initial_checkpoint","trial_checkpoint0","trial_checkpoint1",
             "trial_checkpoint2","accepted_training_checkpoint","deployment_checkpoint")
META=("FILE_MANIFEST.json","OUTER_ADMISSION.json","EXECUTION.json","PUBLICATION.original.json",
      "science.RECEIPT.json","science/FILE_MANIFEST.json","science/PROCESS.json",
      "science/ADMISSION.json","science/CHOICE_BEFORE_EVAL.json",
      "source/SOURCE_MANIFEST.json","executor/EXECUTOR_MANIFEST.json","source/FROZEN_C_BINDING.json")
PATHS=META+tuple("science/checkpoints/"+n+".npz" for n in CHECKPOINTS)
MAX_TOTAL=96<<20
HEX=re.compile(r"[0-9a-f]{64}\Z")

def sha(raw):return hashlib.sha256(raw).hexdigest()

def parse(raw):
    def pairs(rows):
        out={}
        for k,v in rows:
            if k in out:raise ValueError("Duplicate JSON key")
            out[k]=v
        return out
    def reject(x):raise ValueError("Nonstandard JSON number")
    value=json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)
    def check(x,depth=0):
        if depth>128:raise ValueError("JSON depth bound")
        if type(x) is float and not math.isfinite(x):raise ValueError("Nonfinite metadata")
        if type(x) is dict:
            for v in x.values():check(v,depth+1)
        elif type(x) is list:
            for v in x:check(v,depth+1)
    check(value);return value

def record_shape(row,cap):
    if (type(row) is not dict or set(row)!={"bytes","sha256"}
        or type(row["bytes"]) is not int or not 0<row["bytes"]<=cap
        or type(row["sha256"]) is not str or HEX.fullmatch(row["sha256"]) is None):
        raise ValueError("Bounded exact byte/SHA descriptor required")

def canonical(path):
    p=Path(path)
    if not p.is_absolute() or str(p)!=str(path) or ".." in p.parts:
        raise ValueError("Canonical absolute read-only path")
    if any(x.is_symlink() for x in (p,*p.parents)):
        raise ValueError("No source/evidence symlink")
    return p

class Reader:
    def __init__(self,retain):
        if not callable(retain):raise TypeError("Immediate evidence retainer required")
        self.retain=retain;self.bytes=0;self.reads=[]
    def take(self,path,wanted,label,*,cap=8<<20,json_value=True):
        record_shape(wanted,cap);p=canonical(path)
        if self.bytes+wanted["bytes"]>MAX_TOTAL:raise ValueError("Total input byte bound")
        self.retain("input_request",{"label":label,"path":str(p),"expected":wanted})
        fd=os.open(p,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
        try:
            before=os.fstat(fd)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1
                or before.st_size!=wanted["bytes"]):raise ValueError("Original regular-file extent")
            chunks=[];remaining=wanted["bytes"]
            while remaining:
                piece=os.read(fd,min(1<<20,remaining))
                if not piece:raise ValueError("Truncated original input")
                chunks.append(piece);remaining-=len(piece)
            if os.read(fd,1):raise ValueError("Original file grew")
            after=os.fstat(fd)
        finally:os.close(fd)
        raw=b"".join(chunks);self.bytes+=len(raw)
        info={"bytes":len(raw),"sha256":sha(raw)}
        self.retain("input_return_before_assert",{"label":label,"path":str(p),"observed":info,
            "total_read_bytes":self.bytes,"raw":raw if json_value else None})
        if ((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) or info!=wanted):
            raise ValueError("Original bytes changed or mismatch")
        self.reads.append({"label":label,"path":str(p),**info})
        return parse(raw) if json_value else raw

def _archive(row):
    a=row.get("archive",{})
    if (a.get("preservation_passed") is not True or a.get("within_fixed_cap") is not True
        or a.get("full_member_sha_and_eof_crc_checked") is not True or a.get("errors")!=[]):
        raise ValueError("Original complete archive/CRC/SHA outcome required")
    record_shape(a.get("archive_record"),12<<30)

def admit(binding,reader):
    if (type(binding) is not dict or set(binding)!={"schema","root","published_commit","normal_job_id",
            "source_manifest","executor_manifest","files","outer_receipt"}
        or binding["schema"]!="natural400.all-nine.joint-v2-input-binding.v1"
        or binding["root"]!=ROOT or binding["normal_job_id"]!=JOB
        or binding["source_manifest"]!=SCIENCE or binding["executor_manifest"]!=EXECUTOR
        or binding["published_commit"]!=COMMIT
        or type(binding["files"]) is not dict or set(binding["files"])!=set(PATHS)):
        raise ValueError("Only the fixed new successful v2, never the failed v1")
    root=canonical(ROOT);commit=binding["published_commit"]
    for name in ("OUTER_FAILURE.json","science/FAILURE.json","science/records/STORAGE_FAILURE.json"):
        if (root/name).exists():raise ValueError("Original failure marker forbids admission")
    values={}
    for name in META:
        if name=="science/CHOICE_BEFORE_EVAL.json":continue
        values[name]=reader.take(root/name,binding["files"][name],name,cap=2<<20)
    source=values["source/SOURCE_MANIFEST.json"];executor=values["executor/EXECUTOR_MANIFEST.json"]
    if (binding["files"]["source/SOURCE_MANIFEST.json"]["sha256"]!=SCIENCE
        or binding["files"]["executor/EXECUTOR_MANIFEST.json"]["sha256"]!=EXECUTOR
        or binding["files"]["source/FROZEN_C_BINDING.json"]["sha256"]!=C_BINDING):
        raise ValueError("Actual v2/C manifest pins")
    for folder,manifest,filename in (("source",source,"SOURCE_MANIFEST.json"),
                                    ("executor",executor,"EXECUTOR_MANIFEST.json")):
        members=manifest.get("files")
        if type(members) is not dict or not 1<=len(members)<=64:
            raise ValueError("Bounded original published source closure")
        directory=root/folder
        if {p.name for p in directory.iterdir()}!=set(members)|{filename}:
            raise ValueError("Original source closure membership changed")
        for name,wanted in members.items():
            if (type(name) is not str or re.fullmatch("[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name) is None
                or name==filename):raise ValueError("Flat original source member")
            reader.take(directory/name,wanted,folder+"/"+name,cap=262144,json_value=False)
    pub=values["PUBLICATION.original.json"]
    if (pub.get("repository")!="TrillionniumFoundation/hepta-private-ci"
        or pub.get("commit")!=commit or pub.get("publication_verified") is not True):
        raise ValueError("Actual original immutable publication")
    for key,folder,mf,digest in (("science","source",source,SCIENCE),
                                ("executor","executor",executor,EXECUTOR)):
        filename="SOURCE_MANIFEST.json" if folder=="source" else "EXECUTOR_MANIFEST.json"
        expected={**mf["files"],filename:binding["files"][folder+"/"+filename]}
        if pub.get(key)!={"manifest_sha256":digest,"files":expected}:
            raise ValueError("Full original publication member binding")
    c=values["source/FROZEN_C_BINDING.json"]
    if (c.get("source_commit")!=C_COMMIT or c.get("source_manifest")!=C_SOURCE
        or c.get("executor_manifest")!=C_EXECUTOR
        or c.get("baseline_frozen_before_training") is not True):
        raise ValueError("Original successful C was frozen before training")
    original=values["FILE_MANIFEST.json"];science=values["science/FILE_MANIFEST.json"]
    if original.get("inventory_errors")!=[] or science.get("inventory_errors")!=[]:
        raise ValueError("Original inventories must be complete")
    for name,info in binding["files"].items():
        record_shape(info,8<<20)
        if name!="FILE_MANIFEST.json" and original.get("files",{}).get(name)!=info:
            raise ValueError("Outer inventory does not bind allowed input")
        if name.startswith("science/") and name!="science/FILE_MANIFEST.json":
            if science.get("files",{}).get(name[len("science/"):])!=info:
                raise ValueError("Science inventory does not bind allowed input")
    execution=values["EXECUTION.json"];process=values["science/PROCESS.json"]
    outer_admission=values["OUTER_ADMISSION.json"];admission=values["science/ADMISSION.json"]
    inner=values["science.RECEIPT.json"]
    if (execution.get("child_started") is not True or execution.get("child_terminal") is not True
        or execution.get("child_returncode")!=0 or execution.get("timed_out") is not False
        or execution.get("science_passed") is not True or execution.get("error","missing") is not None
        or process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
        or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
        or inner.get("passed") is not True or inner.get("finalization_errors")!=[]
        or inner.get("process")!=process):
        raise ValueError("Actual completed training and finalization required")
    _archive(inner)
    for a in (outer_admission,admission):
        if (a.get("published_commit")!=commit or a.get("source_manifest")!=SCIENCE
            or a.get("runtime_job_id")!=JOB or a.get("automatic_retry") is not False):
            raise ValueError("Original same actual job/publication binding")
    if (outer_admission.get("executor_manifest")!=EXECUTOR
        or outer_admission.get("source_snapshot_preimport_verified") is not True):
        raise ValueError("Original source admission before imports")
    counts=process.get("actual_counts",{})
    if (counts.get("logging_errors")!=[] or counts.get("open_call_ids")!=[]
        or execution.get("actual_counts_if_returned")!=counts
        or process.get("setup_actual",{}).get("training_returned")!=1):
        raise ValueError("Original complete retained training outcome")
    desc=binding["outer_receipt"]
    if (type(desc) is not dict or set(desc)!={"path","bytes","sha256"}
        or desc["path"]!=ROOT+".RECEIPT.json"):
        raise ValueError("Fixed original outer receipt descriptor")
    outer=reader.take(desc["path"],{k:desc[k] for k in ("bytes","sha256")},"outer_receipt",cap=2<<20)
    handoff=reader.take(Path(__file__).with_name("ORIGINAL_SUCCESS_HANDOFF.json"),
        SUCCESS_HANDOFF,"immutable_original_normal_handoff",cap=16384)
    evidence=validate_normal(handoff,job=JOB,root=ROOT,commit=COMMIT,science=SCIENCE,executor=EXECUTOR)
    reader.retain("normal_evidence_return_before_assert",evidence)
    if (outer.get("passed") is not True or outer.get("finalization_errors")!=[]
        or outer.get("execution")!=execution or outer.get("archive")!=evidence["original_archive"]):
        raise ValueError("Original authoritative outer success")
    _archive(outer)
    for name,record in evidence["pre_eval_inputs"].items():
        if binding["files"].get("science/"+name)!=record:
            raise ValueError("Root's independent original pre-eval input pin differs")
    if set(evidence["pre_eval_inputs"])!={"CHOICE_BEFORE_EVAL.json"}|{
            "checkpoints/"+name+".npz" for name in CHECKPOINTS}:
        raise ValueError("Exactly seven original pre-eval inputs")
    for label,name in (("execution_record","EXECUTION.json"),("outer_receipt_record",None)):
        original=evidence[label]
        wanted=binding["files"][name] if name else {k:desc[k] for k in ("bytes","sha256")}
        expected_path=ROOT+"/"+name if name else desc["path"]
        if (original.get("path")!=expected_path
            or {"bytes":original.get("size"),"sha256":original.get("sha256")}!=wanted):
            raise ValueError("Original independent file-info record differs")
    # Report reads occur only after full original success admission.
    name="science/CHOICE_BEFORE_EVAL.json"
    values[name]=reader.take(root/name,binding["files"][name],name,cap=2<<20)
    # No whole-archive read: admit the root-pinned original SHA/CRC check.
    # Never call checked_manifest on the original science directory.
    return values,{"joint_commit":commit,"job_id":JOB,"source_manifest":SCIENCE,
        "executor_manifest":EXECUTOR,"original_C_binding_sha256":C_BINDING,
        "root_pinned_normal_and_archive_evidence_admitted":True,
        "full_original_archive_rehashed_here":False,"RESULT_read":False,
        "RETURNS_frames_read":False,"eval_metrics_or_payloads_read":False,
        "original_C_objective_recomputed":False,
        "baseline_authentication":"Transitive through the fixed successful original recovery/source/outer gate",
        "archive_record":outer["archive"]["archive_record"],"normal_evidence":evidence}
