"""Capture eight fixed probes against the unmodified native executable on a locked tree."""
from pathlib import Path
from hashlib import sha256
import json
import lzma
import os
import subprocess
import time

PIN="40f21f7272b02c6e70fd0a237420f6eff1838530"
TREE="9ec74833e0336f9e610b31d2f13053318b6128e7"


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def invoke(exe,folder,requests):
    exe=Path(exe).resolve()
    folder=Path(folder)
    os.umask(0o077)
    folder.mkdir(mode=0o700)
    path=folder/"inputs.jsonl"
    records=list(requests())
    assert len(records)==8
    path.write_text("".join(json.dumps(r,sort_keys=True,allow_nan=False)+"\n"for r in records))
    initial=digest(exe)
    out=folder/"native.jsonl"
    durations=[]
    with out.open("xb")as f:
        for request in path.read_bytes().splitlines():
            t=time.monotonic()
            raw=subprocess.check_output([str(exe)],input=request,timeout=30,cwd=folder)
            durations.append(time.monotonic()-t)
            obj=json.loads(raw)
            assert obj["schema"]=="hepta.hcsn.qvi.initial-state-native-probe.v1"
            assert obj["authority"]=="deny_all" and len(obj["trace"])==16
            f.write(raw+b"\n")
    assert digest(exe)==initial
    data=dict(commit=PIN,tree=TREE,executable=initial,source=digest(__file__),
              inputs=digest(path),outputs=digest(out),seconds=durations)
    (folder/"manifest.json").write_text(json.dumps(data,sort_keys=True,allow_nan=False)+"\n")
    raw=lzma.compress(out.read_bytes())
    (folder/"native.xz").write_bytes(raw)
    print(len(raw),data)


if __name__=="__main__":
    import sys
    from make_native_probe_inputs import requests
    invoke(*sys.argv[1:],requests)
