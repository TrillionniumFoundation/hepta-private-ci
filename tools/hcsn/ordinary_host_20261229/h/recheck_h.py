"""Build the post-G host-lifetime check. Preserve previous trial logs."""
from pathlib import Path
import argparse
import json
from hashlib import sha256
import runtime
import port

HERE=Path(__file__).resolve().parent

def build(roots):
    sig=json.loads((HERE/'H.json').read_bytes())
    if {p:port.blob(t.encode()) for p,t in runtime.patch(roots).items()}!=sig['git_blobs']:
        raise ValueError('source changed')
    return runtime.integrate.runner.driver(roots['latest'],'g',sig,runtime.delta(roots),'h')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:p.add_argument(k,type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    script=build({k:getattr(a,k) for k in [*port.REVISIONS,'latest']})
    with a.output.open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
