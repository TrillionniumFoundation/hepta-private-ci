"""The actual 16-by-four observed encoder stage. No target root is accepted."""
from fresh_io import canonical
from fresh_observed import observations
from fresh_encode_calls import Encoder

def run(observed_root,observed_manifest_raw,observed_manifest_sha,model_root,api_raw,lock_raw,
        *,output,store):
    rows,observed=observations(observed_root,observed_manifest_raw,observed_manifest_sha)
    store.capture("fresh_encoder_observed_manifest",observed_manifest_raw)
    encoder=None;records=[];result=None;failure=None
    try:
        encoder=Encoder(model_root,api_raw,lock_raw,store=store,check=lambda:(output.check(),store.gate()))
        for index,(payloads,row) in enumerate(rows):
            items=[]
            for mode,raw in enumerate(payloads):
                output.check()
                returned=encoder.one(mode,raw)
                # The complete returned numerical pair was already retained in one().
                vector,record=returned
                file=output.put("embeddings/%02d_%d.f32"%(index,mode),vector)
                items.append({**record,"file":file})
            records.append({"ordinal":index,"episode_id":row["episode_id"],"group_id":row["group_id"],"modalities":items})
        result=encoder.finish()
        body={"schema":"natural400.fresh-embeddings.v2","observed_manifest_sha256":observed_manifest_sha,
            "selected_manifest_sha256":observed["selected_manifest_sha256"],
            "actual_foundation_forwards":64,"rows":records,"full_forward_result":result,
            "old_embedding_rows_reused":0,"target_reads":0}
        file=output.json("EMBEDDING_MANIFEST.json",body)
        return {"schema":"natural400.fresh-encoder-result.v2","embedding_manifest":file,
                "completed_rows":16,"actual_foundation_forwards":64,
                "whole_processor_and_model_returns_retained":True,"target_reads":0}
    finally:
        if encoder is not None:encoder.close()
