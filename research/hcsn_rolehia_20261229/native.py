"""Host ABI for the three HIA v9 kernels. Offline replay and proposals only."""
import ctypes as ct
import json
import math
import struct
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
Q = 1 << 24
EPS = 1679
CAP = (1 << 31) - 1
EXTENT = 1 << 20
PIN = '794af08e9d15aa96e668662bb224525d4f2d054c762e847fc0d7b46076ffa35d'
STATUS = {1: 'retry', 0: 'stop', -1: 'defer', -2: 'ineligible', -3: 'unreachable', -4: 'invalid'}


def enclosure(t):
    """Enclose 1-exp(-t/16) with exact alternating sums at 30 and 31 terms."""
    u = Fraction(-t, 16)
    term = Fraction(1)
    value = Fraction(0)
    for k in range(1, 32):
        term *= u/k
        value -= term
        if k == 30:
            lower = value
    return lower, value


def compile_table():
    cells = []
    den_lo, den_hi = enclosure(16)
    for tick in range(17):
        if tick in (0, 16):
            a = b = tick*(Q//16)
        else:
            lower, upper = enclosure(tick)
            a, b = (Q*lower)//den_hi, math.ceil(Q*upper/den_lo)
            if b-a != 1:
                raise ArithmeticError('unresolved threshold')
        cells.append([[b, Q, -Q, -b], [a, Q, -Q, -a]])
    # Match the previously published table by content, no supplied coefficients.
    if sha256((json.dumps(cells, indent=2)+'\n').encode()).hexdigest() != PIN:
        raise ArithmeticError('coefficient disagreement')
    return struct.pack('<136q', *(v for cell in cells for row in cell for v in row))


WEIGHTS = compile_table()


class Kernel:
    def __init__(self, tmp, name, width, out_width):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src = (HERE/(name+'.hepta')).read_bytes()
        path = Path(tmp)/(name+'.so')
        info = build_core(assemble_program(src), path, backend='native', kind='shared',
                          foreign_buffer_exports=((name, EXTENT),))
        if not info['ok'] or sha256(path.read_bytes()).hexdigest() != info['artifact_sha256']:
            raise ArithmeticError('build failed')
        keys = ('target', 'core_sha256', 'artifact_sha256', 'implementation_sha256',
                'machine_text_bytes', 'exports')
        self.info = {k:info[k] for k in keys}
        self.info['source_sha256'] = sha256(src).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        self.entry = getattr(self.lib, name)
        self.entry.argtypes = (ct.c_void_p, ct.c_uint64)*2
        self.entry.restype = ct.c_uint64
        self.width = width
        self.out_width = out_width

    def _batch(self, rows, prefix=b''):
        if (not rows or len(prefix)+len(rows)*self.width*8 > EXTENT or
                len(rows)*self.out_width*8 > EXTENT):
            raise ValueError('batch extent')
        if any(len(row) != self.width or any(type(v) is not int or not -(1<<63)<=v<(1<<63)
                                             for v in row) for row in rows):
            raise ValueError('i64 row format')
        if self.width == 36 and any(
                any(abs(x)>8*Q for x in r[:28]) or any(not 0<=x<=Q for x in r[28:32]) or
                any(x not in (0,1) for x in r[32:36]) for r in rows):
            raise ValueError('role domain')
        fmt = struct.Struct(f'<{self.width}q')
        values = prefix+b''.join(fmt.pack(*r) for r in rows)
        x = ct.create_string_buffer(values, len(values))
        size = len(rows)*self.out_width*8
        y = ct.create_string_buffer(b'\xa5'*size, size)
        if self.entry(x, len(values), y, size) or x.raw != values:
            raise ArithmeticError('native status or immutable buffer mismatch')
        return list(struct.iter_unpack(f'<{self.out_width}q', y.raw))


class Offline:
    """Only call with an empty temporary directory. No model state or action provider."""
    def __init__(self, tmp):
        self._roles = Kernel(tmp, 'role_vectors', 36, 40)
        self._retry = Kernel(tmp, 'conditional_retry', 13, 4)
        self._counts = Kernel(tmp, 'ordered_counts', 13, 4)
        self.info = dict(ordered_counts=self._counts.info, role_vectors=self._roles.info, conditional_retry=self._retry.info,
                         coefficients_sha256=sha256(WEIGHTS).hexdigest(), json_sha256=PIN,
                         coefficients_bytes=len(WEIGHTS))

    def roles(self, rows):
        return self._roles._batch(rows)

    def conditional(self, rows):
        return self._retry._batch(rows, WEIGHTS)

    def ordered(self, rows):
        return self._counts._batch(rows, WEIGHTS)
