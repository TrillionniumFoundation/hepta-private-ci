"""Independent admission of the fixed two private training inputs.

Hash every original member before decoding the selected train targets. This
module never opens evaluation media, encoders, checkpoints other than head8,
or an ML dependency.
"""
from dataclasses import dataclass
import io
import math
from pathlib import PurePosixPath
import stat
import struct
import zipfile
import frozen_audit_codec as codec
from audit_words import need,fields,same,parse,sha,digest
from audit_parameters import old_checkpoint

CONTEXTS=tuple(range(8,16))
MODES=("text","image","audio","video")
EXT=("utf8","png","wav","avi")
INPUT_BYTES=580684
INPUT_SHA="6689b628aed6014f15ddccbf28e14f233549e1dda772d32f721fb1db87f7046d"
INPUT_MANIFEST_SHA="c9a1bdfe47e36d8add5b5e1afbde6572e41de4000b9b585c9f8892b2485e026e"
BANK_MANIFEST_SHA="c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"


@dataclass(frozen=True)
class Inputs:
    embeddings: tuple
    masks: tuple
    target_bytes: tuple
    targets: tuple
    original_head8: bytes
    original_layout: bytes
    physical_signature: str
    summary: dict


def identity(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}


def safe_name(name):
    need(type(name) is str and 0<len(name.encode("utf-8"))<=256 and "\\" not in name and "\0" not in name,
         "Bounded plain POSIX name")
    path=PurePosixPath(name)
    need(not path.is_absolute() and ".." not in path.parts and "." not in path.parts
         and path.as_posix()==name,"Canonical relative member")
    return name


