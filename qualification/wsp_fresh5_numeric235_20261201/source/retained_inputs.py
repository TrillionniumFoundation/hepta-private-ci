"""Authenticate existing envelopes and old words; never generate a reference."""
import io
import numpy as np
import data_contract as dc
import cohort_contract as C
from qualification_io import archive,checked,encoded,find_original,gunzip_json,manifest_archive,parsed,pin

def leaf(container,expected,label,locations):
    raw,names=find_original(container,expected)
    locations[label]=dict(pin=expected,original_member_aliases=names)
    return raw

def bytes_only(raw,p,work):
    outer=archive(checked(raw["fixed48_package"],p["whole_inputs"]["fixed48_package"]),count=97)
    cohort=manifest_archive(checked(raw["four_head_cohort"],p["whole_inputs"]["four_head_cohort"]),"COMPLETE_MEMBERS.json")
    locations={}
    ref=p["retained_references"]
    original_raw=leaf(outer,ref["original_protocol"],"original_protocol",locations)
    original=parsed(original_raw)
    old_semantic=original["semantic_sources"]
    if (set(old_semantic)!=set(p["semantic_sources"]) or any(
            {k:old_semantic[name][k] for k in ("bytes","sha256")}
            !={k:p["semantic_sources"][name][k] for k in ("bytes","sha256")}
            for name in old_semantic)):
        raise ValueError("original six-source semantics differ")
    spec=original["fits"]["53"]
    if len(spec["graphs"])!=32: raise ValueError("original32 GEN worlds")
    graph_raw={}
    expected={spec["model"]["path"]:{k:spec["model"][k] for k in ("bytes","sha256")}}
    for item in spec["graphs"]:
        expected[item["graph"]["path"]]={k:item["graph"][k] for k in ("bytes","sha256")}
    if expected!=p["original_files"]: raise ValueError("original complete33 model/graph pins")
    for name,q in expected.items(): graph_raw[name]=leaf(outer,q,name,locations)
    hraw=leaf(outer,ref["hidden"],"hidden",locations)
    if ref["hidden"]!={k:spec["hidden"][k] for k in ("bytes","sha256")}:
        raise ValueError("original whole-H identity")
    reader=leaf(outer,ref["numeric_reader"],"numeric_reader",locations)
    old_runtime_raw=leaf(outer,ref["old_runtime_profile"],"old_runtime_profile",locations)
    old_science=manifest_archive(leaf(outer,ref["attainment_owner_zip"],"attainment_owner_zip",locations),
        "ARTIFACT_MEMBERS.json",count=137)
    result=parsed(checked(old_science["RESULT.json"],ref["attainment_result"]))
    if (result["status"]!="COMPLETE" or result["protocol_sha256"]!=ref["attainment_protocol"]["sha256"]
            or len(result["worlds"])!=32):
        raise ValueError("completed retained original numerical references")
    old_seal=parsed(cohort["cohort/COHORT_SEAL.json"])
    if (old_seal["fit"]!=53 or old_seal["arms"]!=list(C.ARMS[:4])
            or old_seal["status"]!="FROZEN_HEADS_ONLY_NO_FRESH_AUTHORITY"):
        raise ValueError("original four-head seal")
    old_models={};head_bytes={}
    for arm in C.ARMS[:4]:
        entry=old_seal["arm_records"][arm]
        old_models[arm]=checked(cohort["cohort/"+arm+".MODEL.json.gz"],entry["model_gzip"])
        head_bytes[arm]=checked(cohort["cohort/"+arm+".HEAD.f64"],entry["head196"])
    if checked(cohort["cohort/HEADS.f64"],old_seal["heads"])!=b"".join(head_bytes.values()):
        raise ValueError("complete original6272 head bytes/order")
    for name,key in (("RESEARCH_B0_CANDIDATE.model.json.gz","fixed48_model"),
                     ("RESEARCH_B0_HEAD.f64","fixed48_head"),
                     ("CANDIDATE_SEAL.json","fixed48_seal")):
        checked(old_science[name],ref[key])
    old_models["FIXED48"]=old_science["RESEARCH_B0_CANDIDATE.model.json.gz"]
    head_bytes["FIXED48"]=old_science["RESEARCH_B0_HEAD.f64"]
    if old_models["KEEP"]!=graph_raw[spec["model"]["path"]]: raise ValueError("one exact parent model")
    if [x["world_index"] for x in spec["graphs"]]!=p["world_order"]:
        raise ValueError("original world order")
    worlds=[]
    result_worlds={x["world_index"]:x for x in result["worlds"]}
    if len(result_worlds)!=32: raise ValueError("unique old result worlds")
    for item in spec["graphs"]:
        index=item["world_index"]
        preflight=parsed(old_science["PREFLIGHT_"+str(index)+".json"])
        candidate=parsed(old_science["ATTAINMENT_"+str(index)+".json"])
        keep_npz=checked(old_science["KEEP_"+str(index)+".npz"],preflight["raw_forward"])
        candidate_npz=checked(old_science["CANDIDATE_"+str(index)+".npz"],candidate["raw_arrays"])
        if (preflight["world_index"]!=index or candidate["world_index"]!=index
                or preflight["graph_pin"]!={k:item["graph"][k] for k in ("bytes","sha256")}
                or candidate["graph_pin"]!=preflight["graph_pin"]
                or candidate["raw_arrays"]!=result_worlds[index]["raw_arrays"]):
            raise ValueError("whole old score frames bound to exact graph")
        worlds.append(dict(item=item,graph_raw=graph_raw[item["graph"]["path"]],
            old_arrays=dict(KEEP=keep_npz,FIXED48=candidate_npz)))
    work.update(outer_members_authenticated=97,old_science_members_authenticated=137,
        old_cohort_members_authenticated=len(cohort),whole_original_graphs_authenticated=32)
    return dict(original=original,model_raw=old_models,head_raw=head_bytes,hidden_raw=hraw,
        numeric_reader_raw=reader,old_runtime_raw=old_runtime_raw,worlds=worlds,
        locations=locations,old_four_seal=old_seal)

