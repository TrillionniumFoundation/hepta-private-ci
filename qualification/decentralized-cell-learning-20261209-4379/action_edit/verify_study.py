"""Verify immutable study bytes, then recheck the recovered native robust head."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile

from cell_head_identity import load_identity_json


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    archive, out = Path(args.archive), Path(args.out)
    manifest = load_identity_json(args.manifest)
    if sha(archive) != manifest["archive_sha256"] or archive.stat().st_size != manifest["archive_bytes"]:
        raise ValueError("archive identity mismatch")
    for source in manifest["source_files"]:
        path = Path(__file__).parent / source["path"]
        if sha(path) != source["sha256"] or path.stat().st_size != source["bytes"]:
            raise ValueError("source identity mismatch: " + source["path"])
    expected = {row["path"]: row for row in manifest["members"]}
    if len(expected) != len(manifest["members"]):
        raise ValueError("duplicate manifest member")
    # No extraction until the complete bounded member set and bytes are checked.
    members, payloads = set(), {}
    with tarfile.open(archive, "r:xz") as stream:
        for member in stream:
            path = PurePosixPath(member.name)
            if (not member.isfile() or path.is_absolute() or ".." in path.parts or
                    str(path) != member.name or member.name in members or member.name not in expected):
                raise ValueError("unexpected archive member: " + member.name)
            record = expected[member.name]
            if member.size != record["bytes"] or not 0 <= member.size <= 16 * 1024 * 1024:
                raise ValueError("member length mismatch")
            file = stream.extractfile(member)
            if file is None:
                raise ValueError("missing member data")
            data = file.read(member.size + 1)
            if len(data) != member.size or hashlib.sha256(data).hexdigest() != record["sha256"]:
                raise ValueError("member bytes mismatch")
            members.add(member.name)
            payloads[member.name] = data
    if members != expected.keys():
        raise ValueError("missing archive members")
    out.mkdir(parents=True, exist_ok=False)
    for name, data in payloads.items():
        destination = out / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)
    new_result = out / "RECOMPUTED_ACTUAL_NATIVE_DOMAIN.json"
    command = [sys.executable, str(Path(__file__).with_name("verify_robust_native.py"))]
    for flag, member in manifest["robust_verification_inputs"].items():
        command.extend(["--" + flag, str(out / member)])
    command.extend(["--out", str(new_result)])
    completed = subprocess.run(command, check=False, capture_output=True, text=True)
    (out / "verification.stdout.txt").write_text(completed.stdout)
    (out / "verification.stderr.txt").write_text(completed.stderr)
    if completed.returncode:
        raise ValueError("actual artifact domain recheck failed: " + completed.stderr)
    actual = load_identity_json(new_result)
    prior = load_identity_json(out / manifest["original_robust_verification_result"])
    if actual != prior:
        raise ValueError("portable numerical recheck differs from the original")
    receipt = {"passed": True, "archive_sha256": sha(archive), "verified_members": len(members),
               "verified_original_bytes": sum(row["bytes"] for row in expected.values()),
               "native_domain_result_identical": True, "new_reference_head_forwards": 80,
               "new_native_head_forwards": 0, "new_encoder_forwards": 0, "new_solver_calls": 0}
    (out / "VERIFICATION.json").write_text(json.dumps(receipt, sort_keys=True) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
