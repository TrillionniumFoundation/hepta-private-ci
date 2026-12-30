"""Reproducible native build. Pass a checkout of TrillionniumFoundation/Hepta
632c7a928a762b2de842fed56f4d658ad07ff675, plus a new output path.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,sys
ROOT=Path(__file__).resolve().parent
CORE='bfe0231983d4a7b6d4abc571c1227ff7ce262400ea13498109ccf173de625e06'
OBJ='f31679855b8104728fd2cb269352044d8d59068f0a65cd2484ba0315f193afa4'
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
ELF='dec80710b59d8bafa0ea7a5c2993b39d71fca48d3e96f4456892c5bc160db6d0'
def sha(p):
    return sha256(p.read_bytes()).hexdigest()
def build(source,dest):
    sys.path.insert(0,str(source.resolve()))
    from hepta import hia_program_native as native
    from hepta import hia_agent_assembly as asm
    f=ROOT/'bayes_gate.hepta'
    program=asm.assemble_program(f.read_text('ascii'))
    obj=native.emit_program_machine(program,foreign_buffer_exports=(('bayes_gate',1<<20),))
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
