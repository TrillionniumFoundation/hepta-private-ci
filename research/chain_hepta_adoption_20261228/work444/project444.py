"""Read static JSON and byte identities only. No upstream module import."""
from hashlib import sha1,sha256
from pathlib import Path
import json

B=Path(__file__).resolve().parent.parent
SCI=Path("research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction")
R="actual_rog_v1/"
HERE=B/"local443"/SCI
HEAD="a546cf02c065f827c64e78e4f67b74b3a77018a5"
INDEX="5b6bd0a34834c29f8bb44aa7c8dbafc02559334b2a7810bc829c4a189caea1ba"


def ck(ok,k):
    if not ok:
        raise ValueError(k)


def h(b):
    return sha256(b).hexdigest()


def info(b):
    return dict(bytes=len(b),sha256=h(b))


def subset(d,*keys):
    return {k:d[k] for k in keys}


def read(name):
    return json.loads((HERE/name).read_bytes())


def records():
    index=(B/"local443/index.json").read_bytes()
    ck(h(index)==INDEX,"Git index")
    pins={}
    for e in json.loads(index):
        path=Path(e["path"])
        if SCI not in path.parents:
            continue
        data=(B/"local443"/path).read_bytes()
        ck(len(data)==e["size"] and
           sha1(b"blob %d\x00"%len(data)+data).hexdigest()==e["sha"],"Git blob")
        pins[str(path.relative_to(SCI))]=[len(data),h(data),e["sha"]]
    pub=read("PUBLICATION_GROUPS.json")
    published=[x for g in pub["groups"] for x in g["files"]]
    ck(len(pins)==32 and len(published)==31 and
       {x["path"] for x in published}==set(pins)-{"PUBLICATION_GROUPS.json"},"coverage")
    for x in published:
        ck([x["bytes"],x["sha256"]]==pins[x["path"]][:2],"publication")
    ck(not any(pub[k] for k in ("checkpoint_weights_included","private_pixels_included",
                                  "generated_raw_outputs_included")),"public metadata")
    return pub,pins


def sources(pub,pins,run,rev,archive):
    candidate=read("IMAGE_SOURCE_CANDIDATE.json")
    files=candidate["files"]
    ck(len(files)==7 and len(candidate["dependency_sources"])==3,"frozen sources")
    ck(all(pins[x["file"]][:2]==[x["bytes"],x["sha256"]] for x in files),"frozen scripts")
    identities={k.split("/",1)[1]:v for k,v in run["source_identities"].items()}
    ck(len(identities)==11 and rev["source_identities"]=={k:v["sha256"] for k,v in identities.items()},"review sources")
    ck({k:v["sha256"] for k,v in identities.items() if k.startswith(str(SCI)+"/")}==
       {str(SCI/x):pins[x][1] for x in [f["file"] for f in files]+["IMAGE_SOURCE_CANDIDATE.json"]},"stage sources")
    frozen={}
    for k,v in identities.items():
        if k.startswith(str(SCI)+"/"):
            path=B/"local443"/k
        else:
            path=B/("local396" if k.endswith("text_models.py") else "local359")/k
            key="../text_models.py" if k.endswith("text_models.py") else k
            ck(v["sha256"]==candidate["dependency_sources"][key],"earlier source")
            frozen[path.name]=v["sha256"]
        ck(info(path.read_bytes())==v,"file origin")
    ck(len(frozen)==3 and frozen["model.py"]==pub["upstream_dependency_source_sha256"],"upstream")
    members=archive["public_files"]
    ck(len(members)==24 and archive["source_inputs_verified"]==11,"archive members")
    ck({k[len("source/science_repo/"):]:v for k,v in members.items() if k.startswith("source/")}==identities,
       "archived sources")
    for k,v in members.items():
        if not k.startswith("source/"):
            ck(info((HERE/R/k).read_bytes())==v,"archive record")
    return frozen,candidate["pilot"]


