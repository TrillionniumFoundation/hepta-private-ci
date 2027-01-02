"""Assemble the closed interval-chain source set; no numerical imports or execution."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path

NEW={"interval_law.py","interval_node.py","chain_cases.py","qualify_chain.py",
     "PLAN_AND_PROOF_ZH.md","BASIS_PINS.json"}
BASIS={"directed_decimal.py","exact_law.py","unscaled_jvp_v2.py"}


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def read_regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular source required: "+path.name)
    return path.read_bytes()


def main():
    parser=argparse.ArgumentParser()
    for key in ("candidate-root","basis-root","freeze-sha256","output-dir"):
        parser.add_argument("--"+key,required=True)
    args=parser.parse_args()
    candidate,basis=Path(args.candidate_root),Path(args.basis_root)
    raw_freeze=read_regular(candidate/"SOURCE_FREEZE.json")
    if hashlib.sha256(raw_freeze).hexdigest()!=args.freeze_sha256:
        raise ValueError("explicit chain source freeze")
    freeze=json.loads(raw_freeze)
    expected=NEW|{"basis/"+name for name in BASIS}
    if (freeze["schema"]!="hepta.fixed-policy-chain-interval.source.v1"
            or set(freeze["files"])!=expected):
        raise ValueError("closed nine-member source set")
    collected={}
    for name in sorted(expected):
        path=basis/Path(name).name if name.startswith("basis/") else candidate/name
        raw=read_regular(path)
        if identity(raw)!=freeze["files"][name]:
            raise ValueError("exact source identity: "+name)
        if name.endswith(".py"):ast.parse(raw,filename=name)
        collected[name]=raw
    pins=json.loads(collected["BASIS_PINS.json"])
    if pins["frozen_candidate_sha256"]!="c7674a2df3d38b1c7001e36d318f40511398f176d7b8d070206dabefc7a2b831":
        raise ValueError("original c767 basis identity")
    if pins["basis_sources"]!={name:identity(collected["basis/"+name]) for name in BASIS}:
        raise ValueError("basis pins do not match closed source")
    destination=Path(args.output_dir)
    destination.mkdir(mode=0o700,parents=False,exist_ok=False)
    for name,raw in sorted(dict(collected,**{"SOURCE_FREEZE.json":raw_freeze}).items()):
        path=destination/name;path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
    for name,raw in collected.items():
        if read_regular(destination/name)!=raw:
            raise ValueError("assembly readback changed source")
    print(json.dumps({"schema":"hepta.fixed-policy-chain-interval.assembly.v1",
        "source_freeze_sha256":args.freeze_sha256,"files":len(collected),
        "bytes":sum(len(raw) for raw in collected.values()),"ast_only":True,
        "candidate_imported":False,"new_model_calls":0,"new_inverse_solves":0},
        sort_keys=True))


if __name__=="__main__":
    main()
