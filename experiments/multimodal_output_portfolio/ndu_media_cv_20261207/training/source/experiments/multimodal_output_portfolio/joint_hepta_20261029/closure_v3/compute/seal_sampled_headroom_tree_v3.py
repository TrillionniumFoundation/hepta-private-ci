"""Archive a complete immutable output tree and independently reread all bytes."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import resource
import tarfile
import time


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def seal(directory, archive_path):
    directory, archive_path = Path(directory).resolve(), Path(archive_path).resolve()
    if archive_path.is_relative_to(directory) or archive_path.exists():
        raise ValueError("Complete archive must be new and outside the source output tree")
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter(); usage = resource.getrusage(resource.RUSAGE_SELF)
    cpu_before = usage.ru_utime + usage.ru_stime
    inventory = {}
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError("Linked output trees cannot be sealed")
        if path.is_file():
            inventory[str(path.relative_to(directory))] = {"sha256": sha(path), "bytes": path.stat().st_size}
    if not inventory:
        raise ValueError("An empty output tree cannot stand for a completed task")
    manifest_path = archive_path.with_name(archive_path.name + ".FILES.json")
    with manifest_path.open("x") as stream:
        json.dump({"directory": str(directory), "files": inventory}, stream, indent=2, sort_keys=True); stream.write("\n")
    with archive_path.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode="w:gz", compresslevel=6) as archive:
            archive.add(directory, arcname=directory.name)
    observed = {}
    with tarfile.open(archive_path, "r:gz") as archive:
        members = set()
        for member in archive:
            path = PurePosixPath(member.name)
            if (path.is_absolute() or ".." in path.parts or path.parts[0] != directory.name
                    or str(path) != member.name or member.name in members or not (member.isfile() or member.isdir())):
                raise ValueError("Archive member is duplicate, linked or outside the output tree")
            members.add(member.name)
            if member.isdir():
                continue
            relative = str(PurePosixPath(*path.parts[1:])); content = archive.extractfile(member).read()
            observed[relative] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
    if observed != inventory:
        raise ValueError("Complete archive does not contain exactly the originally hashed file bytes")
    for relative, pinned in inventory.items():
        if sha(directory / relative) != pinned["sha256"]:
            raise ValueError("Output tree changed while sealing")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {"schema": "hepta.sampled-headroom.complete-tree-archive.v3", "directory": str(directory),
        "archive": str(archive_path), "archive_sha256": sha(archive_path), "archive_bytes": archive_path.stat().st_size,
        "inventory_sha256": sha(manifest_path), "files_rehashed": len(inventory),
        "uncompressed_file_bytes": sum(item["bytes"] for item in inventory.values()),
        "actual_trajectories": sum(Path(name).name == "TRAJECTORY.json" for name in inventory),
        "actual_media_files": sum(Path(name).parent.name == "outputs" and Path(name).name in
                                  {"image.png", "audio.wav", "video.gif", "text.txt"} for name in inventory),
        "complete_original_bytes_retained": True, "no_omissions": True,
        "archive_and_full_verification_cpu_seconds": usage.ru_utime + usage.ru_stime - cpu_before,
        "archive_and_full_verification_wall_seconds": time.perf_counter() - started}
    with archive_path.with_name(archive_path.name + ".VERIFIED.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True); stream.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(seal(args.directory, args.archive), sort_keys=True))
