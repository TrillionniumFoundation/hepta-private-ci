"""Package exact preexecution sources; never import a model or generate data."""
import ast
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT.parent.resolve()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def write_once(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("Existing bundle differs; preserve its execution history: " + str(path))
    else:
        with path.open("xb") as stream:
            stream.write(data)


def main():
    source_lock = (ROOT / "SOURCE_LOCK.json").read_bytes()
    lock = json.loads(source_lock)
    contents = {}
    for name, expected in lock["files"].items():
        path = (ROOT / name).resolve()
        canonical = str(path.relative_to(REVIEW))
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Frozen source differs: " + name)
        if canonical in contents:
            raise ValueError("Duplicate payload source")
        contents[canonical] = data
    contents["t7/SOURCE_LOCK.json"] = source_lock
    records = {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
               for name, data in sorted(contents.items())}
    manifest = encode({"schema": "hepta.cell.T7.cloud-payload.v1", "files": records,
                       "T7_source_lock_sha256": hashlib.sha256(source_lock).hexdigest(),
                       "data_generated_by_builder": False, "native_calls_by_builder": 0})
    contents["PAYLOAD_MANIFEST.json"] = manifest
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:") as archive:
        for name, data in sorted(contents.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mtime, item.mode = len(data), 0, 0o644
            archive.addfile(item, io.BytesIO(data))
    payload = gzip.compress(stream.getvalue(), mtime=0)
    source = (ROOT / "cloud_template.py.in").read_text()
    replacements = {"__PAYLOAD_BASE64__": base64.b64encode(payload).decode(),
                    "__PAYLOAD_SHA256__": hashlib.sha256(payload).hexdigest(),
                    "__PAYLOAD_MANIFEST_SHA256__": hashlib.sha256(manifest).hexdigest()}
    for key, value in replacements.items():
        if source.count(key) != 1:
            raise ValueError("Cloud template placeholder mismatch: " + key)
        source = source.replace(key, value)
    data = source.encode()
    ast.parse(source)
    if len(data) > 262144:
        raise ValueError("Source exceeds the existing cloud profile")
    write_once(ROOT / "cloud_entry_t7.py", data)
    receipt = {"schema": "hepta.cell.T7.cloud-bundle.v1", "source_bytes": len(data),
               "source_sha256": hashlib.sha256(data).hexdigest(),
               "payload_bytes": len(payload), "payload_sha256": hashlib.sha256(payload).hexdigest(),
               "payload_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
               "source_lock_sha256": hashlib.sha256(source_lock).hexdigest(),
               "input_files": len(contents), "new_worlds_generated": 0, "native_calls": 0}
    write_once(ROOT / "CLOUD_BUNDLE.json", encode(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
