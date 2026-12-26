"""Run a local reference 16-process replay. Does not create device attestations."""
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from host_control import main as broadcast
from host_eval import main as evaluate
from host_pack import get,bytes_for
from host_peer import valid
from prefix import HERE


def run(root,public):
    train = get(root,"train")
    example = json.loads((HERE/"host_runs.json").read_text())
    files = {p.name:sha256(p.read_bytes()).hexdigest() for p in [HERE/"host_peer.py"]}
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        inputs = []
        for i in range(4):
            data = bytes_for(train,i)
            path = d/f"input{i}"
            path.write_bytes(data)
            inputs.append([path, str(i),sha256(data).hexdigest()])
        for index in ("1","2"):
            for phase in ("stats","val"):
                target = d/("four"+phase+index)
                target.mkdir()
                extra = [d/"directions"] if phase=="val" else []
                run = example["four"+phase+index]
                valid(run["worker_source"]==files["host_peer.py"])
                def one(i):
                    args = [sys.executable,"-I","-B",HERE/"host_peer.py",*inputs[i],*extra]
                    out = subprocess.run(args,check=True,capture_output=True)
                    msg = b64decode(out.stdout.strip(),validate=True)
                    key = run["peers"][i]
                    valid(not out.stderr and key["rank"]==i and key["exit"]==0 and not key["reused"]
                          and not any(key["truncated"].values()) and key["stderr_bytes"]==0)
                    valid(len(msg)==key["message_bytes"] and sha256(msg).hexdigest()==key["sha256"])
                    (target/f"{i}.b64").write_bytes(out.stdout)
                with ThreadPoolExecutor(4) as pool:
                    list(pool.map(one,range(4)))
                if phase=="stats":
                    from contextlib import redirect_stdout
                    with redirect_stdout(sys.stderr):
                        broadcast(root,d,index)
                    (d/"directions").write_bytes(b64decode((d/("candidates"+index+".b64")).read_bytes()))
        evaluate(root,d,public)


if __name__=="__main__":
    run(*(Path(p) for p in sys.argv[1:]))
