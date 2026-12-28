"""Execute one pinned HIA-generated Bayes kernel from immutable verified bytes."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
from types import MappingProxyType
import weakref

SCALE = 1 << 24
MODEL = "969f3d6390ee70eda825e8be50d85648d719edceb1451aabbee32af8de00a2d6"
PROTECTED = "d4d53c80750fde8bce43fdd0290d9fd72b771b3f3becd7d3e9700040c1db53a0"
SOURCE = "ae0f4b6eb85b61c56a2982d2ce42f5d2f2b3a56c452034c4ce8d6be43faab384"
CORE = "1f019ee17b014ac750615d3be7a6b43c081b97ae936b2bc3075993bcb79c41b7"
STATE = "90f0314e354550932d2dc5c93a943b4f983cd5ced814721c0b24e90527a84cde"


def _unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON field")
        result[k] = v
    return result


def _json(data):
    def invalid(value):
        raise ValueError("nonfinite JSON value")
    return json.loads(data, object_pairs_hook=_unique, parse_constant=invalid)


def _snapshot(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
            raise ValueError("file must be regular and bounded")
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(fd, min(remaining, 65536))
            if not chunk:
                raise ValueError("file shortened during read")
            chunks.append(chunk)
            remaining -= len(chunk)
        after = os.fstat(fd)
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("file changed during read")
        return b"".join(chunks)
    finally:
        os.close(fd)


class NativeBayes:
    """The caller pins binding_sha256; the digest is identity, not authentication."""
    def __init__(self, directory, binding_sha256):
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "amd64"):
            raise ValueError("this emitted artifact requires Linux x86_64")
        if not isinstance(binding_sha256, str) or not re.fullmatch("[0-9a-f]{64}", binding_sha256):
            raise ValueError("an exact binding digest is required")
        directory = Path(directory)
        binding_bytes = _snapshot(directory / "binding.json", 16384)
        if hashlib.sha256(binding_bytes).hexdigest() != binding_sha256:
            raise ValueError("binding digest mismatch")
        binding = _json(binding_bytes)
        expected = {"schema", "model_digest", "protected_digest", "scale", "files", "catalog_sha256", "core_artifact", "native_artifact", "build_receipt", "core_receipt", "native_receipt"}
        if type(binding) is not dict or set(binding) != expected:
            raise ValueError("binding field set mismatch")
        if binding["schema"] != "hcsn.hia.bayes-q24.native-binding.v1" or binding["model_digest"] != MODEL or binding["protected_digest"] != PROTECTED:
            raise ValueError("wrong fixed model identity")
        if type(binding["scale"]) is not int or binding["scale"] != SCALE:
            raise ValueError("wrong quantization profile")
        if type(binding["files"]) is not dict or set(binding["files"]) != {"profile.json", "bayes.hiaasm", "bayes.so"}:
            raise ValueError("binding inventory mismatch")
        blobs = {}
        for name, expected_sha in binding["files"].items():
            if not isinstance(expected_sha, str) or not re.fullmatch("[0-9a-f]{64}", expected_sha):
                raise ValueError("invalid file digest")
            blob = _snapshot(directory / name, 1048576)
            if hashlib.sha256(blob).hexdigest() != expected_sha:
                raise ValueError("artifact content digest mismatch")
            blobs[name] = blob
        profile = _json(blobs["profile.json"])
        if profile["model_digest"] != MODEL or profile["protected_digest"] != PROTECTED or profile["fixed_core_sha256"] != CORE or profile["source_state_weights_sha256"] != STATE or profile["source_sha256"] != SOURCE or binding["files"]["bayes.hiaasm"] != SOURCE:
            raise ValueError("profile does not bind the qualified core and source")
        if binding["native_artifact"]["sha256"] != binding["files"]["bayes.so"]:
            raise ValueError("native artifact receipt identity mismatch")
        fd = os.memfd_create("hcsn-r2-bayes", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        try:
            blob = blobs["bayes.so"]
            position = 0
            while position < len(blob):
                count = os.write(fd, blob[position:])
                if count <= 0:
                    raise OSError("short memfd write")
                position += count
            seals = fcntl.F_SEAL_SEAL | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_GROW | fcntl.F_SEAL_WRITE
            fcntl.fcntl(fd, fcntl.F_ADD_SEALS, seals)
            if fcntl.fcntl(fd, fcntl.F_GET_SEALS) & seals != seals:
                raise ValueError("immutable native snapshot could not be sealed")
            library = ctypes.CDLL("/proc/self/fd/" + str(fd))
        except BaseException:
            os.close(fd)
            raise
        weakref.finalize(library, os.close, fd)
        function = library.update_bayes
        function.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64]
        function.restype = ctypes.c_uint64
        self._library = library
        self._function = function
        self._fd = fd
        self.identity = MappingProxyType({"binding_sha256": binding_sha256, "native_sha256": binding["files"]["bayes.so"], "model_digest": MODEL, "protected_digest": PROTECTED, "scale": SCALE})

    def update(self, ready_q24, action, observation):
        if any(type(v) is not int for v in (ready_q24, action, observation)):
            raise ValueError("exact integer inputs required; bool is not a state")
        if not 0 <= ready_q24 <= SCALE or action not in (0, 1) or observation not in (0, 1):
            raise ValueError("input outside the frozen Q24 profile")
        result = self._function(ready_q24, action, observation)
        if not 0 <= result <= SCALE:
            raise ArithmeticError("native output outside probability domain")
        return int(result)
