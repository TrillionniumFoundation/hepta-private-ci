"""Two local observation bytes for the two sparse heads. No synthesis or target is needed to rank."""
from contextlib import contextmanager
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..student_teacher_jointhead import minimum as m
from ..student_teacher_evidence import engine as e

HERE=Path(__file__).parent
GROUPS=tuple(group for n in (1,2,3) for group in combinations(range(3),n))
check,r=m.check,m.r
INDEX=(14,21,41,56,60)


def packet(many,scope,rows):
    check(type(many)==type(scope)==bool and 1<=len(rows)<=3)
    check(all(type(x)==int and 0<=x<16 for x in rows))
    word=len(rows)|(int(many)<<2)|(int(scope)<<3)|sum(x<<(4+4*j) for j,x in enumerate(rows))
    return word.to_bytes(2,"little")


def unpack(message):
    if len(message)!=2:
        return None
    word=int.from_bytes(message,"little")
    n=word%4
    if not n or word>>(4+4*n):
        return None
    return bool(word&4),bool(word&8),tuple(word>>(4+4*j)&15 for j in range(n))


def encode(state,mode):
    check(mode in m.MODES)
    pre,post,many=r.policy.flags(state.text)
    def code(row):
        selected=(pre and row.pending) or (post and row.delivered)
        return int(selected)+2*int(row.full>0)+4*int(row.options>0)+8*int(row.mentioned)
    return packet(bool(many),mode=="scope",tuple(map(code,state.seen)))


def features(many,rows,group):
    chosen=[rows[i] for i in group]
    return (int(many and len(chosen)>1),int(all(x&8 for x in chosen)),
            int(all(x&1 for x in chosen)),int(all(x&2 for x in chosen)),
            sum(int(bool(x&4)) for x in chosen))


def reply(values):
    check(len(values)==7 and all(0<=x<=7 for x in values))
    return bytes((max(range(7),key=lambda j:values[j]),*values))


def reference(message):
    decoded=unpack(message)
    check(decoded is not None)
    many,scope,rows=decoded
    scores=[]
    for group in GROUPS:
        if max(group)>=len(rows):
            scores.append(0)
        else:
            v=features(many,rows,group)
            scores.append(sum(v)-(0 if scope else v[1]))
    return reply(scores)


@contextmanager
def compile_hia(chain,hepta,compiler):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    _,cc,stamp=loader.pinned_source(chain,hepta.resolve(),compiler)
    original=e.sharing()["hia"]
    check(stamp["compiler_sha256"]==original["compiler"] and stamp["toolchain_revision"]==original["toolchain"])
    source=(HERE/"rank.hepta").read_bytes()
    with TemporaryDirectory() as folder:
        path,binding=loader.build_kernel(source,cc,Path(folder))
        check(sha256(path.read_bytes()).hexdigest()==binding["artifact_sha256"])
        check(binding["backend"]=="pinned-native-selfhost" and not binding["fallback_used"]
              and not binding["python_emitter_used"])
        yield e.base.Kernel(path,dict(build=binding,compiler=stamp["compiler_sha256"],
                               toolchain=stamp["toolchain_revision"],source=sha256(source).hexdigest()))


def negative(kernel):
    frame=packet(True,True,(15,14,7))
    bad=((frame[:0],8,100),(frame[:1],8,100),(frame+b"0",8,100),
         (frame,7,100),(frame,0,100),(bytes((0,0)),8,101),
         (bytes((1,1)),8,101),(bytes((2,16)),8,101))
    for msg,capacity,error in bad:
        code,output=kernel.direct(msg,capacity)
        check(code==error and output==b"\xa5"*capacity)
    code,out=kernel.direct(frame,13)
    check(code==0 and out==reference(frame)+b"\xa5"*5)
    return len(bad)
