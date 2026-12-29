"""Read selected JSON receipts and opaque file identities only."""
from hashlib import sha1, sha256
from pathlib import Path
from argparse import ArgumentParser
import json

SCI = Path("research/ndu_portfolio_continuation_20261229/natural_inputs")
NEW = SCI/"memory_v2"
HEAD = "fafda0b3fd1d593c5483574316be414ce3ef801f"
INDEX = "86e816346b05f7636d7bb0b8de32bd7dd48e46fb62393d040b543f0c467bb9fc"
PILOT = "b74afc1e5707fc328634744f1e03326b2677cdda9ddcd4e18ba3398294aaa489"


def ck(ok, name):
    if not ok:
        raise ValueError(name)


def h(raw):
    return sha256(raw).hexdigest()


def tree(raw):
    return sha1(b"blob "+str(len(raw)).encode()+bytes(1)+raw).hexdigest()


def read(file):
    return json.loads(file.read_bytes())


def info(raw):
    return dict(bytes=len(raw), sha256=h(raw))


def project(current, old, core, pilot):
    index = (current/"index.json").read_bytes()
    ck(h(index) == INDEX and h(pilot.read_bytes()) == PILOT, "fixed projections")
    v1 = read(pilot)
    here = current/NEW
    there = old/SCI
    files = {}
    for row in json.loads(index):
        path = Path(row["path"])
        if path.is_relative_to(NEW):
            raw = (current/path).read_bytes()
            ck(row["size"] == len(raw) and row["sha"] == tree(raw), "Git identity")
            files[str(path.relative_to(NEW))] = [len(raw), h(raw), row["sha"]]
    ck(len(files) == 21, "memory publication")
    publication = read(here/"PUBLICATION_GROUPS.json")
    entries = [v for g in publication["groups"] for v in g["files"]]
    ck(len(entries) == 20 and {x["path"] for x in entries} == set(files)-{"PUBLICATION_GROUPS.json"},
       "publication coverage")
    for row in entries:
        ck([row["bytes"],row["sha256"]] == files[row["path"]][:2], "published byte identity")
    review = read(here/"INDEPENDENT_REVIEW.json")
    ck(review["passed"] and not review["private_checkpoint_deserialized_by_this_review"] and
       review["new_scientific_model_executions_in_this_review"] == 0 and
       review["archive_sha256"] == publication["archive_sha256"], "review scope")
    ck(len(review["files"]) == 17 and all(info((here/key).read_bytes()) == val
       for key,val in review["files"].items()), "seventeen results and logs")
    for path in ("MEMORY_RUN_FREEZE.json","LONG_MEMORY_CONFIG.json","pilot_v2/RUN_RECEIPT.json",
                 "pilot_v2/AGGREGATE.json","pilot_v2/SOURCE_MANIFEST.json"):
        ck(h((there/path).read_bytes()) == v1["files"][path]["sha256"], "pilot receipt")
    protocol = read(there/"MEMORY_RUN_FREEZE.json")
    spec = read(there/"LONG_MEMORY_CONFIG.json")
    oldrun = read(there/"pilot_v2/RUN_RECEIPT.json")
    oldagg = read(there/"pilot_v2/AGGREGATE.json")
    raw = read(here/"RUN_RECEIPT.json")
    agg = read(here/"results/MEMORY_AGGREGATE.json")
    interim = read(here/"results/MEMORY_AGGREGATE.partial.json")
    ck(protocol["profile_preregistration_sha256"] == h((there/"LONG_MEMORY_CONFIG.json").read_bytes())
       and h((there/"MEMORY_RUN_FREEZE.json").read_bytes()) == raw["protocol_sha256"] == review["protocol_sha256"],
       "freeze link")
    basis = protocol["budget"]["basis"]
    ck(basis["pilot_run_receipt_sha256"] == h((there/"pilot_v2/RUN_RECEIPT.json").read_bytes()) and
       basis["pilot_training_phase_seconds"] == oldrun["steps"][0]["elapsed_seconds"] and
       basis["pilot_all_scientific_phases_seconds"] == oldrun["elapsed_seconds"], "pilot cost source")
    ck(agg["source"] == oldagg["source"] == read(there/"pilot_v2/SOURCE_MANIFEST.json") and
       agg["baseline_bigram"] == oldagg["baseline_bigram"], "same documented split and bigram")
    ck(not interim["execution_passed"] and agg == dict(interim, execution_passed=True,
       selected_trained_checkpoint_in_every_arm=True, baseline_bigram=agg["baseline_bigram"],
       elapsed_seconds=agg["elapsed_seconds"]), "consistent runs")
    ck(agg["execution_passed"] and not agg["original_E64_recovered"] and not agg["four_modality_closure"] and
       agg["same_seed_window_stream_across_profiles"] and agg["objective"]=="teacher-forced mean next-byte NLL",
       "result scope")
    ck(raw["all_passed"] and raw["exit_code"]==0 and not raw["timed_out"] and
       raw["selected_trained_checkpoint_in_every_arm"] and raw["source_identities"] == protocol["source_identities"],
       "run identity")
    ck(protocol["status"]=="preregistered_before_memory_training" and
       not protocol["test_based_configuration_selection"] and not spec["test_based_tuning_allowed"] and
       protocol["configuration"] == raw["configuration"] == v1["memory"]["configuration"] and
       agg["configuration"] == dict({k.replace("-","_"):v for k,v in raw["configuration"].items()},
                                    source_sha256=spec["source_sha256"]), "fixed recipe")
    ck(protocol["profile_order"]==agg["profiles"]==[x["name"] for x in spec["arms"]] and
       protocol["post_training"]["lag_tokens"]==spec["lag_tokens"], "predeclared arms and lags")
    sources = {}
    ck(len(review["source_checks"])==9 and len(raw["source_identities"])==10, "source count")
    for name, ref in review["source_checks"].items():
        f = Path(name)
        source = (old if f.is_relative_to(SCI) else core)/f
        val = info(source.read_bytes())
        ck(val==ref and dict(val,role="scientific_source")==raw["source_identities"]["science_repo/"+name]
           and val["sha256"]==v1["memory"]["bindings"][f.name], "recorded script digest")
        sources[f.name] = val["sha256"]
    ck(agg["source_sha256"]=={k:v for k,v in sources.items() if k not in ("config.py","model.py")}, "seven scripts")
    book = agg["source"]
    ck(book["original_sha256"]==spec["source_sha256"] and
       dict(bytes=book["original_bytes"],sha256=book["original_sha256"],role="private_original_text")
       in raw["source_identities"].values(), "book metadata")
    arms = []
    for arm, other in zip(agg["runs"],review["runs"],strict=True):
        name = arm["profile"]
        t = arm["training"]
        tag = "results/"+name+"_mean_2931"
        config = read(here/(tag+"_config.json"))
        probe = read(here/(tag+"_probe/MEMORY_PROBE.json"))
        ck(probe==arm["probe"] and config==arm["profile_configuration"] and
           arm["config_file_sha256"] == files[tag+"_config.json"][1] == probe["config_file_sha256"] and
           t["checkpoint_sha256"] == config["checkpoint_sha256"] == probe["checkpoint_sha256"] and
           config["configuration_sha256"] == probe["configuration_sha256"], "three-way binding")
        ck(arm["execution_passed"] and arm["independent_probe_exit_code"]==0 and t["arm"]==name+"_mean" and
           t["seed"]==arm["seed"]==2931 and t["selected_checkpoint_has_trained_all_three_groups"] and
           t["first_update_gradient"]["missing_or_nonfinite"]==[], "training")
        ck(probe["source_sha256"]==book["original_sha256"] and probe["all_lags_retained"] and
           probe["teacher_forced_common_future"] and not probe["prefix_graph_detached"] and
           probe["initial_state_difference_linf_by_layer"] == probe["lags"][0]["state_difference_linf_by_layer"]
           and probe["configuration_bound_reload"] and
           probe["prefix_ranges"] == "64 bytes at offset 512 of training chapters I and II" and
           probe["common_future_range"] == "273 bytes at offset 576 of training chapter I", "probe ranges")
        ck(read(here/(tag+"_probe.stdout.log"))==dict(configuration_bound_reload=True,lag_count=6,
           configuration_sha256=probe["configuration_sha256"]), "reload stdout")
        warn = (here/(tag+"_probe.stderr.log")).read_bytes()
        ck(review["probe_warning_checks"][name] == dict(info(warn),preserved=True) and
           b"Converting a tensor with requires_grad=True to a scalar" in warn, "reported warning")
        ck(other == dict(profile=name, parameters=t["parameters"], selected_step=t["selected_step"],
            arm_elapsed_seconds=t["elapsed_seconds"], checkpoint_sha256=t["checkpoint_sha256"],
            config_file_sha256=probe["config_file_sha256"], training_token_updates=t["train_token_updates"],
            independent_probe_seconds=arm["independent_probe_seconds"], independent_reload_and_generation=True,
            test_bits_per_byte=t["test"]["bits_per_byte"], test_nll_nats_per_byte=t["test"]["nll_nats_per_byte"],
            test_chunk_entropic_risk_nats=t["test"]["chunk_entropic_risk_nats"], all_six_lag_records=probe["lags"]),
            "cross-record comparison")
        for item in [t["test"]]+[r["validation"] for r in t["validation_history"]]:
            ck(item["risk_beta"]==2 and item["state_reset"]=="each nonoverlapping chunk"
               and item["tail_chunks_in_risk_have_equal_weight"], "metric contract")
        g = probe["generation"]
        ck(g["recurrent_state_reused_for_every_generated_byte"] and
           g["prompt_sha256"] not in [x["prompt_sha256"] for x in t["generations"]], "separate prompt")
        lags = []
        for event in probe["lags"]:
            ck(event["prefix_embedding_gradient_nonzero"] and event["suffix_target_bytes"]==16, "probe targets")
            lags.append([event[k] for k in ("lag_tokens","suffix_nll_nats","state_difference_linf_by_layer",
                        "logit_difference_linf","prefix_embedding_gradient_squared_l2","initial_state_gradient_squared_l2")])
        arms.append(dict(name=name,training_s=t["elapsed_seconds"],probe_s=arm["independent_probe_seconds"],
             steps=t["selected_step"], parameters=t["parameters"], trained_targets=t["train_token_updates"],
             selected_bytes=t["checkpoint_bytes"], checkpoint=t["checkpoint_sha256"], config=arm["config_file_sha256"],
             config_identity=probe["configuration_sha256"], times=config["initial_zero_input_duration_ranges"],
             seed=arm["seed"], lags=lags, gradient=t["first_update_gradient"]["squared_l2_by_group"],
             change=t["selected_parameter_change"]["squared_l2_by_group"],
             prefix_future_ids=[probe[k+"_sha256"] for k in ("prefix_a","prefix_b","common_future")],
             generation=[g[k] for k in ("sample_seed","generated_bytes","utf8_replacement_characters")],
             history=[[e["step"],e["validation"]["nll_nats_per_byte"],e["validation"]["target_bytes"],
                       e["validation"]["chunks"]] for e in t["validation_history"]],
             test=[t["test"][k] for k in ("nll_nats_per_byte","bits_per_byte","target_bytes","chunks",
                  "chunk_mean_nll_nats","chunk_entropic_risk_nats","chunk_p90_nll_nats")]))
    ck(raw["scientific_phase_seconds"]==review["scientific_phase_seconds"] and
       agg["elapsed_seconds"]==review["aggregate_elapsed_seconds"], "time")
    events = [json.loads(x) for x in (here/"logs/memory.stdout.log").read_bytes().splitlines()]
    ck(len(events)==15, "events")
    return dict(commit=HEAD, index=INDEX, previous_commit=v1["commit"],
           publication_prior=publication["previous_natural_publication_main"], files=files,
           archive_sha256=review["archive_sha256"], pilot_projection=PILOT, sources=sources,
           freeze=raw["protocol_sha256"], spec=protocol["profile_preregistration_sha256"],
           prior_receipt=basis["pilot_run_receipt_sha256"], prior_times=[oldrun["steps"][0]["elapsed_seconds"],oldrun["elapsed_seconds"]],
           recipe=raw["configuration"], probes=protocol["post_training"], planned_threads=protocol["threads"],
           profiles=[[a["name"],a["dt_min"],a["dt_max"]] for a in spec["arms"]],
           horizons=spec["arms"][2]["boundary_efolding_horizon_logspace"], shift=spec["arms"][2]["layer_channel_circular_shift"],
           timeout=protocol["budget"]["scientific_timeout_seconds"], split_targets=review["split_target_counts"],
           book=[book["original_bytes"],book["original_sha256"]], chapters=v1["chapter_ranges"], splits=book["splits"],
           bigram=agg["baseline_bigram"]["test"]["nll_nats_per_byte"], arms=arms,
           pilot=[[r["arm"],r["seed"],r["selected_step"],r["train_token_updates"],r["test"]["nll_nats_per_byte"]]
                  for r in oldagg["runs"]],
           elapsed=[interim["elapsed_seconds"],agg["elapsed_seconds"],raw["scientific_phase_seconds"],raw["elapsed_seconds"]],
           log_seconds=[v["elapsed_seconds"] for v in events if v["event"]=="validation"])


if __name__ == "__main__":
    p=ArgumentParser()
    for label in ("current","previous","core","pilot"):
        p.add_argument(label,type=Path)
    args=p.parse_args()
    print(json.dumps(project(args.current,args.previous,args.core,args.pilot),sort_keys=True,indent=2))
