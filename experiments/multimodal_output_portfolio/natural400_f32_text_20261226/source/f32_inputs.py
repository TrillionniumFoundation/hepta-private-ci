"""Three pinned original files, inert trees, all owner seals; never constructs a model."""
import hashlib
import os
from pathlib import Path
import re
import stat
import numpy as np
from f32_contract import INPUTS, OLD_OWNER, NEW_OWNER, LABELS, SOURCE_COMMIT, SOURCE_MANIFEST
from n4_return_pack import parse_json, scan_log, RecordReader
from n4_return_reader import _expand_capture
from natural400_retained_words import unpack, class_fields, ClassWords

INPUT_SHAPES={"stem_w":(4,4,768),"stem_b":(4,4),"fusion_w":(5,20),"fusion_b":(5,)}
DIMS=(16448,3072,16000,12288)
CONTROL_SHAPES={"body":(76,),"adapter":(8,6),"driver_raw":(2,5),"actor_w":(15,3),"actor_b":(3,)}

def _hash(raw):return hashlib.sha256(raw).hexdigest()
def _array(value,shape,bound):
    if (type(value) is not np.ndarray or value.dtype.str!="<f8" or value.shape!=shape
            or not np.isfinite(value).all() or np.any(np.abs(value)>bound)):
        raise ValueError("Original F64 finite shape/box")

def _same(a,b):
    return a.dtype.str==b.dtype.str and a.shape==b.shape and a.tobytes(order="C")==b.tobytes(order="C")

def _bounded(row,keep):
    path=Path(row["path"])
    before=path.lstat()
    if (not stat.S_ISREG(before.st_mode) or path.is_symlink()
            or before.st_nlink!=1 or before.st_size!=row["bytes"] or row["bytes"]>64<<20):
        raise ValueError("Pinned bounded regular original input")
    h=hashlib.sha256();pieces=[];size=0
    with path.open("rb") as stream:
        for piece in iter(lambda:stream.read(1<<20),b""):
            h.update(piece);size+=len(piece)
            if keep:pieces.append(piece)
    after=path.stat()
    if (size!=row["bytes"] or h.hexdigest()!=row["sha256"]
            or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)
              !=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)):
        raise ValueError("Original file bytes changed")
    return b"".join(pieces) if keep else None

def _raw(value):
    if type(value) is not dict or set(value)!={"bytes","hex","sha256"}:
        raise ValueError("Saved original raw-byte record")
    raw=bytes.fromhex(value["hex"])
    if len(raw)!=value["bytes"] or _hash(raw)!=value["sha256"]:
        raise ValueError("Original byte identity")
    return raw

def _seal(domain,items):
    h=hashlib.sha256(domain.encode("ascii")+b"\0")
    for name,array in items:
        h.update(name.encode("ascii")+b"\0"+repr(array.shape).encode("ascii")+b"\0"+array.tobytes(order="C"))
    return h.hexdigest()

def _owner(value,expected):
    fields=class_fields(value,"natural400_core.Owner")
    inp=class_fields(fields["input_weights"],"natural400_input.Weights")
    heads=class_fields(fields["head_owner"],"natural400_heads.HeadOwner")
    blocks={name:inp[name] for name in INPUT_SHAPES};shapes=dict(INPUT_SHAPES)
    if len(heads["weights"])!=4 or len(heads["biases"])!=4:raise ValueError("Four full head blocks")
    for m,d in enumerate(DIMS):
        blocks["head_w"+str(m)]=heads["weights"][m];blocks["head_b"+str(m)]=heads["biases"][m]
        shapes["head_w"+str(m)]=(d,16);shapes["head_b"+str(m)]=(d,)
    blocks.update((name,fields[name]) for name in CONTROL_SHAPES);shapes.update(CONTROL_SHAPES)
    if len(blocks)!=17 or sum(a.size for a in blocks.values())!=825327:
        raise ValueError("Complete original 17 blocks / 825327 words")
    for name,array in blocks.items():_array(array,shapes[name],16 if name in CONTROL_SHAPES else 4)
    iid=_seal("natural400.input.weights.v1",((name,blocks[name]) for name in INPUT_SHAPES))
    hid=_seal("natural400.head.owner.v1",((prefix+str(m),blocks["head_"+("w" if prefix=="weight" else "b")+str(m)])
                  for m in range(4) for prefix in ("weight","bias")))
    oid=_seal("natural400.core.owner.v1:"+iid+":"+hid,((name,blocks[name]) for name in CONTROL_SHAPES))
    if (iid!=inp["identity"] or hid!=heads["identity"] or oid!=fields["identity"] or oid!=expected):
        raise ValueError("Full original independent owner seals")
    return blocks,{"owner":oid,"input":iid,"head":hid}

