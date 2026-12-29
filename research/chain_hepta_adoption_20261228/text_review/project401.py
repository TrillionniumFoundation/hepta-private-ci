"""Read fixed metadata and execution receipts. Project numbers, labels and file identities only."""
from argparse import ArgumentParser
from hashlib import sha256,sha1
from pathlib import Path
import json

COMMIT="053dbe922586b209f1949edb37f77d9e6b70aa3d"
BASE="3d15d49fd56e5d20957f05c3a8882fa4881605c2"
INDEX="396eeefd9392a2e0c600bb7b551c4b0d09b3b52c1db30b1273314df1f2b35ab2"
SCI="research/ndu_portfolio_continuation_20261229/natural_inputs/"
CORE="tools/hcsn/direct_stem_20261227/upstream/"


def require(v,n):
    if not v:
        raise ValueError(n)


def take(d,keys):
    return {k:d[k] for k in keys.split()}


def identity(raw):
    return dict(bytes=len(raw),sha256=sha256(raw).hexdigest(),
                blob=sha1(b"blob "+str(len(raw)).encode()+bytes(1)+raw).hexdigest())


def project(new,core):
    idx=(new/"index.json").read_bytes()
    require(sha256(idx).hexdigest()==INDEX,"index")
    names={v["path"][len(SCI):]:v for v in json.loads(idx) if v["path"].startswith(SCI)}
    require(len(names)==44,"tree")
    files={}
    for k,item in names.items():
        # Opaque byte identities only, no import or execution.
        rec=identity((new/SCI/k).read_bytes())
        require(rec["blob"]==item["sha"] and rec["bytes"]==item["size"],"Git object")
        files[k]=rec
    def read(name):
        return json.loads((new/SCI/name).read_bytes())
    pub=read("PUBLICATION_GROUPS.json")
    entries=[i for g in pub["groups"] for i in g["files"]]
    require(len(entries)==43 and {x["path"] for x in entries}==set(files)-{"PUBLICATION_GROUPS.json"},"groups")
    for e in entries:
        require(take(e,"bytes sha256")==take(files[e["path"]],"bytes sha256"),"published file")
    def pilot(name):
        return read("pilot_v2/"+name+".json")
    receipt=pilot("RUN_RECEIPT")
    review=read("PILOT_V2_INDEPENDENT_REVIEW.json")
    a=pilot("AGGREGATE")
    partial=pilot("AGGREGATE.partial")
    manifest=pilot("SOURCE_MANIFEST")
    require(a==dict(partial,completed=True) and a["source"]==manifest,"partial and manifest")
    require(review["files"]=={k[9:]:take(v,"bytes sha256") for k,v in files.items()
                            if k.startswith("pilot_v2/")},"independent review")
    core_ids={n:identity((core/CORE/n).read_bytes()) for n in ("model.py","config.py")}
    def bindings(d):
        bound={}
        for path,item in d.items():
            p=path.removeprefix("science_repo/")
            if p.startswith(SCI):
                key=p[len(SCI):]; obj=files[key]
            elif p.startswith(CORE):
                key=p[len(CORE):]; obj=core_ids[key]
            elif item.get("role")=="private_original_text":
                require(item["sha256"]==manifest["original_sha256"] and
                        item["bytes"]==manifest["original_bytes"],"metadata only")
                continue
            else:
                continue
            require(take(item,"bytes sha256")==take(obj,"bytes sha256"),"science identity")
            bound[key]=item["sha256"]
        return bound
    science=bindings(receipt["source_identities"])
    require(science==bindings(review["source_checks"]) and len(science)==8,"eight sources")
    history=read("NATURAL_SOURCE_REVISION_V2.json")
    spec=pilot("FROZEN_SPEC")
    require(spec["configuration"]==receipt["configuration"] and
            spec["book_sha256"]==receipt["book_sha256"],"freeze")
    steps=[json.loads(line) for line in (new/SCI/"pilot_v2/logs/training.stdout.log").read_bytes().splitlines()]
    require(all(set(e)==set("event arm seed step nll elapsed_seconds".split()) for e in steps[:-1])
            and set(steps[-1])=={"event","runs","source_sha256"},"numeric events")
    graph=pilot("PREFIX_GRAPH")
    inference=pilot("INFERENCE_PUBLIC")
    arms=[]
    for run in a["runs"]:
        keep=take(run,"arm seed parameters selected_step checkpoint_sha256 checkpoint_bytes first_update_gradient selected_parameter_change test elapsed_seconds train_token_updates selected_checkpoint_has_trained_all_three_groups")
        keep["valid"]=[dict(step=x["step"],**take(x["validation"],"nll_nats_per_byte bits_per_byte target_bytes chunks")) for x in run["validation_history"]]
        keep["generations"]=[take(x,"generated_bytes utf8_replacement_characters unique_output_bytes sample_seed recurrent_state_reused_for_every_generated_byte") for x in run["generations"]]
        arms.append(keep)
    affine=read("affine_precision/RUN_RECEIPT.json")
    grids=[g for fname in ["AFFINE_PRECISION","AFFINE_LONG_DURATION"]
           for g in read(f"affine_precision/results/{fname}.json")["grids"]]
    phase_keys="name exit_code timed_out elapsed_seconds stdout_sha256 stderr_sha256"
    memory=read("MEMORY_RUN_FREEZE.json")
    profiles=read("LONG_MEMORY_CONFIG.json")
    return dict(commit=COMMIT,delta_from=BASE,index_sha256=INDEX,folder=SCI,files=files,
       source_pins=core_ids, publication=take(pub,"checkpoint_weights_included generated_raw_outputs_included memory_execution_results_included private_original_text_included"),
       revision={"v1":take(history["v1"],"state execution_attempted scientific_training_completed loader_sha256 upstream_model_sha256"),
                 "v2":take(history["v2"],"status fix_commit loader_sha256 upstream_model_sha256 upstream_config_sha256 upstream_model_git_blob other_five_pilot_sources_unchanged raw_text_sha256")},
       book=take(manifest,"original_bytes original_sha256 splits unique_nonoverlapping_chapter_ranges repeated_phrases_within_book_not_deduplicated original_E64_recovered natural_modalities"),
       chapter_ranges=[[v["chapter"],v["offset"],v["end"],v["bytes"]] for v in manifest["chapters"]],
       frozen=spec["configuration"],after=take(spec["post_training"],"checkpoint_arm checkpoint_seed reload_seed reload_new_bytes"),
       receipt=dict(**take(receipt,"all_passed elapsed_seconds bundle_sha256 book_sha256 runtime"),
                    steps=[take(v,phase_keys) for v in receipt["steps"]], bindings=science),
       log_events=steps,aggregate=take(a,"completed config frozen_hcsn_source_sha256 environment baseline_bigram"),
       arms=arms,independent=take(review,"passed new_scientific_model_executions_in_this_review private_checkpoint_deserialized_by_this_review bigram_test_nll_nats_per_byte runs split_target_counts"),
       prefix=take(graph,"passed checkpoint_sha256 source_sha256 prefix_bytes suffix_target_bytes all_derivatives_finite prefix_embedding_gradient_squared_l2 actual_initial_state_gradient_squared_l2 actual_initial_state_tensor_shapes full_vs_split_parameter_gradient_max_abs_error full_vs_split_parameter_gradient_relative_l2_error full_vs_split_suffix_logit_max_abs_error full_suffix_nll_nats split_suffix_nll_nats actual_state_from_prefix_passed_to_same_model state_detached"),
       reload=take(inference,"generated_bytes utf8_replacement_characters unique_output_bytes sample_seed full_vs_chunked_prompt_max_abs_logit_error recurrent_state_reused_for_every_generated_byte checkpoint_sha256 kind width layers loaded_with_weights_only"),
       memory=dict(**take(memory,"status configuration profile_order threads train_token_updates_per_profile shared_seed_and_training_window_stream test_based_configuration_selection profile_preregistration_sha256"),
                   bindings=bindings(memory["source_identities"]),source_sha256=profiles["source_sha256"],
                   completed_at_freeze=memory["scope"]["scientific_execution_already_completed"],
                   forecast=take(memory["budget"],"training_estimate_seconds scientific_timeout_seconds"),
                   basis=take(memory["budget"]["basis"],"pilot_run_receipt_sha256 pilot_training_phase_seconds pilot_steps_per_arm pilot_arms"),
                   profiles=[take(v,"name dt_min dt_max") for v in profiles["arms"]],
                   probe=take(memory["post_training"],"prefix_chapters prefix_bytes common_future_chapter common_future_bytes lag_tokens target_bytes_per_lag")),
       affine=dict(bindings=bindings(affine["source_identities"]),grids=grids,
                   steps=[take(v,phase_keys) for v in affine["steps"] if v["name"].startswith("affine_")]))


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("delta",type=Path)
    parser.add_argument("core",type=Path)
    args=parser.parse_args()
    print(json.dumps(project(args.delta,args.core),ensure_ascii=True,sort_keys=True,indent=2))