def transport(pub,run,rev,outer,archive):
    ck(run["execution_passed"] and rev["passed"] and rev["both_actual_state_qualifications_passed"]
       and rev["validation_only_selection"] and not rev["private_media_or_tensors_loaded"]
       and rev["scientific_models_rerun"]==0 and not rev["private_artifact_reassembled_independently_here"],
       "scope of upstream review")
    ck(outer["source_sha256"]==run["bundle_sha256"]==archive["source_sha256"] and
       outer["science_source_unchanged"] and not archive["source_changed"],"bundle")
    prep=read(R+"source_preparation/ORIGINAL_PREPARE_JOB_STATUS.json")
    err=(HERE/R/"source_preparation/prepare_original.stderr.log").read_bytes()
    ck(prep["state"]=="failed" and prep["exit_code"]==1 and not prep["timed_out"] and
       prep["log_bytes"]["stderr"]["stored"]==len(err) and b"AssertionError" in err,"prepare record")
    ck(outer["exit_code"]==archive["original_transport_exit_code"]==rev["original_outer_exit_code"]==1
       and not outer["timed_out"] and rev["original_packaging_failure_preserved"] and
       rev["original_source_prepare_failure_preserved"] and not archive["scientific_rerun"] and
       b"AssertionError" in (HERE/R/"process.stderr.log").read_bytes(),"publication status")
    for k in ("process.stdout.log","process.stderr.log"):
        ck(info((HERE/R/k).read_bytes())==subset(outer["outputs"][k],"bytes","sha256"),"process logs")
    public=archive["public_archive"]
    private=subset(outer["outputs"]["image_state_private_results.zip"],"bytes","sha256")
    ck(public==subset(outer["outputs"]["image_state_public_results.zip"],"bytes","sha256") and
       public["sha256"]==pub["public_results_archive_sha256"]==rev["public_archive_sha256"],"reported public ZIP")
    ck(private["sha256"]==archive["private_reassembled_sha256"] and archive["private_fragments_created"]==3 and
       archive["original_archives_unchanged"],"reported repair")
    phases=[]
    for key in ("train","qualify_hcsn_state","qualify_mlp"):
        p=run["phase_results"][key]
        ck(p["exit_code"]==0 and not p["timed_out"],"phase exit")
        for suffix in ("stdout","stderr"):
            path=HERE/R/"logs"/(key+"."+suffix+".log")
            ck(h(path.read_bytes())==p[suffix+"_sha256"],"phase logs")
        phases.append([p["exit_code"],p["elapsed_seconds"],p["remaining_budget_at_start_seconds"]])
    obs=run["resource_observation"]
    ck(outer["cpu_only"] and outer["cpu_affinity_count"]==obs["cpu_affinity_count"]==2 and
       outer["scientific_budget_seconds"]==obs["combined_scientific_timeout_seconds"] and
       outer["child_peak_rss_kib"]==obs["child_peak_rss_kib"] and outer["threads"]==obs["requested_torch_threads"]==2,
       "CPU limits")
    ck(run["scientific_elapsed_seconds"]==rev["scientific_wall_seconds"]==archive["scientific_elapsed_seconds"],
       "science clock")
    return dict(prepare_exit=prep["exit_code"],outer_exit=outer["exit_code"],science=run["scientific_elapsed_seconds"],
                phases=phases,run=run["elapsed_seconds"],outer=outer["elapsed_seconds"],public=public,private=private,
                fragment_count=archive["private_fragments_created"],source_bundle=run["bundle_sha256"],
                limits=subset(outer,"scientific_budget_seconds","transport_timeout_seconds","memory_max_bytes",
                              "child_peak_rss_kib","cpu_affinity_count","threads"))


