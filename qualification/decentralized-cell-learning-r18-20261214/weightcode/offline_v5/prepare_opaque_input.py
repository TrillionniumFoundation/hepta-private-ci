import argparse
import base64
import hashlib
import json
from pathlib import Path
import time

HEADER = b"HEPTA-OPAQUE-INPUT-V1\n"
ZIP_BYTES = 21662163
ZIP_SHA256 = "0f431599fdcdac95d58e2230892694c7cc5368c6d46a4f4f3c77dd1fb5871bad"

parser = argparse.ArgumentParser()
parser.add_argument("--input", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path)
parser.add_argument("--receipt", required=True, type=Path)
args = parser.parse_args()
cpu, wall = time.process_time_ns(), time.perf_counter_ns()
raw = args.input.read_bytes()
if len(raw) != ZIP_BYTES or hashlib.sha256(raw).hexdigest() != ZIP_SHA256:
    raise ValueError("original frozen ZIP mismatch")
opaque = HEADER + base64.b64encode(raw)
decoded = base64.b64decode(opaque[len(HEADER):], validate=True)
if decoded != raw:
    raise ValueError("opaque encoding roundtrip mismatch")
with args.output.open("xb") as stream:
    stream.write(opaque)
reread = args.output.read_bytes()
if reread != opaque:
    raise ValueError("opaque output readback mismatch")
record = dict(schema="hepta.r18.weightcode-opaque-preparation.v1",
    model_executed=False, source_zip_bytes=len(raw), source_zip_sha256=ZIP_SHA256,
    header_ascii=HEADER.decode("ascii"), container_bytes=len(opaque),
    container_sha256=hashlib.sha256(opaque).hexdigest(),
    source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    exact_roundtrip=True, exact_file_readback=True,
    cpu_ns=time.process_time_ns()-cpu, wall_ns=time.perf_counter_ns()-wall)
with args.receipt.open("x") as stream:
    json.dump(record, stream, indent=2, sort_keys=True)
    stream.write("\n")
print(json.dumps(record), flush=True)
