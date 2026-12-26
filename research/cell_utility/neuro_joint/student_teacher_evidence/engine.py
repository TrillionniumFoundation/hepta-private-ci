"""Typed byte framing of a bounded HIA update. Public input validation belongs to the observer."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from string import Template
from struct import Struct
import sys
from tempfile import TemporaryDirectory

from ..student_teacher_sharing import native as base
from . import scales as s

HERE = Path(__file__).parent
HEAD,TAIL,STEP,ANSWER = Struct("<4sIIQ"),Struct("<Q"),Struct("<4sIIQB"),Struct("<BQ")
STATE = Struct("<7HQH")
check = s.check


def tag(bits):
    return b"EV1"+bytes([bits])


def frame(bits,codes,used=0,score=0):
    return HEAD.pack(tag(bits),len(codes),used,score)+codes


def render(bits):
    check(bits in s.SCALES)
    layer = s.create(bits)
    args = dict(bits=bits,magic=int.from_bytes(tag(bits),"little"),
                unit=layer.unit,goal=layer.threshold,minimum=min(layer.bias),maximum=max(layer.bias))
    args.update({f"w{i}":v for i,v in enumerate(layer.bias)})
    return Template((HERE/"steps.hepta.in").read_text()).substitute(**args).encode()


def sharing():
    return json.loads((base.HERE/"selection.json").read_bytes())


@contextmanager
def compile_hia(chain,hepta,compiler,bits):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    _,cc,stamp = loader.pinned_source(chain,hepta.resolve(),compiler)
    original = sharing()["hia"]
    check(stamp["compiler_sha256"]==original["compiler"] and stamp["toolchain_revision"]==original["toolchain"])
    source = render(bits)
    with TemporaryDirectory() as folder:
        path,binding = loader.build_kernel(source,cc,Path(folder))
        check(sha256(path.read_bytes()).hexdigest()==binding["artifact_sha256"])
        check(binding["backend"]=="pinned-native-selfhost" and not binding["fallback_used"]
              and not binding["python_emitter_used"])
        yield base.Kernel(path,dict(build=binding,compiler=stamp["compiler_sha256"],
                                    toolchain=stamp["toolchain_revision"],source=sha256(source).hexdigest()))


def reference(layer,codes,used,score):
    answers = []
    for symbol in codes:
        score += layer.bias[symbol]
        used += 1
        answers.append(layer.classify(score,used))
    return bytes(answers)+TAIL.pack(score)


def exercise(kernel,bits):
    layer = s.create(bits)
    one = frame(bits,b"\x00")
    largest = 2**32-1
    errors = [(b"",100),(one[:19],100),(b"X"+one[1:],100),(frame(bits-1,b"\x00"),100),
              (frame(bits,b""),100),(frame(bits,bytes(513)),100),(frame(bits,b"\x00",512),100),
              (HEAD.pack(tag(bits),largest,largest,0),100),(HEAD.pack(tag(bits),largest,1,0),100),
              (one[:-1],101),(one+b"\x00",101),
              (frame(bits,b"\x01",0,1),102),(frame(bits,b"\x03",1,min(layer.bias)-1),102),
              (frame(bits,b"\x01",1,max(layer.bias)+1),102),(frame(bits,b"\x01",511,s.U64),102),
              (frame(bits,bytes(511)+b"\x07"),102),(frame(bits,b"\xff"),102)]
    for msg,status in errors:
        check(kernel.direct(msg,520)[0]==status)
    check(kernel.direct(one,8)[0]==101)
    okay = 0
    for stream in (bytes(512),bytes([6])*512,(bytes(range(7))*74)[:512]):
        full = reference(layer,stream,0,0)
        check(kernel.direct(frame(bits,stream),520)==(0,full))
        okay += 1
        used = score = 0
        for n in (1,6,125,1,378,1):
            codes = stream[used:used+n]
            expected = reference(layer,codes,used,score)
            check(kernel.direct(frame(bits,codes,used,score),n+8)==(0,expected))
            check(full[used:used+n]==expected[:n])
            score = TAIL.unpack_from(expected,n)[0]
            used += n
            okay += 1
        check(used==512 and score==TAIL.unpack_from(full,512)[0])
    check(kernel.calls==okay)
    kernel.ticks = kernel.calls = 0
    return dict(valid=okay,invalid=len(errors)+1)
