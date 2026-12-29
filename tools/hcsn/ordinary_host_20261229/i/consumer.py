"""Build an external consumer metadata check. No linkage, entry invocation or service."""
from hashlib import sha256
from pathlib import Path
import postrun
import modify
from modify import HERE,KEYS

def build(roots):
    job=postrun.build(roots).decode()
    src=job[:job.index('PAYLOAD = ')]
    src+=job[job.index('ENV = '):job.index('def check(dst,tests=False):')]
    src+=job[job.index('EXTRA='):job.index('def scan(dst):')]
    sample=(HERE/'consumer.rs').read_bytes()
    src+='\nCONSUMER='+repr(sample.decode())+'\nCONSUMER_SHA='+repr(sha256(sample).hexdigest())+'\n'
    src+=(HERE/'consumer.in').read_text()
    compile(src,'consumer','exec')
    assert 'def switch(' not in src and 'PAYLOAD =' not in src and 'CANDIDATE =' in src
    return src.encode()

if __name__=='__main__':
    p=modify.roots_parser()
    p.add_argument('job',type=Path)
    a=p.parse_args()
    script=build({k:getattr(a,k) for k in KEYS})
    with a.job.open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
