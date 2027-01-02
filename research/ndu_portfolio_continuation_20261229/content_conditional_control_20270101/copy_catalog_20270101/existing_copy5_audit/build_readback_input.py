"""Assemble exact published audit inputs locally; contains historical private locators."""
import argparse
import hashlib
import json
import os
from pathlib import Path


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive-root",type=Path,required=True)
    p.add_argument("--readback",type=Path,required=True)
    p.add_argument("--catalog28-result",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if not a.output.name.endswith(".private.json"): raise ValueError("explicit private assembly filename")
    report=json.loads(a.readback.read_bytes())
    if report["schema"]!="hepta.copy5-reuse-independent-readback.v1" or not report["passed"]:
        raise ValueError("the exact published readback")
    root=a.archive_root.resolve(strict=True); rows=[]; total=0
    for pin in report["original_identities"]:
        path=(root/pin["path"]).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size>1048576:
            raise ValueError("bounded archive member")
        raw=path.read_bytes(); total+=len(raw)
        if identity(raw)!={k:pin[k] for k in ("bytes","sha256","git_blob")}:
            raise ValueError("changed original:"+pin["path"])
        rows.append(dict(pin,text=raw.decode("utf-8")))
    raw=a.catalog28_result.read_bytes()
    if identity(raw)!=report["new_28c6_result"] or total+len(raw)>4194304:
        raise ValueError("exact original 28c6 result and bounded total")
    packet={"schema":"hepta.copy5-reuse-audit-input.v1","fixed_ref":report["fixed_ref"],
            "entries":rows,"new28_result":dict(report["new_28c6_result"],text=raw.decode("utf-8"))}
    data=json.dumps(packet,ensure_ascii=False).encode()
    fd=os.open(a.output,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
    print(json.dumps(dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                          source_records=len(rows),science_calls=0)))


if __name__=="__main__": main()
