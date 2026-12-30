"""Build the HIA bias constraint and update operators from the reviewed v9 source."""
from pathlib import Path
import json,sys,hashlib
HERE=Path(__file__).resolve().parent
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def build(language,target):
    sys.path.insert(0,str(language))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as native
    target.mkdir(mode=0o700)
    source=HERE/'command_bias.hepta'
    p=assembler.assemble_program(source.read_text('ascii'))
    image=native.emit_program_machine(p,foreign_buffer_exports=(('bias_add',1<<20),('bias_solve',1<<20)))
    files=[target/'command_bias.so',target/'repeat.so']
    for f in files:native.compile_program_machine(image,program=p,output=f,linker='ld')
    if files[0].read_bytes()!=files[1].read_bytes():raise ValueError('non-repeatable')
    return dict(source=digest(source),core=p.sha256,object=image.sha256,
        compiler=image.implementation_sha256,shared=digest(files[0]),target=image.target,profile=image.profile,
        repeat_exact=True)
if __name__=='__main__':
    print(json.dumps(build(*(Path(s).resolve() for s in sys.argv[1:])),indent=2,sort_keys=True))
