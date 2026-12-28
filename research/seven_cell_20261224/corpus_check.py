"""Numerical replay only, using public data. Never opens any Rust or formal study state."""
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ACTION = "ce92dfff471b911daa190cf1493fbd968c3cac147860a530e4952bf1e3135e53"


def normalized(doc):
    if isinstance(doc,dict):
        return {k:normalized(v) for k,v in doc.items() if k not in ("timing_ns","observed_ns")}
    if isinstance(doc,list):
        return list(map(normalized,doc))
    return doc


def replay(libs,mnist,fashion,km,pen,har,root):
    env = {**os.environ,"OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1",
           "PYTHONDONTWRITEBYTECODE":"1"}
    def launch(script,*args):
        subprocess.run([sys.executable,"-B",HERE/(script+".py"),*args],cwd=root,env=env,
                       check=True,stdout=subprocess.DEVNULL)

    checked = []
    def equal(filename,ref=None):
        first = (root/filename).read_bytes()
        second = (HERE/(ref or filename)).read_bytes()
        if (ref or filename).endswith(".gz"):
            second = gzip.decompress(second)
        if normalized(json.loads(first))!=normalized(json.loads(second)):
            raise ValueError(filename)
        checked.append(filename)
        return sha256(first).hexdigest()

    for n in ("1","2"):
        launch("fashion",n,fashion,libs,root)
        equal("g"+n+".json")
    launch("fashion_consume","freeze",fashion,libs,root)
    equal("actions.json")
    for phase in ("cold1","cold2","audit"):
        launch("fashion_consume",phase,fashion,libs,root,ACTION)
        equal(phase+".json","fashion_"+phase+".json")
    print("ok Fashion",flush=True)

    launch("cross",libs,mnist,fashion,root/"programs.json")
    equal("programs.json","cross_programs.json.gz")
    launch("cross_transfer",libs,km,root)
    frozen = equal("cross_freeze.json")
    launch("cross_score",km,root,frozen)
    equal("cross_score.json")
    launch("cross_groups",km,root)
    if gzip.decompress((root/"cross_groups.bin.gz").read_bytes())!=gzip.decompress(
            (HERE/"cross_groups.bin.gz").read_bytes()):
        raise ValueError("groups")
    print("ok crossed transfer",flush=True)

    launch("trace_freeze",libs,pen,root)
    equal("trace_freeze.json")
    launch("trace_stream","start",libs,root,pen,root)
    pin = sha256((root/"prefix.json").read_bytes()).hexdigest()
    launch("trace_stream","resume",libs,root,pen,root,pin)
    launch("trace_score",root,pen,root,root/"trace_score.json")
    equal("trace_score.json")
    print("ok delayed trajectory",flush=True)

    launch("partition_freeze",libs,har,root)
    equal("partition_freeze.json")
    launch("partition_score",root,har,libs,root/"partition_score.json")
    equal("partition_score.json")
    print("ok state partitions",flush=True)
    return checked


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        report = replay(*[Path(k).resolve(strict=True) for k in sys.argv[1:]],Path(tmp))
        print(len(report),"JSON comparisons without variable timings plus one count array")
