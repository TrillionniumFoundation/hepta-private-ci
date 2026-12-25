"""Build a byte-pinned startup observation payload; never execute it locally."""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import re

SOURCE_SHA = "1f9e1a27eae0c9dd7ad5a7c48350279c699390be60e2f23730bfe7218a6d58d9"
SOURCE_BYTES = 15651


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--publication", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    assert re.fullmatch("[0-9a-f]{40}", args.publication)
    raw = args.source.read_bytes()
    assert len(raw) == SOURCE_BYTES and hashlib.sha256(raw).hexdigest() == SOURCE_SHA
    ast.parse(raw, filename=str(args.source))
    encoded = base64.b64encode(raw).decode("ascii")
    prefix = "SOURCE_B64 = " + repr(encoded) + "\nPUBLICATION = " + repr(args.publication) + "\n"
    body = '''import base64
import hashlib
import json
import os
from pathlib import Path
raw = base64.b64decode(SOURCE_B64, validate=True)
expected = "1f9e1a27eae0c9dd7ad5a7c48350279c699390be60e2f23730bfe7218a6d58d9"
if len(raw) != 15651 or hashlib.sha256(raw).hexdigest() != expected:
    raise ValueError("startup_source_payload_identity")
source = Path.cwd()/"startup_role_source_v3.py"
with source.open("xb") as stream:
    stream.write(raw); stream.flush(); os.fsync(stream.fileno())
if source.read_bytes() != raw:
    raise ValueError("startup_source_written_identity")
receipt = {"schema":"hepta.omni.startup-role.payload-source.v1",
           "publication":PUBLICATION,"source":{"bytes":len(raw),"sha256":expected},
           "candidate_executed_at_receipt":False,
           "expected_artifacts":["startup_roles.json","startup_summary.json","startup_source_identity.json"]}
with (Path.cwd()/"startup_source_identity.json").open("x") as stream:
    json.dump(receipt,stream,sort_keys=True);stream.write("\\n");stream.flush();os.fsync(stream.fileno())
os.execv("/usr/bin/python3",["/usr/bin/python3","-I","-B",str(source)])
'''
    payload = (prefix+body).encode()
    ast.parse(payload, filename="startup_roles_payload.py")
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"startup_roles_payload.py").write_bytes(payload)
    identity = {"bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest()}
    (args.output/"BUILD_RECEIPT.json").write_text(json.dumps(
        {"publication":args.publication,"source_sha256":SOURCE_SHA,"payload":identity,
         "scope":"AST and bytes only; no candidate execution"},sort_keys=True,indent=2)+"\n")
    print(json.dumps(identity,sort_keys=True))


if __name__ == "__main__":
    main()
