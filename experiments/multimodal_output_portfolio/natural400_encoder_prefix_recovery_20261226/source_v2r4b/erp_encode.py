"""Reuse 29 original pairs, pool one retained forward, then run only the 34-call suffix."""
from hashlib import sha256
import os
import time
from fresh_io import parse
from fresh_observed import observations
from fresh_encode_calls import Encoder as OriginalEncoder
import fresh_model_admission as admission
from fresh_tensor_words import tensor_words
from erp_words import need, restore_fixed_tensor
from erp_calls import RecoveryCalls

class SuffixEncoder(OriginalEncoder):
    def __init__(self, model_root, api_raw, lock_raw, *, store, check):
        super().__init__(model_root, api_raw, lock_raw, store=store, check=check)
        # This is a declared logical data offset, never a prepaid local counter.
        self.forward_index = 30
        self.calls = RecoveryCalls(store, check, self.session["torch"], self.session["np"])

    def finish_suffix(self):
        ledger = self.calls.finish()
        need(self.forward_index == 64 and self.towers == {"vision": 17, "audio": 9, "language": 34},
             "Actual remaining 34 forwards and measured new tower hooks")
        s = self.session
        assets = self.calls.measure("final_actual_asset_hash",
                                    admission.asset_identity, s["model_root"], s["api"], self.check)
        self.store.capture("recovery_actual_asset_posthash_return", {"assets_after": assets})
        need(assets == s["assets"], "All actual model bytes remain unchanged")
        observed_sources = {name: admission.stable(s["transformer_root"]/name, 262144)
                            for name in s["transformer_originals"]}
        self.store.capture("recovery_transformer_source_postread_return", observed_sources)
        need(observed_sources == s["transformer_originals"],
             "Actual transformer implementation remains unchanged")
        return {"new_calls": ledger, "new_tower_hooks": dict(self.towers),
                "assets_after": assets, "new_model_parameters_trained": False}

def _record(raw, index, mode, input_sha, towers, origin, file):
    return {"index": index, "mode": mode, "input_sha256": input_sha,
        "raw_f32_sha256": sha256(raw[:3072]).hexdigest(),
        "unit_f32_sha256": sha256(raw[3072:]).hexdigest(),
        "model_revision": admission.MODEL_REV, "towers": towers,
        "all_processor_and_model_named_tensor_values_retained": True,
        "origin": origin, "file": file}

def pending_pool(encoder, prior, fixed, observed_raw):
    p = fixed["pending"]
    s = encoder.session
    torch, np = s["torch"], s["np"]
    need(sha256(observed_raw).hexdigest() == p["input_sha256"],
         "The pending old forward used this exact visible image")
    hidden = restore_fixed_tensor(prior["hidden_raw"], p["hidden"], torch, np)
    mask_source = restore_fixed_tensor(prior["mask_raw"], p["mask"], torch, np)
    # Full reconstructed request words are saved. No processor/model is invoked.
    request = {"model_call_id": 89, "input_sha256": p["input_sha256"],
        "original_failed_model_capture": p["model_capture"],
        "original_failed_normal_job": fixed["normal_job"],
        "input_tensors": tensor_words({"last_hidden_state": hidden, "attention_mask": mask_source}, torch, np),
        "role": "new_pooling_of_one_complete_old_forward"}
    def pooling():
        with torch.inference_mode():
            mask = mask_source.unsqueeze(-1).float()
            pooled = (hidden.float()*mask).sum(1)/mask.sum(1)
            unit = torch.nn.functional.normalize(pooled, p=2, dim=-1)
            return {"mask": mask, "pooled": pooled, "unit": unit}
    result = encoder.calls.call("pooling", request, pooling)
    # These are the original operations and post-return numerical gates.
    if (not bool((result["mask"].sum(1)>0).all()) or not bool(torch.isfinite(result["pooled"]).all())
        or not bool(torch.isfinite(result["unit"]).all()) or float(torch.linalg.vector_norm(result["pooled"]))<=0):
        raise ValueError("Finite nonempty mean pooling and normalization")
    vector = np.stack([result["pooled"][0].cpu().numpy(),
                       result["unit"][0].cpu().numpy()]).astype("<f4")
    raw = vector.tobytes(order="C")
    encoder.store.capture("encoder_f32_return_029", {
        "mode": 1, "input_sha256": p["input_sha256"], "raw_and_unit_f32le": raw, "shape": (2,768),
        "towers_before": None, "towers_after": None,
        "old_forward_hook_counts_not_retained": True,
        "model_origin": {"normal_job": fixed["normal_job"], "capture": p["model_capture"]},
        "new_pooling_call_id": 90})
    if len(raw)!=6144 or not np.isfinite(vector).all() or abs(float(np.linalg.norm(vector[1].astype(np.float64)))-1)>1e-5:
        raise ValueError("Exact finite raw/unit F32 return")
    need(encoder.towers == {"vision": 0, "audio": 0, "language": 0},
         "Pooling did not invoke a model tower")
    descriptor = encoder.calls.flush_pair(29)
    return raw, descriptor

