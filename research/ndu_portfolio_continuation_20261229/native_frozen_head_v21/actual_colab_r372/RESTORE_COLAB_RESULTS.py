"""Restore the original normal Colab inputs and results without executing them."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
args = parser.parse_args()
base = Path(__file__).resolve().parent

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def checked(raw, item):
    if pin(raw) != {key: item[key] for key in ("bytes", "sha256")}:
        raise ValueError("archived byte identity")
    return raw

def write(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as handle:
        if handle.write(raw) != len(raw):
            raise OSError("short restore write")
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise OSError("restore complete readback")

archive = json.loads((base / "ORIGINAL_TRANSPORT_ARCHIVE.json").read_bytes())
original = checked(archive["utf8"].encode("utf-8"), archive)
bundle = json.loads(original)
inputs = json.loads((base / "FROZEN_INPUT_ARCHIVE.json").read_bytes())
input_bytes = checked(base64.b64decode(inputs["content"], validate=True), inputs)
files = {}
for item in bundle["files"]:
    name = item["name"]
    if PurePosixPath(name).name != name or name in files:
        raise ValueError("repeated or unsafe artifact name")
    files[name] = checked(base64.b64decode(item["data_base64"], validate=True), item)
outer = json.loads(files["HEAD_OUTER_RECEIPT.json"])
parts = b"".join(files["HEAD_PART_%03d.bin" % i] for i in range(7))
checked(parts, outer["artifact_archive_pin"])
science = {}
with zipfile.ZipFile(io.BytesIO(parts)) as zipped:
    names = zipped.namelist()
    if len(names) != len(set(names)) or set(names) != set(outer["artifact_members"]):
        raise ValueError("complete original scientific member set")
    for info in zipped.infolist():
        if PurePosixPath(info.filename).name != info.filename or not stat.S_ISREG(info.external_attr >> 16):
            raise ValueError("ordinary scientific artifact required")
        science[info.filename] = checked(zipped.read(info), outer["artifact_members"][info.filename])
output = Path(args.output).absolute()
output.mkdir(mode=0o700, exist_ok=False)
write(output / "ORIGINAL_TRANSFER_BUNDLE.json", original)
write(output / "inputs" / inputs["filename"], input_bytes)
for name, data in files.items():
    write(output / "transport" / name, data)
for name, data in science.items():
    write(output / "science" / name, data)
for name, data in bundle["normal_cli_original_stdout"].items():
    if name not in ("plan", "inspect_before", "execute", "collect"):
        raise ValueError("unknown saved CLI stage")
    write(output / "transport" / ("CLI_" + name + ".original.json"), data.encode("utf-8"))
print(json.dumps({"restored_transport": len(files), "restored_science": len(science),
                  "executed_models": 0, "output": str(output)}, sort_keys=True))
