"""Compile the sealed walk.hepta exactly as before, with all temporary files under this directory."""
from pathlib import Path
import os,sys,json,tempfile,ctypes as C
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'field_matrix')]
from compiled import compiler,ensure,platform,sha,generate
from matrix import Matrix,Session
def build_local(deps):
    ensure(__debug__ and platform.system()=='Linux' and platform.machine()=='x86_64' and sys.byteorder=='little')
    fixed=HERE.parent/'field_matrix'
    record=json.loads((fixed/'BUILD.json').read_bytes())
    source=(fixed/'walk.hepta').read_bytes()
    ensure(source==generate() and sha(source)==record['source'])
    old=tempfile.tempdir,os.environ.get('TMPDIR')
    try:
        with tempfile.TemporaryDirectory(dir=HERE) as work:
            tempfile.tempdir=os.environ['TMPDIR']=work
            p,n,a=compiler(Path(deps).resolve())
            core=a.assemble_program(source.decode('ascii'))
            obj=n.emit_program_machine(core,foreign_buffer_exports=(('walk',1<<20),))
            ensure(core.sha256==record['core'] and obj.sha256==record['object'] and
                   obj.implementation_sha256==record['compiler'])
            lib=Path(work)/'path.so'
            n.compile_program_machine(obj,program=core,output=lib,linker='ld')
            ensure(sha(lib.read_bytes())==record['linked'])
            f=C.CDLL(str(lib)).walk
            f.argtypes=[C.c_void_p,C.c_size_t]*4+[C.c_uint64,C.c_uint64]
            f.restype=C.c_uint64
            return f,record
    finally:
        tempfile.tempdir,v=old
        if v is None:os.environ.pop('TMPDIR',None)
        else:os.environ['TMPDIR']=v
