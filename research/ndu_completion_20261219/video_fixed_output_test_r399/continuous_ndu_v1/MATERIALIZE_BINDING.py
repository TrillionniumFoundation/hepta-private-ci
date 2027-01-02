"""Write the exact reviewed binding only; no tensor decoding or solver execution."""
import hashlib
import json
from pathlib import Path
import sys

source = json.loads((Path(__file__).parent / "INPUT_BINDING.source.json").read_bytes())
raw = source["content"].encode("utf-8")
if len(raw) != source["bytes"] or hashlib.sha256(raw).hexdigest() != source["sha256"]:
    raise ValueError("exact original binding mismatch")
with Path(sys.argv[1]).open("xb") as output:
    output.write(raw)
print(json.dumps({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                  "coefficient_calls": 0, "solver_calls": 0}))
