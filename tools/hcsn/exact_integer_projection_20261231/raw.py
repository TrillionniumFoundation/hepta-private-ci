"""EIS1 to EIP1 query ABI. Native execution has no arithmetic fallback."""
import hashlib
import json
from pathlib import Path
import struct

from ..numeric_belief_native_20261231 import hia_loader, native_f32_patch_adapter

Q30 = 1 << 30
FUNCTION = "exact_project_q30"
SCHEMA = "hepta.exact-integer-projection.v1"
MAX_BUFFER_BYTES = 1048576


def _dimensions(k, limbs, cursor):
    if (type(k) is not int or not 1 <= k <= 64 or type(limbs) is not int or not 2 <= limbs <= 1023
            or type(cursor) is not int or not 0 <= cursor <= 0xffffffff):
        raise ValueError("bounded K, limb count and u32 cursor required")


def pack_input(masses, limbs, cursor=0):
    if type(masses) not in (list, tuple) or len(masses) % 2:
        raise ValueError("even explicit integer mass vector required")
    _dimensions(len(masses)//2, limbs, cursor)
    if any(type(x) is not int or x < 0 or x.bit_length() > 32*limbs for x in masses):
        raise ValueError("unsigned masses must fit the declared limbs")
    return (b"EIS1"+struct.pack("<III", len(masses)//2, limbs, cursor)+
            b"".join(x.to_bytes(4*limbs, "little") for x in masses))


def pack_output(k, limbs, cursor=0, fill=0xa5):
    _dimensions(k, limbs, cursor)
    if type(fill) is not int or not 0 <= fill <= 255:
        raise ValueError("byte fill required")
    return b"EIP1"+struct.pack("<III", k, limbs, cursor)+bytes([fill])*(8*k+8*(limbs+1))


def parse_input(payload):
    if type(payload) is not bytes or len(payload) < 16 or payload[:4] != b"EIS1":
        raise ValueError("canonical EIS1 payload required")
    k, limbs, cursor = struct.unpack_from("<III", payload, 4)
    _dimensions(k, limbs, cursor)
    if len(payload) != 16+8*k*limbs:
        raise ValueError("EIS1 payload extent differs")
    masses = tuple(int.from_bytes(payload[16+4*limbs*j:16+4*limbs*(j+1)], "little") for j in range(2*k))
    return k, limbs, cursor, masses


def parse_output(payload):
    if type(payload) is not bytes or len(payload) < 16 or payload[:4] != b"EIP1":
        raise ValueError("canonical EIP1 output required")
    k, limbs, cursor = struct.unpack_from("<III", payload, 4)
    _dimensions(k, limbs, cursor)
    if len(payload) != 16+8*k+8*(limbs+1):
        raise ValueError("EIP1 output extent differs")
    q = struct.unpack_from("<"+"I"*(2*k), payload, 16)
    if (any(x >= Q30 for x in q) or not Q30-2*k < sum(q) <= Q30
            or any(payload[16+8*k:])):
        raise ValueError("noncanonical projected mass or scratch")
    return k, limbs, cursor, q


def reference(payload, before):
    """Independent integer division oracle; never invokes binary long division."""
    if type(payload) is not bytes or type(before) is not bytes:
        raise TypeError("byte buffers required")
    if len(payload) < 16 or len(before) < 16:
        return 10, before
    try:
        k, limbs, cursor, masses = parse_input(payload)
    except ValueError:
        return 10, before
    if (before[:4] != b"EIP1" or struct.unpack_from("<III", before, 4) != (k, limbs, cursor)
            or len(before) != 16+8*k+8*(limbs+1)):
        return 10, before
    if any(x == 0 for x in masses):
        return 12, before
    total = sum(masses)
    q = tuple(Q30*x//total for x in masses)
    return 0, before[:16]+struct.pack("<"+"I"*len(q), *q)+bytes(8*(limbs+1))


def runtime_sources():
    paths = [Path(__file__), Path(__file__).with_name("exact_project_q30.hepta"),
             Path(native_f32_patch_adapter.__file__), Path(hia_loader.__file__)]
    root = Path(__file__).resolve().parents[3]
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


RUNTIME_ID = hashlib.sha256(json.dumps({"schema": SCHEMA, "sources": runtime_sources()},
                                    sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class NativeProjection(native_f32_patch_adapter.NativeProgram):
    def __init__(self, hepta_root, workdir):
        payload = pack_input([1, 2], 2, 0xffffffff)
        before = pack_output(1, 2, 0xffffffff)
        zero = pack_input([1, 0], 2)
        examples = ((payload, before, 0), (zero, pack_output(1, 2), 12), (payload[:15], before, 10))
        cases = [dict(function=FUNCTION, arguments=[{"bytes_hex": p.hex()}, {"bytes_hex": s.hex()}],
                      expected=dict(status="returned", values=[code])) for p, s, code in examples]
        self.calls = []
        super().__init__(hepta_root, workdir, FUNCTION, Path(__file__).with_name("exact_project_q30.hepta").read_bytes(),
                         cases, MAX_BUFFER_BYTES)

    def project(self, payload, output=None, request_key=None):
        if output is None:
            k, limbs, cursor, _ = parse_input(payload)
            output = pack_output(k, limbs, cursor)
        code, after, receipt = self.run(payload, output, (), request_key)
        self.calls.append(dict(input=native_f32_patch_adapter.identity(payload),
            before=native_f32_patch_adapter.identity(output), after=native_f32_patch_adapter.identity(after),
            status=code, runtime_id=RUNTIME_ID,
            request_key=request_key or self.function+"/"+str(self.sequence), native_receipt=receipt))
        return code, after, receipt
