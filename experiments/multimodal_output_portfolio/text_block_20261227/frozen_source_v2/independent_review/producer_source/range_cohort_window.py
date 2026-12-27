"""One newly paid original remaining window; no selector, HEAD, or index-zero replay."""
from hashlib import sha256
from fresh_io import canonical
from range_file import AvRangeProxy,error
from range_resumable import ResumableRangeCache as RangeCache
from range_window_once import Captures,CodecRecorder,extract_retained

def run(source,row,*,av,np,codec,output,producer_identity,seed,recovery_report):
    required={"source_profile","source_manifest_sha256","source_commit","publication_sha256","input_binding_sha256"}
    if type(producer_identity) is not dict or set(producer_identity)!=required:
        raise ValueError("Actual separate Range producer identity")
    if producer_identity["source_profile"]!="natural400.remaining-range-window-source.v3":
        raise ValueError("New producer profile, never the old full-GET manifest")
    for key in ("source_manifest_sha256","publication_sha256","input_binding_sha256","source_commit"):
        value=producer_identity[key];length=40 if key=="source_commit" else 64
        if type(value) is not str or len(value)!=length or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("Actual source/publication/input SHA binding")
    virtual="range-pinned:"+source["episode_id"]
    keep=Captures(output);cache=None;proxy=None;recorded_codec=CodecRecorder(codec,keep)
    failed=None;returned=None
    try:
        keep.capture("retained_original_window",row)
        if row["id"]!=source["episode_id"] or row["candidate_index"]!=source["selection_index"] or row["source_url"]!=source["url"]:
            raise ValueError("Original fixed remaining window")
        output.json("private/SELECTED_FIRST_WINDOW.json",row)
        if (type(recovery_report) is not dict
            or recovery_report["fixed_selection_index"]!=source["selection_index"]
            or recovery_report["seed_identity"]!=(None if seed is None else seed["identity"])):
            raise ValueError("Actual prior-failure admission and imported byte identity")
        cache=RangeCache(source,output,seed=seed)
        proxy=AvRangeProxy(av,cache)
        keep.capture("extract_request",{"virtual_path":virtual,"row":row,"source":source})
        returned=extract_retained(virtual,row,proxy,np,recorded_codec,output.check,keep)
        # Complete returned payloads already durable before these postconditions.
        inputs,targets,trace=returned
        if len(inputs)!=4 or len(targets)!=4 or any(type(v) is not bytes for v in (*inputs,*targets)):
            raise ValueError("All four observed and target payloads")
        if proxy.open_attempts!=2 or proxy.open_returns!=2:
            raise ValueError("One original video and one original audio container")
        if recorded_codec.attempts!=8 or len(recorded_codec.returns)!=8:
            raise ValueError("Original eight pack/decode calls")
        expected_modes=list(range(4))*2
        for item,mode,raw in zip(recorded_codec.returns,expected_modes,targets+inputs):
            if item["mode"]!=mode or item["raw_sha256"]!=sha256(raw).hexdigest() or item["value"][0] is not True:
                raise ValueError("Actual complete codec return/payload binding")
        input_records=[output.put("public/observed/%d.raw"%m,raw) for m,raw in enumerate(inputs)]
        target_records=[output.put("private/targets/%d.raw"%m,raw) for m,raw in enumerate(targets)]
        private={"row":row,"source":source,"targets":target_records,"trace":trace,"partial_source":cache.state()}
        private_raw=canonical(private)
        private_record=output.put("private/TARGET_RETURN.json",private_raw)
        public={"schema":"natural400.single-ranged-observation.v3","episode_id":source["episode_id"],
                "inputs":input_records,"private_target_commitment":sha256(private_raw).hexdigest(),
                "preparation_identity":dict(producer_identity),
                "original_window_and_codec_source_commit":"2d8e6e5cf45015a10f863017a2c2326cb463ebae",
                "transport_scope":"HTTPS/strong ETag/206 fragment consistency; full publisher MD5 unverified",
                "source_selection_sha256":source["selection_sha256"],"new_foundation_forwards":0,
                "annotations_or_target_paths_in_manifest":False}
        public_record=output.json("public/OBSERVED_MANIFEST.json",public)
        result={"schema":"natural400.remaining-range-window-result.v3","complete":True,"episode_id":source["episode_id"],
                "source":source,"producer_identity":dict(producer_identity),"public_observations":public_record,"private_targets":private_record,
                "container_opens_attempted":proxy.open_attempts,"container_opens_returned":proxy.open_returns,
                "codec_decode_attempted":recorded_codec.attempts,"codec_decode_returned":len(recorded_codec.returns),
                "retained_original_windows":16,"new_window_selector_calls":0,
                "fixed_selection_index":source["selection_index"],"actual_media_windows_extracted":1,
                "video_audit":trace["video"],"audio_audit":trace["audio"],"cache":cache.state(),
                "prior_failed_window_admission":recovery_report,
                "old_full_source_GET_profile_not_executed":True,"whole_source_MD5_unverified":True,
                "new_encoder_calls":0,"model_or_training_calls":0,"reselection":False}
        output.json("RESULT.json",result)
        return result
    except BaseException as exc:
        failed=exc;raise
    finally:
        if proxy is not None:
            try:proxy.close_all()
            except BaseException as exc:
                if failed is None:failed=exc
                else:failed.add_note("Additional virtual-file finalization: "+repr(exc))
        prefix={"capture_index":keep.index,"source":source,
                "cache":None if cache is None else cache.state(),
                "container_opens_attempted":None if proxy is None else proxy.open_attempts,
                "container_opens_returned":None if proxy is None else proxy.open_returns,
                "codec_decode_attempted":recorded_codec.attempts,"codec_decode_returned":len(recorded_codec.returns),
                "extract_returned":returned is not None,
                "partial_decoder_packet_frame_counts_unknown":returned is None,
                "error":None if failed is None else error(failed)}
        try:output.json("ACTUAL_PREFIX.json",prefix)
        except BaseException as exc:
            if failed is None:failed=exc
            else:failed.add_note("Additional prefix finalization: "+repr(exc))
        if failed is not None:raise failed
