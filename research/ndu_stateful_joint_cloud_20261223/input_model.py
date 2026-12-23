"""Exact prepared-input admission and word-preserving model construction.

No initializer RNG, media generation, target scoring, update or provider action
is called here.  The separately frozen joint numerical runner owns all losses.
"""
from dataclasses import dataclass
import hashlib
import io
import math
from pathlib import Path
import struct
import sys
import zipfile
import numpy as np
import torch
import neural_media_model as neural
from stateful_phase_media import StatefulPhaseMedia, PublicProjection, zero_drive_initialization, BODY_SHAPES
from stateful_joint_io import identity, read, unique_json

CONTEXTS = tuple(range(8,16))
MODES = ("text","image","audio","video")
HEAD = {"bytes":3308588,"sha256":"90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654"}
BUNDLE = {"bytes":580684,"sha256":"6689b628aed6014f15ddccbf28e14f233549e1dda772d32f721fb1db87f7046d"}
MANIFEST = {"bytes":27439,"sha256":"c9a1bdfe47e36d8add5b5e1afbde6572e41de4000b9b585c9f8892b2485e026e"}
LAYOUT = {"bytes":5415,"sha256":"4fc62b34f96f6ebe23bb8e516ec91fd0d2e81177e056a0c987ed1a3e63a3e3d0"}
BANK_MANIFEST_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
BODY24 = ("bias_0","U_1","bias_1")

def need(ok,why):
    if not ok:raise ValueError(why)

def words(tensor):
    need(tensor.device.type=="cpu" and tensor.dtype in (torch.float32,torch.float64),"CPU F32/F64")
    need(sys.byteorder=="little","Admitted little-endian host")
    return tensor.detach().contiguous().numpy().tobytes(order="C")

def leaf(raw,shape,dtype):
    npdtype="<f4" if dtype==torch.float32 else "<f8"
    array=np.frombuffer(raw,dtype=npdtype).copy().reshape(shape)
    t=torch.from_numpy(array).clone()
    need(t.dtype==dtype and bool(torch.isfinite(t).all()),"Finite exact stored array")
    need(words(t)==raw,"Stored array words survived construction")
    return t.detach().requires_grad_(True)

@dataclass(frozen=True)
class Prepared:
    embeddings: torch.Tensor
    masks: torch.Tensor
    target_payloads: tuple
    original_parts: dict
    origins: dict
    manifest: dict

