"""Extract fixed train-only bytes; no model, head, encoder or target evaluation."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import zipfile

BANK_SHA="173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5"
SCIENCE_SHA="e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f"
BANK_MANIFEST_SHA="c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
INITIAL_SHA="a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d"
BASE_SHA="d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348"
LAYOUT_SHA="eecac610ba76e3a4cc78f2f3b418c3cd126aeb2c310d1c387681488764aa9a53"
CORE_MANIFEST_SHA="2e738f3ed27cb6dc3b4cf260b426dc8675ff5bf46fd65b3f562581d97d85f937"
CORE_MANIFEST_BYTES=2704
SITES_SOURCE_SHA="106d42de7407dc49d6206911833384184bb2d2c22ff9ead3f3da160da9134a54"
PLAN_SHA="9552157508459a3328d6acf8842de3c54dd695a16b30011a51d89166f3bd3ee0"
SHAPES=(
 ("base.adapter_w",(4,4,768)),("base.adapter_b",(4,4)),
 ("base.flow1_w",(32,44)),("base.flow1_b",(32,)),
 ("base.flow2_w",(16,32)),("base.flow2_b",(16,)),
 ("phase.bias_0",(4,)),("phase.U_1",(4,4)),("phase.bias_1",(4,)))
CONTEXTS=tuple(range(8,16))
MODES=("text","image","audio","video")

def need(ok,message):
    if not ok:raise ValueError(message)

def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def read(path):
    first=path.lstat()
    need(stat.S_ISREG(first.st_mode) and first.st_nlink==1,"Regular single-link input")
    raw=path.read_bytes();last=path.lstat()
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(first)==stamp(last) and len(raw)==first.st_size,"Input changed during read")
    return raw

def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError("Short extraction write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    need(read(path)==raw,"Extracted readback differs")

def floats(raw,width):
    need(type(raw) is bytes and len(raw)%width==0,"Whole represented words")
    values=tuple(x[0] for x in struct.iter_unpack("<f" if width==4 else "<d",raw))
    need(all(math.isfinite(x) for x in values),"Finite represented words")
    return values

def word_hex(text,width,count):
    need(type(text) is str and len(text)==2*width*count,"Exact word hex length")
    raw=bytes.fromhex(text);need(raw.hex()==text,"Canonical lowercase word hex")
    floats(raw,width)
    return raw

def run(args):
    bank_path=Path(args.bank).resolve();science_path=Path(args.science).resolve()
    out=Path(args.output).resolve()
    need(not out.exists() and not any(p.is_relative_to(out) for p in (bank_path,science_path)),
         "New output cannot contain original inputs")
    bank_raw=read(bank_path);science_raw=read(science_path)
    need(identity(bank_raw)==dict(bytes=2803293,sha256=BANK_SHA),"Original bank ZIP")
    need(identity(science_raw)==dict(bytes=47396463,sha256=SCIENCE_SHA),"Original capability ZIP")
    out.mkdir(mode=0o700)
    files={};embedding_rows=[];vectors=[];masks=[];observations=[];tree_rows=[]
    with zipfile.ZipFile(io.BytesIO(bank_raw)) as bank:
        names=bank.namelist();need(len(names)==len(set(names)),"No duplicate bank members")
        manifests=[n for n in names if PurePosixPath(n).name=="BANK_MANIFEST.json"]
        need(len(manifests)==1,"One bank manifest")
        manifest_name=manifests[0];bank_manifest=bank.read(manifest_name)
        need(identity(bank_manifest)["sha256"]==BANK_MANIFEST_SHA,"Original bank manifest")
        b=json.loads(bank_manifest);prefix=PurePosixPath(manifest_name).parent
        selected=[(i,p) for i,p in enumerate(b["packets"]) if p["split"]=="train"]
        need(tuple(i for i,p in selected)==CONTEXTS,"Select train8..15 before vector reads")
        for index,p in selected:
            desc=p["embedding"]
            need(set(desc)=={"name","bytes","sha256"} and desc["bytes"]==12288,"Original 4x768 vector descriptor")
            rel=PurePosixPath(desc["name"])
            need(not rel.is_absolute() and ".." not in rel.parts,"Safe vector member")
            member=(prefix/rel).as_posix();raw=bank.read(member)
            need(identity(raw)=={k:desc[k] for k in ("bytes","sha256")},"Exact original vector bytes")
            values=floats(raw,4)
            need(len(values)==3072 and p["mask"]==[1,1,1,1]
                 and len(p["encoder_rows"])==4,"Four original vectors and complete input mask")
            for mode,row in enumerate(p["encoder_rows"]):
                need(row["modality"]==MODES[mode]
                     and row["unit_f32_sha256"]==identity(raw[3072*mode:3072*(mode+1)])["sha256"],
                     "Original modality unit-vector linkage")
                need(abs(math.fsum(x*x for x in values[768*mode:768*(mode+1)])-1)<1e-4,
                     "Original unit-vector admission")
            vectors.append(raw);mask=struct.pack("<4f",*p["mask"]);masks.append(mask)
            embedding_rows.append(dict(context_index=index,split="train",member=member,
                original_descriptor=desc,shape=[4,768],offset=12288*(index-8),**identity(raw),
                mask_source="bank packet integer mask; F32 ones words required by original bank.load",
                mask_f32_hex=mask.hex()))
    files["embeddings.f32le"]=b"".join(vectors);files["masks.f32le"]=b"".join(masks)
    with zipfile.ZipFile(io.BytesIO(science_raw)) as science:
        names=science.namelist();need(len(names)==len(set(names)),"No duplicate science members")
        core_raw=science.read("evidence/source/core/SOURCE_MANIFEST.json")
        need(identity(core_raw)==dict(bytes=CORE_MANIFEST_BYTES,sha256=CORE_MANIFEST_SHA),"Original core closure")
        core=json.loads(core_raw);source_identities={}
        need(len(core["files"])==21,"Complete original 21-source closure")
        for name,desc in core["files"].items():
            raw=science.read("evidence/source/core/"+name)
            need(identity(raw)==desc,"Original source bytes "+name)
            source_identities["core/"+name]=identity(raw)
            write(out/"origins/source/core"/name,raw)
        site_source=science.read("evidence/source/proposal/proposal_sites.py")
        need(identity(site_source)==dict(bytes=6063,sha256=SITES_SOURCE_SHA),"Original site collection source")
        source_identities["proposal/proposal_sites.py"]=identity(site_source)
        write(out/"origins/source/proposal_sites.py",site_source)
        layout_raw=science.read("checkpoints/initial.layout.json");layout=json.loads(layout_raw)
        initial=science.read("checkpoints/initial.f32le")
        need(identity(initial)==dict(bytes=3308588,sha256=INITIAL_SHA)
             and identity(layout_raw)==dict(bytes=5415,sha256=LAYOUT_SHA),"Full original initial checkpoint/layout")
        need(identity(initial[:3308492])["sha256"]==BASE_SHA
             and layout["sha256"]==INITIAL_SHA and layout["arm"]=="phase_trainable"
             and layout["parameters"]==827147,"Original initial parameter seals")
        blocks={r["name"]:r for r in layout["layout"]}
        need(len(blocks)==len(layout["layout"])==19,"Unique full original parameter layout")
        offset=0
        for item in layout["layout"]:
            need(item["offset"]==offset and item["bytes"]==4*math.prod(item["shape"]),
                 "Complete original layout is contiguous")
            offset+=item["bytes"]
        need(offset==len(initial),"Complete original checkpoint byte count")
        parameters=[];parameter_rows=[];offset=0
        for name,shape in SHAPES:
            item=blocks[name];need(item["shape"]==list(shape),"Fixed selected parameter shape")
            raw=initial[item["offset"]:item["offset"]+item["bytes"]]
            vals=floats(raw,4);bound=1 if name=="phase.U_1" else 4
            need(len(vals)==math.prod(shape) and all(abs(x)<=bound for x in vals),"Original parameter domain")
            parameter_rows.append(dict(name=name,shape=list(shape),offset=offset,
                original_offset=item["offset"],original_checkpoint_sha256=INITIAL_SHA,**identity(raw)))
            parameters.append(raw);offset+=len(raw)
        need(offset==57184,"Only six base blocks plus original24 phase coordinates")
        flow=blocks["base.flow1_w"];zero_slices=[]
        for row in range(32):
            start=flow["offset"]+4*(44*row+21);piece=initial[start:start+64]
            need(piece==bytes(64),"Original 512 feedback weights must be exact positive zero")
            zero_slices.append(piece)
        files["parameters.f32le"]=b"".join(parameters)
        files["original/initial.layout.json"]=layout_raw
        sites_raw=science.read("sites/frozen_sites.json");sites=json.loads(sites_raw)
        need(len(sites_raw)==46644 and sites["schema"]=="natural-proposal-frozen-text-sites-v1"
             and sites["checkpoint_sha256"]==INITIAL_SHA and sites["context_order"]==list(CONTEXTS)
             and sites["sites_per_context"]==19 and len(sites["sites"])==152
             and sites["targets_present"] is False,"Original152 target-free sites")
        need(len(sites["tree_sha256"])==8,"Original8 site tree bindings")
        feedback=[]
        expected_sites=[(0,0,0),(0,-1,4),(0,1,13)]
        expected_sites += [(node,sign,5+9*(node-1)+(sign==1))
                          for node in range(1,9) for sign in (-1,1)]
        for ordinal,index in enumerate(CONTEXTS):
            member="actual/initial/tree_%02d.json"%ordinal
            raw=science.read(member);tree=json.loads(raw)
            need(identity(raw)["sha256"]==sites["tree_sha256"][ordinal]
                 and tree["context_index"]==index
                 and len(tree["policy_nodes"])==9 and len(tree["payloads"])==76
                 and len(tree["leaves"])==73,"Original training tree/site binding")
            tree_rows.append(dict(context_index=index,member=member,**identity(raw)))
            group=sites["sites"][19*ordinal:19*(ordinal+1)]
            for item,(node,sign,pid) in zip(group,expected_sites):
                need((item["context_index"],item["node_index"],item["sign"],item["payload_index"])
                     ==(index,node,sign,pid),"Exact original19-site order")
                need(item["state_f32_hex"]==tree["policy_nodes"][node]["state_f32_hex"]
                     and item["original_head_sha256"]==tree["payloads"][pid]["head_f32_sha256"]
                     and tree["payloads"][pid]["mode"]=="text","Original state/head-event provenance")
                word_hex(item["state_f32_hex"],4,16)
            for action in range(4):
                for sign_index,sign in enumerate((-1,1)):
                    matches=[leaf for leaf in tree["leaves"] if leaf["path"]==[action,sign,"STOP"]]
                    need(len(matches)==1 and matches[0]["depth"]==1,"One exact first-action STOP leaf")
                    pid=matches[0]["payload_ids"][action];branch=2*action+sign_index
                    need(type(pid) is int and pid==4+9*branch,"Original DFS first emission index")
                    payload=tree["payloads"][pid];need(payload["mode"]==MODES[action],"Observed modality")
                    words=word_hex(payload["feedback_f64_hex"],8,16)
                    feedback.append(words)
                    observations.append(dict(context_index=index,action=action,innovation=sign,
                        post_action_remaining=1,node_index=branch+1,payload_index=pid,
                        tree_member=member,tree_sha256=identity(raw)["sha256"],
                        original_payload_sha256=payload["sha256"],
                        feedback_f64_hex=payload["feedback_f64_hex"],
                        feedback_offset=128*(8*ordinal+branch),**identity(words)))
        files["original/frozen_sites.json"]=sites_raw
        files["historical_feedback.f64le"]=b"".join(feedback)
        need(len(feedback)==64 and len(files["historical_feedback.f64le"])==8192,"All64 original observed feedback vectors")
    need(read(bank_path)==bank_raw and read(science_path)==science_raw,"Original archives unchanged")
    manifest=dict(schema="carry-mlp-paired-train-byte-inputs-v1",plan_sha256=PLAN_SHA,
        bank_archive=identity(bank_raw),bank_manifest_sha256=BANK_MANIFEST_SHA,
        science_archive=identity(science_raw),initial_checkpoint=dict(name="checkpoints/initial.f32le",**identity(initial)),
        initial_layout=dict(name="checkpoints/initial.layout.json",**identity(layout_raw)),
        core_source_manifest=dict(name="evidence/source/core/SOURCE_MANIFEST.json",**identity(core_raw)),
        source_identities=source_identities,contexts=list(CONTEXTS),dtype="F32LE original words",
        embeddings_shape=[8,4,768],masks_shape=[8,4],embeddings=embedding_rows,
        parameters=parameter_rows,parameter_order=[name for name,shape in SHAPES],
        feedback_shape=[8,4,2,16],feedback_dtype="F64LE original words",
        feedback_order="context8..15,action0..3,innovation(-1,+1),coordinate0..15",
        observations=observations,original_trees=tree_rows,
        original_sites=dict(name="sites/frozen_sites.json",**identity(sites_raw)),
        files={name:identity(raw) for name,raw in files.items()},
        original_zero_feedback_weight_words=512,zero_feedback_sha256=identity(b"".join(zero_slices))["sha256"],
        phase_U_0=[[0.0]]*4,held_input_fixed_zero=True,
        scope=dict(target_payloads_read=0,evaluation_payloads_read=0,labels_read=0,
            media_payloads_read=0,head_parameter_blocks_decoded=0,ML_imports=0,
            model_or_encoder_or_head_forward=0,checkpoint_selection=0,
            training_quality_fields_used=False,scientific_measurement_executed=False,
            full_initial_checkpoint_hashed_locally=True,
            provider_can_rehash_selected_blocks_not_full_initial_checkpoint=True,
            masks_serialized_from_original_integer_metadata=True))
    files["INPUT_MANIFEST.json"]=canonical(manifest)
    need(len(files)==7 and sum(map(len,files.values()))<=512*1024,"Seven small private input members")
    for name,raw in files.items():write(out/"files"/name,raw)
    archive=out/"carry_mlp_train_inputs.private.zip"
    fd=os.open(archive,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w+b") as handle:
        with zipfile.ZipFile(handle,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for name in sorted(files):z.writestr(name,files[name])
        handle.flush();os.fsync(handle.fileno())
    with zipfile.ZipFile(archive) as z:
        need(z.testzip() is None and sorted(z.namelist())==sorted(files),"Complete bundle namespace/CRC")
        for name,raw in files.items():need(z.read(name)==raw,"Bundle exact original/selected bytes")
    receipt=dict(schema="carry-mlp-paired-input-extraction-v1",passed=True,
        archive=identity(read(archive)),members=7,member_bytes=sum(map(len,files.values())),
        files={name:identity(raw) for name,raw in files.items()},
        extractor=identity(read(Path(__file__).resolve())),scope=manifest["scope"],
        original_archives_unchanged=True,full_sources_verified=22)
    write(out/"EXTRACTION_RECEIPT.private.json",canonical(receipt))
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bank","science","output"):p.add_argument("--"+name,required=True)
    run(p.parse_args())
