"""In-process ABI for the fixed 135-node HIA v9 expiry policy. No policy construction."""
import ctypes as ct
import hashlib
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock

import numpy as np

D = Path(__file__).resolve().parent
SOURCE = 'c7661503f35f380989cf3abf969c6b1083b74b709a1a32a0dc60fa9f0c4aec6f'
STATIC = 'ba312f705af3ee937506d822c33767725f759477c7bde133441609821969a95d'
NATIVE = {
    'probe.py':'368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a',
    'DEPENDENCIES.json':'d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad'}
HEADER = struct.Struct('<8sQ32s')
REQUEST = struct.Struct('<8sQ32s8Q')
REPLY = struct.Struct('<21Q')
CLASSES = ('retry', 'done', 'expired_or_missing', 'unknown')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(valid):
    if not valid:
        raise ValueError('incorrect image, ABI, observation or sequence')


def uint(x):
    check(type(x) is int and 0 <= x < 1 << 64)
    return x


def request(epoch, version, c, mode, arg=0, value=0, seq=0, prev=0, age=0, pulse=0):
    check(type(version) is str and len(version) == 64 and version == bytes.fromhex(version).hex())
    args = (c, mode, arg, value, seq, prev, age, pulse)
    return REQUEST.pack(b'HNQREQ09', uint(epoch), bytes.fromhex(version), *map(uint, args))


class Kernel:
    def __init__(self, deps, folder):
        compiler = D.parent/'action_native'
        for f, expected in NATIVE.items():
            check(sha((compiler/f).read_bytes()) == expected)
        src = (D/'noisy.hepta').read_bytes()
        check(sha(src) == SOURCE)
        sys.path.insert(0, str(compiler))
        from probe import prepare
        _, emitter = prepare(deps.resolve())
        from hepta import hia_agent_assembly
        core = hia_agent_assembly.assemble_program(src.decode())
        machine = emitter.emit_program_machine(core, foreign_buffer_exports=(('noisy', 1 << 20),))
        paths = [folder/'noisy.so', folder/'repeat.so']
        for out in paths:
            emitter.compile_program_machine(machine, program=core, output=out, linker='ld')
        binary = paths[0].read_bytes()
        check(binary == paths[1].read_bytes())
        self.identity = dict(source=SOURCE, core=core.sha256, machine=sha(machine.object_bytes),
                             object_bytes=len(machine.object_bytes), elf=sha(binary), elf_bytes=len(binary))
        self.fn = ct.CDLL(str(paths[0].resolve())).noisy
        self.fn.argtypes = [ct.c_void_p,ct.c_size_t] * 3
        self.fn.restype = ct.c_uint64
        self.calls = 0

    def invoke(self, model, cmd, width=REPLY.size):
        dst = ct.create_string_buffer(b'\xff'*width, width)
        self.calls += 1
        status = self.fn(model, len(model), cmd, len(cmd), dst, width)
        return status, dst.raw

    def run(self, model, cmd):
        code, raw = self.invoke(model, cmd)
        if code:
            if code != 1 or any(raw):
                raise RuntimeError('native trap or dirty rejection')
            raise ValueError('rejected by HIA')
        return REPLY.unpack(raw)


@dataclass(frozen=True)
class Probe:
    parent: str
    epoch: int
    context: int
    age: int
    ordinal: int


@dataclass(frozen=True, eq=False)
class Page:
    """The caller supplies an independently verified full digest at model import."""
    kernel: Kernel
    raw: bytes = field(repr=False)
    epoch: int
    digest: str
    version: str = field(init=False)
    model: bytes = field(init=False, repr=False)

    def __post_init__(self):
        uint(self.epoch)
        check(type(self.raw) is bytes and len(self.raw) == 71680 and sha(self.raw) == self.digest)
        b = np.frombuffer(self.raw, 'u1').reshape(2560,28)
        check(b.max() <= 1)
        locked = b.copy()
        for row in (800,1260):
            locked[1024+row:1024+row+32,:8] = 0
        check(sha(locked.tobytes()) == STATIC)
        packed = np.packbits(b[1024:], bitorder='little')
        version = sha(packed.tobytes())
        words = np.packbits(b[1024:],axis=1,bitorder='little').view('<u4').astype('<u8')
        frame = HEADER.pack(b'HNWMOD09', self.epoch, bytes.fromhex(version)) + words.tobytes()
        object.__setattr__(self,'version',version)
        object.__setattr__(self,'model',frame)

    def state(self, c):
        return self.kernel.run(self.model, request(self.epoch, self.version, c, 0))[:7]

    def ask(self, c):
        *_, k, ordinal = self.state(c)
        return Probe(self.version, self.epoch, c, k, ordinal) if k else None

    def evolve(self, feedback):
        # Validate the entire batch on one immutable parent before copying any child words.
        patches = {}
        for q, bit in feedback:
            check(type(q) is Probe and type(bit) is bool and q.context not in patches)
            cmd = request(q.epoch, q.parent, q.context, 1, q.age, int(bit), q.ordinal)
            patches[q.context] = self.kernel.run(self.model,cmd)[7:9]
        check(patches)
        b = np.frombuffer(self.raw, 'u1').reshape(2560,28).copy()
        for c, pair in patches.items():
            for slot, word in zip((1260,800), pair, strict=True):
                packed = np.array([word],dtype='<u4').view('u1')
                b[1024+slot+c] = np.unpackbits(packed, bitorder='little')[:28]
        raw = b.tobytes()
        return Page(self.kernel, raw, self.epoch+1, sha(raw))


class Live:
    """Serialize in-process publication. A rollback restores bytes under a new epoch."""
    def __init__(self, page):
        self._current, self._previous, self._lock = page, None, Lock()

    def snapshot(self):
        with self._lock:
            return self._current

    def apply(self, parent, feedback):
        staged = parent.evolve(feedback)
        with self._lock:
            check(self._current is parent)
            self._previous, self._current = parent, staged
            return self._current

    def undo(self, parent):
        with self._lock:
            check(self._current is parent and self._previous is not None)
            old = self._previous
            self._current = Page(old.kernel, old.raw, parent.epoch+1, old.digest)
            self._previous = None
            return self._current


class Trace:
    def __init__(self, page, context):
        check(uint(context) < 32)
        self._context = context
        self._page = page
        self._state = (0,0,0)  # saturated age, pulse, sequence
        self._lock = Lock()

    @property
    def state(self):
        with self._lock:
            return self._state

    def step(self, page, context, seq, obs, elapsed, *, bits=False):
        check(uint(context) == self._context and type(obs) is int and obs in (-1,0,1))
        with self._lock:
            age, pulse, prev = self._state
            cmd = request(self._page.epoch, self._page.version, context, 2,
                          {0:0,-1:1,1:2}[obs], elapsed, seq, prev, age, pulse)
            out = page.kernel.run(page.model,cmd)
            self._state = out[9:12]
            if bits:
                return out[12], out[13:17], out[17:21]
            return out[12], out[13:17]
