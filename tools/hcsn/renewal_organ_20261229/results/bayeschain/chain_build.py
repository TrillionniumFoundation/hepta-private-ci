"""Reproducible native build. Pass a checkout of TrillionniumFoundation/Hepta
632c7a928a762b2de842fed56f4d658ad07ff675, plus a new output path.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,sys
ROOT=Path(__file__).resolve().parent
CORE='e4c674928577af62bb725b4b0ef8b5ed28e58a07618031953151e9a764f0563e'
OBJ='4fc898046d5087a0b956cd5a463949dd0673ff815c32dadc93130329de4f602e'
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
ELF='bd3bc73994bc2395cc94e4ec2a687de4ff646b9fd246c4f2d735496996350b87'
def sha(p):
    return sha256(p.read_bytes()).hexdigest()
def build(source,dest):
    sys.path.insert(0,str(source.resolve()))
    from hepta import hia_program_native as native
    from hepta import hia_agent_assembly as asm
    f=ROOT/'bayes_dfa.hepta'
    program=asm.assemble_program(f.read_text('ascii'))
    obj=native.emit_program_machine(program,foreign_buffer_exports=(('bayes_dfa',1<<20),))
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
