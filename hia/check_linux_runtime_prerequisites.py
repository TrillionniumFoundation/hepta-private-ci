"""Record the system bwrap selected by the current Linux launcher rules."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


receipt_path = Path(sys.argv[1])
cwd = Path.cwd().resolve()
receipt = {"cwd": str(cwd), "path": os.environ.get("PATH"), "candidates": []}
try:
    if receipt["path"] is None:
        raise RuntimeError("PATH is unset")
    selected = None
    for directory in receipt["path"].split(os.pathsep):
        candidate = Path(directory) / "bwrap"
        if not candidate.is_file() or not os.access(candidate, os.X_OK):
            continue
        try:
            resolved = candidate.resolve(strict=True)
        except OSError:
            continue
        excluded = cwd.parent != cwd and resolved.is_relative_to(cwd)
        receipt["candidates"].append({"path": str(candidate), "resolved": str(resolved),
                                      "excluded_under_cwd": excluded})
        if not excluded:
            selected = resolved
            break
    if selected is None:
        raise RuntimeError("no eligible system bwrap on PATH")
    metadata = selected.stat()
    receipt["selected"] = str(selected)
    receipt["sha256"] = hashlib.sha256(selected.read_bytes()).hexdigest()
    receipt["stat"] = {"bytes": metadata.st_size, "mode": oct(stat.S_IMODE(metadata.st_mode)),
                       "uid": metadata.st_uid, "gid": metadata.st_gid,
                       "mtime_ns": metadata.st_mtime_ns}
    probes = [
        ("package", ["dpkg-query", "-W", "-f=${Package}\t${Version}\t${Status}\n", "bubblewrap"]),
        ("package_owner", ["dpkg-query", "-S", str(selected)]),
        ("version", [str(selected), "--version"]),
        ("help", [str(selected), "--help"]),
    ]
    for label, argv in probes:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=10, check=False)
        receipt[label] = {"argv": argv, "returncode": result.returncode,
                          "stdout": result.stdout, "stderr": result.stderr}
        if result.returncode:
            raise RuntimeError(f"{label} probe failed: {result.returncode}")
    help_text = receipt["help"]["stdout"] + receipt["help"]["stderr"]
    receipt["capabilities"] = {
        option: option in help_text
        for option in ("--as-pid-1", "--perms", "--argv0", "--ro-bind-fd")
    }
    if not all(receipt["capabilities"][option] for option in ("--as-pid-1", "--perms")):
        raise RuntimeError("selected bwrap lacks mandatory launcher capabilities")
    receipt["state"] = "qualified_system_dependency"
except Exception as error:
    receipt["state"] = "failed"
    receipt["error"] = f"{type(error).__name__}: {error}"
finally:
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
sys.exit(0 if receipt["state"] == "qualified_system_dependency" else 1)
