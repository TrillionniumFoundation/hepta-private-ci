#!/usr/bin/python3
"""Task-local cc shim: limit only the observed LLD linker's worker count."""
import json
import os
from pathlib import Path
import sys

arguments = sys.argv[1:]
using_lld = "-fuse-ld=lld" in arguments
if using_lld:
    arguments.append("-Wl,--threads=1")
log = os.environ.get("HEPTA_LINKER_LOG")
if log:
    with Path(log).open("a") as stream:
        stream.write(json.dumps({"executable": "/usr/bin/cc", "arguments": arguments,
                                 "lld_worker_limit_applied": using_lld}) + "\n")
os.execv("/usr/bin/cc", ["/usr/bin/cc", *arguments])
