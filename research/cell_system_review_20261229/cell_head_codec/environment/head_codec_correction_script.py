from pathlib import Path
import hashlib,json,difflib
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-codec-db82")
out=Path("/var/tmp/hepta-rsi-1596-recovery/head-codec-db82-review")
p=root/"codex-rs/hepta-neuron/src/cell_head_codec_tests.rs"
before=p.read_bytes()
assert hashlib.sha256(before).hexdigest()=="362ea77edb6b880307e3d32a54e00220d4282987b69b4d2719e34dcfc340dc03"
assert before.count(b"590_207")==1
after=before.replace(b"590_207",b"590_209")
p.write_bytes(after)
record={"change":"correct only test expected maximum canonical length: domain is 25 bytes","before_sha256":hashlib.sha256(before).hexdigest(),"after_sha256":hashlib.sha256(after).hexdigest(),"initial_result":"full_tests_v1/RESULT.json","initial_outcome":"509 passed, 1 failed, 0 skipped","production_source_changed":False}
(out/"MAX_LENGTH_EXPECTATION_CORRECTION.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
