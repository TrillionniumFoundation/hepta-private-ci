"""Pinned read-only inputs and byte framing; no fitting or native invocation."""
import hashlib, io, json, struct
from pathlib import Path
import numpy as np

STUDY_FREEZE="3ac75e5a5e873aa8111add481b5109f971f120fdaf1a88d20b48e4e4c66b7c5e"
EVIDENCE_MANIFEST="472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414"
VERIFICATION="f8550492382901a0ece229ea05be967e2d9772b573874b92f9c85f6370e4e014"
BOUND_HEADS="cccb522eab6d95c584201d405ae149592932dbb62b2704dc49d6710922795fd4"
HIA_SOURCE="e65d4d387cb7df803a1121c4252c4eb339ec34c32504457211842b592c3a9a29"
FAMILIES=("hold_suffix_iid","hold_suffix_shared","mixed_iid","mixed_shared","noise_shift_iid","noise_shift_shared")
EVENTS=(0,1,31,511)
EPISODES=(0,8,16,24,32,40,48,56)
Q=1<<24
LIMIT=8*Q
TOTAL=1536

def require(ok,message):
    if not ok: raise ValueError(message)
def digest(raw): return hashlib.sha256(raw).hexdigest()
def plain_file(path):
    require(path.is_file() and not path.is_symlink(),"regular input file required: "+str(path))
    return path.read_bytes()
def read_pin(path,sha,size=None):
    raw=plain_file(path)
    require(size is None or len(raw)==size,"pinned input byte count")
    require(digest(raw)==sha,"pinned input SHA256: "+str(path))
    return raw
