"""Run the existing ignored Rust test, or replay a labelled fixture for the scorer alone."""
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now

from cache_tasks import HERE,encoded,require

TEST = "learning_fit::cache::calendar_refresh_with_external_questions"


def fixture(address,mode,slot):
    from settle_store import form
    peer = json.loads((HERE/f"deferred_{mode}.json").read_bytes())["slots"][slot]
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(60)
        conn.connect(str(address))
        with conn.makefile("rwb") as stream:
            def call(line):
                stream.write((line+"\n").encode("ascii"))
                stream.flush()
                return json.loads(stream.readline(1024))
            ids = [None]*8
            ids[slot] = call(f"I {slot}")
            for seq,(flag,hit) in enumerate(peer["events"]):
                word = "read" if flag else "abstain"
                message = form(ids,slot,seq)+word
                require(call(message)==[message,str(hit)],"replay response")
            require(call(f'R {slot} {word} {peer["receipts"]} 34 {hit}')==["recorded"],"replay footer")


def trial(binary,archive,native,root,mode,case,broker):
    subprocess.run([sys.executable,"-B","-S",HERE/"settle_store.py","prepare",archive,native,mode,root],
                   timeout=90,check=True)
    elapsed = []
    with TemporaryDirectory(prefix="sr-") as temp:
        address = Path(temp)/"peer"
        require(len(os.fsencode(address))<104,"short address")
        env = dict(os.environ,TMPDIR=temp,RUST_MIN_STACK="8388608",HEPTA_TEST_CACHE_SOCKET=str(address),
                   HEPTA_TEST_CACHE_DEFERRED="1")
        peer = subprocess.Popen([sys.executable,"-B","-S",broker,root,address,case],
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
        try:
            require(peer.stderr.readline()==b"ready\n" and address.is_socket(),"ready")
            for slot in range(8):
                started = now()
                if binary is None:
                    fixture(address,mode,slot)
                else:
                    env["HEPTA_TEST_CACHE_SLOT"] = str(slot)
                    p = subprocess.run([binary,"--ignored","--exact",TEST,"--test-threads=1"],
                                       capture_output=True,env=env,timeout=150)
                    if p.returncode or b"1 passed" not in p.stdout or TEST.encode() not in p.stdout:
                        print("terminal",mode,case,slot,p.returncode,sha256(p.stdout+p.stderr).hexdigest(),
                              file=sys.stderr,flush=True)
                        raise ValueError("terminal")
                elapsed.append(now()-started)
            out,errors = peer.communicate(timeout=30)
            require(peer.returncode==0 and not errors and not out,"peer")
        except Exception:
            if peer.poll() is not None:
                print("peer",peer.returncode,peer.stderr.read()[-220:],file=sys.stderr)
            raise
        finally:
            if peer.poll() is None:
                peer.terminate()
                peer.wait(timeout=10)
    result = json.loads((root/"receipt").read_bytes())
    target = (HERE/f"deferred_{mode}.json").read_bytes()
    reference = json.loads(target)
    require(all(result[k]==reference[k] for k in ("mode","transcript","assignment")),"transcript")
    return dict(mode=mode,case=case,target=sha256(target).hexdigest(),times_ns=elapsed,
                receipt=sha256((root/"receipt").read_bytes()).hexdigest())


def run(binary,archive,native,root,broker=HERE/"settle_proxy.py"):
    root.mkdir()
    image = sha256(binary.read_bytes()).hexdigest() if binary is not None else None
    records = []
    for mode in ("clock","value"):
        for case in ("control","fault"):
            record = trial(binary,archive,native,root/(mode+"-"+case),mode,case,broker)
            records.append(record)
            print(mode,case,record["receipt"],flush=True,file=sys.stderr)
    if image:
        require(sha256(binary.read_bytes()).hexdigest()==image,"binary")
    result = dict(binary=image,source="rust" if image else "fixture",runs=records)
    with (root/"runs").open("xb") as fd:
        fd.write(encoded(result))
    return result


if __name__=="__main__":
    os.umask(0o077)
    target,source,router,out = sys.argv[1:]
    result = run(None if target=="fixture" else Path(target).resolve(),Path(source),Path(router),Path(out))
    print(json.dumps(result,sort_keys=True,indent=2))
