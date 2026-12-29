"""Offline syntax pass for the generated Rust sources. No dependency resolution."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import tempfile
import subprocess
import os
import base64
import bz2


def check(sources):
    env=dict(os.environ,PATH=str(Path.home()/'.cargo/bin')+os.pathsep+os.environ.get('PATH',''),
             CARGO_NET_OFFLINE='true',RUSTUP_AUTO_INSTALL='0')
    with tempfile.TemporaryDirectory(prefix='int02-parse-') as tmp:
        env.update(TMPDIR=tmp)
        print(subprocess.check_output(['rustfmt','--version'],cwd=tmp,env=env,text=True).strip())
        for p,s in sorted(sources.items()):
            check=subprocess.run(['rustfmt','--edition','2024','--emit','stdout','--config','skip_children=true'],
                input=s.encode(),stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,cwd=tmp,timeout=25,env=env)
            if check.returncode:
                print('error',p,check.stderr.decode(errors='replace').replace(tmp,'<TMP>').replace(str(Path.home()),'<HOME>')[:1250])
                raise SystemExit(check.returncode)
        print('Rust source parse OK',len(sources),sha256(json.dumps(sources,sort_keys=True).encode()).hexdigest())


if __name__=='__main__':
    import port
    parser=argparse.ArgumentParser()
    for k in port.REVISIONS:
        parser.add_argument(k,type=Path)
    parser.add_argument('--emit',type=Path)
    args=parser.parse_args()
    out=port.patch(port.source({k:getattr(args,k) for k in port.REVISIONS}))
    if args.emit:
        s=Path(__file__).read_text().split("if __name__==")[0]
        payload=base64.b64encode(bz2.compress(json.dumps(out).encode())).decode()
        with args.emit.open('x') as f:
            f.write(s+'\ncheck(json.loads(bz2.decompress(base64.b64decode("'+payload+'"))))\n')
    else:
        check(out)
