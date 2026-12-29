"""Fixed-shape local E2 experiment. Tickets are local pins, not authentication."""
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct, pack
from native_entry import WordMachine

N, D, Y = 144, 13, 30
W = D + Y
WIDTH = Struct("<44d")
MATRIX = Struct("<559d")
WEIGHTS = Struct("<390d")
HEADER = Struct("<Q")


class Machine(WordMachine):
    image = "d49167782546c33026b3b66ff7457eb3a416e6ccdc722e9c35f3ce722ba9618a"

    def checked(self, payload, length):
        rc,result = self.invoke(payload, length, MATRIX.size)
        if rc:
            raise ArithmeticError(f"HIA rejected frame ({rc})")
        return result

    def local(self, rows):
        return self.checked(HEADER.pack(0)+rows,MATRIX.size)

    def merge(self, payload):
        return self.checked(payload,WEIGHTS.size)


@dataclass(frozen=True)
class Ticket:
    seed: int
    slot: int
    cell: int
    version: int
    digest: str

    def valid(self):
        return (all(type(v) is int for v in (self.seed,self.slot,self.cell,self.version))
                and 0 <= self.seed < 2**64 and 0 <= self.slot < 4
                and 0 <= self.cell < 8 and 0 < self.version < 2**64
                and type(self.digest) is str and len(self.digest)==64
                and all(v in "0123456789abcdef" for v in self.digest))


def pin(seed,slot,cell,version,raw):
    if type(raw) is not bytes or len(raw)!=MATRIX.size:
        raise ValueError("matrix size")
    t = Ticket(seed,slot,cell,version,"0"*64)
    if not t.valid():
        raise ValueError("ticket fields")
    tag = b"e2-mean-v1\0"+pack("<QBBQ",seed,slot,cell,version)
    return Ticket(seed,slot,cell,version,sha256(tag+raw).hexdigest())


def frame(seed,slot,roster,arrivals):
    # The caller provides an independent snapshot of the currently admitted set.
    if (type(seed) is not int or type(slot) is not int or not 1<=len(roster)<=8 or
            any(type(t) is not Ticket or not t.valid() or t.seed!=seed or t.slot!=slot
                for t in roster)):
        raise ValueError("roster")
    known = {t.cell:t for t in roster}
    if len(known)!=len(roster):
        raise ValueError("duplicate cell in roster")
    cells = {}
    for t,raw in arrivals:
        if (type(t) is not Ticket or not t.valid() or t.cell in cells or known.get(t.cell)!=t
                or t!=pin(seed,slot,t.cell,t.version,raw)):
            raise ValueError("duplicate, stale, wrong head, or content mismatch")
        cells[t.cell] = raw
    if cells.keys()!=known.keys():
        raise ValueError("missing")
    return HEADER.pack(len(known))+b"".join(cells[j] for j in sorted(known))


# Independent scalar oracle. Compare packed double bytes, including signed zeros.
def reference_local(raw):
    if len(raw)!=N*WIDTH.size:
        raise ValueError("local shape")
    out = [[0.]*W for _ in range(D)]
    for p,*row in WIDTH.iter_unpack(raw):
        for i in range(D):
            a = row[i]
            accum = out[i]
            for j,value in enumerate(row):
                accum[j] += p*(a*value)
    return MATRIX.pack(*(v for row in out for v in row))


def reference_merge(matrices):
    flat = [0.]*(W*D)
    for raw in matrices:
        flat = [x+y for x,y in zip(flat,MATRIX.unpack(raw),strict=True)]
    A = [flat[i*W:(i+1)*W] for i in range(D)]
    for k in range(D):
        A[k][k] += .045
    for k in range(D):
        pivot = A[k][k]
        if not 2**-24<=pivot<=2**40:
            raise ArithmeticError("pivot")
        for j in range(k+1,W):
            A[k][j] /= pivot
        for i in range(D):
            if i!=k:
                for j in range(k+1,W):
                    A[i][j] -= A[i][k]*A[k][j]
    return WEIGHTS.pack(*(x for row in A for x in row[D:]))
