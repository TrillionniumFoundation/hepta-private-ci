"""Four signed Q24 lanes with separate occupancy. The host admits typed frames."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import struct
from time import perf_counter_ns

Q = 1 << 24
ZERO = (0,)*4
TAG = {"HOLD": 0, "WRITE": 1, "RESET": 2}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(raw):
    return sha256(raw).hexdigest()


def lanes(vector):
    require(type(vector) is tuple and len(vector) == 4 and
            all(type(x) is int and -8*Q <= x <= 8*Q for x in vector), "Q24 domain")


class Kernel:
    def __init__(self, tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src = Path(__file__).with_name("slot.hepta").read_bytes()
        out = Path(tmp) / "slot.so"
        start = perf_counter_ns()
        info = build_core(assemble_program(src), out, kind="shared", backend="native",
                          foreign_buffer_exports=(("slot_step",160),))
        require(info["ok"] and sha(out.read_bytes()) == info["artifact_sha256"], "build")
        self.library = ct.CDLL(str(out.resolve()))
        self.func = self.library.slot_step
        self.func.argtypes = (ct.c_void_p,ct.c_uint64)*2
        self.func.restype = ct.c_uint64
        self.info = {k:info[k] for k in ("artifact_sha256","core_sha256","implementation_sha256",
                                          "artifact_bytes","machine_text_bytes","target")}
        self.info.update(source_sha256=sha(src), compile_load_ns=perf_counter_ns()-start)
        self.calls = self.ffi_ns = 0

    def invoke(self, raw):
        require(len(raw) == 160, "typed frame length")
        source = ct.create_string_buffer(raw,160)
        dst = ct.create_string_buffer(96)
        begin = perf_counter_ns()
        status = self.func(source,160,dst,96)
        self.ffi_ns += perf_counter_ns()-begin
        self.calls += 1
        require(status == 0 and source.raw == raw, "native rejection")
        values = struct.unpack("<12q",dst.raw)
        require(values[0] in (0,1) and values[::3] == (values[0],)*4, "occupancy")
        if not values[0]:
            require(values == (0,)*12,"nonempty absent")
            return None
        a,b = values[1::3],values[2::3]
        lanes(a)
        lanes(b)
        return a,b

    def step(self, prior, op, value=None):
        require(op in TAG and (value is not None) == (op == "WRITE"), "action payload")
        first,latest = (ZERO,ZERO) if prior is None else prior
        v = ZERO if value is None else value
        for vector in (first,latest,v):
            lanes(vector)
        return self.invoke(b"".join(struct.pack("<5q",TAG[op],int(prior is not None),a,b,c)
                                   for a,b,c in zip(first,latest,v,strict=True)))
