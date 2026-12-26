"""Prepare a frozen Colab source; never allocate or execute cloud resources."""

import argparse
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile


def relative_name(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts or "\0" in value:
        raise ValueError(f"invalid relative path: {value!r}")
    if str(path) != value:
        raise ValueError(f"noncanonical relative path: {value!r}")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text())
    if not 30 <= spec["wall_seconds"] <= 600 or not spec["commands"]:
        raise ValueError("invalid duration or empty commands")
    root = args.source_dir.resolve()
    contents, files = {}, {}
    for name in spec["files"]:
        relative_name(name)
        path = root / name
        if name in contents or name == "SOURCE_MANIFEST.json" or path.is_symlink():
            raise ValueError("duplicate, reserved or symlink input")
        path.resolve().relative_to(root)
        data = path.read_bytes()
        if name.endswith(".py"):
            compile(data, name, "exec")
        contents[name] = data
        files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    for command in spec["commands"]:
        if command["entry"] not in contents or not all(isinstance(a, str) for a in command["args"]):
            raise ValueError("commands must use frozen entries and string arguments")
    for name in spec["artifacts"]:
        relative_name(name)
    relative_name(spec["science_root"])
    manifest = {"schema": "hepta-matched-training-cloud-input-v1", "files": files,
                "commands": spec["commands"], "artifacts": spec["artifacts"],
                "science_root": spec["science_root"], "wall_seconds": spec["wall_seconds"]}
    contents["SOURCE_MANIFEST.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, data in sorted(contents.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o644
            archive.addfile(info, io.BytesIO(data))
    payload = gzip.compress(buffer.getvalue(), mtime=0)
    digest = hashlib.sha256(payload).hexdigest()
    template = Path(__file__).with_name("cloud_task_template.py").read_text()
    task = template.replace("__PAYLOAD__", base64.b64encode(payload).decode()).replace("__EXPECTED__", digest)
    compile(task, "cloud_task.py", "exec")
    if len(task.encode()) > 262_144:
        raise ValueError("task exceeds the ordinary Colab source limit")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in {"payload.tar.gz": payload, "cloud_task.py": task.encode(),
                       "SOURCE_MANIFEST.json": contents["SOURCE_MANIFEST.json"]}.items():
        with (args.output_dir / name).open("xb") as stream:
            stream.write(data)
    result = {"payload_sha256": digest, "payload_bytes": len(payload),
              "task_sha256": hashlib.sha256(task.encode()).hexdigest(), "task_bytes": len(task.encode()),
              "router_artifacts": ["CLOUD_EXECUTION.json", "CLOUD_MANIFEST.json", "CLOUD_OUTPUTS.tar.gz"]}
    (args.output_dir / "UPLOAD_MANIFEST.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
