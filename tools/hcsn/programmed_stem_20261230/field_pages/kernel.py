"""Regenerate, verify, emit, link twice and check the native v9 entry."""
from pathlib import Path
import sys,os,json,tempfile,ctypes as C
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'field_matrix')]
from generator import generate
from compiled import sha,platform,ensure,compiler
def build(deps,seal=True):
    ensure(__debug__ and sys.byteorder=='little' and platform.system()=='Linux' and platform.machine()=='x86_64')
    source=generate()
    record=D/'BUILD.json'
    emitted=D/'pages.hepta'
    if seal or emitted.exists():ensure(source==emitted.read_bytes())
    if seal:ensure(record.is_file())
    saved=tempfile.tempdir,os.environ.get('TMPDIR')
    try:
        with tempfile.TemporaryDirectory(dir=D) as work:
            tempfile.tempdir=os.environ['TMPDIR']=work
            p,n,a=compiler(Path(deps).resolve())
            core=a.assemble_program(source.decode('ascii'))
            obj=n.emit_program_machine(core,foreign_buffer_exports=(('walk',1<<20),))
            ensure(obj.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
            paths=[Path(work)/x for x in ('page.so','again.so')]
            for out in paths:n.compile_program_machine(obj,program=core,output=out,linker='ld')
            ensure(paths[0].read_bytes()==paths[1].read_bytes())
            meta=dict(source=sha(source),core=core.sha256,compiler=obj.implementation_sha256,
                      object=obj.sha256,linked=sha(paths[0].read_bytes()),machine_bytes=len(obj.text_bytes),
                      elf=paths[0].stat().st_size)
            if record.is_file():ensure(meta==json.loads(record.read_bytes()))
            if not seal:return None,meta
            fn=C.CDLL(str(paths[0])).walk
            fn.argtypes=[C.c_void_p,C.c_size_t]*8+[C.c_uint64,C.c_uint64]
            fn.restype=C.c_uint64
            return fn,meta
    finally:
        tempfile.tempdir,value=saved
        if value is None:os.environ.pop('TMPDIR',None)
        else:os.environ['TMPDIR']=value
if __name__=='__main__':
    print(json.dumps(build(sys.argv[1],False)[1],sort_keys=True,separators=(',',':')))
