"""J1 zero-argv private carrier; all scientific code and real cache are pinned.
The caller performs no installs, network access, encoder calls or ref mutations.
"""
import array
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import resource
import stat
import struct
import sys
import tarfile
import time
import traceback
import types
import zlib

WALL0=time.monotonic()
MAX_INPUT=8*1024*1024
MAX_OUTPUT=7*1024*1024
BANK_ARCHIVE=(1197506,"dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52")
BANK_MANIFEST=(61803,"909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c")
ENCODER_RESULT=(51958,"66d6c7023862f056758b1f1eabff7d594eabad79cf20dc8cb7515cc80e5e5346")
ORIGIN=(3308492,"677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8")
COMMON=(3308492,"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2")
SOURCES={
 "neural_media_codecs.py":(11489,"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"),
 "neural_media_model.py":(42699,"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"),
 "actual_ndu_assessment.py":(21617,"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d"),
 "joint_core.py":(34123,"99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b")}
SCHEMA="hepta.j1.private-run.v1"
SCIENCE_AUDIT=[]
STAGED_CANDIDATE={}
PROGRESS={"phase":"SETUP","science_completed":False,"encoder_calls":0,"encoder_VJP_calls":0,
          "completed_contexts":0,"completed_audit_records":0}

def need(ok,why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"duplicate JSON key");out[k]=v
    return out

def parse(raw):
    return json.loads(raw,object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def check(publish=False):
    need(time.process_time()<=(38 if publish else 33) and
         time.monotonic()-WALL0<=(48 if publish else 43),"private bounded science/publication")

def token(st):
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns

class Runtime:
    def __init__(self):
        root=os.environ.get("HEPTA_PRIVATE_INPUT_ROOT","")
        att=os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION","")
        need(os.path.isabs(root) and os.path.realpath(root)==root and os.path.isdir(root),"existing private input root")
        need(os.path.isabs(att) and os.path.basename(att)=="hepta-input-attestation.json"
             and os.path.realpath(att)==att,"existing protocol attestation")
        st=os.stat(att,follow_symlinks=False)
        need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid(),"owner protocol attestation")
        self.root=root;self.work=os.path.dirname(att);self.inputs={};self.outputs=[];self.output_bytes=0
    def whole(self,path,cap,publish=False):
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            st=os.fstat(fd)
            need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and
                 stat.S_IMODE(st.st_mode)==0o600 and st.st_nlink==1 and 0<=st.st_size<=cap,
                 "bounded regular owner0600 single-link file")
            parts=[];size=0
            while True:
                check(publish);part=os.read(fd,65536)
                if not part:break
                size+=len(part);need(size<=st.st_size,"bounded whole read")
                parts.append(part)
            after=os.fstat(fd)
            need(size==st.st_size and token(st)==token(after)==token(os.lstat(path)),"stable whole original")
            return b"".join(parts)
        finally:
            os.close(fd)
    def read(self,name,identity=None,cap=4*1024*1024):
        need(re.fullmatch(r"[A-Za-z0-9_.-]+",name) is not None,"flat private filename")
        raw=self.whole(os.path.join(self.root,name),cap)
        if identity is not None:
            need(len(raw)==identity[0] and sha(raw)==identity[1],"whole fixed input identity")
        old=self.inputs.setdefault(name,raw);need(old==raw,"same received input bytes")
        need(len(self.inputs)<=16 and sum(map(len,self.inputs.values()))<=MAX_INPUT,"actual aggregate input cap")
        return raw
    def unchanged(self):
        for name,raw in self.inputs.items():
            check(True)
            need(self.whole(os.path.join(self.root,name),len(raw),True)==raw,"whole source/input postimage")
    def write(self,name,raw,cap):
        check(True)
        need(re.fullmatch(r"[A-Za-z0-9_.-]+",name) is not None and name not in
             ("hepta-input-attestation.json","hepta-process-resources.json"),"new science artifact only")
        need(type(raw) is bytes and len(raw)<=cap and self.output_bytes+len(raw)<=MAX_OUTPUT,"science output cap")
        path=os.path.join(self.work,name)
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            view=memoryview(raw)
            while view:
                check(True);n=os.write(fd,view);need(n>0,"complete write");view=view[n:]
            os.fsync(fd);check(True)
        finally:
            os.close(fd)
        need(self.whole(path,len(raw),True)==raw,"entire published artifact readback")
        item={"name":name,"bytes":len(raw),"sha256":sha(raw),"whole_readback":True}
        self.outputs.append(item);self.output_bytes+=len(raw)
        return item

