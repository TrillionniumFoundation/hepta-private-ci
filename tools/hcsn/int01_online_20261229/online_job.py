"""Package the original VM, temporal source, physical worker and independent native HIA checks."""
import argparse
import base64
import json
import lzma
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_online_20261229'
sys.path.insert(0,str(HERE.parent/'int01_native_20261229'))
import native_job as core
from native_job import once,job,need,sha
from verify_native import CASES
PIN='136dd9b1506b836247bab850703fecc8a9433b8128d3ac24d36dbcb6b8a9b21c'
BRIDGE='1617276bdc71cb54af376b2703eb837c2d70d505af3c41dfb95e348a6f77d658'


def fixture(repo,compiler):
    checkout=(repo/'research/hcsn_int01_hiaexec_20261229/REPLAY.json').read_bytes()
    need(sha(checkout)==PIN,'HIA validation')
    original=json.loads(checkout)
    source={}
    for rel in ['int01_hiaexec_20261229/bridge.py','int01_proof_20261229/solver.py',
                'int01_proof_20261229/ssa.py','int01_proof_20261229/execute.py',
                'temporal_hia_20261229/temporal.hepta']:
        path='tools/hcsn/'+rel
        source[path]=(repo/path).read_bytes()
    need(sha(source['tools/hcsn/int01_hiaexec_20261229/bridge.py'])==BRIDGE,'bridge')
    source['scalar.py']=(core.HERE/'service.py').read_bytes()
    source['service.py']=(HERE/'coupled.py').read_bytes()
    for name,pin in original['modules'].items():
        need(name.endswith('.py') and Path(name).name==name,'module path')
        data=(compiler/'hepta'/name).read_bytes()
        need(sha(data)==pin,name)
        source['hepta/'+name]=data
    need(len(source)==36,'fixed module set')
    identity=dict(modules=original['modules'],core=original['core'],adapter=original['adapter_core'],
                  native=core.LIBRARY,files={k:sha(v) for k,v in source.items()})
    source['identity.json']=job.canonical(identity)
    return source


def package(repo,old,later,assets,library,compiler,size,direct=False):
    tree,worker,plan,original=core.package(repo,old,later,assets,size,library,direct)
    source=fixture(repo,compiler)
    # scalar.py is the original native adapter, already included in the parent trial.
    native=source.pop('scalar.py')
    paths=sorted(source)
    raw=b''.join(source[k] for k in paths)
    packed=base64.b85encode(lzma.compress(raw,preset=6))
    index=[(k,len(source[k])) for k in paths]
    insertion=f'''
VM_DATA=lzma.decompress(base64.b85decode({packed!r}))
ensure(sha(VM_DATA)=={sha(raw)!r},'online sources')
VM_INDEX={index!r}
ensure(sha(SERVICE)=={sha(native)!r},'scalar engine')
'''
    install='''    offset=0
    for relative,length in VM_INDEX:
        path=work/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as destination:
            destination.write(VM_DATA[offset:offset+length])
        path.chmod(0o400)
        offset+=length
    ensure(offset==len(VM_DATA),'all sources')
'''
    src=once(original.decode(),"('service.py',SERVICE)","('scalar.py',SERVICE)")
    marker='\nCASE='+repr(job.CASE)
    src=once(src,marker,insertion+marker)
    monitor="    out,rec=monitor(binary,work,work/'live.log',CASE)"
    src=once(src,monitor,install+monitor)
    end="    result=json.loads((work/'live-output.json').read_bytes())"
    src=once(src,end,end+"\n    result['online']=json.loads((work/'online.json').read_bytes())")
    compile(src,'direct VM and native','exec')
    raw=src.encode()
    meta=dict(script=sha(raw),bytes=len(raw),size=size,tree=tree['index_sha256'],plan=sha(plan),
              worker=sha(worker),identity=sha(source['identity.json']),driver=sha(source['service.py']))
    return tree,meta,raw


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','assets','library','compiler','output'):
        p.add_argument(name,type=Path)
    p.add_argument('size',choices=CASES.values())
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,meta,raw=package(a.repo,a.old,a.later,a.assets,a.library,a.compiler,a.size,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as f:
        f.write(raw)
    print(json.dumps(meta,sort_keys=True))
