"""Bound host bridge for fixed, public seven-row experiments."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import numpy as np
from make_hia import HERE, ROLES, canon, check, pack

sys.path.insert(0, str(HERE.parent))
import hia_theta

SPEC = "f6f09db3cc23aed52b01cffccecebe64c29b0ddef438584c76f9e04d55ea2112"
MAX = 65536


def descriptors():
    data = (HERE/"bindings.json").read_bytes()
    check(sha256(data).hexdigest() == SPEC, "descriptor identity")
    return json.loads(data)


_ROLES = tuple(canon(r) for r in descriptors())
_HASHES = tuple(bytes.fromhex(r["digest"]) for r in descriptors())


def seal(expected, descriptor, records):
    """Use the descriptor from the producer and a separate consumer role."""
    check(type(expected) is str and expected in ROLES, "expected role")
    k = ROLES.index(expected)
    check(type(descriptor) is dict and canon(descriptor) == _ROLES[k], "descriptor mismatch")
    check(type(records) in (list, tuple) and 1 <= len(records) <= MAX, "batch")
    trusted = json.loads(_ROLES[k])
    payload = bytearray(_HASHES[k])
    for v in records:
        payload += struct.pack("<4I", *pack(trusted, v))
    return bytes(payload)


def c_header():
    specs = descriptors()
    def array(v):
        return "{" + ",".join(map(str,v)) + "}"
    def mat(rows):
        return "{" + ",".join(array(r) for r in rows) + "}"
    return "\n".join((
        "static const uint32_t tags[7]="+array([r["tag"] for r in specs])+";",
        "static const int16_t weights[7][18]="+mat([r["weights"] for r in specs])+";",
        "static const uint8_t hashes[7][32]="+mat(_HASHES)+";\n"))


class Reader:
    def __init__(self):
        check(sys.byteorder == "little", "ABI")
        self.hia = hia_theta._native_lerp()
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p = Path(d)
            (p/"rows.h").write_text(c_header(), encoding="ascii")
            (p/"integer.c").write_bytes((HERE/"integer.c").read_bytes())
            subprocess.run(["gcc", "-std=c11","-O3","-Wall","-Wextra","-Werror","-fPIC",
                            "-shared","integer.c","-o","integer.so"], cwd=p, check=True)
            self.bridge_file_bytes = (p/"integer.so").stat().st_size
            self.lib = ct.CDLL(str(p/"integer.so"))
        self.entry = self.lib.score_batch
        self.entry.argtypes = [ct.c_void_p, ct.c_uint, ct.c_uint32, ct.c_char_p, ct.c_size_t,
                               ct.c_void_p, ct.c_size_t]
        self.entry.restype = ct.c_int64
        self.resident = self.lib.resident_bytes()

    def read(self, expected, frame, arm="hia"):
        check(type(expected) is str and expected in ROLES and arm in ("hia","direct"), "role or arm")
        check(type(frame) is bytes and 48 <= len(frame) <= 32+16*MAX, "frame")
        n = (len(frame)-32)//16
        check(len(frame)==32+16*n, "alignment")
        out = np.empty(n, dtype=np.int32)
        calls = self.entry(self.hia, int(arm=="hia"), ROLES.index(expected), frame, len(frame),
                           out.ctypes.data, n)
        check(calls >= 0, "rejected frame")
        return out, calls
