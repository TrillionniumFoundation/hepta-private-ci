"""Reconstruct the original Chain CI evidence without executing its contents."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath


parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True, type=Path)
recovery = parser.add_mutually_exclusive_group()
recovery.add_argument(
    "--parts-dir", type=Path, help="Read missing original parts from this directory."
)
recovery.add_argument(
    "--source-repository",
    type=Path,
    help="Read missing parts from the pinned commit in this local Git repository.",
)
args = parser.parse_args()
root = Path(__file__).resolve().parent
manifest = json.loads((root / "MANIFEST.json").read_text())
if manifest.get("schema") != "chain1037-official-ci-evidence-v1":
    raise SystemExit("Unsupported Chain evidence manifest schema")
chunks = []
retained_reader = None
names = set()
for part in manifest["parts"]:
    name = part["path"]
    if (
        PurePosixPath(name).name != name
        or "\\" in name
        or name in ("", ".", "..")
        or name in names
    ):
        raise SystemExit("Invalid or duplicate evidence part name")
    names.add(name)
    part_path = root / name
    try:
        data = part_path.read_bytes()
    except FileNotFoundError:
        if part_path.is_symlink():
            raise SystemExit("Missing evidence part is a dangling symlink: " + name)
        if args.parts_dir is not None:
            data = (args.parts_dir / name).read_bytes()
        else:
            try:
                if retained_reader is None:
                    repository = root.parents[3]
                    spec = importlib.util.spec_from_file_location(
                        "retained_artifact",
                        repository / "scripts" / "retained_artifact.py",
                    )
                    helper = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(helper)
                    retained_reader = helper.RetainedGitArchive(
                        args.source_repository or repository,
                        root.relative_to(repository).as_posix() + "/MANIFEST.json",
                        manifest,
                        json.loads((root / "retained_git.json").read_text()),
                    )
                data = retained_reader.read_part(name)
            except (OSError, ValueError) as error:
                raise SystemExit(str(error)) from error
    if len(data) != part["bytes"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
        raise SystemExit("Evidence part identity mismatch: " + name)
    native_oid = hashlib.sha1(
        b"blob " + str(len(data)).encode() + b"\0" + data
    ).hexdigest()
    if native_oid != part["git_blob"]:
        raise SystemExit("Evidence part Git identity mismatch: " + name)
    chunks.append(data)
data = b"".join(chunks)
archive = manifest["archive"]
if (
    len(data) != archive["bytes"]
    or hashlib.sha256(data).hexdigest() != archive["sha256"]
):
    raise SystemExit("Reconstructed archive identity mismatch")
native_oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
if native_oid != archive["git_blob"]:
    raise SystemExit("Reconstructed archive Git identity mismatch")
with args.output.open("xb") as stream:
    stream.write(data)
print(archive["sha256"], args.output)
