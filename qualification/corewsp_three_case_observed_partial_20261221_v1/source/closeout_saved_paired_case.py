"""Byte-only closeout of a completed fixed case; never imports scientific code."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import sys
import zipfile

def need(ok, message):
    if not ok:
        raise ValueError(message)

def p(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read(path, cap):
    need(path.is_file() and not path.is_symlink(), "missing original regular file")
    raw=path.read_bytes()
    need(len(raw)<=cap,"original byte bound")
    return raw

def same(raw, expected):
    return all(p(raw)[k]==expected[k] for k in ("bytes","sha256"))

def float_words(obj):
    if isinstance(obj,float):
        return {"decimal":obj,"f64le_hex":struct.pack("<d",obj).hex()}
    if isinstance(obj,list):
        return [float_words(v) for v in obj]
    if isinstance(obj,dict):
        return {k:float_words(v) for k,v in obj.items()}
    return obj

def main():
    need(len(sys.argv)==3,"one actual root and independent review destination")
    root=Path(sys.argv[1]).resolve();dest=Path(sys.argv[2]).resolve()
    need(root.is_dir() and not dest.exists(),"actual root and new review only")
    raw_parent=read(root/"PROCESS_RECEIPT.json",131072)
    parent=json.loads(raw_parent);key=parent["key"]
    need(key in ("wsp601614-corewsp-adam-paired-churn-20261221-v1",
                 "wsp601614-corewsp-adam-paired-credit-20261221-v1",
                 "wsp601614-corewsp-adam-paired-blood-20261221-v1"),"case identity")
    archive=parent["archive"];need(archive is not None,"no complete saved archive")
    original_zip=read(root/"OUTPUTS.zip",4194304)
    need(same(original_zip,archive["ZIP"]),"complete original ZIP pin")
    originals={};total=0
    with zipfile.ZipFile(root/"OUTPUTS.zip") as z:
        names=[i.filename for i in z.infolist()]
        need(len(names)==len(set(names))<=281,"bounded unique original archive namespace")
        for i in z.infolist():
            name=i.filename;path=PurePosixPath(name)
            need(not path.is_absolute() and ".." not in path.parts
                 and not i.is_dir() and i.compress_type==zipfile.ZIP_STORED
                 and i.file_size<=4194304,"original member shape")
            originals[name]=z.read(name);total+=len(originals[name])
            need(total<=3538944+131072,"full original archive byte bound")
    manifest=json.loads(originals.pop("ARCHIVE_MANIFEST.json"))
    expected={r["path"]:r for r in manifest["files"]}
    need(manifest["key"]==key and set(expected)==set(originals),"whole manifest closure")
    records=[]
    for name,raw in sorted(originals.items()):
        need(same(raw,expected[name]),"member whole hash")
        local=read(root/Path(name),4194304)
        need(local==raw,"whole saved filesystem original differs")
        records.append(dict(path=name,**p(raw)))
    need(len(records)==archive["original_file_count"]
         and sum(r["bytes"] for r in records)==archive["original_bytes"]
         and archive["all_originals_roundtrip"] is True,"whole archived source counts")
    prefix="work/"+key+"/"
    eraw=originals.get(prefix+"ENTRY_RESULT.json")
    entry=None if eraw is None else json.loads(eraw)
    if eraw is not None:
        need(same(eraw,parent["entry_receipt"]),"parent entry binding")
    body_raw=originals.get(prefix+"scientific/RESULT.json")
    body=None if body_raw is None else json.loads(body_raw)
    complete=bool(parent.get("success") is True and parent.get("scientific_completed") is True
      and parent.get("child_exit_code")==0 and parent.get("child_wait4_returned") is True
      and parent.get("collection_complete") is True and not parent.get("timeout")
      and not parent.get("errors") and entry and entry.get("scientific_completed") is True
      and not entry.get("errors") and entry.get("denied",{}).get("count")==0
      and entry.get("closeout",{}).get("all_evidence_closed_and_readback") is True
      and body and body.get("science_body_completed") is True and not body.get("errors"))
    report={"schema":"corewsp-paired-original-byte-closeout-v1","key":key,
      "scientific_completed_from_joint_receipts":complete,
      "parent":p(raw_parent),"archive":p(original_zip),"all_originals":records,
      "independent_whole_original_byte_verification":True,
      "entry":None if eraw is None else p(eraw),"body":None if body_raw is None else p(body_raw),
      "saved_arm_completion":None if body is None else body.get("arm_completion"),
      "saved_metric_words":None if body is None else float_words(body.get("metrics")),
      "saved_seed_summary_words":None if body is None else float_words(body.get("seed_summary")),
      "saved_named_counts":None if body is None else body.get("counts"),
      "saved_costs":None if body is None else body.get("costs"),
      "child_wait4_rusage":parent.get("child_wait4_rusage"),
      "parent_CPU_increment":parent.get("parent_CPU_increment_before_receipt"),
      "parent_wall_increment":parent.get("parent_wall_increment_before_receipt"),
      "entry_CPU_seconds":None if entry is None else entry.get("entry_CPU_seconds_before_receipt"),
      "entry_wall_seconds":None if entry is None else entry.get("entry_wall_seconds_before_receipt"),
      "body_errors":None if body is None else body.get("errors"),
      "entry_errors":None if entry is None else entry.get("errors"),
      "parent_errors":parent.get("errors"),
      "new_scientific_imports":0,"new_fits":0,"new_forward_calls":0,"new_AUC_calls":0,
      "new_candidate_selection":0,"only_existing_reported_scalar_values_encoded":True}
    dest.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with dest.open("xb") as f:f.write(raw)
    need(dest.read_bytes()==raw,"review original readback")
    print(json.dumps({"review":str(dest),**p(raw),"scientific_completed":complete},sort_keys=True))

if __name__=="__main__":
    main()

