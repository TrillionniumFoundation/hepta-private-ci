"""Cross-validated local compilers for a no-table HIA sum and a six-byte Rust reader."""
from contextlib import contextmanager
import ctypes
from hashlib import sha256
from pathlib import Path
from shutil import which
from string import Template
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..student_teacher_evidence import engine as e
from . import codec as c

check,HERE = c.check,c.p.HERE
SOURCE = e.HERE/"steps.hepta.in"
ERROR = 2**64-1
MASK = (1<<48)-1


def digest(data):
    return sha256(data).hexdigest()


def tag(model):
    return b"CP"+bytes([model.id,model.bits])


def hia_input(model):
    # Before writing outputs, reject the two inapplicable codes in each mode.
    template = SOURCE.read_text()
    old = "  branch valid verified(vi,vo,vn,vu,vv,vp) outside()"
    check(template.count(old)==1 and set(range(7))-set(model.alphabet)=={5,4 if model.id==0 else 1})
    new = """  branch valid check_alphabet(vi,vo,vn,vu,vv,vp,next_symbol) outside()
block check_alphabet(ai:readbuf,ao:mutbuf,an:usize,au:u64,av:u64,ap:usize,ac:u8)
  five:u8 = const() {"value":5}
  excluded:u8 = const() {"value":$excluded}
  skip:bool = compare.eq(five,ac)
  other:bool = compare.eq(excluded,ac)
  denied:bool = bool.or(skip,other)
  branch denied outside() verified(ai,ao,an,au,av,ap)"""
    template = template.replace(old,new).replace("hepta_research_online_guard_","hepta_research_compact_")
    layer = model.layer
    args = dict(bits=model.bits,magic=int.from_bytes(tag(model),"little"),excluded=4 if model.id==0 else 1,
                unit=layer.unit,goal=layer.threshold,minimum=model.minimum,maximum=model.maximum)
    args.update({f"w{i}":v for i,v in enumerate(layer.bias)})
    return Template(template).substitute(**args).encode()


@contextmanager
def hia(chain,hepta,compiler,model):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    _,cc,stamp = loader.pinned_source(chain,hepta.resolve(),compiler)
    old = e.sharing()["hia"]
    check(stamp["compiler_sha256"]==old["compiler"] and stamp["toolchain_revision"]==old["toolchain"])
    source = hia_input(model)
    with TemporaryDirectory() as folder:
        path,binding = loader.build_kernel(source,cc,Path(folder))
        check(digest(path.read_bytes())==binding["artifact_sha256"])
        check(binding["backend"]=="pinned-native-selfhost" and not binding["fallback_used"]
              and not binding["python_emitter_used"])
        yield e.base.Kernel(path,dict(build=binding,compiler=stamp["compiler_sha256"],
                                      toolchain=stamp["toolchain_revision"],source=digest(source)))


def rust_input():
    a,b = c.models()
    check(a.alphabet==(0,1,2,3,6) and b.alphabet==(0,2,3,4,6))
    for model in (a,b):
        check(model.layer.threshold+max(map(abs,model.weights))*c.N+c.N<2**63)
        check(tuple(sorted(model.weights,reverse=True))==model.weights and model.weights[3]>0>model.weights[4])
    args = dict(slots=a.slots,pre=list(a.weights),post=list(b.weights),
                pre_goal=a.layer.threshold,post_goal=b.layer.threshold)
    return Template((HERE/"compact.rs.in").read_text()).substitute(**args).encode()


@contextmanager
def rust():
    compiler = Path(which("rustc"))
    version = subprocess.check_output([compiler,"--version"]).decode().strip()
    check(version=="rustc 1.96.0 (ac68faa20 2026-05-25)")
    text = rust_input()
    with TemporaryDirectory() as folder:
        work = Path(folder)
        lib = work/"compact.so"
        src = work/"compact.rs"
        src.write_bytes(text)
        flags = ["--crate-type=cdylib","--edition=2021","-Copt-level=3","-Coverflow-checks=yes",
                 "-Cstrip=symbols","-Cpanic=abort"]
        subprocess.run([compiler,*flags,src.name,"-o",lib.name],cwd=folder,check=True)
        artifact = dict(version=version,compiler=digest(compiler.read_bytes()),flags=flags,source=digest(text),
                        library=digest(lib.read_bytes()),size=lib.stat().st_size)
        library = ctypes.CDLL(str(lib))
        for name,n in (("advance",4),("verify",2)):
            f = getattr(library,name)
            f.argtypes = [ctypes.c_uint64]*n
            f.restype = ctypes.c_uint64
        yield library,artifact
