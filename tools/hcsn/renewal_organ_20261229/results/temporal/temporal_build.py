"""Build only pinned native HIA v9 source. No compiler flags or configuration changes."""
from pathlib import Path
import sys,tempfile,os,json,hashlib,subprocess,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from temporal_generate import generate,LIMITS
def digest(data):return hashlib.sha256(data).hexdigest()
def build(deps,dest):
    dest=dest.resolve()
    dest.mkdir(mode=0o700,exist_ok=False)
    os.environ['TMPDIR']=tempfile.tempdir=str(dest)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as native
    text=(HERE/'temporal_edit.hepta').read_bytes()
    assert text==generate().encode('ascii')
    t=time.monotonic()
    core=asm.assemble_program(text.decode('ascii'))
    args=tuple((name,1<<20) for name in LIMITS)
    obj=native.emit_program_machine(core,foreign_buffer_exports=args)
    assert obj.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
    (dest/'temporal_edit.o').write_bytes(obj.object_bytes)
    for name in ('temporal_edit.so','repeat.so'):
        native.compile_program_machine(obj,program=core,output=dest/name,linker='ld')
    a=(dest/'temporal_edit.so').read_bytes()
    assert a==(dest/'repeat.so').read_bytes()
    data=dict(source=digest(text),core=core.sha256,compiler=obj.implementation_sha256,object=obj.sha256,
        elf=digest(a),size=len(a),source_bytes=len(text),object_bytes=len(obj.object_bytes),
        text_bytes=len(obj.text_bytes),linker=subprocess.check_output(['ld','--version']).decode().splitlines()[0],
        target=obj.target,max_extent=1<<20,export=list(LIMITS),repeat=True,
        files={key:digest((HERE/key).read_bytes()) for key in ('temporal_build.py','temporal_generate.py')})
    (dest/'temporal_build.json').write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
    print(json.dumps(data),round(time.monotonic()-t,3))
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