def data_source(run,rev,outer,agg):
    source=agg["source"]
    prep=read(R+"source_preparation/corrected_readback.stdout.log")
    inp=run["private_subset_identity"]
    ck(prep["canonical_roundtrip_verified"] and prep["archive_sha256"]==inp["sha256"]==
       agg["subset_sha256"]==rev["subset_sha256"] and prep["archive_bytes"]==inp["bytes"] and
       subset(inp,"bytes","sha256")==outer["private_inputs"]["fashion_subset.zip"],"subset")
    ck(prep["splits"]==source["splits"] and h((json.dumps(source,sort_keys=True,indent=2)+"\n").encode())==
       prep["manifest_sha256"],"manifest")
    orig=read("EXISTING_SOURCE_RECEIPT.json")
    ck(orig["all_four_match"] and not orig["original_private_E64_recovered"] and
       {r["filename"]:subset(r,"bytes","sha256") for r in orig["files"]}==source["source_files"],"four IDX metadata")
    ck(source["license_sha256"]==h((HERE/"FASHION_MNIST_LICENSE.txt").read_bytes()) and
       source["publisher_commit"]==orig["publisher"]["commit"],"license")
    ck(source["domains"]==["official_train","official_test"] and source["split_ranking_seed"]==2951 and
       source["ranking_rule"]=="ascending SHA256 of hepta-fashion-subset-v1:2951:{domain}:{decimal_index}, then index"
       and source["shape"]==[28,28] and source["original_dataset_previously_exposed"] and
       not source["labels_used_for_training_or_selection"] and source["normalization"]=="float32(u8) / 255","data contract")
    split={}
    for k,s in source["splits"].items():
        items={e:s["files"][k+"."+e] for e in ("images.u8","labels.u8","indices.u32le")}
        split[k]=dict(count=s["count"],counts=[s["class_counts"][str(i)] for i in range(10)],
                      domain=s["official_split"],files=items)
    return dict(parts=split,raw=source["source_files"],manifest=prep["manifest_sha256"],
                subset=subset(inp,"bytes","sha256"),seed=source["split_ranking_seed"])


def metric(x):
    return [x[k] for k in ("images","pixels","mse","mae","psnr_from_global_mse_db","per_image_p90_mse")]+[
        [x["per_class"][str(i)]["count"],x["per_class"][str(i)]["mse"]] for i in range(10)]


