"""Full soft-array layout and saved word checks; no VJP or physics replay."""
import struct
from audit_words import need,same,sha,represented_readout,held_consistency,DIMS
from audit_parameters import read_arrays

NODES=("root",)+tuple("child_%d_%s"%(a,s) for a in range(4) for s in ("minus","plus"))
MODES=tuple(range(4))+tuple(m for a in range(4) for _ in range(2)
                          for m in (a,0,0,1,1,2,2,3,3))
HEADS=tuple(("payload_%02d"%i,(64,257) if m==0 else (DIMS[m],),"<f4")
            for i,m in enumerate(MODES))
STATES=tuple(v for n in NODES for v in ((n+"/physical",(1,2,4,2),"<f8"),
                                      (n+"/readout32",(16,),"<f4")))
STATES+=tuple((n+"/floor_logit",(5,),"<f8") for n in NODES)
STATES+=tuple(v for i in range(8) for v in
       (("step_%d/features"%i,(44,),"<f8"),("step_%d/held"%i,(1,1),"<f8"),
        ("step_%d/observed_feedback"%i,(16,),"<f8")))
SCORED=(("loss",(76,8),"<f8"),("q",(76,8),"<f8"),("corrected",(76,),"<f8"),
        ("terminal_utilities",(73,),"<f8"),("terminal_charges",(73,),"<f8"),
        ("terminal_rewards",(73,),"<f8"),("recursive_parameters",(315,),"<f8"),
        ("recursive_root_value",(),"<f8"),("root",(),"<f8"),("node_values",(9,),"<f8"),
        ("log_mass",(73,),"<f8"),("physical_mass",(73,),"<f8"),("terminal_risk_mass",(73,),"<f8"))
INTERMEDIATE=tuple((n+"/physical",(1,2,4,2),"<f8") for n in NODES)
INTERMEDIATE+=tuple((n+"/floor_logit",(5,),"<f8") for n in NODES)
INTERMEDIATE+=tuple(v for i in range(8) for v in
                    (("step_%d/features"%i,(44,),"<f8"),("step_%d/held"%i,(1,1),"<f8")))
INTERMEDIATE+=tuple(v for i in range(76) for v in
          (("payload_%02d/loss"%i,(8,),"<f8"),("payload_%02d/q"%i,(8,),"<f8"),
           ("payload_%02d/corrected"%i,(),"<f8")))
INTERMEDIATE+=tuple(("terminal_%02d/utility"%i,(),"<f8") for i in range(73))
INTERMEDIATE+=tuple(("terminal_%02d/reward"%i,(),"<f8") for i in range(73))
INTERMEDIATE+=(("recursive_parameters",(315,),"<f8"),("recursive_root_value",(),"<f8"))
PARTIALS=tuple(("step_%d/feedback_partial"%i,(16,),"<f8") for i in range(8))
TARGETS=tuple(("normalized_mode_%d"%m,(8,DIMS[m]),"<f8") for m in (1,2,3))
TARGETS+=(("scales",(4,),"<f8"),)
TARGETS+=tuple(v for m in range(4) for v in
              (("zero_loss_%d"%m,(8,),"<f8"),("zero_normalized_loss_%d"%m,(8,),"<f8"),
               ("zero_q_%d"%m,(8,),"<f8")))


def _ids(parts):
    return {n:{"bytes":len(raw),"sha256":sha(raw)} for n,raw in parts.items()}


def expected_names():
    names=set()
    for n in ("before","gradient_recursive","gradient_native","after"):
        names|={"train/parameters/"+n+e for e in (".words",".layout.json")}
    for prefix in ("train","train_after"):
        for c in range(8,16):
            p="%s/contexts/context_%02d/"%(prefix,c)
            names|={p+"graph.json",p+"scored_graph.json"}
            stems=("raw_heads","state_arrays","scored_arrays")
            if prefix=="train":
                stems+=("grad_raw_heads","grad_intermediates","grad_feedback_partials")
            names|={p+s+e for s in stems for e in (".words",".layout.json")}
    names|={"train/"+n for n in ("INPUT_BINDINGS.json","input_arrays.words","input_arrays.layout.json",
        "GENERATION_COMPLETE.json","targets/METADATA.json","targets/normalized.words",
        "targets/normalized.layout.json","OBJECTIVES.json","COMPARISON.json","PROPOSAL.json",
        "IDENTITIES_AFTER.json","SUMMARY.json")}
    names|={"train_after/"+n for n in ("INPUT_BINDINGS.json","GENERATION_COMPLETE.json","OBJECTIVES.json",
                                      "IDENTITIES_AFTER.json","SUMMARY.json")}
    need(len(names)==201,"Fixed complete soft namespace arithmetic")
    return names


