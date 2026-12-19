#!/usr/bin/env python3
"""Saved-byte/JSON analysis only; no model, decoder or candidate import."""
import hashlib
import json
import re
import sys
import zipfile
from fractions import Fraction
from pathlib import Path

MIB=1<<20
MANIFEST_SHA="d8e8b1dd5d9bc8dbfbba41c18b88121f588caae3944373a894698adef7f07119"
MANIFEST_GIT="b57848e82d427da5f642134bfef605a5375c57fe"
VERIFICATION_SHA="8876f449035d623ee17cbbd35b25f7d2e311761f2939c4dfbeb1eca6a063d4a9"
BASE_SHA="d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348"
ARMS=("joint_gated","joint_ungated","static_gated","factorized_gated")
MODES=("text","image","audio","video")
CHECKS=[]
def need(ok,label):
    CHECKS.append({"check":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError("duplicate JSON key")
        out[k]=v
    return out
def parsed(raw):
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def git(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def q(pair):
    need(isinstance(pair,list) and len(pair)==2 and all(isinstance(v,str) for v in pair) and int(pair[1])>0,"rational pair")
    return Fraction(int(pair[0]),int(pair[1]))
def shown(value):
    return {"exact":str(value),"approximate":float(value)}
def identity(raw):
    return {"bytes":len(raw),"sha256":sha(raw),"git_blob":git(raw)}
def pack(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def canonical():
    out=[(["STOP"],[0,1,2,3],0)]
    for a in range(4):
        for sigma in (-1,1):
            j=2*a+int(sigma==1);first=4+9*j;ids=[0,1,2,3];ids[a]=first
            out.append(([a,sigma,"STOP"],ids,1))
            for b in range(4):
                for tau in (-1,1):
                    end=list(ids);end[b]=first+1+2*b+int(tau==1)
                    out.append(([a,sigma,b,tau],end,2))
    return out
CANONICAL=canonical()

def receive(path,expected_sha):
    need(re.fullmatch("[0-9a-f]{64}",expected_sha) is not None,"external archive SHA required")
    before=path.stat();need(0<before.st_size<=64*MIB,"archive size bound")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(MIB),b""): h.update(block)
    need(h.hexdigest()==expected_sha,"whole archive SHA")
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();by_name={i.filename:i for i in infos}
        need(len(infos)==len(by_name)==268,"268 unique ZIP members")
        need(all(not (i.flag_bits&1) and i.compress_type==zipfile.ZIP_DEFLATED for i in infos),"ZIP metadata")
        def read(name,cap):
            info=by_name[name];need(0<=info.file_size<=cap,"member size "+name)
            with z.open(info) as f:
                raw=f.read(cap+1);need(len(raw)==info.file_size and f.read(1)==b"","member exact EOF "+name)
            return raw
        index_raw=read("INDEX.json",2*MIB);index=parsed(index_raw)
        need(index["schema"]=="hepta.margin-originals-490.xor-index.v1","index schema")
        need(index["base_sha256"]==BASE_SHA and index["base_bytes"]==3308492,"base identity")
        entries,objects=index["entries"],index["objects"]
        need(len(entries)==490 and len(objects)==265,"index counts")
        need(sum(o["bytes"] for o in objects.values())==40422706 and sum(o["kind"]=="xor-initial-v1" for o in objects.values())==8,"unique bytes and eight XOR objects")
        need(len(index["runs"])==1 and index["runs"][0]["run"]=="margin_v1","one fixed margin run")
        expected={o["member"] for o in objects.values()}|{"INDEX.json","packer.original.py","RESTORE.txt"}
        need(set(by_name)==expected,"exact member namespace")
        source=read("packer.original.py",65536)
        need(git(source)=="2b0dab51467d9e874eb80522176e31784bb4bc22","reviewed data packer source")
        read("RESTORE.txt",65536)
        baseobj=objects[BASE_SHA+":3308492"];base=read(baseobj["member"],4*MIB)
        need(len(base)==3308492 and sha(base)==BASE_SHA and baseobj["kind"]=="raw","full base bytes")
        restored={}
        for key,o in objects.items():
            raw=read(o["member"],4*MIB)
            need(len(raw)==o["encoded_bytes"] and sha(raw)==o["encoded_sha256"],"stored object "+key)
            need(o["kind"] in ("raw","xor-initial-v1"),"representation kind")
            if o["kind"]=="xor-initial-v1":
                need(len(raw)==len(base) and o["base_sha256"]==BASE_SHA,"XOR base binding")
                raw=(int.from_bytes(raw,"little")^int.from_bytes(base,"little")).to_bytes(len(base),"little")
            need(len(raw)==o["bytes"] and sha(raw)==o["sha256"] and key==o["sha256"]+":"+str(o["bytes"]),"restored object "+key)
            restored[key]=raw
        payloads={}
        for e in entries:
            need(e["run"]=="margin_v1" and e["path"] not in payloads,"one entry per path")
            need(not e["path"].startswith("/") and all(c not in ("",".","..") for c in e["path"].split("/")),"relative path")
            raw=restored[e["object_key"]]
            need(len(raw)==e["bytes"] and sha(raw)==e["sha256"] and e["representation"]==objects[e["object_key"]]["kind"],"entry identity "+e["path"])
            payloads[e["path"]]=raw
        mr=payloads["ARTIFACT_MANIFEST.json"]
        need(len(mr)==73189 and sha(mr)==MANIFEST_SHA and git(mr)==MANIFEST_GIT,"actual parent manifest")
        manifest=parsed(mr);files=manifest["files"]
        need(manifest["schema"]=="hepta.neural-media.root-margin.parent-artifacts.v1" and len(files)==489,"actual manifest shape")
        need(set(payloads)==set(files)|{"ARTIFACT_MANIFEST.json"},"all 490 original paths")
        for name,pin in files.items(): need(len(payloads[name])==pin["bytes"] and sha(payloads[name])==pin["sha256"],"original tuple "+name)
        need(sum(map(len,payloads.values()))==76191937,"all original bytes")
    after=path.stat()
    fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
    need(all(getattr(before,k)==getattr(after,k) for k in fields),"local archive stable during read")
    return payloads,identity(index_raw)

def tree(raw,video_id):
    t=parsed(raw)
    need(t["schema"]=="neural-media-actual-tree-completion-v1" and t["video_id"]==video_id,"saved tree context/schema")
    need(t["requested_modalities"]==[True]*4 and t["all_canonical_paths_constructed"] is True,"fixed four-modal tree")
    need(len(t["payloads"])==76 and len(t["leaves"])==73 and len(t["policy_nodes"])==9,"tree shape")
    need(t["integer_total"]==1024 and sum(l["count"] for l in t["leaves"])==1024,"count total")
    for i,(l,(path,ids,depth)) in enumerate(zip(t["leaves"],CANONICAL)):
        need(l["path"]==path and l["payload_ids"]==ids and l["depth"]==depth,"canonical path/payload indices "+str(i))
        need(type(l["count"]) is int and l["count"]>=0,"nonnegative retained count")
        for mode,pid in enumerate(ids):
            p=t["payloads"][pid]
            need(p["mode"]==MODES[mode] and 0<=q(p["quality"])<=1,"recorded modality quality")
    need(t["failure_probability_count"]==sum(l["count"] for l in t["leaves"] if not l["structural_complete"]),"failure count retained")
    return t
def means(t):
    return [sum(q(t["payloads"][l["payload_ids"][m]]["quality"]) for l in t["leaves"])/73 for m in range(4)]
def batch(payloads,arm,stage,ids):
    names=["calculation/"+arm+"/"+stage+"/tree_%02d.json"%i for i in range(8)]
    return [tree(payloads[n],vid) for n,vid in zip(names,ids)]
def batch_mean(trees):
    return [sum(means(t)[m] for t in trees)/8 for m in range(4)]
def observed_text(t,leaf):
    path=leaf["path"];pid=leaf["payload_ids"][0];p=t["payloads"][pid]
    if len(path)==1:
        stage,sigma,node_index="root_sigma0",0,0;prefix=None
    else:
        a,s=path[:2];j=2*a+int(s==1);first_id=4+9*j;first=t["payloads"][first_id]
        prefix={"action":a,"innovation":s,"payload_id":first_id,"sha256":first["sha256"],"bytes":first["bytes"],"feedback_f64_hex":first["feedback_f64_hex"],"state_after_f32_hex":t["policy_nodes"][j+1]["state_f32_hex"]}
        if len(path)==4 and path[2]==0: stage,sigma,node_index="second_refinement",path[3],j+1
        elif a==0: stage,sigma,node_index="root_innovation",s,0
        else: stage,sigma,node_index="root_sigma0",0,0
    return {"payload_id":pid,"bytes":p["bytes"],"sha256":p["sha256"],"head_f32_sha256":p["head_f32_sha256"],"quality":shown(q(p["quality"])),"structural_complete":p["structural_complete"],"last_text_stage":stage,"last_text_innovation":sigma,"emission_public_state_f32_hex":t["policy_nodes"][node_index]["state_f32_hex"],"first_refinement":prefix}

def evaluate_split(payloads,v):
    result=[]
    for c in v["comparisons"]:
        arm=c["arm"];ids=c["held_out_participants"]
        need(len(ids)==8 and ids.count("P07_18")==1,"fixed heldout split")
        old=batch(payloads,arm,"eval_initial",ids);new=batch(payloads,arm,"eval_final",ids)
        om,nm=batch_mean(old),batch_mean(new)
        need(om==list(map(q,c["evaluation_content_before"]["quality_means"])),"eval initial summary binding "+arm)
        need(nm==list(map(q,c["evaluation_content_after"]["quality_means"])),"eval final summary binding "+arm)
        rows=[]
        for vid,a,b in zip(ids,old,new):
            need(a["targets_sha256"]==b["targets_sha256"],"same per-context eval targets")
            am,bm=means(a),means(b)
            rows.append({"video_id":vid,"exact_duplicate_caption":vid=="P07_18","before":list(map(shown,am)),"after":list(map(shown,bm)),"gain":[shown(y-x) for x,y in zip(am,bm)],"incomplete_before":sum(not l["structural_complete"] for l in a["leaves"]),"incomplete_after":sum(not l["structural_complete"] for l in b["leaves"])})
        subsets={}
        for label,selected in (("duplicate_caption", [i for i,x in enumerate(ids) if x=="P07_18"]),("other_seven",[i for i,x in enumerate(ids) if x!="P07_18"])):
            am=[sum(means(old[i])[m] for i in selected)/len(selected) for m in range(4)]
            bm=[sum(means(new[i])[m] for i in selected)/len(selected) for m in range(4)]
            subsets[label]={"contexts":len(selected),"before":list(map(shown,am)),"after":list(map(shown,bm)),"gain":[shown(y-x) for x,y in zip(am,bm)]}
        result.append({"arm":arm,"per_context":rows,"subsets":subsets,"whole_after":list(map(shown,nm))})
    return result

def compare_train(payloads,v):
    results=[]
    for arm in ("joint_gated","static_gated","factorized_gated"):
        r1=next(r for r in v["rounds"] if r["arm"]==arm and r["round"]==1)
        r2=next(r for r in v["rounds"] if r["arm"]==arm and r["round"]==2)
        need(r1["committed"] is True and r2["old_checkpoint_sha256"]==r1["proposed_checkpoint_sha256"],"round01 is round02 baseline "+arm)
        ids=r2["content_gate"]["context_ids"]
        old=batch(payloads,arm,"round_01/actual",ids);new=batch(payloads,arm,"round_02/actual",ids)
        om,nm=batch_mean(old),batch_mean(new)
        need(om==list(map(q,r2["content_gate"]["quality_before"])) and nm==list(map(q,r2["content_gate"]["quality_after"])),"round02 exact content binding "+arm)
        totals={"saved_text_slots":0,"same_sha_size":0,"changed_sha_size_equal_quality":0,"quality_increased":0,"quality_decreased":0}
        details=[];groups={};per_context=[]
        for vid,a,b in zip(ids,old,new):
            need(a["targets_sha256"]==b["targets_sha256"],"same train target "+vid)
            slots=[i for i,p in enumerate(a["payloads"]) if p["mode"]=="text"]
            need(len(slots)==19 and slots==[i for i,p in enumerate(b["payloads"]) if p["mode"]=="text"],"19 fixed text emission slots")
            slot_rows=[]
            for i in slots:
                x,y=a["payloads"][i],b["payloads"][i];same=(x["sha256"],x["bytes"])==(y["sha256"],y["bytes"]);dx=q(y["quality"])-q(x["quality"])
                totals["saved_text_slots"]+=1;totals["same_sha_size"]+=int(same)
                totals["changed_sha_size_equal_quality"]+=int(not same and dx==0)
                totals["quality_increased"]+=int(dx>0);totals["quality_decreased"]+=int(dx<0)
                need(not same or dx==0,"same text identity and target imply same recorded quality")
                if not same or dx:
                    slot_rows.append({"payload_id":i,"old_sha256":x["sha256"],"new_sha256":y["sha256"],"old_bytes":x["bytes"],"new_bytes":y["bytes"],"quality_delta":shown(dx)})
            context_delta=Fraction(0)
            for i,(x,y) in enumerate(zip(a["leaves"],b["leaves"])):
                ox,ny=observed_text(a,x),observed_text(b,y)
                before=q(a["payloads"][x["payload_ids"][0]]["quality"]);after=q(b["payloads"][y["payload_ids"][0]]["quality"]);gain=after-before;context_delta+=gain
                same=(ox["sha256"],ox["bytes"])==(ny["sha256"],ny["bytes"])
                path=x["path"];prefix=ny["first_refinement"]
                key=(ny["last_text_stage"],ny["last_text_innovation"],None if prefix is None else prefix["action"],None if prefix is None else prefix["innovation"])
                g=groups.setdefault(key,{"paths":0,"negative":0,"zero":0,"positive":0,"changed_sha_size":0,"sum_delta":Fraction(0)})
                g["paths"]+=1;g["negative"]+=int(gain<0);g["positive"]+=int(gain>0);g["zero"]+=int(gain==0);g["changed_sha_size"]+=int(not same);g["sum_delta"]+=gain
                if gain or not same:
                    op,np=ox["first_refinement"],ny["first_refinement"]
                    details.append({"video_id":vid,"canonical_index":i,"path":path,"old":ox,"new":ny,"text_quality_delta":shown(gain),"contribution_to_584_mu":shown(gain/584),"old_policy_count":x["count"],"new_policy_count":y["count"],"leaf_joint_quality_before":x["quality"],"leaf_joint_quality_after":y["quality"],"leaf_reward_before":x["reward"],"leaf_reward_after":y["reward"],"first_feedback_hex_changed":None if op is None else op["feedback_f64_hex"]!=np["feedback_f64_hex"],"first_state_hex_changed":None if op is None else op["state_after_f32_hex"]!=np["state_after_f32_hex"],"emission_public_state_hex_changed":ox["emission_public_state_f32_hex"]!=ny["emission_public_state_f32_hex"]})
            per_context.append({"video_id":vid,"text_mu_before":shown(means(a)[0]),"text_mu_after":shown(means(b)[0]),"text_mu_delta":shown(context_delta/73),"changed_text_emission_slots":slot_rows})
        group_rows=[]
        for key,g in sorted(groups.items(),key=lambda kv:str(kv[0])):
            gain=g.pop("sum_delta")
            group_rows.append({"last_text_stage":key[0],"last_text_innovation":key[1],"first_action":key[2],"first_innovation":key[3],**g,"sum_text_quality_delta":shown(gain),"contribution_to_584_mu":shown(gain/584)})
        need(sum(Fraction(r["contribution_to_584_mu"]["exact"]) for r in group_rows)==nm[0]-om[0],"all path groups exact total "+arm)
        results.append({"arm":arm,"round01_to_round02_text_mu_delta":shown(nm[0]-om[0]),"emission_identity_counts":totals,"all_152_text_slots_same_sha_size":totals["same_sha_size"]==152,"per_context":per_context,"path_groups":group_rows,"changed_paths":details,"causality_scope":"recorded path and state/feedback association only; candidate weights also change; no intervention replay"})
    return results

def main():
    need(len(sys.argv)==4,"usage: archive.zip expected_sha256 new_local_output_dir")
    path=Path(sys.argv[1]);out=Path(sys.argv[3]);need(not out.exists(),"new analysis output directory")
    payloads,index_identity=receive(path,sys.argv[2])
    raw=payloads["calculation/verification.json"];need(sha(raw)==VERIFICATION_SHA,"actual verification")
    v=parsed(raw);need(v["completed"] is True,"completed scientific report")
    strata=evaluate_split(payloads,v);changes=compare_train(payloads,v)
    result={"schema":"saved-margin-context-path-stratification-v1","archive_sha256":sys.argv[2],"index_identity":index_identity,"original_manifest_sha256":MANIFEST_SHA,"full_original_paths_verified":490,"original_bytes":76191937,"heldout_contexts":strata,"training_round01_to_02":changes,"observations_not_regenerated":True,"quality_source":"saved payload.quality rational fields; no decoder or score recomputation","text_same_scope":"SHA256/size identities only where raw counterfactual payload absent","model_execution":False,"candidate_import":False,"H_calls":0,"independent_interval_recomputation":False}
    out.mkdir(parents=True,exist_ok=False)
    (out/"STRATIFIED_RESULTS.json").write_bytes(pack(result))
    (out/"DATA_CHECKS.json").write_bytes(pack(CHECKS))
    print(json.dumps({"checks":len(CHECKS),"all_passed":all(x["passed"] for x in CHECKS),"result":identity((out/"STRATIFIED_RESULTS.json").read_bytes()),"full_original_paths_verified":490},sort_keys=True))
if __name__=="__main__":
    main()