def load(input_paths):
    need(set(input_paths)=={"head8.f32le","stateful_train_inputs.private.zip"},"Two complete private inputs")
    head=read(input_paths["head8.f32le"]);bundle=read(input_paths["stateful_train_inputs.private.zip"])
    need(identity(head)==HEAD and identity(bundle)==BUNDLE,"Exact whole head8 and prepared bundle")
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        infos=z.infolist();names=z.namelist()
        need(len(names)==37 and len(set(names))==37 and not z.comment and z.testzip() is None,
             "Exact finite bundle member count/CRC")
        need(all(x.compress_type==zipfile.ZIP_STORED and not x.flag_bits&1 and not x.is_dir()
                 and 0<=x.file_size<=131072 for x in infos),"Stored bounded input members")
        original={n:z.read(n) for n in names}
    raw_manifest=original["INPUT_MANIFEST.json"]
    need(identity(raw_manifest)==MANIFEST,"Fixed preparation manifest")
    m=unique_json(raw_manifest)
    need(m["schema"]=="stateful-fixed-head8-train-inputs-v1" and m["contexts"]==list(CONTEXTS)
         and m["modalities"]==list(MODES) and m["storage_dtype"]=="F32LE"
         and m["head8_checkpoint"]==HEAD and m["head8_layout"]==LAYOUT
         and m["checkpoint_external_native_name"]=="head8.f32le" and m["encoder_rerun"] is False,
         "Exact preparation semantic identity")
    expected=dict(m["files"]);expected["INPUT_MANIFEST.json"]=MANIFEST
    need(set(original)==set(expected) and all(identity(original[n])==d for n,d in expected.items()),
         "Every complete input member accounted")
    layout_words=original["original/head8.layout.json"]
    need(identity(layout_words)==LAYOUT,"Complete original layout identity")
    layout=unique_json(layout_words)
    need(layout["schema"]=="natural-phase-complete-f32-checkpoint-v1"
         and layout["arm"]=="phase_trainable" and layout["sha256"]==HEAD["sha256"]
         and layout["parameters"]==layout["active_parameters"]==827147
         and layout["phase"]["train_body"] is True and layout["phase"]["steps"]==4,
         "Original complete phase checkpoint flags")
    shapes=tuple(("base."+n,tuple(s)) for n,s in neural.SHAPES)
    shapes+=tuple(("phase."+n,BODY_SHAPES[n]) for n in BODY24)
    rows=layout["layout"]
    need(len(rows)==len(shapes)==19,"All original blocks")
    parts={};offset=0
    for row,(name,shape) in zip(rows,shapes):
        count=4*math.prod(shape)
        need(row["name"]==name and tuple(row["shape"])==shape and row["offset"]==offset
             and row["bytes"]==count and row["requires_grad"] is True,"Complete contiguous layout")
        parts[name]=head[offset:offset+count];offset+=count
    need(offset==len(head) and b"".join(parts.values())==head,"No omitted checkpoint byte")
    bm=original["original/BANK_MANIFEST.json"]
    need(identity(bm)["sha256"]==BANK_MANIFEST_SHA,"Original bank metadata")
    bank=unique_json(bm)
    need(bank["schema"]=="epic16-neural-media-bank-v1" and len(bank["packets"])==16
         and bank["actual_forward_count"]==64 and bank["first12_synthetic_rows_used"]==0
         and bank["model_parameters_changed"] is False,"Original saved encoder bank")
    train=tuple((i,p) for i,p in enumerate(bank["packets"]) if p["split"]=="train")
    need(tuple(i for i,_ in train)==CONTEXTS,"Training metadata selected before target access")
    ew=original["embeddings.f32le"];mw=original["masks.f32le"]
    need(len(ew)==98304 and len(mw)==128 and m["embeddings_shape"]==[8,4,768]
         and m["masks_shape"]==[8,4],"Exact input array layout")
    payloads=[]
    need(len(m["packets"])==8,"Eight preparation rows")
    for pos,((context,bank_packet),row) in enumerate(zip(train,m["packets"])):
        need(row["context_index"]==context and row["batch_position"]==pos and row["split"]=="train",
             "Exact context order")
        block=ew[pos*12288:(pos+1)*12288];mask_words=mw[pos*16:(pos+1)*16]
        descriptor=row["embedding"]
        need(descriptor["offset"]==12288*pos and descriptor["bundle_member"]=="embeddings.f32le"
             and descriptor["original_descriptor"]==bank_packet["embedding"]
             and identity(block)=={k:descriptor[k] for k in ("bytes","sha256")}
             and identity(block)=={k:bank_packet["embedding"][k] for k in ("bytes","sha256")},
             "Original embedding word linkage")
        need(bank_packet["mask"]==[1,1,1,1] and all(type(v)is int for v in bank_packet["mask"])
             and mask_words==struct.pack("<4f",*bank_packet["mask"])
             and row["mask"]["offset"]==16*pos and row["mask"]["words_hex"]==mask_words.hex()
             and row["mask"]["from_original_integer_metadata"] is True,"Original mask metadata")
        need(len(row["targets"])==4 and len(bank_packet["encoder_rows"])==4,"Four fixed modalities")
        selected=[]
        for mode,d in enumerate(row["targets"]):
            encoder=bank_packet["encoder_rows"][mode]
            need(encoder["modality"]==MODES[mode]
                 and encoder["unit_f32_sha256"]==identity(block[mode*3072:(mode+1)*3072])["sha256"]
                 and encoder["input_sha256"]==bank_packet["inputs"][mode]["sha256"],"Saved encoder source binding")
            need(d["mode"]==mode and d["modality"]==MODES[mode]
                 and d["original_descriptor"]==bank_packet["targets"][mode],"Original target descriptor")
            target=original[d["bundle_member"]]
            need(identity(target)=={k:d[k] for k in ("bytes","sha256")}
                 and identity(target)=={k:bank_packet["targets"][mode][k] for k in ("bytes","sha256")},
                 "Original training target raw words")
            selected.append(target)
        payloads.append(tuple(selected))
    embeddings=torch.from_numpy(np.frombuffer(ew,dtype="<f4").copy().reshape(8,4,768))
    masks=torch.from_numpy(np.frombuffer(mw,dtype="<f4").copy().reshape(8,4))
    need(words(embeddings)==ew and words(masks)==mw
         and bool(torch.isfinite(embeddings).all()) and bool((masks==1).all()),"Exact finite nondifferentiated inputs")
    norms=embeddings.to(torch.float64).square().sum(dim=2)
    need(bool((norms-1).abs().le(1e-4).all()),"Original saved unit vectors")
    origins={"context_order":list(CONTEXTS),"input_zip_sha256":BUNDLE["sha256"],
       "input_manifest_sha256":MANIFEST["sha256"],"head8_checkpoint":HEAD,
       "head8_layout":LAYOUT,"bank_manifest_sha256":BANK_MANIFEST_SHA,
       "full_295_bank_revalidation":False,"target_bytes_are_offline_loss_inputs_only":True,
       "original_bank_archive":m["original_bank_archive"],"original_science_archive":m["original_science_archive"]}
    return Prepared(embeddings,masks,tuple(payloads),parts,origins,m)

