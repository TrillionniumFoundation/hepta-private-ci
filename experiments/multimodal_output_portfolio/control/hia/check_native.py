#!/usr/bin/env python3
"""Replay the frozen integer oracle against exact HIA-emitted native bytes."""
import ctypes
import hashlib
import json
from pathlib import Path

def main():
    root = Path(__file__).resolve().parent
    library = root / "portfolio_selector.so"
    expected_native_sha = "da0d699f7f4bd631939c30377a4fcdcdda09a09d9d6b7aaa594d618e5feb771a"
    assert hashlib.sha256(library.read_bytes()).hexdigest() == expected_native_sha
    workload = json.loads((root / "workload.json").read_text())
    native = ctypes.CDLL(str(library)).select_action
    native.argtypes = [ctypes.c_uint64] * 6 + [ctypes.c_int64] * 5
    native.restype = ctypes.c_int64
    observed = []
    for index, case in enumerate(workload["cases"]):
        result = int(native(*case["arguments"]))
        assert case["expected"] == {"status": "returned", "values": [result]}, (index, result, case)
        observed.append(result)
    report = {
        "schema": "hepta.output-control.hia-local-replay.v1",
        "native_sha256": expected_native_sha,
        "workload_sha256": hashlib.sha256((root / "workload.json").read_bytes()).hexdigest(),
        "planned_cases": len(workload["cases"]),
        "completed_cases": len(observed),
        "mismatches": 0,
        "source_of_expected": "independent Python arbitrary-precision feasibility and sorted argmax",
        "native_origin": "retained live hia-direct shared artifact, exact bytes",
        "universal_machine_refinement_proved": False,
    }
    print(json.dumps(report))

if __name__ == "__main__":
    main()

