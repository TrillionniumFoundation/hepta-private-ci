"""Reconstruct the byte-identical native evidence archive outside the checkout."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True, type=Path)
recovery = parser.add_mutually_exclusive_group()
recovery.add_argument(
    "--parts-dir", type=Path, help="Read missing parts from this local directory."
)
recovery.add_argument(
    "--source-repository",
    type=Path,
    help="Read missing parts from the pinned commit in this local Git repository.",
)
args = parser.parse_args()
root = Path(__file__).resolve().parent
manifest = json.loads((root / "archive_parts.json").read_text())
chunks = []
retained_reader = None
for part in manifest["parts"]:
    part_path = root / part["name"]
    try:
        data = part_path.read_bytes()
    except FileNotFoundError:
        if part_path.is_symlink():
            raise SystemExit(
                "Missing evidence part is a dangling symlink: " + part["name"]
            )
        if args.parts_dir is not None:
            data = (args.parts_dir / part["name"]).read_bytes()
        else:
            try:
                if retained_reader is None:
                    repository = root.parents[1]
                    spec = importlib.util.spec_from_file_location(
                        "retained_artifact",
                        repository / "scripts" / "retained_artifact.py",
                    )
                    helper = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(helper)
                    retained_reader = helper.RetainedGitArchive(
                        args.source_repository or repository,
                        root.relative_to(repository).as_posix() + "/archive_parts.json",
                        manifest,
                        json.loads((root / "retained_git.json").read_text()),
                    )
                data = retained_reader.read_part(part["name"])
            except (OSError, ValueError) as error:
                raise SystemExit(str(error)) from error
    if len(data) != part["bytes"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
        raise SystemExit("Evidence part identity mismatch: " + part["name"])
    chunks.append(data)
data = b"".join(chunks)
if (
    len(data) != manifest["bytes"]
    or hashlib.sha256(data).hexdigest() != manifest["sha256"]
):
    raise SystemExit("Reconstructed archive identity mismatch")
with args.output.open("xb") as stream:
    stream.write(data)
print(manifest["sha256"], args.output)