def _observation(packet):
    p=class_fields(packet,"natural400_media.ObservedPacket")
    if len(p["memories"])!=4:raise ValueError("Four original observations")
    h=hashlib.sha256(b"natural400.visible-packet.v1\0");text=None
    for m,item in enumerate(p["memories"]):
        f=class_fields(item,"memory_codec.Memory")
        if (f["mode"]!=m or type(f["raw"]) is not bytes or type(f["values"]) is not tuple
                or type(f["missing"]) is not tuple or f["sha256"]!=_hash(f["raw"])
                or any(type(v) is not int for v in (*f["values"],*f["missing"]))):
            raise ValueError("Original immutable memory words")
        h.update(str(m).encode()+b"\0"+str(len(f["raw"])).encode()+b"\0"+f["raw"])
        h.update(repr(f["values"]).encode("ascii")+b"\0"+repr(f["missing"]).encode("ascii")+b"\0")
        if m==0:text=dict(f)
    if h.hexdigest()!=p["identity"]:raise ValueError("Observed packet seal")
    if text["values"]!=tuple(text["raw"]) or 1 not in text["missing"] or len(text["raw"])>63:
        raise ValueError("Fixed input-only text/missing-j1")
    return {"packet_identity":p["identity"],"text":text}

def _tree(value,owner_id):
    f=class_fields(value,"natural400_core.Tree")
    if f["static"] is not True or set(f["nodes"])!={()} or len(f["packets"])!=8:
        raise ValueError("Original static eight-row tree only")
    blocks,seal=_owner(f["owner"],owner_id)
    node=class_fields(f["nodes"][()],"natural400_core.Node")
    readout=node["readout_tape"]
    if type(readout) is not ClassWords:raise ValueError("Inert original readout tape")
    head=class_fields(node["head_tape"],"natural400_heads.HeadTape")
    x=readout.fields["output"];_array(x,(8,16),2)
    if not _same(x,head["features"]):raise ValueError("Stored readout/head feature words")
    logits=head["outputs"][0];_array(logits,(8,64,257),1024)
    observations=tuple(_observation(p) for p in f["packets"])
    return blocks,seal,x,logits,observations

