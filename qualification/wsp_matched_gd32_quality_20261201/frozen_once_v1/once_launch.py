"""One frozen ordinary GD32 launch; no retry or alternate identity."""
import hashlib
import os
from pathlib import Path
import resource
import sys

BASE=Path(__file__).resolve().parent
REQUEST_SHA="19ba6f9f19f3fb0a30fab724f0d4db2b29fbae9c53b46b3eb26ef056ed96c7ce"
request=BASE/"REQUEST.private.json"
if hashlib.sha256(request.read_bytes()).hexdigest()!=REQUEST_SHA:
    raise ValueError("frozen canonical request")
if (BASE/"owner").exists() or (BASE/"external").exists():
    raise FileExistsError("original once-only output is already present")
os.umask(0o077)
for kind,soft,hard in ((resource.RLIMIT_CPU,480,485),
                      (resource.RLIMIT_AS,2147483648,2147483648),
                      (resource.RLIMIT_FSIZE,100663296,100663296)):
    inherited=resource.getrlimit(kind)[1]
    if inherited!=resource.RLIM_INFINITY and inherited<hard:
        raise ValueError("inherited ceiling below frozen bootstrap profile")
    resource.setrlimit(kind,(soft,hard))
allowed=sorted(os.sched_getaffinity(0))
if not allowed:
    raise ValueError("nonempty CPU affinity")
os.sched_setaffinity(0,{allowed[0]})
os.execv(sys.executable,[sys.executable,"-I","-B","-S",
    str(BASE/"owner_source/external_wait.py"),str(request),REQUEST_SHA,
    str(BASE/"external")])
