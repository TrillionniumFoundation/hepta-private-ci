"""Restore the complete fixed private input; no scientific code is executed."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -I -B restore_input.py FRESH_OUTPUT_DIRECTORY")
    here = Path(__file__).resolve().parent
    row = json.loads((here / "R350_PRIVATE_INPUT_COMPLETE_ORIGINAL.json").read_text())
    if row["schema"] != "hepta.lossless.original_binary.v1" or row["encoding"] != "base64":
        raise ValueError("fixed original envelope")
    data = base64.b64decode(row["content"], validate=True)
    if (row["filename"] != "R350_SAVED_INPUTS.original.tar.gz" or
            len(data) != 3499785 or row["bytes"] != len(data) or
            hashlib.sha256(data).hexdigest() != row["sha256"] or
            row["sha256"] != "e9bb0fa29f30a173b837eaf84f7900a5a4af939f76a9ecb83cbb54e5375b81bb"):
        raise ValueError("whole original input identity")
    target = Path(sys.argv[1])
    target.mkdir(mode=0o700, parents=False, exist_ok=False)
    with (target / row["filename"]).open("xb") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    observed = (target / row["filename"]).read_bytes()
    if observed != data:
        raise OSError("complete restored input readback")
    print(json.dumps({"restored": row["filename"], "bytes": len(data),
                      "sha256": row["sha256"], "scientific_calls": 0}))

if __name__ == "__main__":
    main()
