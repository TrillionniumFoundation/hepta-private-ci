"""Standalone source-only offline test in a private disposable directory."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

SOURCE=__RECEIVER__
FRAMES=base64.b64decode(__FRAMES__,validate=True)
EXPECTED=__PINS__


def sha(b):
    return sha256(b).hexdigest()


def main():
    if sha(SOURCE.encode())!=EXPECTED['rust_sha256'] or sha(FRAMES)!=EXPECTED['frames_sha256']:
        raise ValueError('payload drift')
    compiler=shutil.which('rustc')
    if not compiler:
        fallback=Path.home()/'.cargo/bin/rustc'
        if fallback.is_file():
            compiler=str(fallback)
    if not compiler:
        raise RuntimeError('missing offline rustc')
    with tempfile.TemporaryDirectory(prefix='vm-handoff-') as t:
        root=Path(t)
        (root/'receiver.rs').write_text(SOURCE)
        (root/'frames.bin').write_bytes(FRAMES)
        env=dict(os.environ,TMPDIR=t,RAYON_NUM_THREADS='1',RUSTC_THREADS='1',RUST_BACKTRACE='0',
                 RUSTUP_NO_UPDATE_CHECK='1',CARGO_NET_OFFLINE='true')
        version=subprocess.check_output([compiler,'--version'],env=env,cwd=t,timeout=20,text=True).strip()
        build=subprocess.run([compiler,'receiver.rs','--edition=2021','-C','codegen-units=1',
                       '-C','opt-level=0','-C','debuginfo=0','-C','overflow-checks=yes','-o','receive'],
                       cwd=t,env=env,timeout=90,capture_output=True,text=True)
        if build.returncode:
            raise RuntimeError(build.stderr.replace(t,'<temp>')[:2500])
        result=subprocess.run([str(root/'receive')],cwd=t,env=env,timeout=30,capture_output=True,text=True)
        if result.returncode:
            raise RuntimeError(result.stderr.replace(t,'<temp>')[:2500])
        fields=result.stdout.split()
        counts=list(map(int,fields[:9]))
        committed=bytes.fromhex(fields[-1])
        if len(fields)!=10 or counts!=[12,15,1,1,2304,1536,768,84,48] or sha(committed)!=EXPECTED['committed_sha256']:
            raise ValueError('receiver result')
        info=dict(EXPECTED,compiler=version,counts=counts,returned_bytes=len(committed),
                  received_bytes=len(FRAMES),status=result.returncode)
    print(json.dumps(info,sort_keys=True))


if __name__=='__main__':
    main()
