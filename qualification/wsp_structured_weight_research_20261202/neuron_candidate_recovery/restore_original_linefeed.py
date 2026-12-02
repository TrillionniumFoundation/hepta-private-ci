"""Recover the original candidate's complete bytes from the one solver output.

This performs no numerical operation or model execution.  Both SHA pins were
recorded before this wrapper was written.  The original recovery run remains
unchanged and retains its observed no-linefeed artifact identity.
"""
from pathlib import Path
import hashlib
import json
import time
import resource

root = Path(__file__).resolve().parent
raw = (root / "actual_v1/CANDIDATE_PRIVATE.MODEL.json").read_bytes()
assert len(raw) == 384621
assert hashlib.sha256(raw).hexdigest() == "96082b6f032d912752ff7f4549b92a59481a8de59d2f6966e48cd678e440f17c"
before = resource.getrusage(resource.RUSAGE_SELF)
start = time.monotonic()
restored = raw + b"\n"
assert len(restored) == 384622
assert hashlib.sha256(restored).hexdigest() == "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
out = root / "restored_original"
out.mkdir(exist_ok=False)
target = out / "CANDIDATE_PRIVATE.MODEL.json"
with target.open("xb") as f:
    f.write(restored)
after = resource.getrusage(resource.RUSAGE_SELF)
receipt = {"schema": "hepta-byte-exact-original-candidate-restoration-v1",
    "status": "ORIGINAL_CANDIDATE_COMPLETE_BYTES_RECOVERED",
    "restored_path": str(target), "restored_bytes": len(restored),
    "restored_sha256": hashlib.sha256(restored).hexdigest(),
    "recovery_canonical_json_bytes": len(raw), "recovery_canonical_json_sha256": hashlib.sha256(raw).hexdigest(),
    "only_transformation": "append one byte 0x0a; no parameter/JSON token changes",
    "old_source_recovered": False,
    "old_source_sha256": "ecfba7ef37d9fadbf5cbdd92ac8bf0b646fa0b65e5fde8dc01843dea27781e60",
    "recovery_source_sha256": hashlib.sha256((root/"full16_recovery.py").read_bytes()).hexdigest(),
    "old_experiment_cpu_seconds": 18.398197,
    "single_recovery_child_cpu_seconds": 17.906636,
    "single_recovery_child_wall_seconds": 17.992195532000096,
    "byte_wrapper_cpu_seconds": after.ru_utime-before.ru_utime+after.ru_stime-before.ru_stime,
    "byte_wrapper_wall_seconds": time.monotonic()-start,
    "new_solver_calls_in_wrapper": 0, "model_executions_in_wrapper": 0,
    "original_recovery_result_retained_unmodified": True,
    "prior_peer_receipt_recorded_sha256": "82926ad4489e9c916ec77348f82038997e4a999700c7b0a0f1450f9af5c85c03",
    "prior_peer_file_recovered": False,
    "scope": "Restored the complete original candidate, not the lost original source or original private proof files."}
receipt_path = out / "BYTE_RESTORATION_RECEIPT.json"
receipt_path.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
print(json.dumps(receipt))
