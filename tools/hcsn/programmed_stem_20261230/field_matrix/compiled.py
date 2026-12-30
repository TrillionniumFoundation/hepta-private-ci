"""Build exactly the supplied HIA v9 program with the pinned 75-file local compiler closure."""
import ctypes as ct
import os,json,tempfile,platform,sys
from pathlib import Path
from program import D,OLD,sha,generate,OUT
if sha((OLD/'native.py').read_bytes())!='67dfc147cd52c197fb0b4c7092e1fccf843af70fd4ae78851883e12db9f09bde':
    raise ValueError('compiler preparation mismatch')
from native import compiler,ensure
def build(deps,timed=False):
    ensure(__debug__ and platform.machine()=='x86_64' and platform.system()=='Linux' and sys.byteorder=='little')
    if timed:
        from theta import produce
        source=(D/'timed.hepta').read_bytes()
        ensure(source==produce())
    else:
        source=(D/'walk.hepta').read_bytes()
        ensure(source==generate())
    record=D/('THETA_BUILD.json' if timed else 'BUILD.json')
    original=tempfile.tempdir,os.environ.get('TMPDIR')
    try:
        with tempfile.TemporaryDirectory(dir=D) as work:
            tempfile.tempdir=os.environ['TMPDIR']=work
            p,n,a=compiler(Path(deps).resolve())
            core=a.assemble_program(source.decode('ascii'))
            obj=n.emit_program_machine(core,foreign_buffer_exports=(('walk',1<<20),))
            ensure(obj.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
            lib=Path(work)/'walk.so'
            copy=Path(work)/'duplicate.so'
            for item in (lib,copy):n.compile_program_machine(obj,program=core,output=item,linker='ld')
            ensure(lib.read_bytes()==copy.read_bytes())
            receipt=dict(source=sha(source),compiler=obj.implementation_sha256,object=obj.sha256,core=core.sha256,
                      linked=sha(lib.read_bytes()),machine_bytes=len(obj.text_bytes),elf=lib.stat().st_size)
            if record.exists():ensure(json.loads(record.read_bytes())==receipt)
            shared=ct.CDLL(str(lib))
            fn=shared.walk
            fn.argtypes=[ct.c_void_p,ct.c_size_t]*4+[ct.c_uint64,ct.c_uint64]
            fn.restype=ct.c_uint64
            return fn,receipt
    finally:
        tempfile.tempdir,previous=original
        if previous is not None:os.environ['TMPDIR']=previous
        else:os.environ.pop('TMPDIR',None)
if __name__=='__main__':
    func,receipt=build(Path(sys.argv[1]),'timed' in sys.argv[2:])
    print(json.dumps(receipt,sort_keys=True))