def run(prior, fixed, observed_raw, observed_sha, model_root, api_raw, lock_raw,
        *, output, store, source_identity):
    """One fixed suffix. No target capability, alternate order or automatic retry."""
    data_rows, observed = observations(output.root, observed_raw, observed_sha)
    need(len(data_rows) == 16 and len(prior["pairs"]) == 29,
         "One fixed complete visible cohort and exact original pair prefix")
    records = [{"ordinal": i, "episode_id": row["episode_id"], "group_id": row["group_id"],
                "modalities": []} for i, (_,row) in enumerate(data_rows)]
    for old in prior["pairs"]:
        i, mode = divmod(old["index"], 4)
        need(sha256(data_rows[i][0][mode]).hexdigest() == old["input_sha256"],
             "Copied old pair belongs to unchanged public input")
        file = output.put("embeddings/%02d_%d.f32" % (i,mode), old["raw"])
        records[i]["modalities"].append(_record(old["raw"],old["index"],mode,old["input_sha256"],
                                              old["towers"],old["origin"],file))
    encoder = None
    session_timing = {"attempted":0,"returned":0,"failed":0,"wall_seconds":0.0,"process_cpu_seconds":0.0}
    try:
        # The unchanged loader performs complete prehash, original fixed imports,
        # local-only loading, and original CPU/F32/determinism checks.
        session_timing["attempted"] = 1
        wall,cpu = time.monotonic(),time.process_time()
        try:
            encoder = SuffixEncoder(model_root, api_raw, lock_raw, store=store,
                                    check=lambda: (output.check(),store.gate()))
        except BaseException:
            session_timing["failed"] = 1
            raise
        else:
            session_timing["returned"] = 1
        finally:
            session_timing["wall_seconds"] = time.monotonic()-wall
            session_timing["process_cpu_seconds"] = time.process_time()-cpu
        raw, descriptor = pending_pool(encoder,prior,fixed,data_rows[7][0][1])
        file = output.put("embeddings/07_1.f32",raw)
        origin = {"producer":"new_prefix_recovery_v1","normal_job":source_identity["normal_job"],
            "name":"encoder_f32_return_029","frame":descriptor["receipt"],
            "old_model_capture":fixed["pending"]["model_capture"],
            "new_pooling_call_id":90,"old_forward_hook_delta":None}
        records[7]["modalities"].append(_record(raw,29,1,fixed["pending"]["input_sha256"],None,origin,file))
        for index in range(30,64):
            output.check()
            ordinal,mode = divmod(index,4)
            raw,metadata = encoder.one(mode,data_rows[ordinal][0][mode])
            descriptor = encoder.calls.flush_pair(index)
            need(metadata["index"] == index and metadata["mode"] == mode,
                 "The original one-forward implementation respects the fixed suffix")
            file = output.put("embeddings/%02d_%d.f32" % (ordinal,mode),raw)
            origin = {"producer":"new_prefix_recovery_v1","normal_job":source_identity["normal_job"],
                "name":"encoder_f32_return_%03d"%index,"frame":descriptor["receipt"]}
            records[ordinal]["modalities"].append(_record(raw,index,mode,metadata["input_sha256"],
                                                         metadata["towers"],origin,file))
        need(all(len(row["modalities"]) == 4 for row in records), "All original sixteen rows are now complete")
        suffix = encoder.finish_suffix()
        combined = {"processor":64,"model_forward":64,"pooling":64}
        evidence = {"old_directly_saved_hook_counts":prior["last_saved_hooks"],
            "old_thirtieth_hook_delta":None,"old_thirtieth_expected_from_source_only":{
                "vision":1,"audio":0,"language":1},
            "new_actual_hook_counts":dict(encoder.towers),
            "whole_dataset_hook_counts_fully_observed":False,
            "scope":"No old unrecorded hook count is manufactured from a plan."}
        complete = {"schema":"natural400.encoder-prefix-recovery.complete-return.v1",
            "source":dict(source_identity),"original_status":"FAILED",
            "original_normal_job":fixed["normal_job"],"original_archive":fixed["archive"],
            "original_frames":fixed["frames"],"old_actual_stage_counts":fixed["expected_counts"],
            "new_actual_stage_counts":{role:row["returned"] for role,row in suffix["new_calls"]["counts"].items()},
            "combined_actual_stage_counts":combined,"old_pairs_copied_exactly":29,"new_pairs":35,
            "new_pooling_from_one_saved_forward":1,"new_foundation_forwards":34,
            "combined_foundation_forwards":64,"tower_evidence":evidence,
            "suffix":suffix,"session_load_timing":dict(session_timing),
            "target_reads":0,"model_parameters_trained":False,
            "old_failure_relabelled":False}
        store.capture("encoder_final_assets_and_counts",complete)
        store.flush("final_encoder_assets_and_actual_counts")
        need(store.capture_descriptor("encoder_final_assets_and_counts")["durable"] is True,
             "Final actual encoder return is durable")
        manifest = {"schema":"natural400.prefix-recovered-embeddings.v1",
            "observed_manifest_sha256":observed_sha,
            "selected_manifest_sha256":observed["selected_manifest_sha256"],
            "actual_foundation_forwards":64,"new_foundation_forwards":34,
            "original_complete_forwards_reused":30,"original_f32_pairs_reused":29,
            "rows":records,"full_forward_result":complete,
            "target_reads":0,"source":dict(source_identity),
            "success_producer_is_independent_of_the_failed_original":True}
        file = output.json("EMBEDDING_MANIFEST.json",manifest)
        return {"schema":"natural400.encoder-prefix-recovery.result-body.v1",
            "embedding_manifest":file,"complete_rows":16,"raw_and_unit_pairs":64,
            "new_processor_calls":34,"new_model_forward_calls":34,"new_pooling_calls":35,
            "combined_actual_foundation_forwards":64,"new_foundation_forwards":34,
            "cross_producer_named_returns":257,"whole_dataset_hook_counts_fully_observed":False,
            "target_reads":0,"original_job_status":"FAILED","full_return":complete}
    finally:
        prefix_error = None
        try:
            output.json("ENCODER_ACTUAL_PREFIX.json", {
                "session_constructed": encoder is not None,
                "session_load_timing":dict(session_timing),
                "actual_new_calls": None if encoder is None else encoder.calls.report(),
                "actual_new_hooks": None if encoder is None else dict(encoder.towers),
                "original_job_status": "FAILED", "old_hook_gap_not_filled": True,
                "target_reads": 0})
        except BaseException as error:
            prefix_error = error
        try:
            if encoder is not None:
                encoder.close()
        finally:
            if prefix_error is not None:
                raise prefix_error
