"""Source only: fixed baseline k0 inputs, full roles, selected saved words; no model imports."""
from fractions import Fraction as F
import hashlib
import struct
from pathlib import Path
from bounded_npz import read_pinned,read_json,selected,integers,hexwords
from exact_cost import Q,ROWS,DIM,counts,need,word

GENERATOR_SHAPES = {
 "encoder.0.weight":(32,128),"encoder.0.bias":(32,),
 "encoder.2.weight":(16,32),"encoder.2.bias":(16,),
 "text_head.weight":(10,16),"text_head.bias":(10,),
 "image_head.weight":(64,16),"image_head.bias":(64,),
 "text_refiner.0.weight":(32,90),"text_refiner.0.bias":(32,),
 "text_refiner.2.weight":(10,32),"text_refiner.2.bias":(10,),
 "image_refiner.0.weight":(32,90),"image_refiner.0.bias":(32,),
 "image_refiner.2.weight":(64,32),"image_refiner.2.bias":(64,)}
BIAS = "parameter::theta.image_refiner__2__bias"
FAMILIES = ("physical_p0","physical_pt","physical_pit","actor_0","actor_1","actor_2")
KEYS = {name+"_"+kind for name in FAMILIES for kind in ("probability","counts")}
KEYS |= {name+"_logits" for name in ("actor_0","actor_1","actor_2")}
KEYS |= {"feature_0","feature_1","feature_2","images","leaf_token","leaf_macs",
         "leaf_image_index","leaf_route","h","text0_logits","image0_logits",
         "quality","reward","correct","pixel_error","qplus_numerators_u64"}
INVENTORY = {"input_index.npy","ids.npy"}|{role+"_"+name+".npy" for role in ("baseline","candidate") for name in KEYS}
LAYOUTS = {
 "input_index.npy":("<i8",(32,)),"ids.npy":("<i8",(32,)),
 "baseline_physical_p0_counts.npy":("<i8",(32,10)),
 "baseline_actor_0_counts.npy":("<i8",(32,10,3)),
 "baseline_actor_2_counts.npy":("<i8",(32,10,3)),
 "baseline_actor_2_probability.npy":("<f8",(32,10,3)),
 "baseline_feature_2.npy":("<f8",(32,10,96))}
ACTOR_LAYOUTS = {"standard_weight.npy":("<f8",(96,3)),
 "standard_bias.npy":("<f8",(3,)),"mean.npy":("<f8",(96,)),"scale.npy":("<f8",(96,))}
ACTOR_INVENTORY = set(ACTOR_LAYOUTS)|{"weight.npy","bias.npy"}


def pin_only(value):
    need(type(value) is dict and "bytes" in value and "sha256" in value, "file_pin_fields")
    return {key:value[key] for key in ("bytes","sha256")}


