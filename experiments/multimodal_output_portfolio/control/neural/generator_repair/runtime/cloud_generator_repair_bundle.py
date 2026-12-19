#!/usr/bin/env python3
"""Frozen three-arm direct generator repair with bounded multipart transport."""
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

COMMIT = "e2bd449b8889e9ab92ab9a6ed1230756d0a9d800"
PREFIX = "experiments/multimodal_output_portfolio/control/neural/"
REMOTE = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/" + COMMIT + "/" + PREFIX
REQUEST = "ndu-generator-repair-20261214-v1"
ARTIFACTS = [f"generator_repair_{index:02d}.zip" for index in range(16)]
TRANSPORT_INDEX = "generator_repair_manifest.json"
PINS = [["results/original/artifact-manifest.json","inputs/original/artifact-manifest.json",2155,"520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"],["run_neural_portfolio.py","sources/base.py",19981,"9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"],["generator_repair/run_generator_repair.py","sources/generator_repair/run_generator_repair.py",47643,"1b9fc429d1c57f712790f743b56057157ff509f80a3160d914ff30f8b6ab2563"],["generator_repair/contract.py","sources/generator_repair/contract.py",4698,"1b92ff71001d36c53fa2edfa79492b3bd44614b3d7f74b127ef2c2845b0b410a"],["generator_repair/PROTOCOL.md","sources/generator_repair/PROTOCOL.md",13319,"af1529fafbaf87dccaece8147c29b8c64d83651dff2b74601a3d09bfb043fc86"]]
EXPECTED_RESULTS = {
    "original": "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138",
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
    for family in ("original",):
        manifest = json.loads((root / "inputs" / family / "artifact-manifest.json").read_text())
        entries = {row["path"]: row for row in manifest["files"]}
        names = ["result.json"] + [f"checkpoint_{seed}_{mode}.pt"
            for seed in (11, 23, 37) for mode in ("hepta", "ordinary")]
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
    stage_id = REQUEST
    output = root / "outputs" / name
    output.parent.mkdir(parents=True, exist_ok=True)
    logs = root / "logs"
    logs.mkdir(exist_ok=True)
    argv = [sys.executable, str(root / source),
            "--base-source", str(root / "sources/base.py"),
            "--contract-source", str(root / "sources/generator_repair/contract.py"),
            "--base-results", str(root / "inputs/original"),
            "--protocol", str(root / Path(source).parent / "PROTOCOL.md"),
            "--output", str(output), "--request-id", stage_id,
            "--max-seconds", str(work_seconds)]
    record = {"stage": name, "request_id": stage_id, "source_path": source,
              "source_sha256": digest((root / source).read_bytes()), "work_seconds": work_seconds}
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(root / "sources/generator_repair")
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
            "source_sha256", "protocol_sha256", "runtime", "actual_cost", "contract_source_sha256")}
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
    members += [root / name for name in ("input_provenance.json", "execution.json", "cloud_generator_repair_bundle.py")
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
    if sum(row["bytes"] for row in parts) > 512 * 1024 * 1024:
        raise ValueError("aggregate transport bound exceeded")
    index = {"schema": "hepta-multipart-artifacts-v1", "request_id": REQUEST,
             "part_bytes_strictly_below": 24 * 1024 * 1024,
             "existing_provider_per_file_cap": 32 * 1024 * 1024,
             "collection_bound": 512 * 1024 * 1024,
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
    root = Path("hepta_generator_repair_task").resolve()
    root.mkdir()
    shutil.copyfile(__file__, root / "cloud_generator_repair_bundle.py")
    execution = {"schema": "hepta-generator-repair-cloud-research-v1", "request_id": REQUEST,
                 "commit": COMMIT, "wrapper_sha256": digest(Path(__file__).read_bytes()),
                 "provider_timeout_seconds": 600, "wrapper_execution_bound_seconds": 555,
                 "stages": [], "complete": False, "credentials_in_inputs": False}
    try:
        execution["preparation"] = prepare(root)
        if deadline - time.perf_counter() < 490:
            raise TimeoutError("input preparation left insufficient generator repair execution window")
        execution["stages"].append(run_stage(root, "generator_repair", "sources/generator_repair/run_generator_repair.py", 480, deadline))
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

