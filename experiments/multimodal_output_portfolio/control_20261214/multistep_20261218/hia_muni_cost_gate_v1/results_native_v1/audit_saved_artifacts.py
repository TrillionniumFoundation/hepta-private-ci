"""Audit saved validation artifacts without rerunning HIA or its reference."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

FILES = {
    "END.json", "LIMITS_ACTUAL.json", "REQUEST.json", "STDERR.raw.txt", "STDOUT.raw.txt",
    "results/RESULTS.json", "results/build_receipts.json", "results/canonical_core.json",
    "results/case_observations.jsonl.gz", "results/muni_gate.o", "results/muni_gate.o.hex",
    "results/muni_gate.so", "results/muni_gate.so.hex",
}
SOURCE_COMMIT = "19b08df6d48487ed2329d9c6eab7b0596932af30"
CORPUS_SHA256 = "ea898ae5f36304b6f1bad3af9316fcdf0b46e9db3b98f5e3ed38862794ebc403"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    actual = {p.relative_to(args.run_root).as_posix() for p in args.run_root.rglob("*") if p.is_file()}
    require(actual == FILES, "Unexpected or incomplete original artifact set")
    raw = {name: (args.run_root / name).read_bytes() for name in sorted(FILES)}
    manifest = {name: {"bytes": len(data), "sha256": sha(data)} for name, data in raw.items()}
    result = json.loads(raw["results/RESULTS.json"])
    end = json.loads(raw["END.json"])
    request = json.loads(raw["REQUEST.json"])
    limits = json.loads(raw["LIMITS_ACTUAL.json"])
    require(result["published_source_commit"] == request["source_commit"] == end["source_commit"] == SOURCE_COMMIT,
            "Published source identity differs")
    require(result["status"] == "passed" and result["complete_corpus"] is True and result["mismatches"] == [],
            "Saved validation did not pass")
    require(end["process_returncode"] == 0 and end["supervisor_timeout"] is False, "Execution did not finish normally")
    require(limits == end["limits_observed"] and limits["rlimit_as_bytes"] == [1073741824] * 2
            and limits["rlimit_cpu_seconds"] == [600] * 2, "Actual limits differ")
    require(request["wall_timeout_seconds"] == 600 and request["memory_limit_mechanism"] == "RLIMIT_AS",
            "Requested external supervisor differs")
    for stream in ("stdout", "stderr"):
        item = manifest[stream.upper() + ".raw.txt"]
        require(item["bytes"] == end[stream + "_bytes"] and item["sha256"] == end[stream + "_sha256"],
                "Saved process stream differs: " + stream)

    packed = raw["results/case_observations.jsonl.gz"]
    unpacked = gzip.decompress(packed)
    require(sha(packed) == result["observations_gzip_sha256"] and sha(unpacked) == result["observations_uncompressed_sha256"],
            "Observation stream hash differs")
    require(unpacked.endswith(b"\n"), "Observation stream has no final newline")
    groups, actions, ticks = Counter(), Counter(), Counter()
    corpus = hashlib.sha256()
    rows = unpacked.splitlines(keepends=True)
    for index, encoded in enumerate(rows):
        row = json.loads(encoded)
        require(encode(row) == encoded and row["index"] == index, "Row encoding or index differs")
        arguments = row["arguments"]
        require(type(arguments) is list and len(arguments) == 7, "Incorrect seven-argument ABI")
        for position, value in enumerate(arguments):
            lower, upper = (0, (1 << 32) - 1) if position == 2 else (-(1 << 31), (1 << 31) - 1)
            require(type(value) is int and lower <= value <= upper, "Argument outside declared ABI domain")
        require(all(type(row[key]) is int for key in ("native", "reference", "vm_result")), "Noninteger result")
        require(row["native"] == row["reference"] == row["vm_result"], "Stored three-way disagreement")
        require(row["native"] in (0, 1, 2, 3, (1 << 32) - 1), "Unexpected action")
        require(row["vm_status"] == "returned" and row["vm_program_sha256"] == result["canonical_core_sha256"],
                "VM did not return from expected program")
        require(type(row["vm_ticks"]) is int and row["vm_ticks"] == 102, "Unexpected tick count")
        require(type(row["vm_resources"]) is dict and bool(row["vm_resources"])
                and all(type(value) is int and value == 0 for value in row["vm_resources"].values()),
                "Nonzero or malformed VM resource counter")
        corpus.update(encode({"group": row["group"], "arguments": arguments}))
        groups[row["group"]] += 1
        actions[str(row["native"])] += 1
        ticks[str(row["vm_ticks"])] += 1
    require(len(rows) == 6785 and all(value == 6785 for value in result["counts"].values()), "Incomplete corpus")
    require(corpus.hexdigest() == result["case_corpus"]["sha256"] == CORPUS_SHA256, "Input corpus differs")
    require(dict(groups) == result["groups"] and dict(actions) == result["native_action_histogram"]
            and dict(ticks) == result["vm_tick_histogram"], "Stored summary differs from raw observations")
    for name, field in (("muni_gate.o", "object_sha256"), ("muni_gate.so", "shared_sha256"),
                        ("canonical_core.json", "canonical_core_sha256")):
        require(sha(raw["results/" + name]) == result[field], "Compiled artifact hash differs: " + name)
    for name in ("muni_gate.o", "muni_gate.so"):
        require(bytes.fromhex(raw["results/" + name + ".hex"].decode().strip()) == raw["results/" + name],
                "Hex copy differs: " + name)
    receipts = json.loads(raw["results/build_receipts.json"])
    require(receipts["canonical_core_sha256"] == result["canonical_core_sha256"], "Receipt program differs")
    for kind in ("object", "shared"):
        receipt = receipts[kind]
        require(receipt["ok"] is True and receipt["core_sha256"] == result["canonical_core_sha256"]
                and receipt["claims"]["direct_machine_code"] is True, "Unexpected build receipt")
        require(all(receipt["claims"][key] is False for key in
                    ("rust_codegen_used", "c_codegen_used", "llvm_codegen_used", "fallback_used")),
                "Unexpected code generation route")
    require(all((args.run_root / name).read_bytes() == data for name, data in raw.items()), "Input changed during audit")

    args.output.mkdir(parents=True, exist_ok=True)
    archive = args.output / "ORIGINAL_ARTIFACTS.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as container:
        for name, data in raw.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            container.writestr(info, data)
    with zipfile.ZipFile(archive) as container:
        require(container.testzip() is None and set(container.namelist()) == FILES, "Archive CRC or member set differs")
        require(all(container.read(name) == data for name, data in raw.items()), "Archive altered original bytes")
    write_json(args.output / "ARTIFACTS_MANIFEST.json", {
        "schema": "hepta.ndu.muni-gate.original-artifact-manifest.v1", "files": manifest,
        "archive": {"bytes": archive.stat().st_size, "sha256": sha(archive.read_bytes()), "format": "ZIP_STORED"},
    })
    report = {
        "schema": "hepta.ndu.muni-gate.saved-artifact-audit.v1", "passed": True,
        "source_commit": SOURCE_COMMIT, "original_artifacts": len(FILES), "observation_rows": len(rows),
        "input_corpus_sha256": corpus.hexdigest(), "groups": dict(groups), "native_action_histogram": dict(actions),
        "vm_tick_histogram": dict(ticks), "three_way_stored_agreement_rows": len(rows),
        "archive_member_bytes_and_crc_verified": len(FILES), "all_input_bytes_unchanged": True,
        "model_or_hia_or_reference_reexecuted": False,
        "scope": "Read-only posthoc consistency of saved records and packaging; not an independent rerun or backend proof.",
    }
    write_json(args.output / "POSTHOC_AUDIT.json", report)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
