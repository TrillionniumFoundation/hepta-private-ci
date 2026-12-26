"""Build the HIA read-only decision lookup and local evidence step with the pinned native compiler."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from string import Template
from struct import Struct
import sys
from tempfile import TemporaryDirectory

from . import pack as v
from ..student_teacher_evidence import engine

check,x,np,b,m = v.check,v.x,v.np,v.b,v.m
HERE = v.HERE
HEAD,QUERY = Struct("<4sI"),Struct("<HH")
STEP = Struct("<4sHHII")
SUB = 4096
LOOK = b"PHL1"
ONLINE = b"PHS1"


def helpers():
    raw = (engine.HERE/"steps.hepta.in").read_text()
    first = raw.index("fn hr_read(")
    last = raw.index("fn write64(")
    write = raw[last:].replace("write64","write32").replace('width:usize = const() {"value":8}',
                                                        'width:usize = const() {"value":4}')
    return raw[first:last]+write


def render(kind,size):
    check(kind in ("lookup","stream"))
    head = HEAD if kind=="lookup" else STEP
    tag = LOOK if kind=="lookup" else ONLINE
    raw = (HERE/(kind+".hepta.in")).read_text()
    return (Template(raw).substitute(offset=size+head.size,tag=int.from_bytes(tag,"little"))+"\n"+helpers()).encode()


@contextmanager
def build(chain,hepta,compiler,kind,size):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    _,cc,stamp = loader.pinned_source(chain,hepta.resolve(),compiler)
    original = engine.sharing()["hia"]
    check(stamp["compiler_sha256"]==original["compiler"] and stamp["toolchain_revision"]==original["toolchain"])
    source = render(kind,size)
    with TemporaryDirectory() as folder:
        path,binding = loader.build_kernel(source,cc,Path(folder))
        check(sha256(path.read_bytes()).hexdigest()==binding["artifact_sha256"])
        check(binding["backend"]=="pinned-native-selfhost" and not binding["fallback_used"]
              and not binding["python_emitter_used"])
        yield engine.base.Kernel(path,dict(build=binding,compiler=stamp["compiler_sha256"],
                                          toolchain=stamp["toolchain_revision"],source=sha256(source).hexdigest()))


def query(model,rows):
    return HEAD.pack(LOOK,len(rows)//QUERY.size)+model+rows


def layer():
    import json
    rules = json.loads((b.l.HERE/"selection.json").read_bytes())["methods"]["dynamic"]
    weights = np.full((8,5),SUB,dtype=np.int64)
    curves = np.zeros((8,480),dtype=np.int64)
    for j,row in enumerate(rules,1):
        check(row["rate"]==x.RATES[j-1] and row["steps"]==b.l.steps(row["rate"]).tolist())
        weights[j] += np.asarray(row["steps"])
        curves[j] = row["cutoff"][:480]
    check(weights.min()>0 and weights.max()<=8192 and curves.min()>=0 and curves.max()<1<<16)
    data = weights.astype("<u2").tobytes()+curves.astype("<u2").tobytes()
    check(len(data)==7760)
    return data,weights-SUB,curves


def frame(model,ticket,codes,used=0,score=0):
    return STEP.pack(ONLINE,len(codes),used,ticket,score)+model+codes
