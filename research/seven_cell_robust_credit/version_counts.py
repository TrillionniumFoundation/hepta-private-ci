"""Count successful probes in the test process tree. Keep no process paths or arguments."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack,closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory

from cache_tasks import require
from settle_proxy import session
from settle_service import TEST
from settle_store import Store,prepare


class Peer(Store):
    ask = Store.score


def observe(binary,source,kernel,diagnostic):
    with TemporaryDirectory(prefix="vc-") as tmp,ExitStack() as stack:
        panel = Path(tmp)/"case"
        name = str(Path(tmp)/"s")
        prepare(source,kernel,"value",panel)
        desc = json.loads((panel/"assignment").read_bytes())
        peers = {k:stack.enter_context(closing(Peer(panel/k,v))) for k,v in desc["pins"].items()}
        owner = stack.enter_context(socket.socket(socket.AF_UNIX))
        owner.bind(name)
        owner.listen(1)
        owner.settimeout(20)
        env = dict(os.environ,TMPDIR=tmp,RUST_MIN_STACK="8388608",HEPTA_TEST_CACHE_SOCKET=name,
                   HEPTA_TEST_CACHE_DEFERRED="1",HEPTA_TEST_CACHE_SLOT="0")
        env.pop("HEPTA_TEST_CACHE_PREPAID",None)
        cmd = ["strace","-f","-qq",*diagnostic,binary,"--ignored",
               "--exact",TEST,"--test-threads=1"]
        transcript = sha256()
        child = stack.enter_context(subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE))
        runner = stack.enter_context(ThreadPoolExecutor(max_workers=1))
        reader = runner.submit(child.communicate,timeout=110)
        conn,_ = owner.accept()
        with conn,conn.makefile("rwb") as data:
            conn.settimeout(75)
            obs = session(data,0,desc["ids"],peers,False,transcript)
        out,err = reader.result()
        require(child.returncode==0 and b"1 passed" in out and len(obs["steps"])==17,"test")
        return dict(receipt=obs["receipts"],transcript=transcript.hexdigest()),err


def inspect(binary,source,kernel):
    report,err = observe(binary,source,kernel,["-z","-e","trace=execve"])
    tally = Counter(v.decode("ascii") for v in re.findall(rb'execve\("[^"]*/(lsb_release|getconf)",',err))
    require(tally["lsb_release"]>0 and tally["getconf"]>0,"observed names")
    return dict(report,probes=tally)


def compare(before,after,source,kernel):
    images = [sha256(f.read_bytes()).hexdigest() for f in (before,after)]
    require(images[0]!=images[1],"images")
    records = [inspect(bin_path,source,kernel) for bin_path in (before,after,after,before)]
    require(len({v["transcript"] for v in records})==len({v["receipt"] for v in records})==1,"agreement")
    return dict(images=images,order=[0,1,1,0],records=records)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(compare(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
