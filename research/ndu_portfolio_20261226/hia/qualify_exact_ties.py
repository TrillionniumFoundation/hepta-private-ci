"""Observe four additional exact half-grid ties in the retained native image."""

import argparse
import ctypes
import hashlib
import json
import platform
from pathlib import Path

from build_inputs import NAME, ROOT, oracle


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", type=Path, required=True)
    args = parser.parse_args()
    binding = json.loads((ROOT / "evidence/comparison_bindings.json").read_text())
    digest = hashlib.sha256(args.artifact.read_bytes()).hexdigest()
    assert digest == binding["emission"]["native_artifact"]["sha256"]
    library = ctypes.CDLL(str(args.artifact.resolve()))
    function = getattr(library, NAME)
    function.argtypes = [ctypes.c_int16, ctypes.c_int16, ctypes.c_uint16,
                        ctypes.c_int16, ctypes.c_uint16, ctypes.c_uint16]
    function.restype = ctypes.c_uint8
    cases = [(0, 1, 4, 0, 4, 4), (1, 0, 4, 0, 4, 4),
             (3, 0, 4, 0, 4, 4), (0, 3, 4, 0, 4, 4)]
    observations = []
    for case in cases:
        expected, actual = oracle(case), function(*case)
        assert actual == expected
        observations.append({"arguments": list(case), "expected": expected, "actual": actual})
    report = {"schema": "hepta.ndu.grid16.exact-tie-controls.v1", "native_artifact_sha256": digest,
              "execution_host_scope": "Separate ephemeral workspace, same retained ELF bytes",
              "system": platform.system(), "machine": platform.machine(), "cases": len(cases),
              "all_actual_outputs_match_fraction_oracle": True, "observations": observations,
              "timing_claimed": False, "part_of_original_282_case_workload": False}
    (ROOT / "evidence/exact_ties.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