def admit_inputs(archive,head8):
    need(type(archive) is bytes and len(archive)==INPUT_BYTES and sha(archive)==INPUT_SHA,
         "Exact fixed private input archive")
    expected={"embeddings.f32le","masks.f32le","original/BANK_MANIFEST.json",
              "original/head8.layout.json","INPUT_MANIFEST.json"}
    expected|={"targets/context_%02d/%s.%s"%(c,MODES[m],EXT[m])
               for c in CONTEXTS for m in range(4)}
    members={}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        infos=z.infolist()
        need(len(infos)==37 and len({i.filename for i in infos})==37
             and {i.filename for i in infos}==expected,"Complete exact37-member namespace")
        for info in infos:
            safe_name(info.filename)
            need(not info.is_dir() and not info.flag_bits&1 and info.compress_type==zipfile.ZIP_STORED
                 and 0<=info.file_size<=262144
                 and stat.S_IFMT(info.external_attr>>16) in (0,stat.S_IFREG),"Regular full input member")
            raw=z.read(info)
            need(len(raw)==info.file_size,"Input member extent and CRC")
            members[info.filename]=raw
        need(z.testzip() is None,"Full input CRC")
    need(sum(map(len,members.values()))==575860,"Exact retained uncompressed input extent")
    raw_manifest=members["INPUT_MANIFEST.json"]
    need(len(raw_manifest)==27439 and sha(raw_manifest)==INPUT_MANIFEST_SHA,"Original fixed input manifest")
    m=parse(raw_manifest)
    same(m["schema"],"stateful-fixed-head8-train-inputs-v1","New input preparation schema")
    same(m["contexts"],list(CONTEXTS),"Only original train8..15")
    same(m["modalities"],list(MODES),"Exact four modalities")
    same(m["encoder_rerun"],False,"No encoder rerun")
    same(m["embeddings_shape"],[8,4,768],"Complete input embedding shape")
    same(m["masks_shape"],[8,4],"Complete masks")
    same(m["storage_dtype"],"F32LE","Original word precision")
    same(m["checkpoint_external_native_name"],"head8.f32le","Original complete checkpoint")
    need(type(m["files"]) is dict and set(m["files"])==expected-{"INPUT_MANIFEST.json"},
         "All36 original member descriptors")
    for name,record in m["files"].items():
        same(record,identity(members[name]),"Every original member identity")
    bank_raw=members["original/BANK_MANIFEST.json"]
    need(sha(bank_raw)==BANK_MANIFEST_SHA and m["bank_manifest_sha256"]==BANK_MANIFEST_SHA,
         "Frozen complete bank metadata")
    bank=parse(bank_raw)
    need(bank["schema"]=="epic16-neural-media-bank-v1" and len(bank["packets"])==16,
         "Original E64 bank metadata only")
    selected=tuple(i for i,p in enumerate(bank["packets"]) if p["split"]=="train")
    need(selected==CONTEXTS,"Split selected before any target decode")
    _,signature=old_checkpoint(head8,members["original/head8.layout.json"])
    same(m["head8_checkpoint"],identity(head8),"Original head8 words")
    same(m["head8_layout"],identity(members["original/head8.layout.json"]),"Original complete layout")
    same(m["checkpoint_original_member"],"checkpoints/supervised_08.f32le","Previously fixed checkpoint member")
    same(m["layout_original_member"],"checkpoints/supervised_08.layout.json","Previously fixed layout member")
    embeddings=members["embeddings.f32le"];masks=members["masks.f32le"]
    need(len(embeddings)==98304 and len(masks)==128,"Complete original input arrays")
    need(type(m["packets"]) is list and len(m["packets"])==8,"Eight source-bound selected packets")
    e_rows=[];mask_rows=[];target_rows=[];decoded_rows=[];access=[]
    for position,(context,entry) in enumerate(zip(CONTEXTS,m["packets"])):
        packet=bank["packets"][context]
        same(entry["context_index"],context,"Original context order")
        same(entry["batch_position"],position,"Fixed panel position")
        same(entry["split"],"train","Only training payloads")
        same(packet["mask"],[1,1,1,1],"Original availability metadata")
        ew=embeddings[12288*position:12288*(position+1)]
        mw=masks[16*position:16*(position+1)]
        need(mw==struct.pack("<4f",1,1,1,1),"Mask words are exact metadata serialization")
        ed=entry["embedding"]
        same(ed["bundle_member"],"embeddings.f32le","Full embedding member")
        same(ed["offset"],12288*position,"Exact embedding slice")
        same(ed["original_descriptor"],packet["embedding"],"Original vector descriptor")
        same({k:ed[k] for k in ("bytes","sha256")},identity(ew),"Exact selected vector words")
        same({k:packet["embedding"][k] for k in ("bytes","sha256")},identity(ew),"E64 vector identity")
        safe_name(ed["original_member"])
        values=struct.unpack("<3072f",ew)
        need(all(math.isfinite(x) for x in values),"Finite original F32 vector words")
        for mode,row in enumerate(packet["encoder_rows"]):
            need(row["modality"]==MODES[mode]
                 and row["unit_f32_sha256"]==sha(ew[3072*mode:3072*(mode+1)])
                 and row["input_sha256"]==packet["inputs"][mode]["sha256"]
                 and abs(math.fsum(x*x for x in values[768*mode:768*(mode+1)])-1)<=1e-4,
                 "Original unit row and damaged-input source linkage")
        same(entry["mask"],{"bundle_member":"masks.f32le","offset":16*position,
                            "from_original_integer_metadata":True,"words_hex":mw.hex()},
             "Exact mask provenance")
        need(type(entry["targets"]) is list and len(entry["targets"])==4,"Four original train targets")
        raws=[];decodes=[]
        for mode,row in enumerate(entry["targets"]):
            name="targets/context_%02d/%s.%s"%(context,MODES[mode],EXT[mode])
            target=members[name]
            for key,value in (("mode",mode),("modality",MODES[mode]),("bundle_member",name),
                              ("decoded_valid",True)):
                same(row[key],value,"Target descriptor "+key)
            same(row["original_descriptor"],packet["targets"][mode],"Exact original target descriptor")
            same({k:row[k] for k in ("bytes","sha256")},identity(target),"Target raw bytes")
            same({k:packet["targets"][mode][k] for k in ("bytes","sha256")},identity(target),
                 "Original bank target identity")
            safe_name(row["original_member"])
            decoded=codec.decode(mode,target)
            need(decoded[0] is True and decoded[2]=="ok","Independent fixed target decode")
            same(row["decoded_length"],len(decoded[1]),"Complete independent decoded target length")
            words=struct.pack("<16000h",*decoded[1]) if mode==2 else bytes(decoded[1])
            same(row["decoded_words"],{"dtype":"i16le" if mode==2 else "u8",**identity(words)},
                 "Every independent decoded target word")
            raws.append(target);decodes.append(decoded)
            access.append({"context":context,"mode":mode,"member":name,**identity(target)})
        e_rows.append(ew);mask_rows.append(mw);target_rows.append(tuple(raws));decoded_rows.append(tuple(decodes))
    return Inputs(tuple(e_rows),tuple(mask_rows),tuple(target_rows),tuple(decoded_rows),
                  head8,members["original/head8.layout.json"],signature,
       {"schema":"stateful-saved-audit-fixed-inputs-v1","archive":identity(archive),
        "member_count":37,"raw_bytes":575860,"all_member_identities_checked_before_target_decoding":True,
        "head8":identity(head8),"input_manifest":identity(raw_manifest),"target_accesses":access,
        "selected_contexts":list(CONTEXTS),"evaluation_payload_reads":0,
        "full295_original_bank_revalidation_claimed":False,"model_calls":0})
