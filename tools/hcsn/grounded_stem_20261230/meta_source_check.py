import importlib.util,os,sys,tempfile,shutil,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_source import SourceSet,need

def deny(code,f):
    try:
        f()
    except ValueError as e:
        need(str(e)==code,str(e))
        return
    raise ValueError('accepted '+code)
def main(root):
    root=root.resolve()
    def source():
        return SourceSet(root)
    from types import ModuleType
    name='hepta.hia_program_runtime'
    sys.modules[name]=ModuleType(name)
    deny('preloaded',source)
    del sys.modules[name]
    os.environ['HEPTA_HIA_DEMO']=''
    deny('environment',source)
    del os.environ['HEPTA_HIA_DEMO']
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp)
        (t/'hepta').mkdir()
        p='hia-vm-sources.sha256'
        shutil.copyfile(root/p,t/p)
        for line in (root/p).read_text().splitlines():
            rel=line.split('  ')[1]
            shutil.copyfile(root/rel,t/rel)
        f=t/'hepta/hia_program_runtime.py'
        ok=f.read_bytes()
        f.write_bytes(ok+b'\n')
        deny('vm bytes',lambda:SourceSet(t))
        f.write_bytes(ok)
        # Verified A is already bound. Even an identical B may not silently reuse it.
        other=SourceSet(t)
        env=source()
        vm=env.bind()
        deny('preloaded',other.bind)
        deny('vm membership',lambda:importlib.util.find_spec('hepta.not_in_manifest'))
        orig=sys.modules[name]
        sys.modules[name]=ModuleType(name)
        deny('identity',env.check)
        sys.modules[name]=orig
        from hepta import hia_program_runtime
        need(hia_program_runtime is orig,'restore')
        from dogo_native import exercise
        witness=json.loads(Path(__file__).with_name('dogo_physical.json').read_bytes())
        out=exercise(root,witness)
        need(out==json.loads(Path(__file__).with_name('dogo_native.json').read_bytes()),'replay')
        return dict(modules=env.check(),controls=6,graph=out['graph'],calls=out['stats'])
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True))
