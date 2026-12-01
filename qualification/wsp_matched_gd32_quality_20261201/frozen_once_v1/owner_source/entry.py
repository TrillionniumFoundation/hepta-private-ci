"""Fixed ordinary child limits, then exec the one authenticated GD32 runner."""
import os
from pathlib import Path
import resource
import sys

if len(sys.argv) != 4:
    raise ValueError("run path, frozen request path, frozen request SHA required")
program, request, request_sha = sys.argv[1:]
if not Path(program).is_absolute() or not Path(request).is_absolute():
    raise ValueError("frozen absolute paths")
resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
resource.setrlimit(resource.RLIMIT_FSIZE, (67108864, 67108864))
os.execv(sys.executable, [sys.executable, "-I", "-B", "-S", program, request, request_sha])
