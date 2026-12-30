from pathlib import Path
import ast,json,hashlib,sys,tempfile,os,ctypes as ct
D=Path(__file__).resolve().parent
def sha(data):return hashlib.sha256(data).hexdigest()
def ensure(x):
    if not x:raise ValueError("compiler or output mismatch")
def prepare(deps):
    manifest=json.loads((D/'DEPENDENCIES.json').read_bytes())
    for item in manifest['files']:
        p=deps/item['deployed']
        data=p.read_bytes()
        ensure(not p.is_symlink() and hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==item['git_blob'])
        if p.suffix=='.py':ast.parse(data)
        else:json.loads(data)
    sys.path.insert(0,str(deps))
    from hepta import hia_program as program,hia_program_native as native
    return program,native
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        os.environ['TMPDIR']=tempfile.tempdir=tmp
        p,n=prepare(Path(sys.argv[1]).resolve())
        sys.path.insert(0,str(D.parent/'action_integer'))
        import split
        parts=split.produce()
        for k in ['abase','base']:
            z=parts[k].encode() if k in parts else (D.parent/'action_integer'/('base.json')).read_bytes()
            v=p.verify_program(z)
            obj=n.emit_program_machine(v)
            so=Path(tmp)/(k+'.so')
            n.compile_program_machine(obj,program=v,output=so,linker='ld')
            fn=ct.CDLL(str(so)).score
            fn.argtypes=[ct.c_uint32]*len(json.loads(z)['functions'][0]['params'])
            fn.restype=ct.c_uint32
            cases=json.loads(parts['aworkload'] if k in parts else (D.parent/'action_integer'/'workload.json').read_text())['cases']
            for case in cases:ensure(fn(*case['arguments'])==case['expected']['values'][0])
            print(k,len(cases),len(obj.text_bytes),obj.sha256,sha(so.read_bytes()),flush=True)
