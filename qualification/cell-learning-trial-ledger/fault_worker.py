"""Interrupt only this local qualification worker at explicit journal boundaries."""

import os
from pathlib import Path
import sys
import time

from trial_fixture import NativeKernel, REPOSITORY, TrialCellOwner, admit, arguments, invoke, write_json
from trial_owner import RequestConflict
from trial_contract import PendingTrial


def main(root, mode):
    kernel = NativeKernel(REPOSITORY, root / "native-cache")
    owner = TrialCellOwner(root / "owner.sqlite")
    args = arguments(root, name="trial:" + mode, tag="race" if mode.startswith("race") else mode,
                     maximum={"native5": 3, "native7": 1})
    _, request_digest = admit(owner, args)
    if mode.startswith("race"):
        write_json(root / (mode + ".ready.json"), {"ready": True})
        deadline = time.monotonic() + 10
        while not (root / "GO").exists():
            if time.monotonic() > deadline:
                raise TimeoutError("parent did not release the local race barrier")
            time.sleep(0.01)

    def execute(meter):
        if mode == "before":
            os._exit(81)
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        result = invoke(meter, kernel, 5)
        write_json(root / (mode + ".native.json"), {"native_calls": kernel.native_calls,
            "identity": kernel.identity, "dimensions": {"width": 5}, "result": result})
        if mode == "after-call":
            os._exit(82)
        if mode == "after-proof":
            outcome = {"request_digest": request_digest, "status": "completed", "issued": meter.issued,
                "returned_successfully": meter.returned_successfully, "result": result, "error": None,
                "wall_ns": time.perf_counter_ns() - wall, "process_cpu_ns": time.process_time_ns() - cpu,
                **meter.sequence_record()}
            write_json(root / "RECOVERABLE_OUTCOME.json", outcome)
            os._exit(83)
        return result

    try:
        receipt = owner.run_trial(*args, execute)
        write_json(root / (mode + ".receipt.json"), receipt)
        if mode == "after-commit":
            os._exit(84)
        status = {"status": "completed", "native_calls": kernel.native_calls}
    except (RequestConflict, PendingTrial) as error:
        status = {"status": type(error).__name__, "native_calls": kernel.native_calls}
    finally:
        owner.close()
    write_json(root / (mode + ".result.json"), status)
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2]))
