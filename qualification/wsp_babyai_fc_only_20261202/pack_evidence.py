"""Package the completed fixed-epsilon ablation with its own independent artifact audit."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import zipfile
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"evidence_v1"
EPS=ROOT.parent
GAUGE=EPS.parent
CPU0,WALL0=time.process_time(),time.monotonic()
def sha(b):return hashlib.sha256(b).hexdigest()
def js(p):return json.loads(p.read_bytes())
def main():
    assert shutil.disk_usage(ROOT).free>1073741824
    result=js(ROOT/"execution_v1/RESULT.json")
    assert result["status"]=="DISCLOSED_FIXED_EPSILON_ABLATION_COMPLETE"
    freeze=js(ROOT/"SOURCE_FREEZE.json")
    protocol=js(ROOT/"PROTOCOL.json")
    complete=js(ROOT/"execution_v1/COMPLETE.json")
    raw=(ROOT/"execution_v1/MANIFEST.json").read_bytes()
    assert sha(raw)==complete["manifest"]["sha256"]
    execution=json.loads(raw)
    audit=js(ROOT/"INDEPENDENT_ARTIFACT_AUDIT.neuron_recovery.json")
    assert audit["status"] in ("PASS","INDEPENDENT_ARTIFACT_AUDIT_PASS")
    assert audit["new_model_forward_calls"]==0
    members={}
    def add(name,path,pin=None):
        assert name not in members and not name.startswith("/") and ".." not in Path(name).parts
        assert path.is_file() and not path.is_symlink()
        data=path.read_bytes()
        if pin is not None:assert sha(data)==pin,name
        members[name]=data
        return name
    for name,pin in freeze["files"].items():add("source/"+name,ROOT/name,pin)
    add("source/SOURCE_FREEZE.json",ROOT/"SOURCE_FREEZE.json")
    add("source/pack_evidence.py",Path(__file__))
    for name in ("SOURCE_WRITE_RECEIPT.json","FORMAT_RECEIPT.json"):
        add("preparation/"+name,ROOT/name)
    add("preparation/PACK_FORMAT_RECEIPT.json",OUT/"PACK_FORMAT_RECEIPT.json")
    add("preparation/FINAL_FORMAT_RECEIPT.json",OUT/"FINAL_FORMAT_RECEIPT.json")
    for name,pin in execution["members"].items():
        path=ROOT/"execution_v1"/name
        assert path.stat().st_size==pin["bytes"]
        add("execution/"+name,path,pin["sha256"])
    for name in ("MANIFEST.json","COMPLETE.json"):add("execution/"+name,ROOT/"execution_v1"/name)
    bindings={}
    for item in protocol["inputs"]:
        name="inputs/"+item["sha256"][:16]+"_"+Path(item["path"]).name
        if name not in members:add(name,Path(item["path"]),item["sha256"])
        assert len(members[name])==item["bytes"]
        bindings[item["path"]]=name
    parent=js(GAUGE/"DIAGNOSTIC_PROTOCOL.json")
    for relative,pin in parent["official_source_pins"].items():
        add("official/"+relative,Path(parent["work"])/"official"/relative,pin)
    epsfreeze=js(EPS/"SOURCE_FREEZE.json")
    for name,pin in epsfreeze["files"].items():add("parent_epsilon/source/"+name,EPS/name,pin)
    add("parent_epsilon/source/SOURCE_FREEZE.json",EPS/"SOURCE_FREEZE.json")
    for name in ("ABSOLUTE_BOUNDS.npz","SELECTION.json","COMPLETE.json","MANIFEST.json"):
        add("parent_epsilon/execution/"+name,EPS/"execution_v1"/name)
    for name in ("CPUBlas.cpp","BlasKernel.cpp"):add("pytorch_source/"+name,EPS/"source"/name)
    for name in ("PROBE_CRITICAL_ACTIVATIONS.npz","RESULT.json"):
        add("parent_gauge/"+name,GAUGE/"qualify"/name)
    add("audit/INDEPENDENT_ARTIFACT_AUDIT.json",ROOT/"INDEPENDENT_ARTIFACT_AUDIT.neuron_recovery.json")
    add("audit/INDEPENDENT_ARTIFACT_AUDIT.py",ROOT/"INDEPENDENT_ARTIFACT_AUDIT.neuron_recovery.py",audit["audit_source_sha256"])
    add("audit/NATIVE_TERMINAL.json",OUT/"NATIVE_TERMINAL.json")
    add("audit/INDEPENDENT_NATIVE_TERMINAL.json",OUT/"INDEPENDENT_NATIVE_TERMINAL.json")
    add("RESULTS_ZH.md",OUT/"RESULTS_ZH.md")
    manifest={"schema":"hepta.babyai.fc_only.evidence.v1","source_commit":freeze["commit"],
              "result_sha256":sha((ROOT/"execution_v1/RESULT.json").read_bytes()),
              "input_path_to_archive_member":bindings,
              "members":{name:{"bytes":len(data),"sha256":sha(data)} for name,data in sorted(members.items())},
              "independent_audit_sha256":sha((ROOT/"INDEPENDENT_ARTIFACT_AUDIT.neuron_recovery.json").read_bytes()),
              "new_model_forward_calls":0,"new_training_steps":0,"not_self_listed":["EVIDENCE_MANIFEST.json"],
              "scope":"Public WeightCode checkpoint numeric repair, disclosed development only; no new final1024 worlds."}
    raw=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
    with (OUT/"EVIDENCE_MANIFEST.json").open("xb") as f:f.write(raw)
    members["EVIDENCE_MANIFEST.json"]=raw
    target=OUT/"Hepta_BabyAI_Fixed_Epsilon_Weight_Only_20261202.zip"
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,2,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            z.writestr(info,data)
    with zipfile.ZipFile(target) as z:
        assert sorted(z.namelist())==sorted(members) and z.testzip() is None
        for name,data in members.items():assert z.read(name)==data,name
    assert target.stat().st_size<67108864 and shutil.disk_usage(ROOT).free>1073741824
    receipt={"path":str(target),"bytes":target.stat().st_size,"sha256":sha(target.read_bytes()),"members":len(members),
             "all_members_readback_verified":True,"source_commit":freeze["commit"],
             "independent_audit_sha256":manifest["independent_audit_sha256"],
             "CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
             "new_model_forward_calls":0,"new_training_steps":0,"native_library_upload":False}
    data=(json.dumps(receipt,indent=2,sort_keys=True)+"\n").encode()
    with (OUT/"DELIVERY_RECEIPT.json").open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    assert (OUT/"DELIVERY_RECEIPT.json").read_bytes()==data
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":main()
