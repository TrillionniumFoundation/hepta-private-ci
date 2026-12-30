"""Apply the frozen native process limits before exec of the pinned Rust probe."""
import ctypes
import os
import resource
import signal
import sys

if len(sys.argv) != 5:
    raise SystemExit("probe_exec BINARY ENCODER REQUESTS NEW_RESULT")
parent = os.getppid()
libc = ctypes.CDLL(None, use_errno=True)
if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent:
    raise SystemExit(125)
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
if libc.prctl(4, 0, 0, 0, 0) != 0:
    raise SystemExit(125)
os.execv(sys.argv[1], sys.argv[1:])