def arm(z,rev,run,agg,pins,upstream):
    name=z["kind"]
    ident=R+"results/"+name
    conf=read(ident+".config.json")
    qual=read(ident+".QUALIFICATION.json")
    prior=rev["arms"][name]
    checked=run["qualifications"][name]
    ck(prior["qualification"]==qual and prior["arm_elapsed_seconds"]==z["elapsed_seconds"] and
       all(z[k]==prior[k] for k in ("parameters","selected_step","test","train_and_validation_seconds","intervention_effects")),
       "archived independent review")
    ck(qual["kind"]==conf["model"]["kind"]==name and checked["passed"] and checked["exit_code"]==0 and qual["passed"]
       and z["checkpoint"]==conf["checkpoint"] and z["checkpoint"]["sha256"]==qual["checkpoint_sha256"]==checked["checkpoint_sha256"]
       and z["config"]["sha256"]==qual["configuration_sha256"]==checked["config_sha256"]==pins[ident+".config.json"][1]
       and z["reload_reference"]["sha256"]==qual["reference_sha256"] and qual["subset_sha256"]==agg["subset_sha256"]==conf["subset_sha256"],
       "reload identities")
    ck(conf["selected_step"]==z["selected_step"] and conf["seed"]==z["seed"]==agg["configuration"]["seed"] and
       z["selected_by"]=="minimum validation mean pixel MSE; ties keep earlier step","selection")
    if name=="hcsn_state":
        ck(conf["model"]["upstream_sha256"]==subset(upstream,"config.py","model.py"),"stem")
    ck(qual["input_split"].startswith("first eight frozen training examples") and
       qual["raw_pixel_target_detached_for_input_derivative"] and not qual["actual_state_detached"],"gradient scope")
    ck(len(qual["gates"])==10 and all(v is True for v in qual["gates"].values()),"qualification gates")
    gradients=[]
    for gradient in (z["first_update_gradient"],qual["active_gradient_receipt"]):
        ck(gradient["passed"] and not gradient["missing_or_nonfinite_active"] and
           not gradient["inactive_with_gradient"],"active coverage")
        gradients.append(gradient["squared_l2_by_group"])
    delta=qual["trained_parameter_changes"]
    ck(delta==z["selected_parameter_changes"] and delta["all_active_groups_updated"] and
       delta["inactive_unchanged"],"selected deltas")
    parameters=z["parameters"]
    ck({t["name"] for t in parameters["tensors"] if not t["trainable"]}==
       set(delta["inactive_squared_l2_by_tensor"]),"inactive fields")
    nd=qual["diagnostics"]
    return dict(kind=name,configuration=z["config"]["sha256"],checkpoint=subset(z["checkpoint"],"bytes","sha256"),
                reload_reference=subset(z["reload_reference"],"bytes","sha256"),input=qual["input_tensor_sha256"],
                architecture=conf["model"]["architecture"],selected=z["selected_step"],stream=z["training_batch_index_sha256"],
                change=delta["active_squared_l2_by_group"],inactive=list(delta["inactive_squared_l2_by_tensor"].values()),
                gradients=gradients,per_state=qual["actual_state_gradient_squared_l2"],state_shapes=qual["actual_state_shapes"],
                inputs=[qual["input_gradient_squared_l2"],qual["encoded_intermediate_gradient_squared_l2"]],
                gates=sum(qual["gates"].values()),diagnostics=nd,qualification_mse=qual["mse"],
                test_effects=subset(z["intervention_effects"],"swap_vs_donor_reconstruction_max_abs_error",
                                    "swapped_output_max_abs_change","zero_output_max_abs_change"),
                counts=[z["train_image_presentations"],z["train_pixel_targets"]],
                seconds=[z["train_and_validation_seconds"],z["test_and_output_seconds"],z["elapsed_seconds"],qual["elapsed_seconds"]],
                tensors=[t["parameters"]*(1 if t["trainable"] else -1) for t in parameters["tensors"]],
                costs=[parameters[k] for k in ("active_parameters","allocated_parameters","dense_forward_macs_per_image",
                                              "inactive_terminal_gate_out_forward_macs_per_image")],
                validation=[[x["step"],metric(x["validation"])] for x in z["validation_history"]],
                test={k:metric(t) for k,t in z["test"].items()})


def main():
    pub,pins=records()
    run,rev,outer,archive,agg,partial=[read(R+f+".json") for f in ("RUN_RECEIPT","INDEPENDENT_REVIEW","ROG_RUN_RECEIPT",
        "ARTIFACT_REVIEW","results/AGGREGATE","results/AGGREGATE.partial")]
    earlier,plan=sources(pub,pins,run,rev,archive)
    ck(agg["completed"] and not partial["completed"] and
       {k:v for k,v in agg.items() if k not in ("limitations","completed","elapsed_seconds")}==
       {k:v for k,v in partial.items() if k!="completed"},"partial linkage")
    ck(agg["configuration"]=={k:v for k,v in plan.items() if k!="arms"} and
       [x["kind"] for x in agg["runs"]]==plan["arms"],"candidate")
    ck(agg["training_mean_image_baseline"]["test"]==rev["training_mean_image_test"],"baseline")
    arms=[arm(x,rev,run,agg,pins,earlier) for x in agg["runs"]]
    ck(outer["environment"]["upstream_model_sha256"]==earlier["model.py"],"health probe identity")
    print(json.dumps(dict(head=HEAD,index=INDEX,files=pins,external=earlier,plan=plan,
        inputs=data_source(run,rev,outer,agg),timing=transport(pub,run,rev,outer,archive),
        training_seconds=agg["elapsed_seconds"],baseline_seconds=agg["mean_baseline_seconds"],
        env=agg["environment"],arms=arms,mean={k:metric(v) for k,v in agg["training_mean_image_baseline"].items()},
        ratios=[rev[k] for k in ("hcsn_dense_forward_mac_ratio_vs_mlp","hcsn_relative_mse_reduction_vs_mlp",
            "hcsn_relative_mse_reduction_vs_train_mean","hcsn_training_and_validation_time_ratio_vs_mlp")]),
        sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
