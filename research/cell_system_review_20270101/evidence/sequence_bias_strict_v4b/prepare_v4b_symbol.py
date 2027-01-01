#!/usr/bin/env python3
"""Use a shorter dedicated export without changing the three-input contract."""
import hashlib
import json
import pathlib
import time

root = pathlib.Path(__file__).resolve().parent
before = root / "v4_checked_quotient"
after = root / "v4b_checked_quotient"
after.mkdir(exist_ok=True)
t = time.perf_counter_ns()
source = (before / "sequence_bias_checked_quotient_v4.hepta").read_bytes()
workload = (before / "workload_checked_quotient_v4.json").read_bytes()
assert hashlib.sha256(source).hexdigest() == "4fe1e8adbf51147feb0aac094c4e5fc2e2800027922364d3cace761b9b0525a5"
assert hashlib.sha256(workload).hexdigest() == "78f011e825e13961a4766b74f0d25d273e610fa67aa1bc1ae6fe30056e9025f4"
old_name, new_name = b"bias_step_with_quotient", b"bias_q"
assert source.count(old_name) == 1 and workload.count(old_name) == 485
source2, workload2 = source.replace(old_name, new_name), workload.replace(old_name, new_name)
expected = json.loads(workload)
for c in expected["cases"]:
    assert c["function"] == old_name.decode()
    c["function"] = new_name.decode()
assert json.loads(workload2) == expected and len(workload2) <= 65536
(after / "sequence_bias_checked_quotient_v4b.hepta").write_bytes(source2)
(after / "workload_checked_quotient_v4b.json").write_bytes(workload2)
(after / "ORACLE_CASES_DECIMAL.json").write_bytes((before / "ORACLE_CASES_DECIMAL.json").read_bytes())
manifest = json.loads((before / "HOST_PREPARATION_MANIFEST.json").read_text())
manifest.update({"function": new_name.decode(), "source_sha256": hashlib.sha256(source2).hexdigest(), "workload_sha256": hashlib.sha256(workload2).hexdigest(), "prior_source_sha256": hashlib.sha256(source).hexdigest(), "prior_workload_sha256": hashlib.sha256(workload).hexdigest(), "source_bytes": len(source2), "workload_bytes": len(workload2), "rename_only": True, "first_intake_failure_preserved": "v4 inline workload exceeded the published 65536-character intake ceiling", "prior_export_name": old_name.decode(), "rename_validation_and_file_io_wall_ns_decimal": str(time.perf_counter_ns() - t)})
(after / "HOST_PREPARATION_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, sort_keys=True))