def model_roles(seed,root,pins,paths,work,checkpoint):
    need(seed in (7103,8207,9301), "fixed_seed")
    roles_name="science/"+str(seed)+"/k0/MODEL_ROLES.json"
    roles=read_json(root/roles_name,pins["baseline_files"][roles_name],work,checkpoint)
    need(set(roles)=={"assignments","assignment_events","original_identity","candidate_identity",
                      "current_identity","candidate_parameter","optimizer_steps","analytic_proposals"}
         and roles["candidate_parameter"]=="theta.image_refiner__2__bias"
         and roles["current_identity"]==roles["original_identity"]
         and roles["assignments"]==2069 and roles["optimizer_steps"]==0
         and roles["analytic_proposals"]==1, "original_full_model_role_contract")
    original,candidate=roles["original_identity"],roles["candidate_identity"]
    need({k:v for k,v in original.items() if k!=BIAS}=={k:v for k,v in candidate.items() if k!=BIAS},
         "only_original_bias_role_difference")
    expected_roles=[r for role in ("baseline","candidate") for _ in range(5) for r in (role,"baseline")]
    expected_roles += [r for _ in range(ROWS) for role in ("baseline","candidate") for r in (role,"baseline")]
    expected_roles += ["baseline"]
    need(roles["assignment_events"]==[dict(index=i,role=role,copy_returned=True,validated=True)
         for i,role in enumerate(expected_roles)], "all_2069_saved_role_copies")
    model_pins=pins["original_models"][str(seed)]
    actor=read_pinned(paths["actor"],pin_only(model_pins["actor"]),work,checkpoint)
    actor_values,actor_evidence=selected(actor,ACTOR_INVENTORY,ACTOR_LAYOUTS,work,checkpoint)
    known={}
    for key,name in (("standard_weight","parameter::alpha"),("standard_bias","parameter::beta"),
                     ("mean","buffer::mean"),("scale","buffer::scale")):
        descr,shape=ACTOR_LAYOUTS[key+".npy"]
        known[name]=dict(shape=list(shape),dtype="torch.float64",
                        sha256=hashlib.sha256(actor_values[key+".npy"]).hexdigest())
    generator=read_pinned(paths["generator"],pin_only(model_pins["generator"]),work,checkpoint)
    gen_layouts={name+".npy":("<f8",shape) for name,shape in GENERATOR_SHAPES.items()}
    gen_values,gen_evidence=selected_generator(generator,gen_layouts,work,checkpoint)
    for name,shape in GENERATOR_SHAPES.items():
        known["parameter::theta."+name.replace(".","__")]=dict(shape=list(shape),dtype="torch.float64",
            sha256=hashlib.sha256(gen_values[name+".npy"]).hexdigest())
    costs=[6080]*10+[9568]*100+[14496]*100+[11296]*10+[14496]*100
    known["buffer::costs"]=dict(shape=[320],dtype="torch.float64",
        sha256=hashlib.sha256(struct.pack("<320d",*costs)).hexdigest())
    need(known==original, "all_saved_model_parameters_buffers_reconstructed_without_model")
    read_pinned(paths["checkpoint"],pin_only(model_pins["checkpoint"]),work,checkpoint,1<<20)
    alpha,scale=hexwords(actor_values["standard_weight.npy"]),hexwords(actor_values["scale.npy"])
    image_alpha=[alpha[3*j:3*j+3] for j in range(26,90)]
    image_scale=scale[26:90]
    return dict(original_identity=original,alpha_image_hex=image_alpha,scale_image_hex=image_scale,
        original_bias_hex=hexwords(gen_values["image_refiner.2.bias.npy"]),
        archive_members=dict(actor=actor_evidence,generator=gen_evidence),
        STEP600_whole_file_identity=pin_only(model_pins["checkpoint"]),
        STEP600_parameter_equivalence_source="Original complete role/STEP600 admission; no new model instantiated.")


def selected_generator(raw,layouts,work,checkpoint):
    # Generator export keys contain dots. The parser accepts an explicit canonical allowlist.
    return selected(raw,set(layouts),layouts,work,checkpoint,allow_dotted=True)


def rows(seed,root,pins,ids,work,checkpoint,emit):
    need(seed in (7103,8207,9301) and type(ids) is list and len(ids)==ROWS
         and len(set(ids))==ROWS and all(type(v) is int for v in ids), "fixed_training_ids")
    need(len(INVENTORY)==64, "frozen_64_member_endpoint_inventory")
    for start in range(0,ROWS,32):
        checkpoint()
        name="science/"+str(seed)+"/k0/ARRAYS_"+str(start).zfill(3)+".npz"
        raw=read_pinned(root/name,pins["baseline_files"][name],work,checkpoint)
        values,evidence=selected(raw,INVENTORY,LAYOUTS,work,checkpoint)
        need(integers(values["input_index.npy"])==list(range(start,start+32))
             and integers(values["ids.npy"])==ids[start:start+32], "complete_baseline_volume_order")
        ints={name:integers(payload) for name,payload in values.items() if LAYOUTS[name][0]=="<i8"}
        words={name:hexwords(payload) for name,payload in values.items() if LAYOUTS[name][0]=="<f8"}
        emit(dict(seed=seed,start=start,archive=pins["baseline_files"][name],members=evidence))
        for local in range(32):
            checkpoint()
            p0=ints["baseline_physical_p0_counts.npy"][local*10:(local+1)*10]
            first=[ints["baseline_actor_0_counts.npy"][local*30+i*3:local*30+i*3+3] for i in range(10)]
            after=[ints["baseline_actor_2_counts.npy"][local*30+i*3:local*30+i*3+3] for i in range(10)]
            probabilities=[words["baseline_actor_2_probability.npy"][local*30+i*3:local*30+i*3+3] for i in range(10)]
            images=[words["baseline_feature_2.npy"][local*960+i*96+26:local*960+i*96+90] for i in range(10)]
            counts(p0,10)
            for initial,later,prob in zip(first,after,probabilities):
                counts(initial,3);counts(later,3)
                probability=tuple(map(word,prob))
                need(later[2]==0 and probability[2]==0
                     and all((p>0)==(n>0) for p,n in zip(probability,later)),
                     "saved_actor2_support_and_I_mask")
            work.bump("saved_rows_yielded",1)
            yield dict(input_index=start+local,identifier=ids[start+local],
                p0_counts=p0,actor0_counts=first,actor2_probability_hex=probabilities,image_i_hex=images)
        work.bump("baseline_volumes_completed",1)
