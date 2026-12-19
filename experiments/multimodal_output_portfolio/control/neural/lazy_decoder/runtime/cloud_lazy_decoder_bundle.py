#!/usr/bin/env python3
"""Frozen final-only lazy decoder equivalence and exact dense-MAC accounting."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

COMMIT = "7f1378282e996bc510b6ce8caaba67435bfc497c"
PREFIX = "experiments/multimodal_output_portfolio/control/neural/"
REMOTE = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/" + COMMIT + "/" + PREFIX
REQUEST = "ndu-lazy-decoder-20261214-v1"
ARTIFACTS = [f"lazy_decoder_{index:02d}.zip" for index in range(8)]
TRANSPORT_INDEX = "lazy_decoder_manifest.json"
PINS = [
    [
        "run_neural_portfolio.py",
        "sources/base.py",
        19981,
        "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
    ],
    [
        "run_residual_refinement.py",
        "sources/residual.py",
        22642,
        "ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
    ],
    [
        "v2/run_control_v2.py",
        "sources/v2/run_control_v2.py",
        25575,
        "ba58cd351ecd7bca711a49e4186bdcedc3c7caa73b35edbd2739531be3de18f8"
    ],
    [
        "v2/ridge_controller.py",
        "sources/v2/ridge_controller.py",
        5053,
        "0949ebe907a5c627160dbf6b4730c0630b2706546394787e61d0a0178b270e83"
    ],
    [
        "lazy_decoder/run_lazy_decoder.py",
        "sources/lazy_decoder/run_lazy_decoder.py",
        29567,
        "1b87248cfd05ddfb271f4d6e5ee9ebb34f1e85243d9efba9add3fa46febc5670"
    ],
    [
        "lazy_decoder/PROTOCOL.md",
        "sources/lazy_decoder/PROTOCOL.md",
        6731,
        "d4319556850d80af83cc9b5bbbe3f2d0d5b35642250163d22ae7ce6fa8ad5c67"
    ],
    [
        "results/original/artifact-manifest.json",
        "inputs/original/artifact-manifest.json",
        2155,
        "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
    ],
    [
        "results/residual/artifact-manifest.json",
        "inputs/residual/artifact-manifest.json",
        6400,
        "9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a"
    ],
    [
        "results/control_v2/artifact-manifest.json",
        "inputs/control_v2/artifact-manifest.json",
        10767,
        "e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c"
    ]
]
EXPECTED_RESULTS = {
    "original": "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138",
    "residual": "fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850",
    "control_v2": "457e990f38d91118b4a546a53080439dfe3d7fb6876c4c4484ec20a8494f7365",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def download(root, spec):
    remote, local, size, expected = spec
    path = root / local
    if path.is_file():
        data = path.read_bytes()
    else:
        with urllib.request.urlopen(REMOTE + remote, timeout=25) as response:
            data = response.read(size + 1)
    if len(data) != size or digest(data) != expected:
        raise ValueError("immutable input mismatch: " + local)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(data)
    return {"path": local, "repository_path": PREFIX + remote,
            "commit": COMMIT, "bytes": len(data), "sha256": expected}


def prepare(root):
    tick = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda spec: download(root, spec), PINS))
    additional = []
    for family in ("original", "residual", "control_v2"):
        manifest = json.loads((root / "inputs" / family / "artifact-manifest.json").read_text())
        entries = {row["path"]: row for row in manifest["files"]}
        names = ["result.json"]
        for seed in (11, 23, 37):
            for mode in ("hepta", "ordinary"):
                if family == "original":
                    names.append(f"checkpoint_{seed}_{mode}.pt")
                elif family == "residual":
                    for arm in ("initial_only", "latest"):
                        names.extend((f"residual_{seed}_{mode}_{arm}.pt", f"controllers_{seed}_{mode}_{arm}.pt"))
                else:
                    for arm in ("initial_only", "latest"):
                        names.append(f"controllers_{seed}_{mode}_{arm}.pt")
        if entries["result.json"]["sha256"] != EXPECTED_RESULTS[family]:
            raise ValueError("result binding mismatch")
        for name in names:
            record = entries[name]
            additional.append((f"results/{family}/{name}", f"inputs/{family}/{name}",
                               record["bytes"], record["sha256"]))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows += list(pool.map(lambda spec: download(root, spec), additional))
    compiled = []
    for remote, local, size, expected in PINS:
        if local.endswith(".py"):
            py_compile.compile(str(root / local), doraise=True)
            compiled.append(local)
    provenance = {"schema": "hepta-public-pinned-inputs-v1", "commit": COMMIT,
                  "files": sorted(rows, key=lambda row: row["path"]),
                  "py_compile_passed": compiled, "elapsed_seconds": time.perf_counter() - tick}
    save(root / "input_provenance.json", provenance)
    return provenance


def run_stage(root, name, source, work_seconds, deadline):
    stage_id = REQUEST + "-" + name
    output = root / "outputs" / name
    output.parent.mkdir(parents=True, exist_ok=True)
    logs = root / "logs"
    logs.mkdir(exist_ok=True)
    argv = [sys.executable, str(root / source),
            "--base-source", str(root / "sources/base.py"),
            "--residual-source", str(root / "sources/residual.py"),
            "--base-results", str(root / "inputs/original"),
            "--residual-results", str(root / "inputs/residual"),
            "--protocol", str(root / Path(source).parent / "PROTOCOL.md"),
            "--output", str(output), "--request-id", stage_id,
            "--max-seconds", str(work_seconds)]
    argv += ["--v2-source", str(root / "sources/v2/run_control_v2.py"),
             "--ridge-source", str(root / "sources/v2/ridge_controller.py"),
             "--v2-results", str(root / "inputs/control_v2")]
    record = {"stage": name, "request_id": stage_id, "source_path": source,
              "source_sha256": digest((root / source).read_bytes()), "work_seconds": work_seconds}
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(root / "sources/v2")
    tick = time.perf_counter()
    try:
        timeout = min(work_seconds + 7, deadline - time.perf_counter())
        if timeout <= 0:
            raise TimeoutError("wrapper execution window exhausted")
        with (logs / (name + ".stdout.txt")).open("wb") as stdout, (logs / (name + ".stderr.txt")).open("wb") as stderr:
            completed = subprocess.run(argv, stdout=stdout, stderr=stderr, env=environment, timeout=timeout, check=False)
        record["exit_code"] = completed.returncode
    except Exception as exc:
        record["failure"] = type(exc).__name__ + ": " + str(exc)
        record["exit_code"] = None
    record["elapsed_seconds"] = time.perf_counter() - tick
    result_path = output / "result.json"
    if result_path.is_file():
        value = json.loads(result_path.read_text())
        record["result"] = {key: value.get(key) for key in (
            "complete", "invariants_passed", "outcome", "test_evaluated", "old_sealed_data_opened", "failure",
            "elapsed_seconds", "device", "device_name", "cuda_available", "torch",
            "source_sha256", "ridge_source_sha256", "protocol_sha256")}
        record["result_sha256"] = digest(result_path.read_bytes())
    else:
        record["result_missing"] = True
    record["complete"] = record["exit_code"] == 0 and bool(record.get("result", {}).get("complete"))
    return record


def archive(root):
    members = []
    for parent in ("sources", "outputs", "logs"):
        members.extend(path for path in (root / parent).rglob("*")
                       if path.is_file() and "__pycache__" not in path.parts)
    members += [root / name for name in ("input_provenance.json", "execution.json", "cloud_lazy_decoder_bundle.py")
                if (root / name).is_file()]
    members = sorted(members)
    chunk_bytes, payload_bound = 1024 * 1024, 24 * 1024 * 1024 - 65536
    groups, loads, records = [[] for _ in ARTIFACTS], [0] * len(ARTIFACTS), []
    group = 0
    for number, path in enumerate(members):
        size = path.stat().st_size
        record = {"path": path.relative_to(root).as_posix(), "bytes": size,
                  "sha256": digest(path.read_bytes()), "chunks": []}
        offsets = range(0, size, chunk_bytes) if size else (0,)
        for offset in offsets:
            length = min(chunk_bytes, size - offset)
            while group < len(groups) and loads[group] + length > payload_bound:
                group += 1
            if group >= len(groups):
                raise ValueError("declared multipart payload capacity exceeded")
            member = f"chunks/{number:05d}/{offset:010d}.bin"
            groups[group].append((path, offset, length, member, record))
            loads[group] += length
        records.append(record)
    parts = []
    for name, entries in zip(ARTIFACTS, groups):
        with zipfile.ZipFile(name, "x", compression=zipfile.ZIP_STORED) as bundle:
            for path, offset, length, member, record in entries:
                with path.open("rb") as stream:
                    stream.seek(offset)
                    body = stream.read(length)
                if len(body) != length:
                    raise ValueError("source member changed during multipart export")
                bundle.writestr(member, body)
                record["chunks"].append({"artifact": name, "member": member, "offset": offset,
                                         "bytes": length, "sha256": digest(body)})
        part = Path(name)
        if part.stat().st_size >= 24 * 1024 * 1024:
            raise ValueError("transport ZIP exceeds its declared bound")
        parts.append({"path": name, "bytes": part.stat().st_size, "sha256": digest(part.read_bytes()),
                      "chunk_count": len(entries)})
    if sum(row["bytes"] for row in parts) > 256 * 1024 * 1024:
        raise ValueError("aggregate transport bound exceeded")
    index = {"schema": "hepta-multipart-artifacts-v1", "request_id": REQUEST,
             "part_bytes_strictly_below": 24 * 1024 * 1024,
             "existing_provider_per_file_cap": 32 * 1024 * 1024,
             "collection_bound": 256 * 1024 * 1024,
             "artifacts": parts, "files": records, "file_count": len(records),
             "unpacked_bytes": sum(row["bytes"] for row in records)}
    save(Path(TRANSPORT_INDEX), index)
    return {"index": {"path": TRANSPORT_INDEX, "bytes": Path(TRANSPORT_INDEX).stat().st_size,
                      "sha256": digest(Path(TRANSPORT_INDEX).read_bytes())},
            "artifacts": parts, "file_count": len(records), "unpacked_bytes": index["unpacked_bytes"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only")
    parser.add_argument("provider_source_path", nargs="?")
    args = parser.parse_args()
    if args.provider_source_path is not None and Path(args.provider_source_path).resolve() != Path(__file__).resolve():
        raise ValueError("provider source argument must identify this exact script")
    if args.prepare_only:
        root = Path(args.prepare_only).resolve()
        root.mkdir(parents=True, exist_ok=True)
        prepared = prepare(root)
        print(json.dumps({"prepared": True, "files": len(prepared["files"]),
                          "bytes": sum(row["bytes"] for row in prepared["files"]),
                          "py_compile_passed": prepared["py_compile_passed"]}))
        return 0
    started = time.perf_counter()
    deadline = started + 555
    root = Path("hepta_lazy_task").resolve()
    root.mkdir()
    shutil.copyfile(__file__, root / "cloud_recursive_bundle.py")
    execution = {"schema": "hepta-lazy-decoder-cloud-research-v1", "request_id": REQUEST,
                 "commit": COMMIT, "wrapper_sha256": digest(Path(__file__).read_bytes()),
                 "provider_timeout_seconds": 600, "wrapper_execution_bound_seconds": 555,
                 "stages": [], "complete": False, "credentials_in_inputs": False}
    try:
        execution["preparation"] = prepare(root)
        if deadline - time.perf_counter() < 190:
            raise TimeoutError("input preparation left insufficient lazy decoder execution window")
        execution["stages"].append(run_stage(root, "lazy_decoder", "sources/lazy_decoder/run_lazy_decoder.py", 180, deadline))
        save(root / "execution.json", execution)
        execution["complete"] = all(stage.get("complete", False) for stage in execution["stages"])
    except Exception as exc:
        execution["failure"] = type(exc).__name__ + ": " + str(exc)
        execution["failure_traceback"] = traceback.format_exc()
    execution["elapsed_seconds"] = time.perf_counter() - started
    save(root / "execution.json", execution)
    metadata = archive(root)
    print(json.dumps({"complete": execution["complete"], "elapsed_seconds": execution["elapsed_seconds"],
                      "artifact": metadata,
                      "stages": [{key: stage.get(key) for key in ("stage", "complete", "exit_code", "status", "elapsed_seconds")}
                                 for stage in execution["stages"]]}))
    return 0 if execution["complete"] else 4


if __name__ == "__main__":
    raise SystemExit(main())
