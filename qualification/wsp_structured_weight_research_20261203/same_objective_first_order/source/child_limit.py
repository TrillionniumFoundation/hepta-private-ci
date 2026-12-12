"""Fixed owner child limits; no shell, network, retries or detached work."""
import os
import resource
import sys

if len(sys.argv) < 6:
    raise ValueError("child_limit CPU_soft CPU_hard AS_bytes executable [args]")
soft, hard, address = map(int, sys.argv[1:4])
if not (1 <= soft < hard <= 64 and address == 4 * (1 << 30)):
    raise ValueError("unregistered child resource limits")
resource.setrlimit(resource.RLIMIT_CPU, (soft, hard))
resource.setrlimit(resource.RLIMIT_AS, (address, address))
resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
os.execve(sys.argv[4], sys.argv[4:], dict(os.environ))
