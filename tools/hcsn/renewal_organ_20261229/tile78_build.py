"""Reproducible native build. Pass a checkout of TrillionniumFoundation/Hepta
632c7a928a762b2de842fed56f4d658ad07ff675, plus a new output path.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,sys
ROOT=Path(__file__).resolve().parent
CORE='582e4200c47eebf1a6d37c964dac30bc0f53b40acd4c89f08691eb0842264f16'
OBJ='bd0525b5230a2f412c898c37ed1f302e5f547e90b33d04c76b531172b72c61fa'
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
ELF='557b6b66d96e300353a34f12ad6f46f86caec668660214ea9f61628bdbc56891'
def sha(p):
    return sha256(p.read_bytes()).hexdigest()
def build(source,dest):
    sys.path.insert(0,str(source.resolve()))
    from hepta import hia_program_native as native
    from hepta import hia_agent_assembly as asm
    f=ROOT/'tile78.hepta'
    program=asm.assemble_program(f.read_text('ascii'))
    obj=native.emit_program_machine(program,foreign_buffer_exports=(('tile78',1<<20),))
    if (program.sha256,obj.sha256,obj.implementation_sha256)!=(CORE,OBJ,COMPILER):
        raise ValueError('compiler or object mismatch')
    with TemporaryDirectory() as tmp:
        a,b=[Path(tmp)/(k+'.so') for k in ('first','second')]
        for p in (a,b):
            native.compile_program_machine(obj,program=program,output=p,linker='ld')
        if sha(a)!=ELF or a.read_bytes()!=b.read_bytes():
            raise ValueError('expected exact repeat with GNU ld 2.44, Linux x86-64')
        with dest.open('xb') as out:out.write(a.read_bytes())
    return dict(program=sha(f),core=CORE,object=OBJ,compiler=COMPILER,elf=sha(dest),
                repeat=True,size=dest.stat().st_size,target=obj.target)
if __name__=='__main__':
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
