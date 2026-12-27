"""Root freezes the source once; --check only constructs a bounded in-memory preview."""
import argparse
import base64
import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
INPUTS = ['PROTOCOL.json', 'BUDGET_RATIONALE.json', 'PRE_FREEZE_COST_AMENDMENT.md', 'README.md', 'MEMORY_DERIVATION.md', 'SOURCE_SCOPE.md', 'INDEPENDENT_REVIEW.md', 'AUDITED_SOURCE_IDENTITIES.json', 'REUSED_SOURCE_IDENTITIES.json', 't7_contract.py', 'memory_math.py', 'memory_data.py', 'memory_fit.py', 'memory_assessment.py', 'run_memory_t7.py', 'native_updates.py', 'native_journal.py', 'native_reference/prepare.py', 'native_reference/qualify_native.py', 'native_reference/program.elf', 'finite_checks.py', 'preflight_structure.py', 'PRECHECK.json', 'cloud_template.py.in', 'build_bundle.py']


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def pack(contents):
    if len(contents) > 64 or sum(map(len, contents.values())) > 1048576:
        raise ValueError("Source members exceed frozen resource profile")
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:") as archive:
        for name, data in sorted(contents.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mtime, item.mode = len(data), 0, 0o644
            archive.addfile(item, io.BytesIO(data))
    payload = gzip.compress(stream.getvalue(), mtime=0)
    payload_hash = hashlib.sha256(payload).hexdigest()
    lock_hash = hashlib.sha256(contents["SOURCE_LOCK.json"]).hexdigest()
    source = contents["cloud_template.py.in"].decode().replace("__PAYLOAD_BASE64__", base64.b64encode(payload).decode())
    source = source.replace("__PAYLOAD_SHA256__", payload_hash).replace("__LOCK_SHA256__", lock_hash).encode()
    if len(source) > 262144:
        raise ValueError("Cloud entry exceeds resource profile")
    return source, {"schema": "hepta.cell.T7.bundle.v1", "source_bytes": len(source),
                    "source_sha256": hashlib.sha256(source).hexdigest(), "payload_bytes": len(payload),
                    "payload_sha256": payload_hash, "source_lock_sha256": lock_hash,
                    "input_files": len(contents), "input_bytes": sum(map(len, contents.values()))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="No freeze, files or execution; validate an in-memory bundle")
    args = parser.parse_args()
    contents = {name: (ROOT / name).read_bytes() for name in INPUTS}
    checked = json.loads(contents["PRECHECK.json"])
    if not checked["passed"] or checked["science_training_or_assessment_runs"] or checked["native_invocations"]:
        raise ValueError("Expected successful structure-only preflight")
    for name, expected in checked["source_identities"].items():
        if name not in contents or hashlib.sha256(contents[name]).hexdigest() != expected:
            raise ValueError("Source changed after structural preflight: " + name)
    records = {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} for name, data in contents.items()}
    lock_path = ROOT / "SOURCE_LOCK.json"
    if lock_path.exists():
        lock = json.loads(lock_path.read_bytes())
        if lock["files"] != records:
            raise ValueError("Source changed after freeze; retain original source/results")
        lock_bytes = lock_path.read_bytes()
    else:
        lock = {"schema": "hepta.cell.T7.source-lock.v1",
                "frozen_utc": "ROOT_FREEZE_PENDING" if args.check else datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "training_or_native_run_before_freeze": False,
                "bounded_structural_checks_before_freeze": True, "files": records}
        lock_bytes = encoded(lock)
        if not args.check:
            with lock_path.open("xb") as out:
                out.write(lock_bytes)
    contents["SOURCE_LOCK.json"] = lock_bytes
    source, receipt = pack(contents)
    receipt["preview_only_no_freeze_or_execution"] = args.check
    if not args.check:
        with (ROOT / "cloud_entry_t7.py").open("xb") as out:
            out.write(source)
        with (ROOT / "CLOUD_BUNDLE.json").open("xb") as out:
            out.write(encoded(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
