#!/usr/bin/env python3
"""Frozen projected-AdamW T4 study with lossless bounded multipart transport."""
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

COMMIT = "0258ddd19087b9b55c33b6df80abd253eb3ccf2c"
PREFIX = "experiments/multimodal_output_portfolio/control/neural/"
REMOTE = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/" + COMMIT + "/" + PREFIX
REQUEST = "ndu-generator-step-projection-20261215-v1"
ARTIFACTS = [f"step_projection_{index:02d}.zip" for index in range(17)]
TRANSPORT_INDEX = "step_projection_transport.json"
DELIVERY_RECEIPT = "step_projection_delivery.json"
PINS = [["results/original/artifact-manifest.json","inputs/original/artifact-manifest.json",2155,"520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"],["run_neural_portfolio.py","sources/run_neural_portfolio.py",19981,"9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"],["generator_repair/run_generator_repair.py","sources/legacy_generator_repair.py",47643,"1b9fc429d1c57f712790f743b56057157ff509f80a3160d914ff30f8b6ab2563"],["step_projection/run_generator_step_projection.py","sources/run_generator_step_projection.py",27393,"527c5e06ec502814a62fb5e3fce1537733879acb1e8cde706ff86da6da498f3e"],["step_projection/projection_contract.py","sources/projection_contract.py",4718,"cd730e1ccc81f5d620b4ebbbc271b3960fc654baffa161419a38f3fa3c7150a2"],["step_projection/step_projection.py","sources/step_projection.py",9698,"65ca4743a3ec350d7e81b32fee4287a89d0a4a7d8471d7afbf40124c3bc360c1"],["step_projection/train_projection.py","sources/train_projection.py",10949,"0978083012220e1b8ce49a604f721153befa6e1e9d27a9e5f287082c68a2626b"],["step_projection/preflight_projection.py","sources/preflight_projection.py",7796,"a35571c22bb05be0fc46b079dff6bc5905e8415216ba569b54a1f1bc8a6e42b9"],["step_projection/PROTOCOL.md","sources/PROTOCOL.md",15037,"32c5b7e28e8e4bbf8db328af90fddc97a1634cd8596b2f3568003abd4473c04d"],["step_projection/source_manifest.json","sources/source_manifest.json",3561,"12710d79c2158bbd1a8c2fb129adcb83fd87a4f9410e8cfcc0153e48d3d66ea7"]]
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
            "--base-results", str(root / "inputs/original"),
            "--source-manifest", str(root / "sources/source_manifest.json"),
            "--source-manifest-sha256", "12710d79c2158bbd1a8c2fb129adcb83fd87a4f9410e8cfcc0153e48d3d66ea7",
            "--output", str(output), "--request-id", stage_id,
            "--max-seconds", str(work_seconds)]
    record = {"stage": name, "request_id": stage_id, "source_path": source,
              "source_sha256": digest((root / source).read_bytes()), "work_seconds": work_seconds}
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(root / "sources")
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


