"""One complete model, using a pinned old short prefix and bounded new ranges."""
from pathlib import Path
from urllib.parse import quote
import hashlib
from recovery_common import stable,parse,sha,exclusive,full_identity,download as full_download
from prior_inputs import admit
from range_assets import download as range_download

def run(g):
    previous=admit(g,"model")
    api_raw=stable(g.source/"MODEL_API.original.json",65536)
    if sha(api_raw)!=g.plan["model"]["api_sha256"]:raise ValueError("original model API")
    api=parse(api_raw);rows=api["siblings"]
    if (api["id"]!=g.plan["model"]["id"] or api["sha"]!=g.plan["model"]["revision"]
        or api["private"] is not False or api["gated"] is not False or len(rows)!=15):
        raise ValueError("frozen public model identity")
    old=Path(g.plan["original_model_root"]);assets=g.root/"assets";assets.mkdir(mode=0o700)
    observed=parse(stable(g.source/"DESKTOP_ASSET_CHECK.original.json",65536))
    present={r["name"] for r in observed["assets"] if r.get("original_hash_matches") is True}
    result={};small_gets=0;copied_count=0;ranged_assets=0
    g.range_get_requests=0;g.range_head_requests=0;g.range_transient_retries=0
    for row in rows:
        name=row["rfilename"];path=assets/name;origin=old/name;g.gate()
        if name in present:
            raw=stable(origin,65536)
            if len(raw)!=row["size"] or hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=row["blobId"]:
                raise ValueError("retained small asset changed")
            result[name]=exclusive(path,raw);copied_count+=1
            g.event("original_small_asset_copied",result[name])
        else:
            if origin.exists() or origin.is_symlink():
                raise ValueError("new original asset requires fresh binding; do not duplicate")
            url="https://huggingface.co/"+api["id"]+"/resolve/"+api["sha"]+"/"+quote(name,safe="/")
            kw={"expected_sha256":row.get("lfs",{}).get("sha256"),
                "expected_git":None if "lfs" in row else row["blobId"]}
            if row["size"]>g.plan["range"]["threshold_bytes"]:
                prefix=previous["prefix"] if name=="model.safetensors" else None
                if prefix is not None and (Path(prefix["path"])!=previous["root"]/"assets"/"model.safetensors.partial"
                    or prefix["final_full_bytes"]!=row["size"] or prefix["final_full_sha256"]!=kw["expected_sha256"]):
                    raise ValueError("original partial and full fixed model binding")
                result[name]=range_download(g,url,path,row["size"],prefix=prefix,**kw);ranged_assets+=1
            else:
                small_gets+=1;result[name]=full_download(g,url,path,row["size"],**kw)
    names={p.relative_to(assets).as_posix() for p in assets.rglob("*") if p.is_file()}
    if names!={r["rfilename"] for r in rows}:raise ValueError("exact complete fifteen assets")
    for row in rows:
        current=full_identity(assets/row["rfilename"],row["size"])
        if current["sha256"]!=result[row["rfilename"]]["sha256"] or current["bytes"]!=row["size"]:
            raise ValueError("final model identity")
    if copied_count!=7 or small_gets!=5 or ranged_assets!=3:
        raise ValueError("fixed asset acquisition partition")
    for prefix in (previous["prefix"],previous["binding"]["legacy_model_prefix"]):
        if full_identity(prefix["path"],prefix["bytes"])!={"bytes":prefix["bytes"],"sha256":prefix["sha256"]}:
            raise ValueError("original partial changed during new work")
    return {"schema":"hepta.fresh.model-assets-restored.v3","model_root":str(assets),
        "model_revision":api["sha"],"members":result,"members_count":15,
        "small_originals_copied":copied_count,"small_full_get_attempts":small_gets,
        "ranged_assets":ranged_assets,"range_get_attempts":g.range_get_requests,
        "range_head_attempts":g.range_head_requests,"authorized_transient_retry_decisions":g.range_transient_retries,
        "old_prefix_bytes_reused":previous["prefix"]["bytes"],
        "model_instances_created":1,"model_imports":0,"science_calls":0,
        "old_failed_attempt_preserved":True,"original_partial_unchanged":True,
        "same_offset_retries_only_after_zero_progress":True,"final_complete_fixed_hashes_verified":True}