def before_model(prepared,engine):
    base=neural.NeuralMedia(static=False)
    with torch.no_grad():
        for name,shape in neural.SHAPES:
            t=leaf(prepared.original_parts["base."+name],shape,torch.float32)
            base.weights[name].copy_(t)
            need(words(base.weights[name])==prepared.original_parts["base."+name],"Copied base words")
    body24={}
    for name in BODY24:
        original=prepared.original_parts["phase."+name]
        p=leaf(original,BODY_SHAPES[name],torch.float32)
        body24[name]=p.detach().to(torch.float64).clone().requires_grad_(True)
        lifted=b"".join(struct.pack("<d",v[0]) for v in struct.iter_unpack("<f",original))
        need(words(body24[name])==lifted,"Exact F32 body lift")
    body,projection=zero_drive_initialization(body24,new_requires_grad=True)
    return StatefulPhaseMedia(base,engine),body,projection

def after_model(named,engine):
    expected=tuple(("base."+n,tuple(s),torch.float32) for n,s in neural.SHAPES)
    expected+=tuple(("phase."+n,s,torch.float64) for n,s in BODY_SHAPES.items())
    expected+=(("projection.weight",(44,),torch.float64),("projection.bias",(),torch.float64))
    need(type(named)is tuple and len(named)==len(expected)==22,"Complete proposed model words")
    values={}
    for (name,p),(want,shape,dtype) in zip(named,expected):
        need(name==want and isinstance(p,torch.Tensor) and p.dtype==dtype
             and p.device.type=="cpu" and tuple(p.shape)==shape and bool(torch.isfinite(p).all()),
             "Exact full proposed layout")
        values[name]=leaf(words(p),shape,dtype)
    base=neural.NeuralMedia(static=False)
    with torch.no_grad():
        for name,_ in neural.SHAPES:
            base.weights[name].copy_(values["base."+name])
            need(words(base.weights[name])==words(values["base."+name]),"Copied complete after base")
    body={n:values["phase."+n] for n in BODY_SHAPES}
    projection=PublicProjection(values["projection.weight"],values["projection.bias"])
    result=StatefulPhaseMedia(base,engine)
    result._base();result._body(body);projection.check()
    return result,body,projection
