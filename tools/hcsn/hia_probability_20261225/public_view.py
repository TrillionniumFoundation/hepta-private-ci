"""Derive path-redacted public observations from retained raw local API records.

The derived views are not fresh executions or MCP issuer receipts.
Raw bytes are kept separately; their SHA-256 identities remain in each view.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re

PRIVATE_PATH = re.compile(r"/(?:home|Users|workspace|tmp|private/var)/[^\s\"']+")
PROFILE = "hepta.hcsn.paired-probability-q30.public-view.v1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def redact(value):
    if isinstance(value, str):
        return PRIVATE_PATH.sub("<PRIVATE_RUNTIME_PATH>", value)
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, dict):
        if any(PRIVATE_PATH.search(str(k)) for k in value):
            raise ValueError("private paths in mapping keys require an explicit stable mapping")
        return {k:redact(v) for k,v in value.items()}
    return value


def encode(value):
    return (json.dumps(value,indent=2,sort_keys=True)+"\n").encode()


def derive(build_bytes, validation_bytes, transform_sha256):
    raw_build, raw_validation = json.loads(build_bytes), json.loads(validation_bytes)
    if raw_validation["native_build_receipt_sha256"] != sha(build_bytes):
        raise ValueError("raw validation/build link differs")
    body = raw_build["native_build"]
    for key, native_key in (
        ("core_sha256","core_sha256"),("object_sha256","object_sha256"),
        ("native_image_sha256","artifact_sha256"),
        ("backend_implementation_sha256","implementation_sha256"),
    ):
        if raw_validation[key] != body[native_key]:
            raise ValueError("raw implementation or artifact link differs: "+key)
    build = copy.deepcopy(raw_build)
    # Retain identity and byte counts of captured tool output, not encoded path text.
    for command in build["commands"]:
        for stream in ("stdout","stderr"):
            data = bytes.fromhex(command.pop(stream+"_hex"))
            command[stream+"_sha256"] = sha(data)
            if len(data) != command[stream+"_total_bytes"]:
                raise ValueError("raw captured command output is incomplete")
    build = redact(build)
    build.update(
        public_view_schema=PROFILE,
        original_raw_sha256=sha(build_bytes),
        public_view_transform_sha256=transform_sha256,
        public_view_note="Derived path-redacted view of prior local API observation; no new execution or issuer authority.",
    )
    build_public = encode(build)
    validation = redact(raw_validation)
    validation.update(
        public_view_schema=PROFILE,
        original_raw_sha256=sha(validation_bytes),
        original_native_build_receipt_sha256=raw_validation["native_build_receipt_sha256"],
        native_build_receipt_sha256=sha(build_public),
        public_view_transform_sha256=transform_sha256,
        public_view_note="Execution claims belong to the retained raw qualification. The linked build hash now identifies its public view; the raw predecessor hash is retained separately.",
    )
    validation_public = encode(validation)
    if PRIVATE_PATH.search(build_public.decode()) or PRIVATE_PATH.search(validation_public.decode()):
        raise ValueError("private runtime path survived")
    return build_public, validation_public


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--raw-build",type=Path,required=True)
    parser.add_argument("--raw-validation",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():
        raise FileExistsError("retain previous public derivation")
    build,validation=derive(args.raw_build.read_bytes(),args.raw_validation.read_bytes(),
                            sha(Path(__file__).read_bytes()))
    args.out.mkdir(parents=True)
    (args.out/"BUILD_LOCAL_API.json").write_bytes(build)
    (args.out/"VALIDATION.json").write_bytes(validation)
    print(json.dumps(dict(public_build_sha256=sha(build),public_validation_sha256=sha(validation),
                          raw_build_sha256=sha(args.raw_build.read_bytes()),
                          raw_validation_sha256=sha(args.raw_validation.read_bytes()))))


if __name__=="__main__":
    main()
