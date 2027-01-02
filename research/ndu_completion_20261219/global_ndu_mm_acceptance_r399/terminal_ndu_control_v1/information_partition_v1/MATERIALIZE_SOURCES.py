"""Copy exact retained sources; this script never imports or runs a candidate."""
import hashlib
import json
from pathlib import Path
import sys

packet = json.loads((Path(__file__).parent / "SOURCE_INPUTS.json").read_bytes())
target = Path(sys.argv[1])
target.mkdir(mode=0o700)
seen = set()
for row in packet["files"]:
    name = row["name"]
    if name in seen or Path(name).name != name or name in (".", ".."):
        raise ValueError("unique flat source filename required")
    seen.add(name)
    raw = row["text"].encode("utf-8")
    if len(raw) != row["pin"]["bytes"] or hashlib.sha256(raw).hexdigest() != row["pin"]["sha256"]:
        raise ValueError("source pin mismatch")
    with (target / name).open("xb") as output:
        output.write(raw)
print(json.dumps({"copied": len(seen), "candidate_calls": 0}))
