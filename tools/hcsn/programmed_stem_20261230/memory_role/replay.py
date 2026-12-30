"""Compile the pinned Rust modules, run without outcomes, score, replay, check the binding."""
import tempfile,os,subprocess,argparse
from observe import *
sys.path.insert(0,str(ROOT.parent/'neuron_consumer'))
sys.path.insert(0,str(ROOT.parent))
import build as b
import hia_theta as ht
def exercise(p):
    panel_bytes=wire(panel())
    check(sha(panel_bytes)=='6fdb9636c6bfe36b6def4c8d8ecbf14b273e50dfaaaf8257cfcc1e3c41f43839')
    # The original program consumed the inference core transitively. Use its public feature API directly.
    manifest=b.CARGO.replace('[dependencies]\n','[dependencies]\ncodex-hepta-infer-core = { path = "hepta-infer-core" }\n')
    (p/'Cargo.toml').write_text(manifest)
    before='name = "neuron-consumer"\nversion = "0.0.1"\ndependencies = [\n'
    lock=(b.ROOT/'Cargo.lock').read_text()
    b.need(lock.count(before)==1)
    (p/'Cargo.lock').write_text(lock.replace(before,before+' "codex-hepta-infer-core",\n'))
    for fn in ['main.rs','field.json']:(p/'src'/fn).write_bytes((ROOT/fn).read_bytes())
    loc=os.environ.get('HEPTA_REPO_ROOT')
    repo=Path(loc) if loc else next(t for t in ROOT.parents if (t/ht.ELF).is_file())
    image=base64.b64decode((repo/ht.ELF).read_bytes())
    check(sha(image)==ht.ELF_SHA)
    for k,s in [(ht.ASM,ht.ASM_SHA),(ht.CORE,ht.CORE_SHA)]:check(sha((repo/k).read_bytes())==s)
    (p/'libq24.so').write_bytes(image)
    env=dict(os.environ,TMPDIR=str(p),CARGO_TARGET_DIR=str(p/'target'),CARGO_INCREMENTAL='0',CARGO_BUILD_JOBS='2')
    subprocess.run(['cargo','rustc','--offline','--locked','--quiet','--','-L','native='+str(p)],
                   cwd=p,env=env,check=True)
    env['LD_LIBRARY_PATH']=str(p)
    def run(*extras):
        return json.loads(subprocess.check_output([p/'target/debug/neuron-consumer',*extras],input=panel_bytes,
                                                    env=env,cwd=p,timeout=90))
    first=run()
    check(first['metrics'] is None)
    score=observe(first)
    (p/'score.json').write_bytes(pack(score))
    second=run(p/'score.json')
    check(first==dict(second,metrics=None))
    check(test(second)==score)
    check(second==json.loads(zlib.decompress(base64.b64decode((ROOT/'READS.json.z.base64').read_bytes()))))
    print(json.dumps(second['metrics'],sort_keys=True))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--source',type=Path)
    group.add_argument('--fetch',action='store_true')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=b.ROOT) as folder:
        p=Path(folder)
        b.prepare(p,args.source)
        exercise(p)
