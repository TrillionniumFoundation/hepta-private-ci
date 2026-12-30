"""Use python3 -I -B verify_hia_event.py DEPS LOCKED_SOURCE NEW_OUTPUT."""
from pathlib import Path
import ast,hashlib,json,os,platform,shutil,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent
def digest(b):
    return hashlib.sha256(b).hexdigest()
def sha(path):
    return digest(path.read_bytes())
def check(flag,reason):
    if not flag:raise ValueError(reason)
def main(deps,src,out):
    out.mkdir(mode=0o700,exist_ok=False)
    os.environ['TMPDIR']=tempfile.tempdir=str(out.resolve())
    manifest=json.loads((HERE/'hia_sources.json').read_text())
    record={}
    for item in manifest['files']:
        data=(deps/item['deployed']).read_bytes()
        git=hashlib.sha1(b'blob '+str(len(data)).encode('ascii')+b'\x00'+data).hexdigest()
        check(git==item['git_blob'],item['path'])
        if item['path'].endswith('.py'):ast.parse(data)
        else:json.loads(data)
        record[item['path']]=digest(data)
    check(len(record)==len(manifest['files']),'path uniqueness')
    script=src/'eventfield_build.py';asm_file=src/'eventfield.hepta'
    locked={p.name:sha(p) for p in (script,asm_file)}
    check(locked['eventfield.hepta']=='002d4eebfae516ae6e3bf41d257881b0455ce0c91ca3bc56d5299e783d808505','locked program')
    linker=Path(shutil.which('ld')).resolve()
    version=subprocess.check_output([str(linker),'--version']).decode().splitlines()[0]
    exact=out/'locked.so'
    proc=subprocess.run([sys.executable,'-I','-B',str(script),str(deps),str(exact)],text=True,capture_output=True)
    check(proc.returncode==0,'locked validator failed')
    receipt=json.loads(proc.stdout)
    sys.path.insert(0,str(deps))
    from hepta import hia_program_native as native,hia_agent_assembly as asm
    p=asm.assemble_program(asm_file.read_text('ascii'))
    obj=native.emit_program_machine(p,foreign_buffer_exports=(('eventfield',1<<20),))
    check(receipt['compiler']==obj.implementation_sha256 and receipt['core']==p.sha256,'core or encoder')
    check(receipt['object']==obj.sha256==digest(obj.object_bytes),'machine object')
    check(receipt['elf']==sha(exact)=='85148899de56700ff5514c75276a2836d515a099dd0be2476b4c224bcee6e5e8','locked ELF')
    (out/'emitted.o').write_bytes(obj.object_bytes)
    fresh=out/'independent.so'
    native.compile_program_machine(obj,program=p,output=fresh,linker='ld')
    check(fresh.read_bytes()==exact.read_bytes(),'independent ELF')
    check(locked=={p.name:sha(p) for p in (script,asm_file)},'source changed')
    ledger=dict(commit=manifest['commit'],inputs=locked,receipt=receipt,
        independent_object=sha(out/'emitted.o'),independent_elf=sha(fresh),
        object_size=len(obj.object_bytes),text_size=len(obj.text_bytes),
        text_sha256=digest(obj.text_bytes),linker=version,linker_sha256=sha(linker),
        python=platform.python_version(),compiled_for=obj.target,
        files_checked=len(record),python_files=sum(k.endswith('.py') for k in record),
        abi_files=sum(k.endswith('_ABI.json') for k in record),
        independently_identical=True,manifest_sha256=sha(HERE/'hia_sources.json'))
    (out/'hia_receipt.json').write_text(json.dumps(ledger,indent=2,sort_keys=True)+'\n')
    print(json.dumps(ledger,sort_keys=True))
if __name__=='__main__':main(*(Path(k).resolve() for k in sys.argv[1:]))