def load_saved_inputs(binding,retain,gate):
    if binding!=INPUTS:raise ValueError("Exactly three predetermined original inputs")
    receipts=[]
    try:
        raw={}
        for name in ("result","audit","frames"):
            gate()
            raw[name]=_bounded(INPUTS[name],name!="frames")
            receipts.append({"name":name,**INPUTS[name],"complete_sha_verified":True})
            retain("f32_input_"+name+"_verified",receipts[-1])
        result=parse_json(raw["result"]);audit=parse_json(raw["audit"])
        if (result.get("passed") is not True or result.get("accepted") is not True
                or result.get("original_owner_identity")!=OLD_OWNER
                or result.get("candidate_owner_identity")!=NEW_OWNER
                or result.get("selected_owner_identity")!=NEW_OWNER
                or tuple(result["labels"])!=LABELS or audit.get("status")!="PASSED"
                or audit.get("original_selected_owner")!=NEW_OWNER
                or audit.get("original_source_manifest")!=SOURCE_MANIFEST
                or audit.get("original_published_commit")!=SOURCE_COMMIT
                or audit.get("all32_payloads_identical") is not True
                or audit.get("changed_words")!=1597 or audit.get("unselected_changed_words")!=0):
            raise ValueError("Original LP and independent readback admission")
        index=scan_log(INPUTS["frames"]["path"])
        if (index["bytes"]!=INPUTS["frames"]["bytes"] or index["frame_count"]!=1971
                or len(index["captures"])!=1584 or len(index["events"])!=387 or len(index["records"])!=11670):
            raise ValueError("Complete original frame closure")
        old_name=result["target_order"]["tree_capture"]
        if re.fullmatch(r"snapshot_[0-9]{6,}_margin_current_actual_tree",old_name) is None:
            raise ValueError("Exact original current tree label")
        matches=[n for n in index["captures"] if re.fullmatch(r"snapshot_[0-9]{6,}_margin_candidate_actual_tree",n)]
        if len(matches)!=1:raise ValueError("Unique exact original candidate tree")
        reader=RecordReader(index["path"])
        try:
            old=_tree(unpack(_expand_capture(index["captures"][old_name],index,reader)),OLD_OWNER)
            new=_tree(unpack(_expand_capture(index["captures"][matches[0]],index,reader)),NEW_OWNER)
        finally:reader.close()
        ob,oi,x,old_logits,observations=old
        nb,ni,xn,new_logits,observations_n=new
        if not _same(x,xn) or observations!=observations_n:
            raise ValueError("Exact same feature/observed inputs across owners")
        if (x.tobytes(order="C")!=_raw(result["feature_binding"]["feature_bytes"])
                or _hash(x.tobytes(order="C"))!=result["feature_binding"]["feature_sha256"]):
            raise ValueError("Original RESULT full feature bytes")
        changed=outside=0
        for name,a in ob.items():
            left=a.tobytes(order="C");right=nb[name].tobytes(order="C")
            for k in range(a.size):
                if left[8*k:8*k+8]!=right[8*k:8*k+8]:
                    changed+=1
                    allowed=(name=="head_w0" and 290<=k//16<=383) or (name=="head_b0" and 290<=k<=383)
                    outside+=int(not allowed)
        if changed!=1597 or outside:raise ValueError("Original LP exact edit mask")
        payloads={"old":[],"new":[]};fees=[];nontext=[];argmax_checks=0
        for i,row in enumerate(result["decision"]["per_row"]):
            if row["row"]!=i or row["bank_index"]!=i+8 or row["fixed_label"]!=LABELS[i]:
                raise ValueError("Fixed exposed training row identity")
            a=tuple(_raw(v) for v in row["current_payloads"])
            b=tuple(_raw(v) for v in row["candidate_payloads"])
            if len(a)!=4 or a!=b or row["current_fees"]!=row["fees"]:
                raise ValueError("All original payloads/fees identical")
            fees.append(row["fees"]);nontext.append(tuple({"bytes":len(v),"sha256":_hash(v)} for v in a[1:]))
            for label,logits,reference in (("old",old_logits,a[0]),("new",new_logits,b[0])):
                values=list(observations[i]["text"]["values"])
                for offset in observations[i]["text"]["missing"]:
                    values[offset]=33+max(range(94),key=lambda c:float(logits[i,offset,c+33]))
                    argmax_checks+=1
                if bytes(values)!=reference or reference[1]!=LABELS[i]:
                    raise ValueError("Saved complete F64 logits/ASCII baseline payload")
                payloads[label].append(reference)
        if len(fees)!=8 or argmax_checks>496:raise ValueError("Eight rows / finite original argmax checks")
        return {"features":x,"observations":observations,
            "old":{"owner":OLD_OWNER,"weight":ob["head_w0"],"bias":ob["head_b0"],
                   "saved_F64_logits":old_logits,"saved_text_payloads":tuple(payloads["old"])},
            "new":{"owner":NEW_OWNER,"weight":nb["head_w0"],"bias":nb["head_b0"],
                   "saved_F64_logits":new_logits,"saved_text_payloads":tuple(payloads["new"])},
            "fees":tuple(fees),"unchanged_nontext_payload_identities":tuple(nontext),
            "binding":{"inputs":tuple(receipts),"old_seals":oi,"new_seals":ni,
                "old_capture":old_name,"new_capture":matches[0],"source_commit":SOURCE_COMMIT,
                "original_changed_words":changed,"original_saved_argmax_checks":argmax_checks,
                "original_CE_NDU_word":audit["CE_NDU_identical_word"],
                "original_outer_terminal_authority":"inherited root-verified original; new parent publication must authorize this input binding",
                "read_eval":False,"new_target_access":False}}
    finally:
        retain("f32_input_read_prefix",{"verified_inputs":tuple(receipts),
            "scope":"Only original result, frame words and independent readback; no bank/eval/new target"})
