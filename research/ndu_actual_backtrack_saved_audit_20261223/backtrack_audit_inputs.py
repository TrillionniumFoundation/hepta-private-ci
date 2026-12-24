"""New compact-original admission for the fixed three-candidate audit; stdlib only."""
from dataclasses import dataclass
import io
import math
import stat
import struct
import zipfile
import frozen_audit_codec as codec
from audit_words import need,fields,same,parse,sha,unpack,ACTIVE,MODES
from audit_originals import identity,relative
from audit_parameters import FULL,read_arrays,LAYOUT_SHA

CONTEXTS=tuple(range(8,16))
LABELS=("step_1_32","step_1_128","step_1_512")
INPUT_SHA="6689b628aed6014f15ddccbf28e14f233549e1dda772d32f721fb1db87f7046d"
INPUT_MANIFEST_SHA="c9a1bdfe47e36d8add5b5e1afbde6572e41de4000b9b585c9f8892b2485e026e"
BANK_SHA="c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
OLD_READER_SHA="1b4ffd1c4e11f69d17d39608153b6fd1be62c12837f37c310fc17cd9f4a1ff70"


class MemoryBundle:
    def __init__(self,files):
        self.files=files
    def read(self,name):
        relative(name);need(name in self.files,"Original compact member exists")
        return self.files[name]


@dataclass(frozen=True)
class Inputs:
    before: dict
    gradient: dict
    before_info: dict
    gradient_info: dict
    embeddings: tuple
    masks: tuple
    target_bytes: tuple
    targets: tuple
    physical_signature: str
    baseline_scores: tuple
    original_proposal: dict
    original_metadata: dict
    summary: dict


def zip_members(raw,expected,count,cap,total_cap):
    need(type(raw) is bytes and type(expected) is dict and len(expected)==count,
         "Externally bound compact member set")
    result={};total=0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        need(not z.comment and len(infos)==count and len({x.filename for x in infos})==count
             and {x.filename for x in infos}==set(expected),"Complete compact ZIP namespace")
        for x in infos:
            relative(x.filename)
            need(not x.is_dir() and not x.flag_bits&1 and x.compress_type==zipfile.ZIP_STORED
                 and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG)
                 and 0<=x.file_size<=cap,"Bounded regular STORED original")
            total+=x.file_size;need(total<=total_cap,"Compact raw byte bound")
            b=z.read(x);same(identity(b),expected[x.filename],"Every original member hash/extent/CRC")
            result[x.filename]=b
        need(z.testzip() is None,"Every compact member CRC")
    return result


