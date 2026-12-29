"""Small create-only preservation helpers; no model or credential access."""
import hashlib
import json
import os
from pathlib import Path
import stat
import traceback
from urllib.parse import urlsplit
from urllib.error import URLError

class ContractError(ValueError):
    pass

def require(test, message):
    if not test:
        raise ContractError(message)

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + "\n").encode("utf8")

def parse(raw):
    def pairs(rows):
        answer = {}
        for key, value in rows:
            require(key not in answer, "duplicate JSON key")
            answer[key] = value
        return answer
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ContractError("nonfinite JSON")))

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(path):
    result = Path(path)
    require(result.is_absolute() and ".." not in result.parts, "absolute canonical path")
    require(not any(p.is_symlink() for p in (result, *result.parents)), "no symbolic links")
    return result

def identity_key(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def stable(path, cap):
    path = canonical(path)
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                "one regular source object")
        require(0 <= before.st_size <= cap, "bounded original")
        data = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    require(identity_key(before) == identity_key(after) and len(data) == before.st_size,
            "original changed during read")
    return data

def file_identity(path, cap):
    raw = stable(path, cap)
    return {"bytes": len(raw), "sha256": digest(raw)}

def write_all(fd, data):
    offset = 0
    while offset < len(data):
        count = os.write(fd, data[offset:])
        if count <= 0:
            raise OSError("write made no progress")
        offset += count

def sync_directory(path):
    fd = os.open(str(canonical(path)), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def exclusive(path, raw):
    require(type(raw) is bytes, "exact bytes payload")
    path = canonical(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        write_all(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    require(stable(path, len(raw)) == raw, "complete saved-byte readback")
    sync_directory(path.parent)
    return {"bytes": len(raw), "sha256": digest(raw)}

def safe_location(url):
    p = urlsplit(url)
    return {"scheme": p.scheme, "host": p.hostname, "path": p.path,
            "query_present": bool(p.query), "fragment_present": bool(p.fragment)}

def error_projection(error):
    message = str(error)
    code = getattr(error, "code", None)
    number = getattr(error, "errno", None)
    inner = error.reason if isinstance(error, URLError) else None
    inner_number = getattr(inner, "errno", None) if isinstance(inner, BaseException) else None
    return {
        "type": type(error).__module__ + "." + type(error).__qualname__,
        "message": message if type(error) is ContractError else "[private external message]",
        "message_is_public_literal": type(error) is ContractError,
        "message_chars": len(message),
        "message_sha256": digest(message.encode("utf8", "replace")),
        "http_status": code if type(code) is int else None,
        "errno": number if type(number) is int else None,
        "inner_exception": ({"type": type(inner).__module__ + "." + type(inner).__qualname__,
                             "errno": inner_number if type(inner_number) is int else None}
                            if isinstance(inner, BaseException) else None),
        "locations": [{"file": Path(f.filename).name, "line": f.lineno,
                       "function": f.name}
                      for f in traceback.extract_tb(error.__traceback__, limit=16)]
    }
