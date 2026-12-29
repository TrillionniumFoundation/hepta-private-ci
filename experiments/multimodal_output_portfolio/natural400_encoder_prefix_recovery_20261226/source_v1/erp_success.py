"""One complete readback over the new group file, plus immutable old-producer bindings."""
from hashlib import sha256
from pathlib import Path
from fresh_io import canonical, parse, stable
from erp_words import need, identity, decode_capture, pooling_pair_words, exact_tensor_words
from erp_prior import stream_identity
from n4_return_pack import RecordReader, parse_json
from n4_return_reader import _index, _expand_capture

ROLES = ("processor", "model_forward", "pooling")

def _same_frame(saved, capture):
    frame = capture["frame"]
    need({k:saved[k] for k in frame} == frame
         and saved["frame_sequence"] == capture["frame_sequence"],
         "Actual returned descriptor and complete group frame")

def read_success(output_root, encoded, prior, fixed, observed_raw, check):
    root = Path(output_root)
    need(encoded.get("schema") == "natural400.encoder-prefix-recovery.result-body.v1"
         and encoded.get("new_processor_calls") == 34 and encoded.get("new_model_forward_calls") == 34
         and encoded.get("new_pooling_calls") == 35 and encoded.get("complete_rows") == 16
         and encoded.get("raw_and_unit_pairs") == 64 and encoded.get("cross_producer_named_returns") == 257
         and encoded.get("target_reads") == 0 and encoded.get("original_job_status") == "FAILED"
         and encoded.get("whole_dataset_hook_counts_fully_observed") is False,
         "Exact separately successful recovery body")
    descriptor = encoded["embedding_manifest"]
    need(descriptor["name"] == "EMBEDDING_MANIFEST.json", "Fixed recovered embedding file")
    raw = stable(root/"EMBEDDING_MANIFEST.json", 2*1024**2)
    need(identity(raw) == {k:descriptor[k] for k in ("bytes","sha256")}, "Complete manifest original")
    manifest = parse(raw)
    observed = parse(observed_raw)
    need(manifest.get("schema") == "natural400.prefix-recovered-embeddings.v1"
         and manifest.get("observed_manifest_sha256") == sha256(observed_raw).hexdigest()
         and manifest.get("selected_manifest_sha256") == observed["selected_manifest_sha256"]
         and manifest.get("actual_foundation_forwards") == 64
         and manifest.get("new_foundation_forwards") == 34
         and manifest.get("original_complete_forwards_reused") == 30
         and manifest.get("original_f32_pairs_reused") == 29
         and manifest.get("target_reads") == 0 and len(manifest["rows"]) == 16,
         "One exact cross-producer observed cohort, not a replayed first run")
    names = ["encoder_return_%06d_%s" % (n, ROLES[(n-1)%3]) for n in range(90,193)]
    names += ["encoder_f32_return_%03d" % n for n in range(29,64)]
    names += ["encoder_final_assets_and_counts"]
    need(len(names) == 139, "103 new stages + 35 new pairs + final actual counters")
    auxiliary_names = ["fresh_encoder_observed_manifest","recovery_actual_prior_and_storage_identity",
        "encoder_admitted_original_assets","encoder_actual_transformer_sources",
        "encoder_processor_loaded","encoder_model_loading_return",
        "recovery_actual_asset_posthash_return","recovery_transformer_source_postread_return"]
    request_names = ["encoder_request_%06d"%n for n in range(90,193)]
    index = _index(root/"returns")
    need(set(index["captures"]) == set(names+request_names+auxiliary_names)
         and len(index["captures"]) == 250 and len(index["events"]) == 105
         and index["frame_count"] == 355,
         "All 250 captures/105 events are within the complete ACKed new file")
    rr = RecordReader(index["path"])
    new_origins, pooled, stage_rows, intents = [], {}, {}, []
    auxiliary,aux_origins = {},[]
    event_tags=[]
    try:
        for locator in index["events"]:
            check()
            event = parse_json(rr.raw(locator,locator["sha256"]))
            event_tags.append(event["tag"])
            if event["tag"] == "encoder_call_intent":
                intents.append(event["data"])
        need(event_tags == ["encoder_processor_load_intent","encoder_model_load_intent"]+["encoder_call_intent"]*103
             and len(intents) == 103 and [row["id"] for row in intents] == list(range(90,193))
             and [row["local_id"] for row in intents] == list(range(1,104)),
             "Actual local intent sequence, never a planned substitution")
        for name in names:
            check()
            capture = index["captures"][name]
            got = _expand_capture(capture,index,rr)
            data = decode_capture(got)
            need(capture["status"] == "complete", "Only complete original return graphs")
            origin = {"producer":"new_prefix_recovery_v1","name":name,
                      "capture_sequence":capture["capture_sequence"],"frame":capture["frame"],
                      "group_checkpoint":index["durability_checkpoint"]}
            if name.startswith("encoder_return_"):
                n = int(name.split("_")[2]);role = ROLES[(n-1)%3]
                need(type(data) is dict and set(data) == {"id","local_id","role","value"}
                     and data["id"] == n and data["local_id"] == n-89 and data["role"] == role,
                     "Actual logical and local completed return IDs")
                request_name = "encoder_request_%06d"%n
                need(request_name in index["captures"],"Every new return has a complete request")
                request_got = _expand_capture(index["captures"][request_name],index,rr)
                request = decode_capture(request_got)
                need(request.get("logical_id") == n and request.get("local_id") == n-89
                     and request.get("role") == role and intents[n-90]["role"] == role
                     and intents[n-90]["request_capture"] == request_name,
                     "Complete actual new intent/request/return binding")
                request_value = request["request"]
                forward_index = (n-1)//3
                ordinal,mode = divmod(forward_index,4)
                observed_item = observed["rows"][ordinal]["inputs"][mode]
                if role == "processor":
                    observed_bytes = stable(root/observed_item["name"],2*1024**2)
                    need(request_value["mode"] == mode
                         and request_value["actual_observed_bytes"] == observed_bytes
                         and sha256(observed_bytes).hexdigest() == observed_item["sha256"],
                         "Complete actual processor request matches the original public payload")
                elif role == "model_forward":
                    need(request_value["mode"] == mode
                         and request_value["input_sha256"] == observed_item["sha256"]
                         and request_value["model_revision"] == "f9972ac22e696a105c482202646979e33e4b5a1e"
                         and request_value["explicit_extra_model_kwargs"] == {},
                         "Actual model request preserves original modality/input/revision")
                else:
                    need(request_value["input_sha256"] == observed_item["sha256"]
                         and request_value["model_call_id"] == n-1,
                         "Pooling consumes its exact recorded model request")
                    if n == 90:
                        need(request_value["original_failed_model_capture"] == fixed["pending"]["model_capture"]
                             and request_value["original_failed_normal_job"] == fixed["normal_job"]
                             and exact_tensor_words(request_value["input_tensors"]["last_hidden_state"],fixed["pending"]["hidden"])
                                 == prior["hidden_raw"]
                             and exact_tensor_words(request_value["input_tensors"]["attention_mask"],fixed["pending"]["mask"])
                                 == prior["mask_raw"],
                             "The first new operation consumes only the two original tensor byte records")
                stage_rows[n] = {"role":role,"origin":origin}
                if role == "pooling":
                    pooled[(n//3)-1] = pooling_pair_words(data["value"])
            elif name.startswith("encoder_f32_return_"):
                n = int(name.rsplit("_",1)[1]);ordinal,mode = divmod(n,4)
                item = manifest["rows"][ordinal]["modalities"][mode]
                need(data["mode"] == mode and data["shape"] == (2,768)
                     and data["input_sha256"] == item["input_sha256"]
                     == observed["rows"][ordinal]["inputs"][mode]["sha256"],
                     "New vector matches its unchanged original visible input")
                words = data["raw_and_unit_f32le"]
                need(len(words) == 6144 and pooled[n] == words
                     and identity(words) == {k:item["file"][k] for k in ("bytes","sha256")}
                     and sha256(words[:3072]).hexdigest() == item["raw_f32_sha256"]
                     and sha256(words[3072:]).hexdigest() == item["unit_f32_sha256"]
                     and stable(root/item["file"]["name"],6144) == words,
                     "Exact original pooling rows, F32 return, manifest and exported bytes")
                _same_frame(item["origin"]["frame"],capture)
                if n == 29:
                    need(item["towers"] is None and data["towers_before"] is None
                         and data["towers_after"] is None
                         and data["old_forward_hook_counts_not_retained"] is True
                         and data["new_pooling_call_id"] == 90, "Missing old hook evidence remains explicit")
                else:
                    before,after = data["towers_before"],data["towers_after"]
                    delta = {k:after[k]-before[k] for k in before}
                    need(delta == item["towers"] == {"vision":int(mode in (1,3)),
                         "audio":int(mode==2),"language":1}, "Actual new tower hooks")
            else:
                need(canonical(data) == canonical(encoded["full_return"])
                     == canonical(manifest["full_forward_result"]),
                     "Complete saved actual final counters/assets match the exported result")
            new_origins.append(origin)
        for name in auxiliary_names:
            check()
            capture=index["captures"][name]
            auxiliary[name]=decode_capture(_expand_capture(capture,index,rr))
            aux_origins.append({"name":name,"capture_sequence":capture["capture_sequence"],
                                "frame":capture["frame"]})
        need(auxiliary["fresh_encoder_observed_manifest"] == observed_raw
             and auxiliary["recovery_actual_prior_and_storage_identity"]["original_failed_frames"] == fixed["frames"]
             and auxiliary["recovery_actual_prior_and_storage_identity"]["original_failed_archive"] == fixed["archive"]
             and auxiliary["encoder_admitted_original_assets"]["assets"]
                 == auxiliary["recovery_actual_asset_posthash_return"]["assets_after"]
                 == encoded["full_return"]["suffix"]["assets_after"]
             and auxiliary["encoder_actual_transformer_sources"]
                 == auxiliary["recovery_transformer_source_postread_return"],
             "Complete new visible/asset/implementation pre-post originals match")
    finally:
        rr.close()
    need({role:sum(row["role"]==role for row in stage_rows.values()) for role in ROLES}
         == {"processor":34,"model_forward":34,"pooling":35}, "Actual completed new stage counts")
    complete = encoded["full_return"]
    need(complete["old_actual_stage_counts"] == fixed["expected_counts"]
         and complete["new_actual_stage_counts"] == {"processor":34,"model_forward":34,"pooling":35}
         and complete["combined_actual_stage_counts"] == {role:64 for role in ROLES}
         and complete["old_failure_relabelled"] is False and complete["target_reads"] == 0,
         "Cross-producer stage total")
    ledger = complete["suffix"]["new_calls"]
    need(ledger["open_call"] is None and not ledger["logging_errors"]
         and set(ledger["completed_returns"]) == {str(n) for n in range(90,193)},
         "No unmatched current numerical invocation")
    for n,row in stage_rows.items():
        actual = ledger["completed_returns"][str(n)]
        need(actual["logical_id"] == n and actual["local_id"] == n-89
             and actual["role"] == row["role"] and actual["recorded"] is True
             and actual["durable"] is True, "Actually observed local completed-call ledger")
        _same_frame(actual["frame"],index["captures"][actual["capture"]])
    pair_evidence = []
    for ordinal,row in enumerate(manifest["rows"]):
        need(row["ordinal"] == ordinal and row["episode_id"] == observed["rows"][ordinal]["episode_id"]
             and row["group_id"] == observed["rows"][ordinal]["group_id"]
             and len(row["modalities"]) == 4, "Complete unchanged row metadata")
        for mode,item in enumerate(row["modalities"]):
            n = 4*ordinal+mode
            need(item["index"] == n and item["mode"] == mode
                 and item["file"]["name"] == "embeddings/%02d_%d.f32"%(ordinal,mode),
                 "Canonical original embedding namespace")
            words = stable(root/item["file"]["name"],6144)
            need(identity(words) == {k:item["file"][k] for k in ("bytes","sha256")},
                 "Every final pair is a complete original byte file")
            if n < 29:
                old = prior["pairs"][n]
                need(words == old["raw"] and item["input_sha256"] == old["input_sha256"]
                     and item["towers"] == old["towers"] and item["origin"] == old["origin"],
                     "Every reused pair is unchanged, with its old actual origin")
            pair_evidence.append({"index":n,"name":item["file"]["name"],**identity(words),
                                  "producer":item["origin"]["producer"]})
    need(stream_identity(Path(fixed["output"])/"returns/RETURNS.frames",96*1024**2,check)
         == fixed["frames"], "Consumed prior frame snapshot still unchanged")
    need(len(prior["named_returns"]) == 118 and len(new_origins) == 139,
         "Exactly 257 named returns over two explicit original producers")
    return {"schema":"natural400.encoder-prefix-recovery.saved-readback.v1","passed":True,
        "old_named_returns":prior["named_returns"],"new_named_returns":new_origins,
        "cross_producer_named_return_count":257,"pairs":pair_evidence,
        "complete_raw_and_unit_pairs":64,"actual_new_stage_counts":{"processor":34,"model_forward":34,"pooling":35},
        "original_job_status":"FAILED","new_foundation_forward_calls":34,
        "combined_actual_foundation_forward_calls":64,"old_forward_hook_gap":1,
        "complete_dataset_hook_counts_fully_observed":False,
        "new_group_checkpoint":index["durability_checkpoint"],"new_auxiliary_captures":aux_origins,
        "new_complete_capture_count":250,"new_complete_event_count":105,"new_complete_frame_count":355,
        "model_replays_by_reader":0,"target_reads":0}