def admit(archive,cfg,binding):
    raw_inputs={n:archive.read("provenance/originals/input/"+n) for n in cfg["inputs"]}
    same({n:identity(v) for n,v in raw_inputs.items()},cfg["inputs"],"All three fixed original inputs")
    parts=zip_members(raw_inputs["backtrack_metadata.private.zip"],cfg["metadata_members"],18,1<<20,2<<20)
    meta=parse(parts["METADATA_MANIFEST.json"])
    same(meta["schema"],"actual-backtrack-metadata-input-v1","Byte-extraction metadata schema")
    same(meta["scientific_calls"],0,"Original extraction made no scientific call")
    mfraw=parts["original/FILE_MANIFEST.json"]
    same(identity(mfraw),binding["original_archive_manifest"],"Prior complete science manifest")
    mf=parse(mfraw)
    same(mf["schema"],"stateful-joint-complete-original-files-v1","Prior archive manifest schema")
    for new,old in cfg["archive_member_mapping"].items():
        same(identity(parts[new]),mf["files"][old],"Prior original member linkage")
        same(identity(parts[new]),binding["selected_archive_members"][old],"Source-frozen member identity")
    for name in ("before.words","gradient_recursive.words"):
        old="science/train/parameters/"+name
        same(identity(raw_inputs[name]),mf["files"][old],"Full original parameter/gradient linkage")
        same(identity(raw_inputs[name]),binding["selected_archive_members"][old],"Fixed original words")
    for key,name in (("terminal","AUDIT_TERMINAL.json"),("byte_gate","AUDIT_BYTE_GATE.json"),
                     ("parameter_audit","PARAMETER_AUDIT.json")):
        same(identity(parts["original/"+name]),binding["independent_reader"][key],"Prior independent evidence")
    terminal=parse(parts["original/AUDIT_TERMINAL.json"]);gate=parse(parts["original/AUDIT_BYTE_GATE.json"])
    prior=parse(parts["original/PARAMETER_AUDIT.json"])
    need(terminal["passed"] is True and terminal["error_count"]==0
         and terminal["model_or_gradient_replayed"] is False,"Prior completed saved-only numerical audit")
    need(gate["passed"] is True and gate["source_manifest_sha256"]==OLD_READER_SHA
         and gate["terminal"]==identity(parts["original/AUDIT_TERMINAL.json"]),"Prior original byte gate")
    need(prior["active_blocks"]==18 and prior["full_blocks"]==22
         and prior["coordinates_per_gradient"]==825228 and prior["update_words_recomputed"] is True
         and prior["gradients_recomputed"] is False,"Inherited prior gradient provenance, not a new VJP")
    mb=MemoryBundle({n:raw_inputs[n] for n in ("before.words","gradient_recursive.words")}|
                    {n:parts[n] for n in ("before.layout.json","gradient_recursive.layout.json")})
    before,_,bi=read_arrays(mb,"before",FULL);gradient,_,gi=read_arrays(mb,"gradient_recursive",ACTIVE)
    need(bi["words_bytes"]==3309076 and gi["words_bytes"]==3301204
         and sum(math.prod(s) for _,s,_ in ACTIVE)==825228,"All22 before and18 gradient blocks")
    need(prior["before"]["words_sha256"]==bi["words_sha256"]
         and prior["gradient_recursive"]["words_sha256"]==gi["words_sha256"],"Prior audit exact words")
    proposal=parse(parts["original/PROPOSAL.json"])
    need(type(proposal["global_gradient_l2"]) is float and math.isfinite(proposal["global_gradient_l2"])
         and 0<=proposal["global_gradient_l2"]<1 and proposal["step"]==.125
         and proposal["step_f64_le"]==struct.pack("<d",.125).hex()
         and proposal["step_rule"]=="(1/8)/max(1,global_grad_l2)" and proposal["updates"]==1,
         "Fixed original recorded step/norm, no new norm or direction")
    same(proposal["arithmetic"],"Separate eager F64 gradient multiplication, addition, box clamp, cast to original dtype",
         "Original arithmetic contract")
    bundle=parts["stateful_train_inputs.private.zip"]
    same(identity(bundle),{"bytes":580684,"sha256":INPUT_SHA},"Original train-only prepared ZIP")
    # Read the fixed manifest first; every member is then hashed before target decoding.
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        manifest_raw=z.read("INPUT_MANIFEST.json")
    same(identity(manifest_raw),{"bytes":27439,"sha256":INPUT_MANIFEST_SHA},"Fixed prepared-input manifest")
    m=parse(manifest_raw)
    members=zip_members(bundle,m["files"]|{"INPUT_MANIFEST.json":identity(manifest_raw)},37,262144,575860)
    need(sum(map(len,members.values()))==575860,"Complete original prepared input extent")
    fixed={"embeddings.f32le","masks.f32le","original/head8.layout.json","original/BANK_MANIFEST.json","INPUT_MANIFEST.json"}
    fixed|={"targets/context_%02d/%s.%s"%(c,MODES[k],("utf8","png","wav","avi")[k])
            for c in CONTEXTS for k in range(4)}
    same(set(members),fixed,"Only exact original eight training contexts")
    for k,v in (("schema","stateful-fixed-head8-train-inputs-v1"),("contexts",list(CONTEXTS)),
                ("modalities",list(MODES)),("encoder_rerun",False),("storage_dtype","F32LE"),
                ("embeddings_shape",[8,4,768]),("masks_shape",[8,4])):
        same(m[k],v,"Prepared metadata "+k)
    bank_raw=members["original/BANK_MANIFEST.json"]
    need(sha(bank_raw)==BANK_SHA and m["bank_manifest_sha256"]==BANK_SHA,"Full fixed bank metadata identity")
    bank=parse(bank_raw)
    need(bank["schema"]=="epic16-neural-media-bank-v1" and len(bank["packets"])==16
         and tuple(i for i,p in enumerate(bank["packets"]) if p["split"]=="train")==CONTEXTS,
         "Select train split before semantic target reads")
    layout=members["original/head8.layout.json"]
    need(len(layout)==5415 and sha(layout)==LAYOUT_SHA,"Original physical signature provenance")
    lm=parse(layout);signature=lm["phase"]["signature_repr"]
    need(type(signature) is str and 0<len(signature)<=32768,"Fixed PhaseNetwork signature text")
    # The complete new before words are independently pinned above. No absent head8 words are claimed read.
    same(m["head8_layout"],identity(layout),"Original full layout")
    ew=members["embeddings.f32le"];mw=members["masks.f32le"]
    unpack(ew,"<f4",(8,4,768));same(mw,struct.pack("<32f",*([1.]*32)),"Original exact mask words")
    need(type(m["packets"]) is list and len(m["packets"])==8,"Eight source-bound input packets")
    es=[];ms=[];targets=[];decoded=[];scores=[];access=[]
    for pos,(context,row) in enumerate(zip(CONTEXTS,m["packets"])):
        packet=bank["packets"][context];e=ew[12288*pos:12288*(pos+1)];mask=mw[16*pos:16*(pos+1)]
        for k,v in (("context_index",context),("batch_position",pos),("split","train")):
            same(row[k],v,"Selected context metadata")
        same(packet["mask"],[1,1,1,1],"Original integer availability")
        ed=row["embedding"]
        same(ed["bundle_member"],"embeddings.f32le","Full embedding member")
        same(ed["offset"],pos*12288,"Exact embedding offset")
        same(ed["original_descriptor"],packet["embedding"],"Original saved E64 descriptor")
        same({k:ed[k] for k in ("bytes","sha256")},identity(e),"Full selected E64 row")
        same({k:packet["embedding"][k] for k in ("bytes","sha256")},identity(e),"Original E64 bytes")
        values=unpack(e,"<f4",(4,768))
        for mode,er in enumerate(packet["encoder_rows"]):
            need(er["modality"]==MODES[mode] and er["unit_f32_sha256"]==sha(e[3072*mode:3072*(mode+1)])
                 and er["input_sha256"]==packet["inputs"][mode]["sha256"]
                 and abs(math.fsum(x*x for x in values[768*mode:768*(mode+1)])-1)<=1e-4,
                 "Inherited E64 unit-row/source contract")
        same(row["mask"],{"bundle_member":"masks.f32le","offset":16*pos,
             "from_original_integer_metadata":True,"words_hex":mask.hex()},"Exact mask provenance")
        need(len(row["targets"])==4,"All four original target descriptors")
        tr=[];ds=[]
        for mode,td in enumerate(row["targets"]):
            name="targets/context_%02d/%s.%s"%(context,MODES[mode],("utf8","png","wav","avi")[mode])
            raw=members[name]
            for k,v in (("mode",mode),("modality",MODES[mode]),("bundle_member",name),("decoded_valid",True)):
                same(td[k],v,"Original target metadata")
            same(td["original_descriptor"],packet["targets"][mode],"Original target provenance")
            same({k:td[k] for k in ("bytes","sha256")},identity(raw),"Full original target bytes")
            same({k:packet["targets"][mode][k] for k in ("bytes","sha256")},identity(raw),"Bank target bytes")
            d=codec.decode(mode,raw);need(d[0] is True and d[2]=="ok","Independent full target decode")
            same(td["decoded_length"],len(d[1]),"Decoded target extent")
            words=struct.pack("<16000h",*d[1]) if mode==2 else bytes(d[1])
            same(td["decoded_words"],{"dtype":"i16le" if mode==2 else "u8",**identity(words)},"Every target word")
            tr.append(raw);ds.append(d);access.append({"context":context,"mode":mode,"member":name,**identity(raw)})
        s=parse(parts["baseline/context_%02d/SCORES.json"%context])
        same(s["targets"],[{"mode":MODES[k],**identity(v)} for k,v in enumerate(tr)],"Baseline target identity")
        es.append(e);ms.append(mask);targets.append(tuple(tr));decoded.append(tuple(ds));scores.append(s)
    same(parse(parts["original/ENVIRONMENT_BEFORE.json"]),cfg["original_environment"],"Original environment")
    return Inputs(before,gradient,bi,gi,tuple(es),tuple(ms),tuple(targets),tuple(decoded),signature,
        tuple(scores),proposal,parts,{"schema":"backtrack-compact-input-audit-v1",
        "inputs":{n:identity(b) for n,b in raw_inputs.items()},"metadata_members":18,"train_members":37,
        "all_compact_members_hashed_before_target_decode":True,"contexts":list(CONTEXTS),
        "target_decodes":32,"target_accesses":access,"evaluation_payload_reads":0,
        "baseline_codec_quality_inherited_from_fixed_prior_audit":True,
        "baseline_payloads_decoded_again":False,"prior_reader_manifest_sha256":OLD_READER_SHA,
        "before":bi,"recursive_gradient":gi,"new_gradient_or_norm_computation":False,
        "full295_bank_revalidated":False,"original_head8_words_read":False})
