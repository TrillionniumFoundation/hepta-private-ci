"""Exact original before/gradient admission; target payload reads are deferred."""
from dataclasses import dataclass
import io,math,struct,sys,zipfile
import numpy as np
import torch
from neural_media_model import SHAPES
from stateful_phase_media import BODY_SHAPES
from stateful_joint_io import read
from backtrack_common import CONTEXTS,need,identity,parse
UNUSED=frozenset(("base.flow1_w","base.flow1_b","base.flow2_w","base.flow2_b"))
INPUT_SHA="6689b628aed6014f15ddccbf28e14f233549e1dda772d32f721fb1db87f7046d"
INPUT_MANIFEST_SHA="c9a1bdfe47e36d8add5b5e1afbde6572e41de4000b9b585c9f8892b2485e026e"
def words(tensor):
    need(tensor.device.type=="cpu" and tensor.dtype in (torch.float32,torch.float64) and sys.byteorder=="little","Original CPU little-endian F32/F64 profile")
    return tensor.detach().contiguous().numpy().tobytes(order="C")
def arrays(raw,layout,expected):
    need(layout["schema"]=="stateful-joint-binary-arrays-v1" and identity(raw)=={k:layout[k] for k in ("bytes","sha256")},"Complete original binary layout")
    need(len(layout["arrays"])==len(expected),"Complete original parameter or gradient blocks")
    result=[];offset=0
    for row,(name,shape,dtype) in zip(layout["arrays"],expected):
        count=math.prod(shape)*(4 if dtype==torch.float32 else 8)
        need(row["name"]==name and tuple(row["shape"])==shape and row["dtype"]==("<f4" if dtype==torch.float32 else "<f8") and row["offset"]==offset and row["bytes"]==count and row["all_finite"] is True,"Every original block layout, order, dtype and extent")
        part=raw[offset:offset+count];offset+=count
        need(identity(part)=={k:row[k] for k in ("bytes","sha256")},"Complete block word identity")
        t=torch.from_numpy(np.frombuffer(part,dtype=row["dtype"]).copy().reshape(shape)).clone().detach()
        need(t.dtype==dtype and words(t)==part and bool(torch.isfinite(t).all()),"Original finite words preserved exactly")
        result.append((name,t))
    need(offset==len(raw) and b"".join(words(t) for _,t in result)==raw,"No omitted parameter or gradient words")
    return tuple(result)
@dataclass(frozen=True)
class Prepared:
    before: tuple
    gradients: tuple
    embeddings: torch.Tensor
    masks: torch.Tensor
    bundle_raw: bytes
    bundle_manifest: dict
    target_names: tuple
    before_scores: tuple
    original_step: float
    original_proposal: dict
    input_identities: dict
    original_environment: dict
    metadata: dict
