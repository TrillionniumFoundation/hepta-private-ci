"""Reference stdio relay and single-host smoke test. The two-host receipts use separate machines."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys

from cache_tasks import HERE,encoded,require
from settle_observed_check import run
from settle_split_setup import prepare


def get(reader):
    raw = reader.readline(512)
    require(0<len(raw)<512 and raw==encoded(json.loads(raw)),"frame")
    return json.loads(raw)


def put(writer,value):
    writer.write(encoded(value))
    writer.flush()


def relay(mode,ac_in,ac_out,b_in,b_out):
    require(get(b_out)==["ready","B",mode] and get(ac_out)==["ready","AC",mode],"ready")
    put(ac_in,["begin",mode])
    for slot in range(8):
        for sent,received in [("outputs","scored"),("replayed","verified")]:
            request = get(ac_out)
            require(request[:3]==[sent,mode,slot],"request")
            put(b_in,request)
            response = get(b_out)
            require(response[:3]==[received,mode,slot],"reply")
            put(ac_in,response)
    summary = get(ac_out)
    require(len(summary)==4 and summary[:3]==["done","AC",mode],"actor")
    put(b_in,["close",mode])
    require(get(b_out)==["done","B",mode,summary[3]],"reviewer")
    return summary[3]


def trial(binary,z,sensor,root,mode):
    root.mkdir()
    ac_root,b_root = root/"actor",root/"evaluation"
    prepare(z,sensor,b_root,mode,"B")
    prepare(z,sensor,ac_root,mode,"AC")
    with (ac_root/"public").open("xb") as fd:
        fd.write((b_root/"public").read_bytes())
    command = [sys.executable,"-B","-S",HERE/"settle_observed.py"]
    with ExitStack() as stack:
        def launch(*args):
            return stack.enter_context(subprocess.Popen([*command,*args],stdin=subprocess.PIPE,
                                                         stdout=subprocess.PIPE))
        b = launch("B",b_root)
        ac = launch("AC",ac_root,binary)
        try:
            channel = relay(mode,ac.stdin,ac.stdout,b.stdin,b.stdout)
            for child in (ac,b):
                require(child.wait(timeout=25)==0 and child.stdout.read()==b"","exit")
        finally:
            for child in (ac,b):
                if child.poll() is None:
                    child.terminate()
                    child.wait(timeout=25)
    a,p = run(z,ac_root),run(z,b_root)
    require(channel==a["channel"]==p["channel"],"channel reconstruction")
    return dict(channel=channel,counts={**a["counts"],**p["counts"]},transcript=a["transcript"],
                fences=a["fences"],stamps=a["stamps"],mode=mode,binary=a["binary"],same_host=True)


if __name__=="__main__":
    os.umask(0o077)
    binary,z,sensor,folder = map(Path,sys.argv[1:])
    folder.mkdir()
    print(json.dumps([trial(binary.resolve(),z,sensor,folder/m,m) for m in ("clock","value")],
                     sort_keys=True,indent=2))
