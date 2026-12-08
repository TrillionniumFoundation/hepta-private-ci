"""Restore exact study inputs without running model updates."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile

ROOT = Path(__file__).resolve().parent
MANIFEST_SHA256 = "69d98fe82de4b2b68ea59495efb84ad6589d0e2a78f74a6375e4e9147b73e47c"
ARCHIVE_SHA256 = "bbe8fe4c1a8b03fec96ad3d86d259f9468018fcb5c85fea59a595109235f9a89"

def checked_inputs(repo=None, archive=None):
    if (repo is None) == (archive is None):
        raise ValueError("choose exactly one input source")
    encoded = (ROOT/"SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(encoded).hexdigest() != MANIFEST_SHA256:
        raise ValueError("source manifest identity differs")
    manifest = json.loads(encoded)
    expected = {item["vendored_path"]: item for item in manifest["files"]}
    if repo is not None:
        data = {name: (Path(repo)/item["source_path"]).read_bytes()
                for name, item in expected.items()}
    else:
        encoded = Path(archive).read_bytes()
        if hashlib.sha256(encoded).hexdigest() != ARCHIVE_SHA256:
            raise ValueError("source archive identity differs")
        data = {}
        with tarfile.open(fileobj=io.BytesIO(encoded), mode="r:gz") as handle:
            members = handle.getmembers()
            if len(members) != len(expected) or {m.name for m in members} != set(expected):
                raise ValueError("source archive members differ")
            for member in members:
                path = PurePosixPath(member.name)
                if (not member.isfile() or path.is_absolute() or ".." in path.parts
                        or member.size != expected[member.name]["bytes"]):
                    raise ValueError("invalid source archive member")
                data[member.name] = handle.extractfile(member).read()
    for name, item in expected.items():
        if len(data[name]) != item["bytes"] or hashlib.sha256(data[name]).hexdigest() != item["sha256"]:
            raise ValueError("source bytes differ: " + name)
    return data

def restore(destination, repo=None, archive=None):
    data = checked_inputs(repo=repo, archive=archive)
    destination = Path(destination).resolve()
    for name, value in data.items():
        target = destination/name
        if not target.resolve().is_relative_to(destination) or target.is_symlink():
            raise ValueError("source target escapes destination")
        if target.exists() and target.read_bytes() != value:
            raise FileExistsError("refusing to overwrite different source: " + str(target))
    written = 0
    for name, value in data.items():
        target = destination/name
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(value)
            written += 1
    return dict(verified_files=len(data), new_files=written,
                destination=str(destination), source_manifest_sha256=MANIFEST_SHA256)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--repo-root")
    sources.add_argument("--archive")
    parser.add_argument("--destination", default=str(ROOT))
    args = parser.parse_args()
    print(json.dumps(restore(args.destination, repo=args.repo_root, archive=args.archive), sort_keys=True))
