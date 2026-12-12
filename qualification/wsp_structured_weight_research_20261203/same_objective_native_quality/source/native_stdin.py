"""Pass one pinned, private request to the fixed native executable; no shell."""
import hashlib
import os
from pathlib import Path
import sys

if len(sys.argv) != 4:
    raise ValueError("native_stdin fixed-executable request-file request-sha")
path = Path(sys.argv[2])
fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
with os.fdopen(os.dup(fd), "rb") as stream:
    raw = stream.read(8 << 20)
if len(raw) >= 8 << 20 or hashlib.sha256(raw).hexdigest() != sys.argv[3]:
    raise ValueError("complete bounded native input identity")
os.lseek(fd, 0, os.SEEK_SET)
os.dup2(fd, 0)
os.close(fd)
os.execve(sys.argv[1], [sys.argv[1]], dict(os.environ))