def score_arrays(raw,n,arm):
    members=archive(raw,count=3 if arm=="KEEP" else 5,total_cap=1<<20,member_cap=1<<20)
    expected={"scores.npy","belief.npy","logits.npy"}
    if arm=="FIXED48": expected|={"actions.npy","selected_target.npy"}
    if set(members)!=expected: raise ValueError("whole original score-frame schema")
    arrays=[]
    for key,shape in (("scores",(n,6)),("belief",(n,)),("logits",(n,4))):
        value=np.load(io.BytesIO(members[key+".npy"]),allow_pickle=False)
        if (type(value) is not np.ndarray or value.dtype!=np.dtype("<f8")
                or value.shape!=shape or not value.flags.c_contiguous or not np.isfinite(value).all()):
            raise ValueError("old finite Cfloat64 score layout")
        arrays.append(value)
    return tuple(arrays)

def decode(admitted,p,work,store):
    models={};heads={};radii={}
    for arm in C.ARMS:
        model=gunzip_json(admitted["model_raw"][arm],cap=1<<20)
        h=dc.head(model)
        if h.shape!=(4,49) or h.dtype!=np.dtype("<f8") or not np.isfinite(h).all():
            raise ValueError("complete finite original head")
        if h.tobytes()!=admitted["head_raw"][arm]: raise ValueError("stored full196 model/head words")
        models[arm]=model;heads[arm]=h
        protected=parsed(dc.canonical(model))
        for name in ("w2","b2"):protected["network"][name]=models["KEEP"]["network"][name]
        if dc.canonical(protected)!=dc.canonical(models["KEEP"]) or h[3].tobytes()!=heads["KEEP"][3].tobytes():
            raise ValueError("nonhead/protected B49 changed")
        radii[arm]=C.radial_contract(heads["KEEP"],h,arm,dc)
    store.json("FIVE_FROZEN_HEADS.json",dict(heads={a:pin(admitted["head_raw"][a]) for a in C.ARMS},
        models={a:pin(admitted["model_raw"][a]) for a in C.ARMS},domains=radii,
        no_new_head_bytes=True,training_or_quality_comparison=False))
    hidden_members=archive(admitted["hidden_raw"],count=1,total_cap=16<<20)
    if set(hidden_members)!={"H.npy"}: raise ValueError("one whole original H array")
    hidden=np.load(io.BytesIO(hidden_members["H.npy"]),allow_pickle=False)
    if (hidden.dtype!=np.dtype("<f8") or hidden.shape!=(29215,49)
            or not hidden.flags.c_contiguous or not np.isfinite(hidden).all()):
        raise ValueError("original whole-H dtype/shape/words")
    worlds=[];row_total=0;bindings=[]
    for raw in admitted["worlds"]:
        item=raw["item"];index=item["world_index"];graph=gunzip_json(raw["graph_raw"])
        n=len(graph["states"])
        if (not 0<n<=1000 or len(graph["keys"])!=n
                or [dc.canonical(s) for s in graph["states"]]!=graph["keys"]
                or dc.digest(dc.canonical(graph["keys"]).encode())!=item["state_order_sha256"]
                or graph["state_order_sha256"]!=item["state_order_sha256"]
                or type(item["row_start"]) is not int or type(item["row_end"]) is not int
                or not 0<=item["row_start"]<item["row_end"]<=29215
                or item["row_end"]-item["row_start"]!=n):
            raise ValueError("all original semantic states/order/H slice")
        h=hidden[item["row_start"]:item["row_end"]]
        bindings.append(dict(world_index=index,states=n,graph=item["graph"],
            state_order_sha256=item["state_order_sha256"],
            original_H=p["retained_references"]["hidden"],whole_H_shape=[29215,49],
            row_start=item["row_start"],row_end=item["row_end"],
            selected_H_words=pin(h.tobytes()),selected_shape=[n,49]))
        old={arm:score_arrays(raw["old_arrays"][arm],n,arm) for arm in ("KEEP","FIXED48")}
        worlds.append(dict(index=index,graph=graph,H=h,old_scores=old))
        row_total+=n
    if row_total!=14413 or [len(x["H"]) for x in worlds]!=p["world_rows"]:
        raise ValueError("frozen complete14413 row census")
    store.json("ORIGINAL_STATE_H_BINDINGS.json",dict(worlds=bindings,complete=True,
        all_original_state_keys_in_original_order=True,retained_rows=row_total,
        semantic_reconstruction_yet_started=False))
    work.update(model_gzip_decodes=5,whole_hidden_arrays_decoded=1,
        old_score_frames_decoded=64,parameter_radius_checks=5,
        retained_states_decoded=row_total)
    return models["KEEP"],heads,worlds
