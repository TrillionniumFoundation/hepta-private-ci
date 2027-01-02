"""Materialize the original qualified images and frozen Session source bytes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile


BASE = Path("research/hcsn/stem_weight_programming_20270101")
SESSION = BASE / "point_native_v2/session_native_v1"
LOCK_SHA = "aa47fc2d14e3ab1cb65c7a52a10714bdcca96c23c617c85f8742d7a5c2104a00"
ADMISSION_SHA = "1018174b19b2067314ef2da28cab594584bc31669c33a7004b5d0546cf8f945d"
INTEGER_SHA = "1d5ab28192dbdea8555e5a1c81fb50c15c9dffb6fe8fef13b80515684d4d7bac"
POINT_SHA = "0a12fcba74981358198566966c60295f77857e49d668c7ecb4bb68ec2679d6ab"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_locked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError("frozen file identity differs: " + str(path))
    return data


def put(root, name, data, expected):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("invalid frozen relative path")
    if {"bytes": len(data), "sha256": digest(data)} != expected:
        raise ValueError("materialized bytes differ: " + name)
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(strict=True), args.output.resolve()
    if out == repo or out.is_relative_to(repo):
        raise ValueError("materialization must be outside the source checkout")
    if git(repo, "rev-parse", "HEAD") != args.expected_head:
        raise ValueError("actual source HEAD differs")
    if git(repo, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("source checkout must be clean")
    out.mkdir(parents=False, exist_ok=False)
    lock_raw = read_locked(repo / SESSION / "SOURCE_LOCK.json", LOCK_SHA)
    admission_raw = read_locked(repo / SESSION / "ROOT_ADMISSION.json", ADMISSION_SHA)
    lock, admission = json.loads(lock_raw), json.loads(admission_raw)
    integer = read_locked(repo / BASE / "evidence/HCSN_Weight_Programming_20270101.tar.xz", INTEGER_SHA)
    point = read_locked(repo / BASE / "point_native_v2/first_run_53255456284/point-native-qualification-53255456284-1.zip", POINT_SHA)
    source = out / "source"
    source.mkdir()
    with tarfile.open(fileobj=io.BytesIO(integer), mode="r:xz") as archive:
        members = archive.getmembers()
        for name, expected in lock["files"].items():
            if name.startswith("integer/"):
                suffix = "native/" + name.removeprefix("integer/")
                matched = [m for m in members if m.name.lstrip("./") == suffix or m.name.endswith("/" + suffix)]
                if len(matched) != 1 or not matched[0].isfile() or matched[0].size != expected["bytes"]:
                    raise ValueError("original integer member is missing, ambiguous or changed: " + name)
                with archive.extractfile(matched[0]) as stream:
                    data = stream.read()
            elif name.startswith("runtime/"):
                data = (repo / name.removeprefix("runtime/")).read_bytes()
            elif name.startswith("inputs/"):
                canonical = {"inputs/strict_parent.json": "PARENT.model.json", "inputs/recovery_child.json": "CANDIDATE.model.json"}[name]
                data = (repo / BASE / "trace_repair_r2/candidate_attempt1" / canonical).read_bytes()
            else:
                data = (repo / SESSION / name).read_bytes()
            put(source, name, data, expected)
    (source / "SOURCE_LOCK.json").write_bytes(lock_raw)
    (out / "ROOT_ADMISSION.json").write_bytes(admission_raw)
    point_root = out / "point-run"
    point_root.mkdir()
    with zipfile.ZipFile(io.BytesIO(point)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate original ZIP member")
        for name, expected in admission["files"].items():
            member = "point-native-qualification/" + name
            if archive.getinfo(member).file_size != expected["bytes"]:
                raise ValueError("original point member length differs: " + name)
            put(point_root, name, archive.read(member), expected)
    if git(repo, "rev-parse", "HEAD") != args.expected_head or git(repo, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("source changed during materialization")
    report = {"schema": "hepta.native-session.hosted-materialization.v1", "source_head": args.expected_head,
              "source_tree": git(repo, "rev-parse", "HEAD^{tree}"), "source_lock_sha256": LOCK_SHA,
              "root_admission_sha256": ADMISSION_SHA, "integer_archive_sha256": INTEGER_SHA,
              "point_archive_sha256": POINT_SHA, "source_files": len(lock["files"]),
              "point_files": len(admission["files"]), "native_calls": 0, "builds": 0}
    (out / "MATERIALIZATION.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
