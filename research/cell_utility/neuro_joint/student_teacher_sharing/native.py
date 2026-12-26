"""Checked local HIA sum and independent Rust CellHeadV1 evaluation over device indicators."""
from contextlib import contextmanager
import ctypes
from hashlib import sha256
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from moments import native
from prefix import Q,root
from ..student_teacher_probe import identify as i

HERE = Path(__file__).parent
check = i.check
ARMS = len(i.c.FAMILY)
ROW = struct.Struct(f"<{ARMS}I")
HEAD = struct.Struct("<4sI")
MAX = 2048*110


def packet(rows):
    return HEAD.pack(b"CFS1",len(rows))+b"".join(ROW.pack(*row) for row in rows)


def reference(rows):
    check(bool(rows))
    return tuple(map(sum,zip(*rows,strict=True)))


def winner(row):
    check(len(row)==ARMS)
    return max(range(ARMS),key=row.__getitem__)


class Kernel:
    def __init__(self,library,info):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p,ctypes.c_uint64]*3
        self.function.restype = ctypes.c_uint64
        self.info = info
        self.calls = self.ticks = 0

    def direct(self,payload,capacity=ROW.size):
        targets = [payload,b"\xa5"*capacity,b"\x5a"*8]
        guard = b"CFS1-boundary"
        buffers = [ctypes.create_string_buffer(guard+v+guard) for v in targets]
        arguments = [x for b,v in zip(buffers,targets,strict=True)
                     for x in (ctypes.addressof(b)+len(guard),len(v))]
        start = perf_counter_ns()
        code = self.function(*arguments)
        elapsed = perf_counter_ns()-start
        seen = []
        for b,v in zip(buffers,targets,strict=True):
            check(b.raw[:len(guard)]==guard and b.raw[len(guard)+len(v):]==guard+b"\0")
            seen.append(b.raw[len(guard):len(guard)+len(v)])
        check(code>>32==0 and seen[0]==targets[0] and seen[2]==targets[2])
        if code:
            check(seen[1]==targets[1])
        else:
            self.calls += 1
            self.ticks += elapsed
        return code,seen[1]

    def aggregate(self,rows):
        code,output = self.direct(packet(rows))
        check(code==0)
        result = ROW.unpack(output)
        check(reference(rows)==result)
        return result

    def exercise(self):
        row = (MAX,)*ARMS
        payload = packet([row])
        bad = [(b"",100),(payload[:7],100),(b"X"+payload[1:],100),(packet([]),100),
               (packet([row]*49),100),(payload[:-1],101),(payload+b"x",101),
               (payload[:-4]+struct.pack("<I",MAX+1),102)]
        check(all(self.direct(frame)[0]==wanted for frame,wanted in bad))
        check(self.direct(payload,ROW.size-1)[0]==101)
        check(self.aggregate([row]*48)==(MAX*48,)*ARMS)
        check(self.aggregate([tuple(range(ARMS))])==tuple(range(ARMS)))
        self.ticks = self.calls = 0
        return dict(invalid=len(bad)+1,valid=2)


@contextmanager
def compile_hia(chain,hepta,compiler):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    _,cc,stamp = loader.pinned_source(chain,hepta.resolve(),compiler)
    source = (HERE/"aggregate.hepta").read_bytes()
    with TemporaryDirectory() as folder:
        path,binding = loader.build_kernel(source,cc,Path(folder))
        check(sha256(path.read_bytes()).hexdigest()==binding["artifact_sha256"])
        yield Kernel(path,dict(build=binding,compiler=stamp["compiler_sha256"],
                               toolchain=stamp["toolchain_revision"],source=sha256(source).hexdigest()))


def rust(binary,records,requests):
    # Each row is one action. Each column is one simulated device in the aligned group.
    # q24 binary active masks make products exact at these integer score units.
    n = len(records)
    check(0<n<=48 and requests)
    columns = [list(row)+[0] for row in zip(*records,strict=True)]
    check(len(columns)==ARMS)
    features = [[Q*int(j in subset) for j in range(n)] for subset,expected in requests]
    scores = [[] for _ in requests]
    hashes = []
    for start in range(0,ARMS,16):
        data = dict(encoder=root(["feedback-shared-v1",n]),rows=columns[start:start+16],features=features)
        reply = native(binary,data)
        hashes.append(reply["head"])
        for row,new in zip(scores,reply["logits"],strict=True):
            row.extend(new)
    for row,(_,wanted) in zip(scores,requests,strict=True):
        check(tuple(row)==wanted and winner(row)==winner(wanted))
    return dict(calls=len(hashes),vectors=len(requests),digest=root(hashes))
