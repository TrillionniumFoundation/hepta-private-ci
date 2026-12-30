"""HIA v9 native Q38 state kernel. Isolated CPU build."""
from pathlib import Path
import sys,os,json,ctypes as C,subprocess,tempfile
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
def digest(b):return sha256(b).hexdigest()
def build(dep,out):
    sys.path.insert(0,str(dep))
    os.environ['TMPDIR']=tempfile.tempdir=str(ROOT)
    from hepta import hia_program_native as native
    from hepta import hia_agent_assembly as asm
    f=ROOT/'span.hepta'
    program=asm.assemble_program(f.read_text('ascii'))
    obj=native.emit_program_machine(program,foreign_buffer_exports=(('span',1<<20),))
    assert obj.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
    with tempfile.TemporaryDirectory(dir=ROOT) as td:
        a,b=[Path(td)/(k+'.so')for k in ('first','second')]
        for p in (a,b):native.compile_program_machine(obj,program=program,output=p,linker='ld')
        assert a.read_bytes()==b.read_bytes()
        with out.open('xb') as dst:dst.write(a.read_bytes())
    return dict(program=digest(f.read_bytes()),core=program.sha256,object=obj.sha256,compiler=obj.implementation_sha256,
        elf=digest(out.read_bytes()),repeat=True,size=out.stat().st_size,target=obj.target,
        linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])
if __name__=='__main__':
    print(json.dumps(build(*(Path(a).resolve()for a in sys.argv[1:])),sort_keys=True))
