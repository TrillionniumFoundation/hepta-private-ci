"""Build the CPU re-emitter and model. Neither reference outputs nor Rust fixtures are embedded."""
from hashlib import sha256
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PIN={
    'int01_wide_20261229/wide_job.py':'c58a751b5453355ba093a6ca8a38d253215823f344a75b3c765bdd4b58d24670',
    'int01_wide_20261229/long_inputs.py':'41d28d0e948454385c606d5fc4da4d63827331bc1991bac92aa0d5729fd9c6e8',
    'int01_live_20261229/build_peer.py':'4e60ba5d5e38cc4153a2590df116214e268d3d77a7549f63778e6ec4a9d2ef63',
    'int01_live_20261229/peer.py':'e0c32c6c1b8281f1a8017df04a0356a3e983c95b228519542ab34d902ae6eaa2',
}

def material(repo,assets,size):
    if not __debug__:raise ValueError('assertions')
    base=repo.resolve()/'tools/hcsn'
    for name,pin in PIN.items():assert sha256((base/name).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(base/'int01_wide_20261229'))
    from wide_job import wide_peer
    source,ids=wide_peer(repo.resolve(),assets.resolve(),size)
    body=source[:source.index(b'class Stream:')]+(HERE/'agent.in').read_bytes()
    assert b'emit(self.size,basis(self.width))' in body
    compile(body,'local-model','exec')
    return body,ids

def construct(repo,assets,size):
    # int01_host and int02 have distinct top-level port modules.
    import subprocess,base64,json
    raw=subprocess.check_output([sys.executable, '-I','-B',str(HERE/'worker.py'),str(repo),str(assets),size])
    body,ids=json.loads(raw)
    return base64.b64decode(body),ids

if __name__=='__main__':
    import base64,json
    body,ids=material(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
    print(json.dumps([base64.b64encode(body).decode(),ids]))
