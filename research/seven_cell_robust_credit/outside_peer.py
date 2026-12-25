"""CJ06 training-only series peer. Never opens B or C files."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import struct
import sys
import tempfile
import threading

from candidate_peer import Joint
from forecast_hia_peer import Kernel,check,read,main as run_prior

FEED="9822640f004c5df9c9d3cf0fd6a68ccfde92bd1441174427575136781c4515e9"


def conversation(sock,item,api,credit):
    messages=Counter()
    history=sha256()
    for value in item["A"]:
        check(read(sock,1)==b"N","next observation requested")
        sock.sendall(struct.pack("<i",value))
        messages["observations"]+=1
        for _ in range(5 if messages["observations"]==1 else 4):
            check(read(sock,1)==b"M","MEM write")
            body=read(sock,136)
            answer=api.transition(body[:68],body[68:])
            history.update(body+answer)
            sock.sendall(answer)
            messages["register"]+=1
        for _ in range(2):
            check(read(sock,1)==b"T","trace")
            body=read(sock,32)
            answer=api.step(body)
            history.update(body+answer)
            sock.sendall(answer)
            messages["trace"]+=1
    check(read(sock,1)==b"C","credit after reopen")
    sock.sendall(bytes.fromhex(credit.spec["elf"]))
    trail=sha256()
    for idx in range(32):
        size=int.from_bytes(read(sock,8),"little")
        check(size==(216 if idx<31 else 144),"credit extent")
        source=read(sock,size)
        check(struct.unpack_from("<3Q",source)==(1,1 if idx<31 else 2,2),"credit layout")
        status,payload=credit.invoke(source)
        answer=struct.pack("<Q",status)+payload
        messages["step" if idx<31 else "project"]+=1
        trail.update(source+answer)
        sock.sendall(answer)
    check(trail.hexdigest()==item["protocol"],"complete credit transcript")
    check(read(sock,1)==b"R","receipt")
    check(list(struct.unpack("<2q",read(sock,16)))==item["delta"],"host proposal")
    proof=read(sock,32).hex()
    sock.sendall(b"Y")
    check(not sock.recv(1),"end")
    return dict(key=item["key"],calls=dict(messages),state=history.hexdigest(),training=proof,
                protocol=trail.hexdigest())


def serve(listener,api,credit,items,done,results,errors):
    try:
        while len(results)<len(items) and not done.is_set():
            try:
                sock,_=listener.accept()
            except TimeoutError:
                continue
            with sock:
                sock.settimeout(22)
                idx=read(sock,1)[0]
                check(idx==len(results),"order")
                results.append(conversation(sock,items[idx],api,credit))
    except Exception as error:
        errors.append(error)


def main(crate,package,visible,store,library,feed):
    src=feed.read_bytes()
    check(sha256(src).hexdigest()==FEED,"public training subset")
    items=json.loads(src)["rows"]
    check(len(items)==24,"prefixed sample")
    api=Joint(package)
    credit=Kernel(library)
    rows=[]
    errors=[]
    done=threading.Event()
    key="HEPTA_TEST_OUTSIDE_SERIES"
    with tempfile.TemporaryDirectory(prefix="osr-") as d,socket.socket(socket.AF_UNIX) as listener:
        path=str(Path(d)/"series")
        listener.bind(path)
        listener.listen(2)
        listener.settimeout(.4)
        check(key not in os.environ,"preexisting")
        os.environ[key]=path
        th=threading.Thread(target=serve,args=(listener,api,credit,items,done,rows,errors))
        th.start()
        try:
            baseline=run_prior(crate,package,visible,store,library)
        finally:
            os.environ.pop(key)
            done.set()
            th.join(25)
            check(not th.is_alive(),"peer termination")
            api.close()
            credit.close()
            if errors:
                raise errors[0]
    check(len(rows)==len(items) and len({r["training"] for r in rows})==24,"coverage")
    totals=Counter()
    for row in rows:
        totals.update(row["calls"])
    check(api.crosschecks==totals["trace"],"time checks")
    return dict(code=sha256(Path(__file__).read_bytes()).hexdigest(),baseline=baseline,rows=rows,
                calls=dict(totals),feed=FEED,authority=False)


if __name__=="__main__":
    print(json.dumps(main(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
