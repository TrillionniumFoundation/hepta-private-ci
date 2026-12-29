"""One complete desktop asset copy at the fixed published revision."""
from pathlib import Path
from urllib.parse import quote
import hashlib
import os
from recovery_common import stable,parse,sha,exclusive,full_identity,download

def run(g):
    api_raw=stable(g.source/"MODEL_API.original.json",65536)
    if sha(api_raw)!=g.plan["model"]["api_sha256"]:raise ValueError("original model API")
    api=parse(api_raw);rows=api["siblings"]
    if (api["id"]!=g.plan["model"]["id"] or api["sha"]!=g.plan["model"]["revision"]
        or api["private"] is not False or api["gated"] is not False or len(rows)!=15):
        raise ValueError("frozen public model identity")
    old=Path(g.plan["original_model_root"]);assets=g.root/"assets";assets.mkdir(mode=0o700)
    observed=parse(stable(g.source/"DESKTOP_ASSET_CHECK.original.json",65536))
    expected_present={r["name"] for r in observed["assets"] if r.get("original_hash_matches") is True}
    result={};network_count=0;copied_count=0
    for row in rows:
        name=row["rfilename"];p=assets/name;origin=old/name;g.gate()
        if name in expected_present:
            raw=stable(origin,65536)
            if len(raw)!=row["size"] or hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=row["blobId"]:
                raise ValueError("retained small asset changed")
            result[name]=exclusive(p,raw);copied_count+=1
            g.event("original_small_asset_copied",result[name])
        else:
            if origin.exists() or origin.is_symlink():raise ValueError("new original asset requires fresh binding; do not duplicate")
            network_count+=1
            result[name]=download(g,"https://huggingface.co/"+api["id"]+"/resolve/"+api["sha"]+"/"+quote(name,safe="/"),
                p,row["size"],expected_sha256=row.get("lfs",{}).get("sha256"),
                expected_git=None if "lfs" in row else row["blobId"])
    all_names={p.relative_to(assets).as_posix() for p in assets.rglob("*") if p.is_file()}
    if all_names!={r["rfilename"] for r in rows}:raise ValueError("exact complete fifteen assets")
    for row in rows:
        identity=full_identity(assets/row["rfilename"],row["size"])
        if identity["sha256"]!=result[row["rfilename"]]["sha256"] or identity["bytes"]!=row["size"]:raise ValueError("final model identity")
    return {"schema":"hepta.fresh.model-assets-restored.v1","model_root":str(assets),
        "model_revision":api["sha"],"members":result,"members_count":15,
        "network_requests":network_count,"small_originals_copied":copied_count,
        "model_instances_created":1,"model_imports":0,"science_calls":0,
        "old_asset_failure_preserved":True,"old_encoder_success_not_replayed":True}