def verify_soft_structure(bundle,inputs,parameter_audit):
    expected=expected_names()
    actual={n for n in bundle.names if n.startswith(("train/","train_after/"))}
    need(actual==expected,"All201 soft originals and no extras")
    inp,_,_=read_arrays(bundle,"train/input_arrays",
                        (("embeddings",(8,4,768),"<f4"),("masks",(8,4),"<f4")))
    same(inp,{"embeddings":b"".join(inputs.embeddings),"masks":b"".join(inputs.masks)},
         "Complete training arrays equal original selected words")
    targets,_,_=read_arrays(bundle,"train/targets/normalized",TARGETS)
    tb=bundle.json("train/INPUT_BINDINGS.json");post=bundle.json("train/IDENTITIES_AFTER.json")
    same(tb["arrays"],_ids(inp),"Input tensor identities before")
    same(post["arrays"],_ids(inp),"Input tensor identities after")
    same(post["input_arrays_unchanged"],True,"Input mutation rejected")
    same(tb["target_bytes_sha256"],[[sha(v) for v in row] for row in inputs.target_bytes],
         "All32 original target bytes bound to proxy training")
    source=tb["external"]
    need(source["context_order"]==list(range(8,16))
         and source["input_zip_sha256"]==inputs.summary["archive"]["sha256"]
         and source["input_manifest_sha256"]==inputs.summary["input_manifest"]["sha256"]
         and source["head8_checkpoint"]==inputs.summary["head8"],"Original input provenance")
    calibration={"scales":_ids(targets)["scales"]}
    for m in (1,2,3):
        calibration["normalized_%d"%m]=_ids(targets)["normalized_mode_%d"%m]
    for m in range(4):
        for key in ("zero_loss","zero_normalized_loss","zero_q"):
            calibration["%s_%d"%(key,m)]=_ids(targets)["%s_%d"%(key,m)]
    ab=bundle.json("train_after/INPUT_BINDINGS.json");ap=bundle.json("train_after/IDENTITIES_AFTER.json")
    for obj in (ab,ap):
        same(obj["arrays"],_ids(inp),"After candidate uses the same inputs")
        same(obj["calibration"],calibration,"Frozen calibration words reused")
        same(obj["parameters"],parameter_audit.summary["after_full_parameter_identities"],
             "After evaluation uses the saved proposed parameters")
    for key in ("model_unchanged","inputs_unchanged","calibration_unchanged"):
        same(ap[key],True,"After evaluation postcheck")
    same(ab["same_original_panel_object"],True,"Recorded object identity; saved words checked independently")
    target_ids=[{"context":c,"mode":m,"bytes":len(v),"sha256":sha(v)}
                 for c,row in zip(range(8,16),inputs.target_bytes) for m,v in enumerate(row)]
    same(ab["target_identities"],target_ids,"All original target rows")
    generation={"contexts":list(range(8,16)),"trees":8,"states":72,"raw_heads":608,
                "terminals":584,"edges":648}
    same(bundle.json("train/GENERATION_COMPLETE.json"),
         {**generation,"quality_calls_before_complete":0,"actual_codec_calls":0},
         "Complete before generation metadata")
    same(bundle.json("train_after/GENERATION_COMPLETE.json"),
         {**generation,"after_quality_calls_before_complete":0,"additional_updates":0},
         "Complete fixed after generation metadata")
    summary=bundle.json("train/SUMMARY.json")
    same(summary["gradient_consistency"],bundle.json("train/COMPARISON.json"),
         "Final summary binds the complete gradient comparison")
    same(summary["proposal"],bundle.json("train/PROPOSAL.json"),"Final summary binds the sole proposal")
    same(summary["after_parameters"],parameter_audit.summary["after_full_parameter_identities"],
         "Final before-stage summary binds every proposed word")
    same(summary["input_array_identities"],_ids(inp),"Final summary binds both input arrays")
    same(summary["parameters"],{"active_blocks":18,"active_coordinates":825228,"full_blocks":22,
         "flow_coordinates_preserved_not_optimized":1968},"Full optimizer-layout scope")
    same(summary["work"],{"stem":8,"physical_carry":72,"physical_macro_steps":288,
         "public_projection":64,"heads":608,"policies":72,"terminal_caches":584,
         "all_target_losses":4864,"actual_codec_emissions":0,"updates":1},"Fixed producer operation metadata")
    for key,value in (("all_zeros_retained",True),("actual_serialized_quality_evaluated_here",False),
        ("acceptance_or_selection",False),("global_neural_optimum_claimed",False),
        ("BP_free_claimed",False),("original_model_unchanged",True)):
        same(summary[key],value,"Exact training summary scope "+key)
    counts=[];physical=[];held=[];feedback_words=0;original_binary_bytes=0
    for prefix,parameters in (("train",parameter_audit.before),("train_after",parameter_audit.after)):
        weight=struct.unpack("<44d",parameters["projection.weight"])
        bias=struct.unpack("<d",parameters["projection.bias"])[0]
        for position,context in enumerate(range(8,16)):
            p="%s/contexts/context_%02d"%(prefix,context)
            graph=bundle.json(p+"/graph.json");scored=bundle.json(p+"/scored_graph.json")
            same(graph["schema"],"stateful-generated-soft-graph-v1","New soft graph")
            same(graph["payload_modes"],list(MODES),"All76 soft output modes")
            same([r["key"] for r in graph["states"]],list(NODES),"Every prescribed state")
            need(len(graph["terminals"])==73 and len(graph["edges"])==81,"Complete soft topology")
            same(graph["soft_feedback_not_serialized_codec"],True,"Soft/actual feedback distinction")
            same({k:v for k,v in scored.items() if k!="recursive_slots"},graph,"Same generated graph")
            need(type(scored["recursive_slots"]) is list and len(scored["recursive_slots"])==315,
                 "Complete recursive layout; values checked by proxy reader")
            _,_,hi=read_arrays(bundle,p+"/raw_heads",HEADS)
            states,_,si=read_arrays(bundle,p+"/state_arrays",STATES)
            _,_,qi=read_arrays(bundle,p+"/scored_arrays",SCORED)
            need(hi["words_bytes"]==3633408 and si["words_bytes"]==5992 and qi["words_bytes"]==16448,
                 "Full saved raw/state/scored extent")
            for n in NODES:
                raw=states[n+"/physical"];physical.extend(struct.unpack("<16d",raw))
                _,readout=represented_readout(raw)
                need(states[n+"/readout32"]==readout,"Every saved soft F64 readout cast")
            readout,_=represented_readout(states["root/physical"])
            for i in range(8):
                feedback=states["step_%d/observed_feedback"%i]
                values=readout+tuple(float(a==i//2) for a in range(5))
                values+=struct.unpack("<16d",feedback)+(0.,1.,0.)+struct.unpack("<4f",inputs.masks[position])
                need(states["step_%d/features"%i]==struct.pack("<44d",*values),
                     "Full saved soft feedback/features/origin linkage")
                h=struct.unpack("<d",states["step_%d/held"%i])[0]
                held.append(held_consistency(values,weight,bias,h))
            if prefix=="train":
                _,_,gi=read_arrays(bundle,p+"/grad_raw_heads",HEADS)
                inter,_,di=read_arrays(bundle,p+"/grad_intermediates",INTERMEDIATE)
                partials,_,pi=read_arrays(bundle,p+"/grad_feedback_partials",PARTIALS)
                need(gi["words_bytes"]==3633408 and di["words_bytes"]==18424 and pi["words_bytes"]==1024,
                     "Every retained intermediate cotangent word")
                for i in range(8):
                    need(partials["step_%d/feedback_partial"%i]==inter["step_%d/features"%i][21*8:37*8],
                         "Independent saved feedback cotangent slice")
                feedback_words+=128
            counts.append({"prefix":p,"head_arrays":76,"state_arrays":51,"scored_arrays":13,
                           "intermediate_gradient_arrays":410 if prefix=="train" else 0})
    for n in expected:
        if n.endswith(".words"):
            original_binary_bytes+=len(bundle.read(n))
    need(original_binary_bytes==103043248,"All78 full binary originals")
    return {"schema":"stateful-saved-soft-structure-audit-v1","files":201,"binary_files":78,
        "binary_bytes":original_binary_bytes,"contexts":counts,
        "physical_coordinate_range":[min(physical),max(physical)],"held_dot_tanh_consistency":held,
        "feedback_partial_words_exact":feedback_words,
        "all_saved_array_layouts_words_hashes_finite_checked":True,
        "gradient_or_physics_reexecuted":False,"soft_feedback_decoder_reconstructed":False,
        "scope":"Saved soft-state/readout/feature/cotangent-slice consistency; normalized values separately audited."}
