"""Predeclared cold-process conformance; one new 12-step continuation only."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capsule_types import CapsuleIdentity, canonical, file_digest


def write(path, value):
    with Path(path).open("x") as stream:
        stream.write(canonical(value) + "\n")


def compare_arrays(left, right):
    with np.load(left, allow_pickle=False) as a, np.load(right, allow_pickle=False) as b:
        assert set(a.files) == set(b.files)
        for key in a.files:
            assert a[key].shape == b[key].shape and a[key].dtype == b[key].dtype
            assert a[key].tobytes() == b[key].tobytes(), key
        return len(a.files)


def run(args):
    began = time.perf_counter()
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    (root / "requests").mkdir()
    here = Path(__file__).resolve().parent
    pins = {n: file_digest(here / n) for n in ("capsule_types.py", "capsule_backend.py", "capsule_worker.py")}
    records = []
    write(root / "START.json", dict(source_sha256={p.name: file_digest(p) for p in here.iterdir()
          if p.suffix in (".py", ".md")}, original_source_root=str(args.source_root), new_scientific_population=0))

    def checkpoint(folder, anchor_path=None):
        anchor_path = anchor_path or folder.parent / "ANCHOR.json"
        anchor = json.loads(anchor_path.read_text())
        return dict(folder=str(folder), anchor_path=str(anchor_path),
                    identity=CapsuleIdentity.from_verified(folder, anchor_path, anchor).record())

    def request(name, operation, cp, start, end):
        return dict(schema="hepta.population-backend-request.v1", operation_id=name,
                    operation=operation, checkpoint=cp, source_root=str(args.source_root),
                    adapter_sources=pins, from_time_ns=start, to_time_ns=end,
                    events_path=str(args.original / "original/EVENTS.npz"))

    def execute(name, value, output=None):
        request_path = root / "requests" / (name + ".json")
        write(request_path, value)
        output = output or root / name
        existed = output.exists()
        command = [sys.executable, "-I", "-B", str(here / "capsule_worker.py"),
                   "--request", str(request_path), "--request-sha256", file_digest(request_path),
                   "--output", str(output)]
        start = time.perf_counter()
        process = subprocess.run(command, capture_output=True, text=True)
        elapsed = time.perf_counter() - start
        result = json.loads(process.stdout) if process.returncode == 0 else None
        record = dict(name=name, command=command, returncode=process.returncode, stdout=process.stdout,
                      stderr=process.stderr, seconds=elapsed, result=result, prior_operation_existed=existed)
        records.append(record)
        write(root / (name + "_PROCESS.json"), record)
        write(root / (name + "_COST.json"), dict(new_state_steps=0 if existed or result is None else result.get("cost", {}).get("state_steps", 0),
              new_kernel_calls=0 if existed or result is None else result.get("cost", {}).get("kernel_calls", 0), process_seconds=elapsed))
        return result

    base = checkpoint(args.original / "results/base/capsule")
    sealed = execute("seal", request("seal", "seal", base, 1_000_000_000, 1_000_000_000))
    assert sealed and sealed["status"] == "COMPLETED", records[-1]
    complete_arrays = compare_arrays(Path(base["folder"]) / "arrays.npz", root / "seal/capsule/arrays.npz")
    advance_request = request("advance", "advance", checkpoint(root / "seal/capsule"), 1_000_000_000, 1_025_000_000)
    advanced = execute("advance", advance_request)
    assert advanced and advanced["status"] == "COMPLETED", records[-1]
    assert (advanced["cost"]["state_steps"], advanced["cost"]["kernel_calls"], advanced["cost"]["kernel_attempts"]) == (12, 36, 36)
    read = execute("read", request("read", "read", checkpoint(root / "advance/capsule"), 1_025_000_000, 1_025_000_000))
    assert read and read["status"] == "COMPLETED", records[-1]
    assert len({sealed["pid"], advanced["pid"], read["pid"]}) == 3
    assert compare_arrays(root / "advance/capsule/arrays.npz", root / "read/capsule/arrays.npz") == complete_arrays
    readout_arrays = compare_arrays(root / "advance/READOUT.npz", root / "read/READOUT.npz")
    with np.load(root / "seal/capsule/arrays.npz") as a, np.load(root / "advance/capsule/arrays.npz") as b:
        changed = [n for n in a.files if a[n].tobytes() != b[n].tobytes()]
    assert changed
    replay = execute("readback", advance_request, root / "advance")
    assert replay == advanced
    pending = root / "unknown"
    pending.mkdir()
    unknown_request = request("unknown", "advance", base, 1_000_000_000, 1_025_000_000)
    raw = (canonical(unknown_request) + "\n").encode()
    write(pending / "REQUEST.json", dict(request_sha256=hashlib.sha256(raw).hexdigest(), request=unknown_request))
    unknown = execute("unknown_readback", unknown_request, pending)
    assert unknown == {"status": "UNKNOWN", "dispatch": "READBACK_ONLY"}
    wrong_anchor = args.original / "results/split_continued/ANCHOR.json"
    coordinate = checkpoint(args.original / "results/merged/capsule", wrong_anchor)
    cases = [("coordinates", request("coordinates", "read", coordinate, 1_400_000_000, 1_400_000_000), "qualification_identity_changed:coordinates"),
             ("clock", request("clock", "advance", base, 1_000_000_000, 1_000_000_001), "unaligned_physical_clock")]
    changed_source = copy.deepcopy(base)
    changed_source["identity"]["components"]["source_sha256"] = "0" * 64
    cases.append(("source", request("source", "read", changed_source, 1_000_000_000, 1_000_000_000), "typed_checkpoint_identity_changed"))
    for name, value, reason in cases:
        result = execute(name, value)
        assert result and result["status"] == "REJECTED" and result["reason"] == reason, records[-1]
        assert result["cost"]["state_steps"] == result["cost"]["kernel_attempts"] == 0
    conflict_request = copy.deepcopy(advance_request)
    conflict_request["to_time_ns"] = 1_050_000_000
    assert execute("conflict", conflict_request, root / "advance") is None
    assert "operation_conflict" in records[-1]["stderr"]
    result = dict(schema="hepta.typed-population-conformance.v1", all_passed=True,
                  state_arrays=complete_arrays, readout_arrays=readout_arrays, changed_arrays=changed,
                  state_steps=12, kernel_attempts=36, kernel_calls=36, new_fits=0,
                  new_scientific_population=0, anchor_posture="UNANCHORED", authority="DENY_ALL",
                  cases=records, seconds=time.perf_counter() - began)
    write(root / "RESULTS.json", result)
    print(canonical({k: v for k, v in result.items() if k not in ("cases", "changed_arrays")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("source-root", "original", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
