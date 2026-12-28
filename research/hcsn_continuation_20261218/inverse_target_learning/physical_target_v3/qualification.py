"""Persistence qualification only: no data factory, LP, inverse or training."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from inverse_target_learning.physical_target_v3.persistence import CaseStore
from inverse_target_learning.support import Ledger


def main():
    started = time.perf_counter()
    checks = []
    with tempfile.TemporaryDirectory(prefix="hcsn-physical-serialization-") as temporary:
        directory = Path(temporary)
        ledger, values = Ledger(), np.arange(6, dtype=float).reshape(2, 3)
        original = values.copy()
        store = CaseStore(directory, ledger)
        for name, flag in (("candidate_accepted", True), ("candidate_rejected", False)):
            store.write(name, {"gates": {"mean_ce_decrease": bool(np.float64(1 if flag else 0) > 0)},
                               "status": "accepted" if flag else "rowspace_incompatible"}, {"target": values})
        values[:] = -1
        for name, expected in (("candidate_accepted", True), ("candidate_rejected", False)):
            with np.load(directory / (name + ".npz"), allow_pickle=False) as saved:
                record = json.loads(str(saved["record_json"]))
                checks.append(type(record["gates"]["mean_ce_decrease"]) is bool)
                checks.append(record["gates"]["mean_ce_decrease"] is expected)
                checks.append(bool(np.array_equal(saved["target"], original)))
        try:
            store.write("candidate_accepted", {}, {})
        except FileExistsError:
            checks.append(True)
        else:
            checks.append(False)
        try:
            store.write("unserializable", {"flag": np.bool_(True)}, {})
        except TypeError:
            checks.append(not (directory / "unserializable.npz").exists()
                          and not (directory / "unserializable.npz.tmp").exists())
        else:
            checks.append(False)
        summary = store.finish({"scientific_gate_passed": True, "execution_status": "qualification_only"})
        checks.append(len(summary["shards"]) == 2)
        for item in summary["shards"]:
            payload = (directory / item["file"]).read_bytes()
            checks.append(item["bytes"] == len(payload))
            checks.append(item["sha256"] == hashlib.sha256(payload).hexdigest())
        try:
            store.write("after_finish", {}, {})
        except ValueError:
            checks.append(True)
        else:
            checks.append(False)
    report = {"schema": "hcsn.physical-target.serialization-qualification.v1",
              "checks": len(checks), "passed": all(checks), "training_executed": False,
              "lp_executed": False, "data_factory_executed": False,
              "wall_seconds": time.perf_counter() - started}
    output = Path(__file__).with_name("QUALIFICATION_V3.json")
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report))
    if not all(checks):
        raise RuntimeError("serialization qualification failed")


if __name__ == "__main__":
    main()
