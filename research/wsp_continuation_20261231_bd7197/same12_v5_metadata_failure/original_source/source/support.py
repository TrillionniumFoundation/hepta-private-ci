"""Small metadata helpers; no target work on import."""
import hashlib
from pathlib import PurePosixPath

def need(ok, code):
    if not ok: raise ValueError(code)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def relative(name):
    need(type(name) is str and 0 < len(name) <= 240, "BOUNDED_RELATIVE_NAME")
    p = PurePosixPath(name)
    need(not p.is_absolute() and str(p) == name and all(x not in ("", ".", "..") for x in p.parts), "SAFE_RELATIVE_NAME")
    return name