def load(cfg,input_paths):
    need(set(input_paths)=={"before.words","gradient_recursive.words","backtrack_metadata.private.zip"},"Exact three original private input roles")
    originals={n:read(p) for n,p in input_paths.items()}
    need(all(identity(raw)==cfg["inputs"][n] for n,raw in originals.items()),"Native input bytes match frozen configuration")
    with zipfile.ZipFile(io.BytesIO(originals["backtrack_metadata.private.zip"])) as z:
        infos=z.infolist();names=z.namelist()
        need(len(names)==len(set(names)) and set(names)==set(cfg["metadata_members"]) and not z.comment,"Exact bounded metadata ZIP namespace")
        need(all(x.compress_type==zipfile.ZIP_STORED and not x.flag_bits&1 and not x.is_dir() and 0<=x.file_size<=1048576 for x in infos),"Stored metadata members and bounds")
        parts={n:z.read(n) for n in names}
    need(all(identity(raw)==cfg["metadata_members"][n] for n,raw in parts.items()),"Every original metadata member identity")
    metadata=parse(parts["METADATA_MANIFEST.json"])
    need(metadata["schema"]=="actual-backtrack-metadata-input-v1" and metadata["scientific_calls"]==0,"Byte-only original extraction")
    archive_manifest=parse(parts["original/FILE_MANIFEST.json"])
    for out_name,source_name in cfg["archive_member_mapping"].items():
        need(identity(parts[out_name])==archive_manifest["files"][source_name],"Original archive member linkage")
    for name,source_name in (("before.words","science/train/parameters/before.words"),("gradient_recursive.words","science/train/parameters/gradient_recursive.words")):
        need(identity(originals[name])==archive_manifest["files"][source_name],"Complete original source parameter/gradient linkage")
    terminal=parse(parts["original/AUDIT_TERMINAL.json"]);audit=parse(parts["original/PARAMETER_AUDIT.json"])
    need(terminal["passed"] is True and terminal["error_count"]==0 and terminal["model_or_gradient_replayed"] is False,"Bound completed prior independent reader")
    need(audit["active_blocks"]==18 and audit["full_blocks"]==22 and audit["coordinates_per_gradient"]==825228 and audit["update_words_recomputed"] is True and audit["gradients_recomputed"] is False,"Prior full saved-word audit scope")
    expected=tuple(("base."+n,tuple(shape),torch.float32) for n,shape in SHAPES)
    expected+=tuple(("phase."+n,tuple(shape),torch.float64) for n,shape in BODY_SHAPES.items())
    expected+=(("projection.weight",(44,),torch.float64),("projection.bias",(),torch.float64))
    before=arrays(originals["before.words"],parse(parts["before.layout.json"]),expected)
    active=tuple(row for row in expected if row[0] not in UNUSED)
    gradients=arrays(originals["gradient_recursive.words"],parse(parts["gradient_recursive.layout.json"]),active)
    need(len(before)==22 and len(gradients)==18 and sum(t.numel() for _,t in gradients)==825228 and sum(t.numel() for n,t in before if n in UNUSED)==1968,"All original active and inactive coordinates")
    need(audit["before"]["words_sha256"]==identity(originals["before.words"])["sha256"] and audit["gradient_recursive"]["words_sha256"]==identity(originals["gradient_recursive.words"])["sha256"],"Prior audit covers these exact words")
    proposal=parse(parts["original/PROPOSAL.json"])
    step=struct.unpack("<d",bytes.fromhex(proposal["step_f64_le"]))[0]
    norm=proposal["global_gradient_l2"]
    need(type(norm)is float and math.isfinite(norm) and 0<=norm<1 and step==proposal["step"]==.125 and proposal["step_rule"]=="(1/8)/max(1,global_grad_l2)","Reuse original norm/step contract without recomputing a direction or norm")
    need(proposal["updates"]==1 and proposal["arithmetic"]=="Separate eager F64 gradient multiplication, addition, box clamp, cast to original dtype","Original explicit numerical order")
    bundle=parts["stateful_train_inputs.private.zip"]
    need(identity(bundle)=={"bytes":580684,"sha256":INPUT_SHA},"Original saved embedding/target bundle")
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        names=z.namelist();info=z.infolist()
        manifest_raw=z.read("INPUT_MANIFEST.json")
        need(identity(manifest_raw)=={"bytes":27439,"sha256":INPUT_MANIFEST_SHA},"Original preparation manifest")
        m=parse(manifest_raw)
        need(len(names)==37 and len(set(names))==37 and set(names)==set(m["files"])|{"INPUT_MANIFEST.json"} and not z.comment,"Complete prepared bundle namespace")
        need(all(x.compress_type==zipfile.ZIP_STORED and not x.flag_bits&1 and not x.is_dir() and 0<=x.file_size<=131072 for x in info),"Original prepared bundle bounds")
        need(m["schema"]=="stateful-fixed-head8-train-inputs-v1" and m["contexts"]==list(CONTEXTS) and m["storage_dtype"]=="F32LE" and m["encoder_rerun"] is False,"Fixed source inputs; no new encoder")
        targets=tuple(tuple(row["bundle_member"] for row in packet["targets"]) for packet in m["packets"])
        need(len(targets)==8 and all(len(row)==4 for row in targets) and len({n for row in targets for n in row})==32,"Eight distinct four-target rows")
        non_targets=set(names)-{n for row in targets for n in row}
        need(non_targets=={"INPUT_MANIFEST.json","embeddings.f32le","masks.f32le","original/head8.layout.json","original/BANK_MANIFEST.json"},"Only admitted non-target members read before generation")
        non_target_raw={n:z.read(n) for n in non_targets}
        need(all(identity(raw)==m["files"][n] for n,raw in non_target_raw.items() if n!="INPUT_MANIFEST.json"),"Original non-target metadata/array identities")
        for x in info:
            if x.filename!="INPUT_MANIFEST.json":need(x.file_size==m["files"][x.filename]["bytes"],"All prepared member header lengths")
    ew,mw=non_target_raw["embeddings.f32le"],non_target_raw["masks.f32le"]
    need(len(ew)==98304 and len(mw)==128 and m["embeddings_shape"]==[8,4,768] and m["masks_shape"]==[8,4],"Complete original embedding/mask extents")
    embeddings=torch.from_numpy(np.frombuffer(ew,dtype="<f4").copy().reshape(8,4,768))
    masks=torch.from_numpy(np.frombuffer(mw,dtype="<f4").copy().reshape(8,4))
    need(words(embeddings)==ew and words(masks)==mw and bool(torch.isfinite(embeddings).all()) and bool((masks==1).all()),"Exact nondifferentiated saved features")
    scores=tuple(parse(parts["baseline/context_%02d/SCORES.json"%i]) for i in CONTEXTS)
    for pos,(packet,score) in enumerate(zip(m["packets"],scores)):
        need(packet["context_index"]==CONTEXTS[pos] and packet["batch_position"]==pos and packet["split"]=="train","Original input/target context order")
        expected_targets=[{"mode":("text","image","audio","video")[i],"bytes":d["bytes"],"sha256":d["sha256"]} for i,d in enumerate(packet["targets"])]
        need(score["targets"]==expected_targets,"Baseline scores bind the exact same offline targets")
    return Prepared(before,gradients,embeddings,masks,bundle,m,targets,scores,step,proposal,
                    {n:identity(raw) for n,raw in originals.items()},parse(parts["original/ENVIRONMENT_BEFORE.json"]),metadata)
def read_targets_after_all_eight(prepared,completed_trees):
    need(completed_trees==8,"No semantic target payload access before all eight candidate trees")
    result=[]
    with zipfile.ZipFile(io.BytesIO(prepared.bundle_raw)) as z:
        for names in prepared.target_names:
            row=[]
            for name in names:
                raw=z.read(name)
                need(identity(raw)==prepared.bundle_manifest["files"][name],"Every original deferred training target")
                row.append(raw)
            result.append(tuple(row))
    return tuple(result)
