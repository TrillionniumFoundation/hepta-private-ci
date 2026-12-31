"""Assemble a saved JSON original only; no candidate/reference import or call."""
import argparse
import hashlib
import json
import os
from pathlib import Path

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--destination",required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    spec=json.loads((root/"READONLY_SPLIT_MANIFEST_V1.json").read_bytes())
    pieces=[]
    offset=0
    for part in spec["parts"]:
        name=Path(part["path"])
        if name.is_absolute() or ".." in name.parts:
            raise ValueError("relative part path required")
        raw=(root/name).read_bytes()
        if len(raw)>196608 or part["offset"]!=offset or pin(raw)!={k:part[k] for k in ("bytes","sha256")}:
            raise ValueError("part binding failed")
        pieces.append(raw)
        offset+=len(raw)
    raw=b"".join(pieces)
    if pin(raw)!=spec["original"]:
        raise ValueError("original binding failed")
    destination=Path(args.destination)
    fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if destination.read_bytes()!=raw:
        raise ValueError("written original readback failed")
    print(json.dumps({"saved":str(destination),**pin(raw),"numerical_calls":0}))

if __name__=="__main__":
    main()

