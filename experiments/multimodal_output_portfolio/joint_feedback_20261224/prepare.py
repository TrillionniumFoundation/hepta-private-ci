"""Extract the two immutable checkpoints and the original four-tower features privately."""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile
import zlib

ENTRY = "3c891bdf7dce70a5710275c95b80dab1281b337ad8924f19a5c98e9d25b0d28c"
ARCHIVE = "6e7ea4b6ae1ba3f056888ebb3d3ee24d1a212584ef5367ac7218d9fd752fd639"
BANK = "173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5"
BANK_JSON = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
BEFORE = "adf4fb14a59682863da9f2c594b85972fbc59e0ebea61eca83fbfa66b5325afe"
AFTER = "399b51aa93f064281326a0227d8e35c8a51bd04df9a8139f4e58ad17a8a5950e"
TASK = "ndu-hcsn-factorial-ab77a-20261224-v1"


def sha(x):
    return hashlib.sha256(x).hexdigest()


def bound(data, digest):
    if sha(data) != digest:
        raise ValueError("input identity mismatch")
    return data


def dump(x):
    return (json.dumps(x, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def write(path, data):
    with path.open("xb") as f:
        f.write(data)
    bound(path.read_bytes(), sha(data))


def extract(archive, bank, directory):
    with zipfile.ZipFile(io.BytesIO(bound(archive.read_bytes(), ARCHIVE))) as z:
        before = bound(z.read("provenance/originals/input/before.words"), BEFORE)
        metadata = z.read("provenance/originals/input/backtrack_metadata.private.zip")
        with zipfile.ZipFile(io.BytesIO(metadata)) as m:
            layout0 = m.read("before.layout.json")
        prefix = "science/candidates/step_1_128/parameters."
        after = bound(z.read(prefix + "words"), AFTER)
        layout1 = z.read(prefix + "layout.json")
    files = {"before.words": before, "after.words": after}
    compact = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(), BANK))) as z, \
            zipfile.ZipFile(compact, "w") as out:
        for label, data in [("before", layout0), ("after", layout1)]:
            out.writestr(zipfile.ZipInfo(label + ".layout.json"), data)
        manifest = bound(z.read("BANK_MANIFEST.json"), BANK_JSON)
        out.writestr(zipfile.ZipInfo("BANK_MANIFEST.json"), manifest)
        packets = json.loads(manifest)["packets"]
        if [p["split"] for p in packets] != ["eval"] * 8 + ["train"] * 8:
            raise ValueError("fixed split")
        for p in packets:
            for item in [p["embedding"], *p["targets"]]:
                raw = bound(z.read(item["name"]), item["sha256"])
                if len(raw) != item["bytes"]:
                    raise ValueError("bank item length")
                out.writestr(zipfile.ZipInfo(item["name"]), raw)
    files["panel.zip"] = compact.getvalue()
    desc = []
    for name, data in sorted(files.items()):
        path = directory / "inputs" / name
        write(path, data)
        desc.append(dict(name=name, path=str(path), bytes=len(data), sha256=sha(data)))
    size = sum(row["bytes"] for row in desc)
    if size > 8 << 20 or max(row["bytes"] for row in desc) > 4 << 20:
        raise ValueError("transport size")
    return dict(schema="hepta-private-input-manifest-v1", owning_task=TASK, is_private=True,
                license_name="CC-BY-NC-4.0", total_bytes=size, files=desc)


def bundle(entry, manifest, worker):
    raw = bound(entry.read_bytes(), ENTRY)
    literal = next(n.value.value for n in ast.parse(raw).body if isinstance(n, ast.Assign)
                   and getattr(n.targets[0], "id", "") == "PAYLOAD_B64")
    payload = json.loads(zlib.decompress(base64.b64decode(literal, validate=True)))
    sources = {}
    for f in payload["files"]:
        if f["name"].endswith(".py") and not f["name"].startswith("execution/") or f["name"] in (
                "core/phase/SOURCE_MANIFEST.json", "execution/input_model.py", "execution/joint_io.py"):
            sources[f["name"]] = bound(f["text"].encode(), f["sha256"]).decode()
    config = dict(files=sources, roots=payload["configuration"]["import_roots"],
                  prices=payload["configuration"]["prices"], task=TASK,
                  inputs={r["name"]: r["sha256"] for r in manifest["files"]},
                  manifest=sha(dump(manifest)), bank=BANK_JSON)
    blob = base64.b64encode(zlib.compress(dump(config), 9))
    content = worker.read_bytes().replace(b"__FROZEN_DATA__", blob)
    if len(content) > 256 << 10 or content.count(blob) != 1:
        raise ValueError("entry binding")
    return content


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for key in ("archive", "bank", "entry", "directory"):
        ap.add_argument(key, type=Path)
    args = ap.parse_args()
    os.umask(0o077)
    output = args.directory.resolve()
    output.mkdir(mode=0o700)
    (output / "inputs").mkdir(mode=0o700)
    spec = extract(args.archive, args.bank, output)
    write(output / "manifest.json", dump(spec))
    data = bundle(args.entry, spec, Path(__file__).with_name("worker.py"))
    write(output / "entry.py", data)
    print(json.dumps(dict(task=TASK, entry=sha(data), bytes=len(data), manifest=sha(dump(spec)),
                          inputs=spec["total_bytes"], worker=sha(Path(__file__).with_name("worker.py").read_bytes()))))
