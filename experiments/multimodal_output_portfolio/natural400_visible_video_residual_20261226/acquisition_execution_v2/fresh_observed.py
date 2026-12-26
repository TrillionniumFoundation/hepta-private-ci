"""Read only actual observed payloads and actual embeddings; no target capability."""
from hashlib import sha256
from fresh_io import parse,checked

def observations(root,manifest_raw,manifest_sha):
    if type(manifest_raw) is not bytes or sha256(manifest_raw).hexdigest()!=manifest_sha:
        raise ValueError("Frozen complete observed manifest")
    manifest=parse(manifest_raw)
    if manifest.get("schema")!="natural400.fresh-observed-media.v2" or len(manifest["rows"])!=16 or manifest.get("target_path_or_annotation_in_manifest") is not False:
        raise ValueError("All sixteen observed-only rows")
    rows=[];groups=set();ids=set()
    for index,row in enumerate(manifest["rows"]):
        if set(row)!={"ordinal","episode_id","group_id","inputs","private_target_commitment"} or row["ordinal"]!=index:
            raise ValueError("Exact observed metadata shape")
        if row["group_id"] in groups or row["episode_id"] in ids or len(row["inputs"])!=4:
            raise ValueError("Distinct prospective groups and complete modalities")
        groups.add(row["group_id"]);ids.add(row["episode_id"])
        for mode,desc in enumerate(row["inputs"]):
            if desc["name"]!="observed/%02d/%d.raw"%(index,mode):raise ValueError("Observed file namespace only")
        actual=tuple(checked(root,d,2*1024**2) for d in row["inputs"])
        rows.append((actual,row))
    return tuple(rows),manifest

def embedding_words(root,manifest_raw,manifest_sha,observed_manifest_sha):
    if type(manifest_raw) is not bytes or sha256(manifest_raw).hexdigest()!=manifest_sha:
        raise ValueError("Frozen successful fresh encoder manifest")
    manifest=parse(manifest_raw)
    if (manifest.get("schema")!="natural400.fresh-embeddings.v2"
        or manifest.get("observed_manifest_sha256")!=observed_manifest_sha
        or len(manifest["rows"])!=16 or manifest.get("actual_foundation_forwards")!=64):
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