def dump(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    require(len(raw)<480000,"single blob budget")
    with path.open("xb") as f:f.write(raw)
def flat_pins(document):
    pins={}
    for row in document["files"]:
        name=row["path"]
        require(type(name) is str and Path(name).name==name and name not in pins,"unique flat manifest path")
        require(type(row["bytes"]) is int and 0<=row["bytes"]<480000,"bounded manifest file")
        pins[name]=row
    return pins
def admit_source(source,expected):
    raw=read_pin(source/"FROZEN_QUALIFICATION.json",expected)
    manifest=json.loads(raw)
    for row in manifest["files"]:
        rel=Path(row["path"])
        require(not rel.is_absolute() and ".." not in rel.parts,"safe source pin")
        read_pin(source/rel,row["sha256"],row["bytes"])
    return manifest
def admit_upstream(run):
    read_pin(run/"source/FROZEN_SOURCE.json",STUDY_FREEZE)
    v=json.loads(read_pin(run/"verification_v1/VERIFICATION.json",VERIFICATION))
    require(v["status"]=="PASS_SAVED_DATA_VERIFICATION" and
            v["source_freeze_sha256"]==STUDY_FREEZE and
            v["evidence_manifest_sha256"]==EVIDENCE_MANIFEST,"saved verifier binding")
    evidence=run/"evidence_v1"
    pins=flat_pins(json.loads(read_pin(evidence/"MANIFEST.json",EVIDENCE_MANIFEST)))
    require(len(pins)==416,"complete original pins")
    row=pins["RAW_INDEX.json"]
    index=json.loads(read_pin(evidence/row["path"],row["sha256"],row["bytes"]))
    require(len(index["policy_axis"])==7 and len(set(index["policy_axis"]))==7,"policy axis")
    policy={name:index["policy_axis"].index(name) for name in
            ("learned_q24","learned_margin_hold_q24")}
    shards={}
    for row in index["shards"]:
        name=row["path"];pin=pins[name]
        require(name not in shards and row["sha256"]==pin["sha256"] and
                row["bytes"]==pin["bytes"],"unique shard pin binding")
        require(row["episode_count"]==8 and row["events"]==512,"original shard shape metadata")
        shards[name]=row
    require(len(shards)==384,"complete original raw index")
    return evidence,pins,shards,policy
def heads(source):
    data=json.loads(read_pin(source/"bound_inputs/BOUND_HEADS.json",BOUND_HEADS))
    require(data["study_freeze_sha256"]==STUDY_FREEZE and
            data["evidence_manifest_sha256"]==EVIDENCE_MANIFEST and
            data["verification_sha256"]==VERIFICATION and len(data["heads"])==8,"bound original head identity")
    result={}
    for index,h in enumerate(data["heads"]):
        require(h["seed_index"]==index,"fixed head order")
        w=h["weight_q24"];b=h["bias_q24"]
        require(len(w)==3 and all(len(row)==4 for row in w) and len(b)==3,"head shape")
        values=[v for row in w for v in row]+b
        require(all(type(v) is int and -LIMIT<=v<=LIMIT for v in values),"bounded exact original parameters")
        packed=struct.pack("<25i",*([v for row in w for v in row]+[0]*8+b+[0,0]))
        require(packed.hex()==h["native_source_hex"] and digest(packed)==h["native_source_sha256"] and len(packed)==100,"full five-row source binding")
        result[index]=h
    return result
def original_samples(run,source):
    evidence,pins,shards,policy=admit_upstream(run)
    head=heads(source)
    for seed in range(8):
        hp=head[seed]["original_npz"]
        require(pins[hp["path"]]==hp,"original head NPZ pin")
        read_pin(evidence/hp["path"],hp["sha256"],hp["bytes"])
        for family in FAMILIES:
            for episode in EPISODES:
                block=episode//8
                name=f"raw_s{seed}_{family}_b{block}.npz"
                row=shards[name]
                require(row["seed_index"]==seed and row["family"]==family and
                        row["episode_start"]==episode,"exact fixed raw shard coordinates")
                raw=read_pin(evidence/name,row["sha256"],row["bytes"])
                with np.load(io.BytesIO(raw),allow_pickle=False) as z:
                    x=z["obs_q24"];act=z["actions"];gap=z["head_q24_gap"]
                    require(x.dtype==np.dtype("int32") and x.shape==(8,512,4),"original measured input shape")
                    require(act.dtype==np.dtype("uint8") and act.shape==(8,512,7),"original action shape")
                    require(gap.dtype==np.dtype("int64") and gap.shape==(8,512),"original int64 gap")
                    for event in EVENTS:
                        features=[int(v) for v in x[0,event]]
                        require(all(-LIMIT<=v<=LIMIT for v in features),"no clipping: original input outside ABI")
                        yield {"id":f"s{seed}:{family}:e{episode}:t{event}",
                            "seed_index":seed,"family":family,"episode":episode,"event":event,
                            "original_shard":name,"original_shard_sha256":row["sha256"],
                            "features_q24":features,
                            "saved_q24_action":int(act[0,event,policy["learned_q24"]]),
                            "saved_margin_action":int(act[0,event,policy["learned_margin_hold_q24"]]),
                            "saved_q24_gap":int(gap[0,event]),
                            "head_source_sha256":head[seed]["native_source_sha256"]}
def workspace(features):
    return struct.pack("<QQQq4i",1,4,3,0,*features)
def output_empty(): return b"\x6d"*48
def manifest(directory):
    files=[]
    for path in sorted(directory.iterdir()):
        if path.is_file():
            raw=plain_file(path);require(len(raw)<480000,"output blob cap")
            files.append({"path":path.name,"bytes":len(raw),"sha256":digest(raw)})
    dump(directory/"MANIFEST.json",{"files":files})

BUILD_RESULT="9940ddb08394fc9f93ac0940c81468f67ea1bf9ea078af37ec2aaa611fa1d06e"
LIBRARY="c8635ebdb6339ee380c46cce1d9aaabe6cb3391d7a8f17ea5f25135168f9c730"
PREPARED="26444a0848f81212b5c3f5923e77ad4ec3db3eb45755db6a59bedf381ad1e562"
OBJECT="260329ba9a2a285f5ea3a765815ab0c6c568b44c0fbc96876a20bb8a466bf023"
COMPILER="8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"

def admit_native(build):
    receipt=json.loads(read_pin(build/"BUILD_RESULT.json",BUILD_RESULT,3876))
    require(receipt["status"]=="PASS" and receipt["compiler_sha256"]==COMPILER and
            receipt["generated_sha256"]==HIA_SOURCE and receipt["prepared_sha256"]==PREPARED and
            receipt["library"]=="libcell_head_affine_q24.so" and
            receipt["library_sha256"]==LIBRARY and receipt["library_bytes"]==25384 and
            receipt["object_sha256"]==OBJECT,"fixed existing build receipt")
    require(receipt["object"]["exports"]==["f0"] and
            receipt["object"]["machine"]=="EM_X86_64" and
            receipt["object"]["undefined_symbols"]==[],"fixed f0 Linux x86_64 ABI")
    originals={}
    require(len(receipt["source_files"])==8,"original full source snapshot")
    for name,pin in receipt["source_files"].items():
        require(Path(name).name==name,"flat historical source snapshot")
        originals[name]=read_pin(build/"source_snapshot"/name,pin)
    generated=read_pin(build/"cell_head_affine_q24.hepta",HIA_SOURCE,12177)
    require(generated==originals["cell_head_affine_q24.hepta"],"original generated source bytes")
    prepared=read_pin(build/"prepared.hepta",PREPARED,12169)
    require(generated.split(b"\n",1)[1]==prepared.split(b"\n",1)[1],"only prepared module header differs")
    obj=read_pin(build/"cell_head_affine_q24.o",OBJECT,12960)
    library=read_pin(build/"libcell_head_affine_q24.so",LIBRARY,25384)
    require(obj[:6]==b"\x7fELF\x02\x01" and
            struct.unpack_from("<HH",obj,16)==(1,62),"original ELF64 relocatable x86_64")
    require(library[:6]==b"\x7fELF\x02\x01" and
            struct.unpack_from("<HH",library,16)==(3,62),"original ELF64 shared x86_64")
    return {"build_result_sha256":BUILD_RESULT,"library_sha256":LIBRARY,
        "library_bytes":25384,"prepared_source_sha256":PREPARED,"object_sha256":OBJECT,
        "generated_hia_sha256":HIA_SOURCE,"historical_source_files":receipt["source_files"],
        "historical_contract_not_replaced_by_later_document_revision":True,
        "entry_symbol":"f0","build_reused":True,"new_builds":0,
        "library_path":str((build/"libcell_head_affine_q24.so").resolve())}
