"""Single-machine reproduction of the four separate peer processes and the two packet transfers."""
from base64 import b64encode
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from collect_audit import publish
from collect_stats import body,need


def repeat(folder,library,fixtures,public,*,reporter=publish):
    folder.mkdir(mode=0o700)
    roots = [folder/str(i) for i in range(4)]
    worker = Path(__file__).resolve().parent/"collect_peer.py"
    for i,r in enumerate(roots):
        r.mkdir(mode=0o700)
        shutil.copyfile(library/"collect_sum.so",r/"collect_sum.so")
        shutil.copyfile(fixtures/"queries.json",r/"queries.json")
        shutil.copyfile(fixtures/f"rank_{i}.json",r/"local.json")
    for stage in range(3):
        for i,r in enumerate(roots):
            if stage:
                src = roots[i^(1<<(stage-1))]/f"out{stage-1}.bin"
                target = r/f"in{stage-1}.bin"
                need(not target.exists(),"duplicate transfer")
                shutil.copyfile(src,target)
            job = subprocess.run([sys.executable,"-B","-S",str(worker),str(r),str(i),str(stage)],
                                 check=True,capture_output=True,cwd=r)
            packet = (r/f"out{stage}.bin").read_bytes()
            result = dict(note=json.loads(job.stdout),frame=b64encode(packet).decode())
            (folder/f"peer{stage}_{i}.json").write_bytes(body(result))
    reporter(folder,public,folder/"recheck")


if __name__=="__main__":
    os.umask(0o077)
    repeat(*(Path(name).resolve() for name in sys.argv[1:]))
