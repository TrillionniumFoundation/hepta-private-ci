"""Consume the externally observed temporary custody checkpoint, then one frozen phase.

This file does not authenticate arbitrary JSON. The trusted operator separately
observes the immutable public Git blob and retains that tool result before it
writes the checkpoint. No numerical call is replayed on an unknown outcome.
"""
import argparse
import hashlib
import json
from pathlib import Path
from . import qualify, raw


def identity(path):
    data=path.read_bytes()
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=("main","cold"))
    parser.add_argument("--base",type=Path,required=True)
    parser.add_argument("--hepta",type=Path,required=True)
    args=parser.parse_args()
    base=args.base.resolve(strict=True)
    prepared=base/"prepared_v3"
    checkpoint=json.loads((base/"CUSTODY_V3_VERIFIED.json").read_bytes())
    private_archive=base/"HCSN_Lattice_Stopping_Native_Frozen_Plan_v3_Private_20261231_56618.zip"
    public_record=base/"FROZEN_PUBLIC_v3.json"
    if (checkpoint.get("schema")!="hepta.lattice-native-temporary-custody.v3"
            or checkpoint.get("public_readback_equal") is not True
            or checkpoint.get("library_status")!="pending"
            or checkpoint.get("private_archive")!=identity(private_archive)
            or checkpoint.get("public_record")!=identity(public_record)
            or checkpoint.get("protocol")!=identity(prepared/"PROTOCOL.json")
            or checkpoint.get("source_id")!=raw.SOURCE_ID):
        raise ValueError("complete observed temporary custody binding required")
    blob=checkpoint.get("public_git_blob")
    if type(blob) is not str or len(blob)!=40 or any(c not in "0123456789abcdef" for c in blob):
        raise ValueError("exact observed immutable Git blob identity required")
    preflight=json.loads((base/"preflight_v3/RESULT.json").read_bytes())
    if preflight.get("status")!="passed" or preflight.get("source_id")!=raw.SOURCE_ID:
        raise ValueError("matching admitted Core required")
    result=qualify.phase(prepared,args.hepta,base/"executed",args.phase)
    print(json.dumps(result,sort_keys=True),flush=True)


if __name__=="__main__":
    main()