def archive(root, wrapper_started):
    archive_started = time.perf_counter()
    members = []
    for parent in ("sources", "outputs", "logs"):
        members.extend(path for path in (root / parent).rglob("*")
                       if path.is_file() and "__pycache__" not in path.parts)
    members += [root / name for name in ("input_provenance.json", "execution.json", "cloud_step_projection_bundle.py")
                if (root / name).is_file()]
    members = sorted(members)
    chunk_bytes, payload_bound = 256 * 1024, 30 * 1024 * 1024 - 65536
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
        if part.stat().st_size >= 30 * 1024 * 1024:
            raise ValueError("transport ZIP exceeds its declared bound")
        parts.append({"path": name, "bytes": part.stat().st_size, "sha256": digest(part.read_bytes()),
                      "chunk_count": len(entries)})
    if sum(row["bytes"] for row in parts) > 512 * 1024 * 1024:
        raise ValueError("aggregate transport bound exceeded")
    index = {"schema": "hepta-multipart-artifacts-v1", "request_id": REQUEST,
             "part_bytes_strictly_below": 30 * 1024 * 1024,
             "existing_provider_per_file_cap": 32 * 1024 * 1024,
             "collection_bound": 512 * 1024 * 1024,
             "artifacts": parts, "files": records, "file_count": len(records),
             "unpacked_bytes": sum(row["bytes"] for row in records),
             "archive_elapsed_seconds_before_index": time.perf_counter() - archive_started,
             "wrapper_elapsed_seconds_before_index": time.perf_counter() - wrapper_started}
    save(Path(TRANSPORT_INDEX), index)
    if Path(TRANSPORT_INDEX).stat().st_size > 1024 * 1024:
        raise ValueError("transport index exceeds frozen 1 MiB bound")
    if sum(row["bytes"] for row in parts) + Path(TRANSPORT_INDEX).stat().st_size > 512 * 1024 * 1024:
        raise ValueError("parts plus index exceed frozen aggregate bound")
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
    root = Path("hepta_step_projection_task").resolve()
    root.mkdir()
    shutil.copyfile(__file__, root / "cloud_step_projection_bundle.py")
    execution = {"schema": "hepta-step-projection-cloud-research-v1", "request_id": REQUEST,
                 "commit": COMMIT, "wrapper_sha256": digest(Path(__file__).read_bytes()),
                 "provider_timeout_seconds": 600, "wrapper_prearchive_deadline_seconds": 555,
                 "stages": [], "complete": False, "credentials_in_inputs": False}
    try:
        execution["preparation"] = prepare(root)
        if deadline - time.perf_counter() < 490:
            raise TimeoutError("input preparation left insufficient frozen projection execution window")
        execution["stages"].append(run_stage(root, "step_projection", "sources/run_generator_step_projection.py", 480, deadline))
        save(root / "execution.json", execution)
        execution["complete"] = all(stage.get("complete", False) for stage in execution["stages"])
    except Exception as exc:
        execution["failure"] = type(exc).__name__ + ": " + str(exc)
        execution["failure_traceback"] = traceback.format_exc()
    execution["elapsed_seconds_before_archive"] = time.perf_counter() - started
    execution["scientific_complete"] = bool(execution["complete"])
    execution["complete_scope"] = "scientific stages only; separate delivery receipt governs whole-task completion"
    execution["transport_status"] = "pending"
    save(root / "execution.json", execution)
    delivery = {"schema": "hepta-step-projection-delivery-v1", "request_id": REQUEST,
                "commit": COMMIT, "wrapper_sha256": digest(Path(__file__).read_bytes()),
                "scientific_complete": execution["scientific_complete"],
                "transport_complete": False, "complete": False,
                "expected_parts": ARTIFACTS, "expected_index": TRANSPORT_INDEX,
                "scientific_source_reexecuted": False}
    try:
        metadata = archive(root, started)
        delivery.update(artifact=metadata, transport_complete=True)
    except Exception as exc:
        delivery["transport_failure"] = {"type": type(exc).__name__, "message": str(exc),
                                          "traceback": traceback.format_exc()}
        execution["transport_status"] = "failed"
        execution["transport_failure"] = delivery["transport_failure"]
        execution["complete"] = False
        try:
            save(root / "execution.json", execution)
        except Exception as write_exc:
            delivery["execution_failure_record_write_failed"] = type(write_exc).__name__ + ": " + str(write_exc)
    delivery["complete"] = delivery["scientific_complete"] and delivery["transport_complete"]
    delivery["elapsed_seconds_before_delivery_write"] = time.perf_counter() - started
    save(Path(DELIVERY_RECEIPT), delivery)
    if Path(DELIVERY_RECEIPT).stat().st_size > 1024 * 1024:
        raise ValueError("delivery receipt exceeds frozen 1 MiB bound")
    declared = ARTIFACTS + [TRANSPORT_INDEX, DELIVERY_RECEIPT]
    present_total = sum(Path(name).stat().st_size for name in declared if Path(name).is_file())
    if present_total > 512 * 1024 * 1024:
        delivery.update(complete=False, transport_complete=False,
                        transport_failure={"type": "AggregateTransportLimit",
                                           "message": "all declared files exceed frozen 512 MiB bound"})
        save(Path(DELIVERY_RECEIPT), delivery)
    print(json.dumps({"complete": delivery["complete"],
                      "scientific_complete": delivery["scientific_complete"],
                      "transport_complete": delivery["transport_complete"],
                      "actual_completion_seconds": time.perf_counter() - started,
                      "delivery_receipt": {"path": DELIVERY_RECEIPT,
                          "bytes": Path(DELIVERY_RECEIPT).stat().st_size,
                          "sha256": digest(Path(DELIVERY_RECEIPT).read_bytes())},
                      "present_declared_bytes": present_total,
                      "stages": [{key: stage.get(key) for key in ("stage", "complete", "exit_code", "status", "elapsed_seconds")}
                                 for stage in execution["stages"]]}))
    return 0 if delivery["complete"] else 4



if __name__ == "__main__":
    raise SystemExit(main())

