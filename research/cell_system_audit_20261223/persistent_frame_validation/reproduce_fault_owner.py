"""Corrupt one actual native return; a failed proposal must remain pending."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repository, build = args.repository.resolve(), args.build.resolve()
    fixture = (
        repository
        / "research/cell_biomimetic_20261221/continuation_v2/persistent_memory"
    )
    sys.path[:0] = [str(repository), str(repository / "scripts"), str(fixture)]
    from owner_fixture import (
        BUDGET,
        CUE,
        component,
        create_population,
        partition,
        payload,
    )
    from scripts.hepta_cells.component_types import PendingExecution
    from scripts.hepta_cells.lifecycle import CellOwner
    from scripts.hepta_cells.native_persistent_runtime import NativePersistentRuntime

    args.output.mkdir(parents=True, exist_ok=False)
    build_result = json.loads((build / "BUILD_RESULT.json").read_bytes())
    native = NativePersistentRuntime(
        build / build_result["library"], build_result["library_sha256"]
    )
    real_function, returned = native._function, []

    def corrupt_value(source, source_len, destination, length, work, work_len):
        status = real_function(source, source_len, destination, length, work, work_len)
        before = ctypes.string_at(destination, length)
        if status != length:
            raise AssertionError("actual WRITE did not succeed before fault injection")
        # Header is 16 read bytes + 64 state bytes. Change only a retained value.
        ctypes.c_int32.from_address(destination + 80).value = 42
        after = ctypes.string_at(destination, length)
        returned.append(
            dict(
                status=status,
                uncorrupted_output_sha256=hashlib.sha256(before).hexdigest(),
                corrupted_output_sha256=hashlib.sha256(after).hexdigest(),
            )
        )
        return status

    native._function = corrupt_value
    owner = create_population(CellOwner, args.output / "owner.sqlite", native)
    part, model = partition(), component(native)
    saved = owner.checkpoint(part)
    result = dict(
        status="FAIL",
        library_sha256=native.library_sha256,
        scope="one actual native WRITE followed by explicit output corruption",
        runtime_sha256=hashlib.sha256(
            (
                repository / "scripts/hepta_cells/native_persistent_runtime.py"
            ).read_bytes()
        ).hexdigest(),
    )
    try:
        try:
            owner.step(part, model, "fault:write", payload(saved, "write", 1, CUE))
        except PendingExecution as error:
            result["refusal"] = str(error)
        else:
            raise AssertionError("corrupted native output was accepted by the owner")
        status = owner.status(part)
        row = owner.db.execute(
            "SELECT state FROM cells WHERE partition=?", (part.digest,)
        ).fetchone()
        unchanged = json.loads(row["state"]) == saved["state"]
        assert unchanged and status["sequence"] == 0
        assert status["pending"] == ["fault:write"]
        assert status["remaining_work_units"] == 10000 - BUDGET.max_work_units
        assert native.calls == len(returned) == 1
        result.update(
            status="PASS",
            real_native_calls=native.calls,
            returned_calls=returned,
            owner_state_unchanged=unchanged,
            owner_status=status,
            attempts=owner.attempts(part, "fault:write"),
        )
    finally:
        owner.close()
        (args.output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
