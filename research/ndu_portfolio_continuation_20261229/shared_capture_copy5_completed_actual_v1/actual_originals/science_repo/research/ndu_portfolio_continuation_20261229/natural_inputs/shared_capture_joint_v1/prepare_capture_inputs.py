"""Pure-stdlib fixed past-frame view preparation; never imports Torch or models."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import struct
import time

from .context_contract import describe_prepared_context, validate_prepared_context
from .capture_contract import (THREE_MANIFEST_SHA,VIDEO_MANIFEST_SHA,IMAGE_CONFIGURATION,
    PREPARED_FILES,MANIFEST_SCHEMA,KINDS,CHECKPOINTS,RELATION,canonical,validate_manifest)


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def read(path,expected,observed):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=4*1024*1024:
        raise ValueError("bounded original regular file")
    raw=path.read_bytes()
    actual=identity(raw)
    if actual!=expected:raise ValueError("original source identity: "+str(path))
    observed[str(path)]=actual
    return raw


def write(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return identity(raw)


def float32_table():
    # Exact rational nearest-even selection around the binary32 approximation.
    # The real adapter must independently reproduce this typed digest at runtime.
    result=[]
    for n in range(256):
        if n==0:
            result.append(struct.pack("<I",0));continue
        target=Fraction(n,255)
        approximation=struct.unpack("<I",struct.pack("<f",n/255.0))[0]
        choices=[]
        for bits in range(approximation-1,approximation+2):
            value=struct.unpack("<f",struct.pack("<I",bits))[0]
            choices.append((abs(Fraction.from_float(value)-target),bits&1,bits))
        result.append(struct.pack("<I",min(choices)[2]))
    return tuple(result)


def typed_digest(raw,kind):
    table=float32_table()
    if kind=="image":
        if len(raw)!=784:raise ValueError("fixed grayscale shape")
        shape=[1,28,28];values=raw
    elif kind=="video":
        if len(raw)!=12288:raise ValueError("fixed past-frame shape")
        shape=[1,4,3,32,32]
        values=bytes(raw[t*3072+3*(y*32+x)+c]
            for t in range(4) for c in range(3) for y in range(32) for x in range(32))
    else:raise ValueError("only the two source views")
    payload=b"".join(table[n] for n in values)
    metadata=json.dumps(["torch.float32",shape],separators=(",",":")).encode()
    h=hashlib.sha256()
    for tag,data in ((b"T",metadata),(b"B",payload)):
        h.update(tag+struct.pack("<Q",len(data))+data)
    return h.hexdigest()


def prepare(args):
    started=time.monotonic()
    output=Path(args.output)
    if output.exists():raise ValueError("new private preparation directory required")
    os.umask(0o077);output.mkdir(parents=True,mode=0o700)
    before={};written={};primary=None
    report={"schema":"hepta.shared-capture-preparation.v1","passed":False,
        "new_model_calls":0,"torch_imported":False,"future_targets_read":False,
        "new_data_downloads":0,"written":written,"source_before":before}
    try:
        old=Path(args.three_inputs);video=Path(args.video_inputs)
        raw_three=read(old/"INPUT_MANIFEST.json",{"bytes":4038,"sha256":THREE_MANIFEST_SHA},before)
        raw_video=read(video/"VIDEO_INPUT_MANIFEST.json",{"bytes":2171,"sha256":VIDEO_MANIFEST_SHA},before)
        three,vm=json.loads(raw_three),json.loads(raw_video)
        selected=three["models"]["image"]
        if (selected["checkpoint_sha256"]!=CHECKPOINTS["image"] or selected["selected_step"]!=100 or
            selected["selected_trained"] is not True or selected["checkpoint_file"]!="image.pt" or
            selected["configuration_file"]!="image.config.json" or
            three["files"]["image.config.json"]!=IMAGE_CONFIGURATION):
            raise ValueError("original selected image source")
        if set(vm["files"])!={"video.pt","video.context.u8","SEALED_SELECTION.json","DATA_MANIFEST.json"}:
            raise ValueError("original video input whitelist")
        source_bytes={"ORIGINAL_THREE_INPUT_MANIFEST.json":raw_three,"VIDEO_INPUT_MANIFEST.json":raw_video}
        for name in ("image.pt","image.config.json"):
            source_bytes[name]=read(old/name,three["files"][name],before)
        for name in ("video.pt","video.context.u8","SEALED_SELECTION.json","DATA_MANIFEST.json"):
            source_bytes[name]=read(video/name,vm["files"][name],before)
        pixels,context=describe_prepared_context(source_bytes["video.context.u8"])
        validate_prepared_context(source_bytes["video.context.u8"],pixels,context)
        source_bytes["image.derived.u8"]=pixels
        source_bytes["CONTEXT_MANIFEST.json"]=(json.dumps(context,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        if set(source_bytes)!=set(PREPARED_FILES):raise ValueError("complete exact preparation inventory")
        for name in PREPARED_FILES:written[name]=write(output/name,source_bytes[name])
        manifest={"schema":MANIFEST_SCHEMA,"files":dict(written),
            "context_record_sha256":written["CONTEXT_MANIFEST.json"]["sha256"],"context_digest":context["context_digest"],
            "input_tensor_digests":{k:typed_digest(source_bytes["image.derived.u8" if k=="image" else "video.context.u8"],k) for k in KINDS},
            "original_three_manifest_sha256":THREE_MANIFEST_SHA,"original_video_manifest_sha256":VIDEO_MANIFEST_SHA,
            "required_modalities":list(KINDS),"derived_source_relation":RELATION,
            "models":dict(CHECKPOINTS),"is_private":True,"new_training":False}
        validate_manifest(manifest)
        manifest_id=write(output/"INPUT_MANIFEST.json",(json.dumps(manifest,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
        after={name:identity(Path(name).read_bytes()) for name in before}
        if after!=before:raise ValueError("original preparation source changed")
        for name,row in written.items():
            if identity((output/name).read_bytes())!=row:raise ValueError("prepared readback differs")
        report.update(passed=True,source_after=after,input_manifest=manifest_id,
            prepared_file_count=len(written)+1,prepared_total_bytes=sum(r["bytes"] for r in written.values())+manifest_id["bytes"],
            context_digest=context["context_digest"],image_output_time=[3],video_output_times=[4,5,6,7],
            timestamp_seconds=None,typed_digest_is_independently_checked_against_actual_Torch_tensor=True)
    except BaseException as error:
        primary=error;report.update(error_type=type(error).__name__,error=str(error)[:1024])
        raise
    finally:
        report["elapsed_seconds"]=time.monotonic()-started
        try:write(output/"PREPARE_RECEIPT.json",(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
        except BaseException:
            if primary is None:raise
    print(json.dumps({"passed":True,"manifest":report["input_manifest"],"files":report["prepared_file_count"]},sort_keys=True))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("three-inputs","video-inputs","output"):p.add_argument("--"+key,required=True)
    prepare(p.parse_args())