def gunzip(raw,cap):
    d=zlib.decompressobj(16+zlib.MAX_WBITS);body=d.decompress(raw,cap+1)
    need(len(body)<=cap and d.eof and not d.unused_data and not d.unconsumed_tail,
         "one bounded whole gzip stream")
    return body

def load_sources(rt,request):
    for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS",
                "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
        os.environ[key]="1"
    os.environ["PYTHONDONTWRITEBYTECODE"]="1";sys.dont_write_bytecode=True
    need(len(os.sched_getaffinity(0))==1,"one actual affinity CPU")
    bodies={name:rt.read(name,pin) for name,pin in SOURCES.items()}
    import torch
    need(request["runtime"]["python"]==sys.version.split()[0] and
         request["runtime"]["torch"]==torch.__version__ and
         request["runtime"]["device"]=="cpu","preregistered actual Python/Torch CPU backend")
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.manual_seed(0);torch.use_deterministic_algorithms(True)
    modules={}
    for name,body in bodies.items():
        key=name[:-3];need(key not in sys.modules,"no preexisting science module")
        module=types.ModuleType(key);module.__file__=os.path.join(rt.root,name)
        sys.modules[key]=module
        exec(compile(body,module.__file__,"exec"),module.__dict__);modules[key]=module
    return torch,modules

