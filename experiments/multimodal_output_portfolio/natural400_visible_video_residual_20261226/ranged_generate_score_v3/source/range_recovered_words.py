"""Recovered F32 input profile; original embedding conversion body is unchanged."""
from hashlib import sha256
from fresh_io import parse,checked

def embedding_words(root,manifest_raw,manifest_sha,observed_manifest_sha):
    if type(manifest_raw) is not bytes or sha256(manifest_raw).hexdigest()!=manifest_sha:
        raise ValueError("Frozen successful fresh encoder manifest")
    manifest=parse(manifest_raw)
    if (manifest.get("schema")!="natural400.prefix-recovered-embeddings.v1"
        or manifest.get("observed_manifest_sha256")!=observed_manifest_sha
        or len(manifest["rows"])!=16 or manifest.get("actual_foundation_forwards")!=64
        or manifest.get("new_foundation_forwards")!=34
        or manifest.get("original_complete_forwards_reused")!=30
        or manifest.get("original_f32_pairs_reused")!=29
        or manifest.get("success_producer_is_independent_of_the_failed_original") is not True
        or manifest.get("full_forward_result",{}).get("tower_evidence",{}).get("whole_dataset_hook_counts_fully_observed") is not False):
        raise ValueError("Exactly the same observed cohort")
    import numpy as np
    output=[]
    for index,row in enumerate(manifest["rows"]):
        if row["ordinal"]!=index or len(row["modalities"])!=4:raise ValueError("Complete encoder row")
        vectors=[]
        for mode,item in enumerate(row["modalities"]):
            if item["mode"]!=mode:raise ValueError("Frozen modality order")
            raw=checked(root,item["file"],6144)
            if len(raw)!=6144 or sha256(raw[3072:]).hexdigest()!=item["unit_f32_sha256"]:
                raise ValueError("Actual complete raw-and-unit F32 words")
            unit=np.frombuffer(raw[3072:],dtype="<f4").astype("<f8")
            if unit.shape!=(768,) or not np.isfinite(unit).all():raise ValueError("Finite actual encoder words")
            vectors.append(unit)
        output.append(np.ascontiguousarray(np.stack(vectors)[None],dtype="<f8"))
    return tuple(output),manifest
