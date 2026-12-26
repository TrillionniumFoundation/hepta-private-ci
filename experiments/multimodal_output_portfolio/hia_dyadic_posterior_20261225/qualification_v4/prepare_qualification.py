"""Prepare the fixed matrix only after an immutable publication receipt exists."""
import argparse
import collections
import json
from pathlib import Path

from posterior_contract import HOST_REJECTION_INPUTS, admit_abi, decode_word, workload
from qualification_io import (
    admit_source, checked_file, create_bytes, create_json, json_bytes, read_json, sha256,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--publication", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    phase = "source_admission"
    try:
        manifest, receipt = admit_source(args.source, args.publication, args.manifest_sha256)
        create_bytes(args.output / "PUBLICATION_RECEIPT.json", args.publication.read_bytes())
        create_bytes(args.output / "source_snapshot/SOURCE_MANIFEST.json",
                     (args.source / "SOURCE_MANIFEST.json").read_bytes())
        for record in manifest["files"]:
            create_bytes(args.output / "source_snapshot" / record["path"],
                         checked_file(args.source, record))
        phase = "host_argument_admission"
        create_bytes(args.output / "HOST_REQUESTS.original.json", json_bytes(HOST_REJECTION_INPUTS))
        host_checks = []
        for index, arguments in enumerate(HOST_REJECTION_INPUTS):
            try:
                admit_abi(arguments)
            except ValueError as error:
                host_checks.append({"index": index, "original_arguments": arguments,
                                    "status": "rejected_before_native_call", "error": str(error)})
            else:
                raise RuntimeError("a frozen host rejection fixture was accepted")
        create_json(args.output / "HOST_ADMISSION.json",
                    {"checks": host_checks, "native_calls": 0, "mcp_api_rejection_claimed": False})
        phase = "fixed_workload"
        matrix = workload()
        raw = (json.dumps(matrix, separators=(",", ":"), sort_keys=True,
                          allow_nan=False) + "\n").encode()
        if matrix != read_json(args.source / "WORKLOAD.json"):
            raise RuntimeError("oracle reconstruction differs from authored fixed matrix")
        if raw != (args.source / "WORKLOAD.json").read_bytes():
            raise RuntimeError("workload serialization differs from authored fixed bytes")
        if len(raw.decode("utf-8")) > 65536:
            raise RuntimeError("workload exceeds discovered inline artifact profile")
        create_bytes(args.output / "WORKLOAD.json", raw)
        counts = collections.Counter()
        oracle = []
        for index, case in enumerate(matrix["cases"]):
            decoded = decode_word(case["arguments"], case["expected"]["values"][0])
            counts[decoded["status"]] += 1
            oracle.append({"index": index, "original_arguments": case["arguments"],
                           "expected_word": case["expected"]["values"][0], "decoded": decoded})
        if dict(counts) != {"defined": 287, "impossible_evidence": 2, "domain_rejected": 56}:
            raise RuntimeError("frozen case categories changed")
        create_json(args.output / "ORACLE.json", {"cases": oracle})
        create_json(args.output / "PREPARATION.json", {
            "status": "passed", "source_manifest_sha256": args.manifest_sha256,
            "published_commit": receipt["commit"], "unique_cases": 345,
            "counts": dict(counts), "host_rejection_checks": len(host_checks),
            "workload_sha256": sha256(raw), "workload_bytes": len(raw),
            "source_imports": 0, "compiles": 0, "native_calls": 0, "vm_calls": 0,
            "readback_note": "Python exact oracle preparation is not native qualification",
        })
    except Exception as error:
        create_json(args.output / "PREPARATION_FAILED.json",
                    {"phase": phase, "error_type": type(error).__name__, "error": str(error),
                     "native_calls": 0, "vm_calls": 0, "automatic_retry": False})
        raise
    finally:
        rows = []
        for path in sorted(args.output.rglob("*")):
            if path.is_file():
                raw = path.read_bytes()
                rows.append({"path": path.relative_to(args.output).as_posix(),
                             "bytes": len(raw), "sha256": sha256(raw)})
        create_json(args.output / "PREPARED_MANIFEST.json",
                    {"schema": "hepta-hia-posterior-prepared-v1", "files": rows})


if __name__ == "__main__":
    main()
