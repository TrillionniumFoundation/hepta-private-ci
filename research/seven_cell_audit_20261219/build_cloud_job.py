"""Freeze the checked-out seven-cell sources into one inspectable Python job."""

import argparse
import base64
import hashlib
import io
import json
import lzma
from pathlib import Path
import zipfile


def build(output, suite, base_commit, runner_version="v2"):
    allowed = {
        "v1": ("full",), "v2": ("full", "owner"),
        "v3": ("continuation-owner", "continuation-development", "continuation-study"),
        "v4": ("parallel-development", "parallel-confirmation"),
    }
    if runner_version not in allowed or suite not in allowed[runner_version]:
        raise ValueError("suite does not belong to the selected frozen runner")
    here = Path(__file__).resolve().parent
    root = here.parent.parent
    paths = [p for package in ("hepta_cells", "hepta_pred1")
             for p in (root / "scripts" / package).iterdir()
             if p.is_file() and not p.is_symlink()]
    paths += [here / "improvement_plan.json"]
    if runner_version in ("v3", "v4"):
        paths += [here / "joint_continual_protocol.json"]
    contents = {str(p.relative_to(root)): p.read_bytes() for p in sorted(paths)}
    manifest = dict(
        schema="hepta.seven-cell-frozen-source.v1",
        base_commit=base_commit,
        files={name: hashlib.sha256(data).hexdigest()
               for name, data in contents.items()},
    )
    contents["SOURCE_MANIFEST.json"] = (
        json.dumps(manifest, indent=2) + "\n"
    ).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for name, data in sorted(contents.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 19, 0, 0, 0))
            archive.writestr(info, data)
    payload = lzma.compress(buffer.getvalue(), preset=9)
    digest = hashlib.sha256(payload).hexdigest()
    runner_name = {"v1": "cloud_runner_v1.py", "v2": "cloud_runner.py", "v3": "cloud_runner_v3.py", "v4": "cloud_runner_v4.py"}[runner_version]
    runner = (here / runner_name).read_text()
    runner = runner.replace("__FROZEN_SOURCE_BASE64__", base64.b64encode(payload).decode())
    runner = runner.replace("__FROZEN_SOURCE_SHA256__", digest)
    runner = runner.replace("__RUN_SUITE__", suite)
    encoded = runner.encode()
    if len(encoded) > 262144:
        raise ValueError("frozen single-file job exceeds router source limit")
    compile(runner, str(output), "exec")
    with output.open("xb") as stream:
        stream.write(encoded)
    print(json.dumps(dict(
        output=str(output), bytes=len(encoded), files=len(paths),
        source_payload_sha256=digest,
        job_sha256=hashlib.sha256(encoded).hexdigest(),
    )))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite", choices=("full", "owner", "continuation-owner", "continuation-development", "continuation-study", "parallel-development", "parallel-confirmation"), default="full")
    parser.add_argument("--runner-version", choices=("v1", "v2", "v3", "v4"), default="v2")
    parser.add_argument("--base-commit", default="b98332e42a15986c576b7adbdaf6bd53a10c4d65")
    args = parser.parse_args()
    build(args.output, args.suite, args.base_commit, args.runner_version)
