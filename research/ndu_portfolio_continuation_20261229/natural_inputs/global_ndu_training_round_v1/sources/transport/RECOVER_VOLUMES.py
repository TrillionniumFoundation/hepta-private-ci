"""Reassemble one original training ZIP from exact fixed transport volumes.

This utility never imports Torch, deserializes a tensor, or extracts ZIP members.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import zipfile

CAP=4*1024*1024


def identity(path,maximum):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>maximum:
        raise ValueError("bounded regular delivery file")
    digest,size=hashlib.sha256(),0
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):
            size+=len(block);digest.update(block)
    if size!=path.stat().st_size:
        raise ValueError("delivery changed while reading")
    return dict(bytes=size,sha256=digest.hexdigest())


def recover(artifacts,manifest_path,manifest_sha256,group,output):
    artifacts,manifest_path,output=map(Path,(artifacts,manifest_path,output))
    if identity(manifest_path,CAP)["sha256"]!=manifest_sha256:
        raise ValueError("exact actual artifact manifest")
    manifest=json.loads(manifest_path.read_bytes())
    if (manifest["schema"]!="hepta.global-ndu-training-artifact-manifest.v2"
            or manifest["whole_scientific_tree_quiescent_before_io"] is not True):
        raise ValueError("actual bounded same-job archive manifest")
    count=4 if group=="public" else 24 if group=="private" else None
    if count is None:
        raise ValueError("explicit public/private archive group")
    source=manifest["archives"][group]
    delivery=source["delivery"]
    original=delivery["original"]
    if (type(original) is not dict or set(original)!={"bytes","sha256"}
            or type(original["bytes"]) is not int or not 0<=original["bytes"]<=128*1024*1024
            or type(original["sha256"]) is not str or len(original["sha256"])!=64
            or any(c not in "0123456789abcdef" for c in original["sha256"])):
        raise ValueError("bounded retained original byte identity")
    retained=[row for row in manifest["original_archive_identities"] if row["file"]==source["file"]]
    if (len(retained)!=1 or {k:retained[0][k] for k in ("bytes","sha256")}!=original
            or source["is_private"]!=(group=="private") or type(source["archive_complete"]) is not bool
            or delivery["available"] is not True or delivery["fits_fixed_volume_count"] is not True
            or delivery["reassembly_verified"] is not True or len(delivery["volumes"])!=count
            or source["file"]!="training_"+group+"_results.zip"):
        raise ValueError("retained original/delivery identity differs")
    source_fields={k:source[k] for k in ("bytes","sha256") if k in source}
    if ((source["archive_complete"] and source_fields!=original)
            or (source_fields and source_fields!=original)):
        raise ValueError("optional validated-archive identity differs from retained bytes")
    if output.exists() or output.is_symlink() or output.with_suffix(output.suffix+".pending").exists():
        raise ValueError("new reconstruction destination")
    output.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    pending=output.with_suffix(output.suffix+".pending")
    digest,size,unused=hashlib.sha256(),0,False
    with pending.open("xb") as target:
        os.chmod(pending,0o600)
        for i,row in enumerate(delivery["volumes"]):
            name="training_"+group+".volume%02d.zip"%i
            if row["file"]!=name or type(row["used"]) is not bool:
                raise ValueError("fixed ordered volume name/status")
            path=artifacts/name
            if identity(path,CAP)!={k:row[k] for k in ("bytes","sha256")}:
                raise ValueError("actual volume identity")
            with zipfile.ZipFile(path) as archive:
                if archive.namelist()!=(["fragment.bin"] if row["used"] else []):
                    raise ValueError("volume member inventory")
                if row["used"]:
                    if unused or row["original_offset"]!=size:
                        raise ValueError("contiguous original byte coverage")
                    info=archive.getinfo("fragment.bin")
                    if info.file_size>CAP-4096 or info.compress_type!=zipfile.ZIP_STORED:
                        raise ValueError("bounded stored original byte fragment")
                    if archive.testzip() is not None:
                        raise ValueError("volume CRC")
                    raw=archive.read("fragment.bin")
                else:
                    unused=True;raw=b""
                    if row["original_offset"] is not None or row["original_fragment"] is not None:
                        raise ValueError("explicit unused transport volume")
            if row["used"] and dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())!=row["original_fragment"]:
                raise ValueError("original byte fragment SHA")
            if target.write(raw)!=len(raw):
                raise OSError("short reconstructed archive write")
            digest.update(raw);size+=len(raw)
        target.flush();os.fsync(target.fileno())
    actual=dict(bytes=size,sha256=digest.hexdigest())
    if actual!=delivery["original"] or actual!=delivery["reassembled_identity"]:
        raise ValueError("exact original archive reconstruction")
    os.link(pending,output)
    pending.unlink()
    print(json.dumps(dict(output=str(output),identity=actual,is_private=group=="private",
        producer_archive_complete=source["archive_complete"],original_zip_validity_rechecked=False,
        reconstructs_original_bytes_only=True,archive_members_extracted=False,
        tensors_deserialized=False,scientific_calls=0),sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--artifacts",required=True)
    parser.add_argument("--manifest",required=True)
    parser.add_argument("--manifest-sha256",required=True)
    parser.add_argument("--group",required=True,choices=("public","private"))
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    recover(args.artifacts,args.manifest,args.manifest_sha256,args.group,args.output)
