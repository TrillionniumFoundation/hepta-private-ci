"""Frozen private-input entry; hashes and extracts two declared task archives."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile
import time
import traceback

REQUEST_ID = "b949-quadratic-frozen-four-seed-20261230-v1"
ORIGINAL_BYTES = 1098016
ORIGINAL_SHA256 = "50bf6b6b8ef7161bf80dae32786bd80b0b2b6d4fe31f75cca3551f4f43ed8b24"
SOURCE_BYTES = 35463
SOURCE_SHA256 = "0ab552a2c3216c8aef1c2fb9cb81543e6ab71400ee0dd61a4d83a4e80346b534"
PROTO_REL = "research/decentralized_cell_continual_20261229_b949/diagnostics/quadratic_lift_protocol"


def unpack(path, expected_bytes, expected_sha256, destination, member_limit):
    raw = path.read_bytes()
    if len(raw) != expected_bytes or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("declared archive byte/hash mismatch: " + path.name)
    members, total = [], 0
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            relative = PurePosixPath(member.name)
            if (not member.isfile() or relative.is_absolute() or not relative.parts
                    or any(part in ("", ".", "..") for part in relative.parts)
                    or member.name != relative.as_posix() or member.name in {r["path"] for r in members}
                    or member.size < 0 or member.size > 4*(1 << 20)):
                raise ValueError("invalid private archive regular member")
            total += member.size
            if len(members) >= member_limit or total > 8*(1 << 20):
                raise ValueError("private archive expansion bound")
            target = destination.joinpath(*relative.parts)
            if any(parent.is_symlink() for parent in [target, *target.parents]):
                raise ValueError("private archive symlink destination")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as handle:
                data = handle.read(member.size+1)
            if len(data) != member.size:
                raise ValueError("private archive member length")
            with target.open("xb") as handle:
                handle.write(data)
            members.append(dict(path=member.name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
    return dict(file=path.name, bytes=len(raw), sha256=expected_sha256,
                expanded_bytes=total, members=members)


def main():
    started = time.monotonic()
    output = Path.cwd().resolve()
    receipt = dict(schema="hepta.quadratic-private-bootstrap.v1", request_id=REQUEST_ID,
                   status="in_progress", encoder_forward_calls_in_bootstrap=0,
                   natural_text_fits_in_bootstrap=0, archives=[],
                   no_embedded_private_input=True, provider_limits_modified=False)
    path = output / "quadratic_BOOTSTRAP.json"
    try:
        if SOURCE_SHA256 == "UNFROZEN" or SOURCE_BYTES <= 0:
            raise ValueError("source package not frozen")
        root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        attestation = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
        if not root.is_absolute() or not attestation.is_file():
            raise ValueError("owner private input root/attestation required")
        receipt["input_attestation_sha256_at_entry"] = hashlib.sha256(attestation.read_bytes()).hexdigest()
        receipt["cloud_entry_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        work = output / "quadratic_work"
        work.mkdir(exist_ok=False)
        receipt["archives"].append(unpack(root / "original_whitelist.tar.gz", ORIGINAL_BYTES,
                                            ORIGINAL_SHA256, work, 29))
        receipt["archives"].append(unpack(root / "quadratic_executor.tar.gz", SOURCE_BYTES,
                                            SOURCE_SHA256, work, 32))
        if len(receipt["archives"][0]["members"]) != 29:
            raise ValueError("exact original whitelist member count")
        manifest = json.loads((work / "EXECUTOR_MANIFEST.json").read_bytes())
        source_members = [r for r in receipt["archives"][1]["members"] if r["path"] != "EXECUTOR_MANIFEST.json"]
        if source_members != manifest["files"] or manifest["request_id"] != REQUEST_ID:
            raise ValueError("frozen executor internal inventory")
        receipt.update(status="verified_private_inputs", source_manifest=manifest,
                       elapsed_seconds=time.monotonic()-started)
        path.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
        sys.path.insert(0, str(work / "repo" / PROTO_REL))
        from supervise_diagnostic import main as supervise
        return supervise(work / "repo", work / "inputs", output, started)
    except Exception as error:
        receipt.update(status="failed_before_supervised_completion", error_type=type(error).__name__,
                       error=str(error), traceback=traceback.format_exc(), elapsed_seconds=time.monotonic()-started)
        path.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
        print(json.dumps(dict(status=receipt["status"], error=receipt["error"])))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