def load_bank(rt,torch,codec,core,split):
    raw=rt.read("BANK_ORIGINALS.tar.gz",BANK_ARCHIVE)
    body=gunzip(raw,3*1024*1024);files={}
    with tarfile.open(fileobj=io.BytesIO(body),mode="r:") as archive:
        for item in archive:
            check()
            need(item.isfile() and item.size<=65536 and len(files)<145 and
                 item.name not in files and not item.name.startswith("/") and
                 all(v not in ("",".","..") for v in item.name.split("/")),"ordinary archive file")
            stream=archive.extractfile(item);need(stream is not None,"literal file body")
            data=stream.read(item.size+1);need(len(data)==item.size,"whole archive body")
            files[item.name]=data
    need(len(files)==145 and sum(map(len,files.values()))==1789527,"complete original inventory")
    manifest=files["BANK_MANIFEST.json"]
    need((len(manifest),sha(manifest))==BANK_MANIFEST,"fixed actual bank manifest")
    bank=parse(manifest);receipt=parse(rt.read("ENCODER_ACTUAL.json",ENCODER_RESULT))
    need(bank["schema"]=="epic16-neural-media-bank-v1" and
         bank["actual_forward_count"]==64 and bank["first12_synthetic_rows_used"]==0 and
         bank["model_parameters_changed"] is False and len(bank["packets"])==16,"real cache scope")
    need(receipt["complete"] is True and receipt["exit_code"]==0 and
         receipt["completed_forwards"]==receipt["forward_attempts"]==64 and
         receipt["completed_packets"]==16 and receipt["source_unchanged"] is True and
         receipt["inputs_unchanged"] is True and receipt["assets_before"]==receipt["assets_after"],
         "whole successful original encoder record")
    need(receipt["actual_tower_calls"]=={"audio":16,"language":64,"vision":32} and
         receipt["model_revision"]==bank["model_revision"]=="f9972ac22e696a105c482202646979e33e4b5a1e" and
         receipt["bank_manifest"]=={"name":"BANK_MANIFEST.json","bytes":BANK_MANIFEST[0],"sha256":BANK_MANIFEST[1]},
         "native multimodal towers and selected cache")
    need(receipt["source_manifest_sha256"]==bank["source_manifest_sha256"]==
         "5801486f0a43fc245ce9667ff7bb04eba383a4e953e2df38dea0f0ef1cd887b5" and
         receipt["runtime_lock_sha256"]==bank["runtime_lock_sha256"]==
         "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623",
         "actual executed encode07ba/source manifest eb64 and original runtime")
    need(receipt["assets_before"]["model.safetensors"]==
         {"bytes":1488915288,"sha256":"197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79"},
         "whole actual foundation weights identity")
    ids=core.EVAL_IDS+core.TRAIN_IDS;expected={"BANK_MANIFEST.json"};packets=[]
    need(len({x["participant_id"] for x in bank["packets"]})==16,"sixteen participant groups")
    for i,p in enumerate(bank["packets"]):
        need(p["video_id"]==ids[i] and p["participant_id"]==ids[i].split("_")[0] and
             p["split"]==("eval" if i<8 else "train") and p["mask"]==[1,1,1,1],"fixed sixteen records")
        def get(item):
            need(set(item)=={"name","bytes","sha256"} and item["name"] in files,"complete original pin")
            data=files[item["name"]]
            need(len(data)==item["bytes"] and sha(data)==item["sha256"],"whole cached original")
            expected.add(item["name"]);return data
        inputs=[get(x) for x in p["inputs"]];targets=[get(x) for x in p["targets"]]
        vectors=get(p["embedding"])
        need(len(inputs)==len(targets)==4 and len(vectors)==12288,"four modalities/unit vectors")
        need(len(p["encoder_rows"])==4,"four whole actual forward rows")
        for m,row in enumerate(p["encoder_rows"]):
            block=vectors[3072*m:3072*(m+1)]
            need(row["modality"]==core.MODES[m] and row["input_sha256"]==p["inputs"][m]["sha256"]
                 and row["unit_f32_sha256"]==sha(block) and
                 row["forward_record"]==receipt["forward_records"][4*i+m],
                 "exact input to actual-forward to unit-vector linkage")
        values=struct.unpack("<3072f",vectors)
        need(all(math.isfinite(v) for v in values) and
             all(abs(sum(v*v for v in values[768*m:768*(m+1)])-1)<=1e-4 for m in range(4)),
             "finite actual four unit vectors")
        if p["split"]!=split:
            continue
        decoded_in=[codec.decode(m,inputs[m]) for m in range(4)]
        decoded_target=[codec.decode(m,targets[m]) for m in range(4)]
        need(all(codec.output_complete(m,decoded_in[m]) and codec.output_complete(m,decoded_target[m])
                 for m in range(4)),"whole complete natural input and target codecs")
        text=targets[0].decode("utf-8")
        damaged="".join(ch if ch.isspace() or j%2==0 else "_" for j,ch in enumerate(text)).encode("utf-8")
        need(inputs[0]==damaged,"original deterministic text corruption")
        for m in (1,2,3):
            target=decoded_target[m][1];actual=decoded_in[m][1]
            if m==1:
                desired=tuple(128 if 8<=(j//3)//32<24 and 8<=(j//3)%32<24 else v
                              for j,v in enumerate(target))
            elif m==2:
                desired=tuple(0 if 4000<=j<12000 else v for j,v in enumerate(target))
            else:
                desired=tuple(128 if 3072<=j<9216 else v for j,v in enumerate(target))
            need(actual==desired,"original deterministic natural media corruption")
        q=[codec.quality(m,decoded_in[m],decoded_target[m]) for m in range(4)]
        phi=core.F(codec.q32(codec.joint_quality(q)-core.fee(0)),1<<32)
        need(0<=phi<=1,"actual raw initializer in declared original NDU domain")
        packets.append({"actor":{"inputs":tuple(inputs),
                      "embedding":torch.tensor(values,dtype=torch.float32).reshape(4,768),
                      "mask":torch.ones(4,dtype=torch.float32)},
                        "targets":decoded_target,"raw_quality":[core.pair(x) for x in q]})
    need(expected==set(files) and len(packets)==8 and len(receipt["forward_records"])==64,
         "all145 original files verified and exact chosen eight contexts")
    cache={"bank_manifest_sha256":BANK_MANIFEST[1],"encoder_actual_result_sha256":ENCODER_RESULT[1],
           "actual_encoder_source_git":"07ba1c6ca18c173835879fe355edb44ce5f7bd21",
           "actual_encoder_source_manifest_git":"eb64b5551820aa2f75b2cd2e0e02f98cc16d02e2",
           "cached_historical_forward_count":64,"new_encoder_forwards":0,"new_encoder_VJP":0,
           "selected_split":split,"actual_validation_codec_decodes":64,
           "model_parameters_changed_during_original_encoder_run":False,
           "evaluation_history_unknown":True,
           "known_exact_text_overlap":"eval P07_18 and train P14_03 share damaged text, target text and text vector",
           "provider_authentication_and_source_peer_owned_by_ROOT":True}
    return packets,cache

def request_check(r):
    fields={"schema","phase","scale","price_grid","arm","step","current_sha256","baseline",
            "runtime","registration_sha256","family_id","evaluation_lock","context_index","split","prior_steps"}
    need(type(r) is dict and set(r)==fields and r["schema"]=="hepta.j1.request.v1","fixed request schema")
    need(r["price_grid"]==[["1","1"],["1","2"],["1","4"]] and r["scale"] in r["price_grid"],
         "entire fixed preference-price grid")
    need(re.fullmatch(r"[0-9a-f]{64}",r["registration_sha256"] or "") is not None and
         type(r["family_id"]) is str and 1<=len(r["family_id"])<=128,"ROOT-frozen complete family registration")
    need(re.fullmatch(r"[0-9a-f]{64}",r["current_sha256"] or "") is not None,"whole checkpoint pin")
    need(type(r["runtime"]) is dict and set(r["runtime"])=={"python","torch","device"} and
         all(type(v) is str and 1<=len(v)<=128 for v in r["runtime"].values()),"fixed runtime strings")
    phase=r["phase"]
    need(phase in ("baseline_train","step_train","evaluate_locked","cold_context"),"registered phase")
    if phase in ("baseline_train","step_train"):
        need(r["split"]=="train" and r["evaluation_lock"] is None and r["context_index"] is None,
             "no evaluation material or selection channel in training")
    else:
        lock=r["evaluation_lock"]
        need(type(lock) is dict and set(lock)=={"training_lock_sha256","selected_checkpoint_sha256",
             "all24_training_slots_closed","selection_split","fixed_price_grid"} and
             lock["all24_training_slots_closed"] is True and lock["selection_split"]=="train" and
             lock["fixed_price_grid"]==r["price_grid"] and
             lock["selected_checkpoint_sha256"]==r["current_sha256"] and
             re.fullmatch(r"[0-9a-f]{64}",lock["training_lock_sha256"] or "") is not None,
             "explicit whole-family locked selection before evaluation/cold")
    need(type(r["prior_steps"]) is list,"explicit arm history")
    if phase=="step_train":
        need(type(r["step"]) is int and 0<=r["step"]<4 and len(r["prior_steps"])==r["step"],
             "all earlier arm slots recorded")
        chain=COMMON[1]
        for i,previous in enumerate(r["prior_steps"]):
            need(set(previous)=={"arm","scale","step","input_checkpoint_sha256","next_checkpoint_sha256",
                  "actual_receipt_sha256","report_sha256","slot_closed"} and previous["slot_closed"] is True
                 and previous["arm"]==r["arm"] and previous["scale"]==r["scale"] and previous["step"]==i
                 and previous["input_checkpoint_sha256"]==chain,"same arm/price closed chronological chain")
            for k in ("next_checkpoint_sha256","actual_receipt_sha256","report_sha256"):
                need(re.fullmatch(r"[0-9a-f]{64}",previous[k] or "") is not None,"whole prior result bindings")
            chain=previous["next_checkpoint_sha256"]
        need(chain==r["current_sha256"],"current follows admitted prior arm state")
    else:
        need(r["prior_steps"]==[],"no training history consumed in another phase")
    if phase=="baseline_train":
        need(r["current_sha256"]==COMMON[1] and r["arm"] is None and r["step"] is None
             and r["baseline"] is None,"one common theta7 initializer")
    elif phase=="step_train":
        need(r["arm"] in ("mean","implicit_cubic_q8over9") and type(r["step"]) is int
             and 0<=r["step"]<4,"four proposals per independent training arm")
        if r["step"]==0:
            need(r["current_sha256"]==COMMON[1],"every independent arm starts from identical theta7")
    else:
        need(r["arm"] is None and r["step"] is None and r["split"] in ("train","eval"),"locked verification only")
        if phase=="evaluate_locked":
            need(r["split"]=="eval" and r["context_index"] is None and r["baseline"] is None,
                 "single pre-separated evaluation after lock")
        else:
            need(type(r["context_index"]) is int and 0<=r["context_index"]<8,"one full cold context")
    if phase in ("step_train","cold_context"):
        p=r["baseline"]
        need(type(p) is dict and set(p)=={"bytes","sha256","actual_receipt_sha256"} and
             type(p["bytes"]) is int and 0<p["bytes"]<=262144 and
             all(re.fullmatch(r"[0-9a-f]{64}",p[k] or "") is not None
                 for k in ("sha256","actual_receipt_sha256")),"whole actual baseline/receipt pins")

def read_baseline(rt,r):
    p=r["baseline"];raw=rt.read("J1_BASELINE.json.gz",(p["bytes"],p["sha256"]),262144)
    return parse(gunzip(raw,4*1024*1024))

def summary_assessment(a,core):
    return {"eligible":a["eligible"],"domain_failure_count":len(a["domain_failures"]),
            "all96_raw_restoration_floors_pass":a["all96_raw_restoration_floors_pass"],
            "all_control_states_distinct_at_every_node":a["all_control_states_distinct_at_every_node"],
            "fee_profile":a["fee_profile"],
            "profiles":{law:{arm:({"available":False} if not value["available"] else
                                  {"available":True,"interval":value["interval"]})
                            for arm,value in row["profiles"].items()}
                        for law,row in a["laws"].items()},
            "whole_assessment_sha256":sha(core.canonical(a))}

def science(rt,r):
    PROGRESS["phase"]="SOURCE_AND_REAL_CACHE"
    torch,modules=load_sources(rt,r)
    core=modules["joint_core"];codec=modules["neural_media_codecs"]
    model_module=modules["neural_media_model"];core.set_cost(r["scale"])
    origin=rt.read("THETA0.f32",ORIGIN)
    current=rt.read("CURRENT.f32",(COMMON[0],r["current_sha256"]))
    packets,cache=load_bank(rt,torch,codec,core,r["split"])
    ids=core.TRAIN_IDS if r["split"]=="train" else core.EVAL_IDS
    ball=core.exact_ball(current,origin,check)
    need(ball["inside"],"entire current shared original theta0 ball")
    audit=SCIENCE_AUDIT
    def proposal_sink(raw,metadata):
        STAGED_CANDIDATE.update(expected_bytes=len(raw),expected_sha256=sha(raw),proposal=metadata)
        PROGRESS["proposal_computed"]=True
        STAGED_CANDIDATE["artifact"]=rt.write("J1_CANDIDATE.f32",raw,3308492)
    def sink(video_id,tree,scored):
        audit.append(core.audit_tree(video_id,tree,scored))
        PROGRESS["completed_contexts"]+=1
        PROGRESS["completed_audit_records"]=len(audit)
    report={"schema":SCHEMA,"phase":r["phase"],"scale":r["scale"],"price_grid":r["price_grid"],
            "family_id":r["family_id"],"registration_sha256":r["registration_sha256"],
            "cache":cache,"ball_before":ball,"current_checkpoint_sha256":sha(current),
            "context_ids":list(ids),"raw_input_quality":[p["raw_quality"] for p in packets],
            "evaluation_set_scope":"pre-separated participants; historical use unknown and one exact text overlap",
            "constrained_positive_coverage_restoration":True,
            "free_STOP_global_optimum_claimed":False,"encoder_trained":False,
            "registration_and_prior_slot_authentication":"ROOT external assertion; this caller checks field structure, pin strings and arm chain values, not original prior provider receipts",
            "all24_actual_completion_independently_authenticated_by_this_caller":False}
    bundle=None;candidate=None;media=None;assessment=None;family=None
    if r["phase"] in ("baseline_train","evaluate_locked"):
        PROGRESS["phase"]="ACTUAL_COMPLETE_COHORT"
        model=model_module.from_checkpoint(current,core.layout_for(current))
        items,assessment=core.evaluate(model,packets,ids,check,sink)
        bundle=core.baseline_bundle(current,items,assessment,ids)
        report.update(status="COHORT_COMPLETE",assessment=summary_assessment(assessment,core),
                      logical_eligible=assessment["eligible"],new_gradient_calls=0,
                      native_full_media_cold_verification_pending=True)
        family=core.assess_price_family(items,ids,check)
    elif r["phase"]=="step_train":
        PROGRESS["phase"]="WHOLE_BASELINE_RECONSTRUCTION"
        prior=read_baseline(rt,r)
        need(prior["checkpoint_sha256"]==sha(current),"previous actual baseline checkpoint")
        prior,_=core.reprice_baseline(prior,r["scale"],ids,check)
        PROGRESS["phase"]="PROXY_GRADIENT_AND_ACTUAL_CANDIDATE"
        candidate,bundle,step=core.train_step(current,origin,packets,prior,r["arm"],r["step"],check,sink,proposal_sink)
        report.update(status=step["status"],step_result=step,
                      logical_eligible=step.get("candidate_eligible",False),
                      accepted_for_training_only=step["accepted"],
                      native_full_media_cold_verification_pending=True)
        if bundle is not None:
            family=core.assess_price_family(bundle["items"],ids,check)
    else:
        PROGRESS["phase"]="INDEPENDENT_COLD_FULL_MEDIA"
        prior=read_baseline(rt,r)
        need(prior["checkpoint_sha256"]==sha(current) and tuple(prior["context_ids"])==tuple(ids),
             "selected complete warm baseline binding")
        prior,_=core.reprice_baseline(prior,r["scale"],ids,check)
        index=r["context_index"];previous=prior["items"][index]
        model=model_module.from_checkpoint(current,core.layout_for(current))
        tree=core.build_tree(model,packets[index]["actor"],check,{})
        scored=core.score_tree(tree,packets[index]["targets"],ids[index],check,{})
        class_to_key={};key_to_class={};partition_match=True
        for b,c in zip(tree["branches"],previous["child_classes"]):
            key=b["public_key"]
            partition_match=partition_match and class_to_key.setdefault(c,key)==key
            partition_match=partition_match and key_to_class.setdefault(key,c)==c
        fresh=core.compact_tree(tree,scored,previous["root_class"],previous["child_classes"])
        match=partition_match and fresh==previous
        sink(ids[index],tree,scored)
        parts=[b"J1MEDIA1",struct.pack("<I",292)]
        caps=(63,3172,32044,12616)
        for j,payload in enumerate(tree["payloads"]):
            check();raw=payload["raw"];m=payload["mode"]
            need(len(raw)<=caps[m] and (m==0 or len(raw)==caps[m]),"canonical complete media dimension")
            parts.extend((struct.pack("<IBI",j,m,len(raw)),raw))
        media=b"".join(parts)
        need(len(media)<=3498975,"whole73 four-modal portfolios plus framing")
        quality=[]
        for law in core.ndu.LAW_NAMES:
            for m in range(4):
                value=sum(scored["laws"][law][i]*scored["leaves"][i]["quality"][m] for i in range(73))
                floor=scored["leaves"][0]["quality"][m]
                quality.append({"law":law,"mode":m,"expected":core.pair(value),
                                "raw_input_floor":core.pair(floor),"passed":value>=floor})
        report.update(status="COLD_CONTEXT_MATCH" if match else "COLD_CONTEXT_MISMATCH",
                      context_index=index,cold_exact_compact_match=match,public_partition_match=partition_match,
                      changed_compact_fields=[k for k in fresh if fresh[k]!=previous.get(k)],
                      context_all12_quality=quality,domain_failures=scored["domain_failures"],
                      cold_context_compact=fresh,
                      cold_controls_distinct=tree["controls_distinct_at_all_nodes"],
                      logical_eligible=match and tree["controls_distinct_at_all_nodes"] and not scored["domain_failures"] and all(x["passed"] for x in quality),
                      whole_cohort_cold_admission_owned_by_ROOT=True)
    check();PROGRESS["phase"]="WHOLE_INPUT_POSTIMAGES"
    rt.unchanged();check()
    report["science_completed"]=True
    report["method_attempt_counters"]=core.RUN_TALLIES
    report["method_attempt_counter_scope"]="increments immediately before each logical call; completed phase has exact per-tree checks"
    report["runtime"]={"python":sys.version.split()[0],"torch":torch.__version__,"device":"cpu",
                       "torch_config_sha256":sha(torch.__config__.show().encode()),
                       "actual_affinity_cpus":sorted(os.sched_getaffinity(0)),
                       "single_thread":torch.get_num_threads()==torch.get_num_interop_threads()==1}
    report["input_postimages_whole_equal"]=True
    return report,{"bundle":bundle,"candidate":None if STAGED_CANDIDATE else candidate,"media":media,
                   "audit":{"contexts":audit,"assessment":assessment,"price_family":family}}

def main():
    need(len(sys.argv)==1,"private zero-argv entry")
    rt=None;exit_code=1;report={"schema":SCHEMA,"science_completed":False}
    auxiliary=None
    try:
        rt=Runtime()
        request_raw=rt.read("J1_REQUEST.json",cap=8192)
        r=parse(request_raw);request_check(r)
        report,auxiliary=science(rt,r)
        PROGRESS["science_completed"]=True
        exit_code=0
    except Exception as error:
        report={"schema":SCHEMA,"status":"SCIENCE_INCOMPLETE","science_completed":False,
                "error_type":type(error).__name__,"error":str(error)[:2048],
                "traceback":traceback.format_exc()[-8192:],"progress":dict(PROGRESS),
                "computed_proposal_publication":STAGED_CANDIDATE,
                "encoder_calls":0,"encoder_VJP_calls":0,"model_success_claimed":False}
        module=sys.modules.get("joint_core")
        if module is not None:
            report["method_attempt_counters"]=module.RUN_TALLIES
        auxiliary={"audit":{"contexts":SCIENCE_AUDIT,"partial":True},"bundle":None,"candidate":None,"media":None}
    if rt is None:
        print(json.dumps({"schema":SCHEMA,"status":"NO_PRIVATE_WORK_DIRECTORY","exit_code":1}),flush=True)
        return 1
    try:
        check(True);PROGRESS["phase"]="BOUNDED_PUBLICATION"
        if auxiliary["candidate"] is not None:
            rt.write("J1_CANDIDATE.f32",auxiliary["candidate"],3308492)
        if auxiliary["bundle"] is not None:
            data=gzip.compress(canonical(auxiliary["bundle"]),compresslevel=6,mtime=0)
            rt.write("J1_BASELINE.json.gz",data,262144)
        if auxiliary["media"] is not None:
            rt.write("J1_MEDIA.bin",auxiliary["media"],4*1024*1024)
        data=gzip.compress(canonical(auxiliary["audit"]),compresslevel=6,mtime=0)
        rt.write("J1_AUDIT.json.gz",data,2*1024*1024)
        use=resource.getrusage(resource.RUSAGE_SELF)
        report.update(artifacts=list(rt.outputs),request_and_source_inputs=[
            {"name":name,"bytes":len(raw),"sha256":sha(raw)} for name,raw in rt.inputs.items()],
            exit_code=exit_code,actual_cpu_seconds=time.process_time(),
            actual_wall_seconds=time.monotonic()-WALL0,peak_process_rss_bytes=use.ru_maxrss*1024,
            resource_scope="whole Linux process high-water RSS; no exclusive-memory claim",
            protocol_attestation_and_resources_untouched=True,
            all_listed_artifacts_whole_readback=True,
            logical_status_requires_separate_admission=True)
        result=rt.write("J1_RESULT.json",canonical(report),1024*1024)
        check(True)
        print(json.dumps({"schema":SCHEMA,"exit_code":exit_code,
                          "science_completed":report["science_completed"],"status":report["status"],
                          "result":result,"artifacts":rt.outputs,"all_whole_readback":True},
                         sort_keys=True),flush=True)
        check(True)
    except Exception as error:
        print(json.dumps({"schema":SCHEMA,"status":"PUBLICATION_INCOMPLETE","exit_code":2,
                          "error_type":type(error).__name__,"error":str(error)[:1024],
                          "already_whole_readback":rt.outputs},sort_keys=True),flush=True)
        return 2
    return exit_code

if __name__=="__main__":
    raise SystemExit(main())
