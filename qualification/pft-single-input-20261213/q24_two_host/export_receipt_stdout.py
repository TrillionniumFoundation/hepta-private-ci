"""Publication-only fallback after an authoritative EDQUOT failure.

Imports the exact already-staged arithmetic worker, leaves its calculations and
input identities unchanged, and replaces only save_new with stdout export.
No file is created or changed on the constrained worker host.
"""

import base64
import importlib.util
import json
from pathlib import Path
import sys
import zlib


publisher_sha256, root_text = sys.argv[1:]
root = Path(root_text)
spec = importlib.util.spec_from_file_location("existing_q24_worker", root / "qualify.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def stdout_export(path, receipt):
    body = dict(receipt["body"])
    body["artifact_publication"] = {
        "mode": "stdout_zlib_base64",
        "publisher_source_sha256": publisher_sha256,
        "worker_files_written": False,
        "reason": "prior authoritative EDQUOT failure at file publication",
    }
    receipt = module.seal(body)
    raw = module.canonical(receipt) + b"\n"
    packed = zlib.compress(raw, 9)
    info = {"name": path.name, "bytes": len(raw), "sha256": module.sha(raw),
            "publication": "stdout_zlib_base64", "compressed_bytes": len(packed)}
    print(json.dumps({"artifact": info,
                      "receipt_zlib_base64": base64.b64encode(packed).decode()},
                     separators=(",", ":")), flush=True)
    return info


module.save_new = stdout_export
module.worker(root, "right")
