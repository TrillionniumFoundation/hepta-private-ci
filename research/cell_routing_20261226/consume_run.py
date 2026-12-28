"""Restart clients at every boundary. Each machine has only the published fixture packet."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import platform
import sqlite3
from subprocess import run
import sys
from time import perf_counter_ns as clock

from public_consumer import PIN,RESULT,require

PROGRAM=Path(__file__).resolve().with_name("public_consumer.py")


def exercise(packet,folder):
    folder.mkdir()
    packet=packet.resolve(strict=True)
    db=folder/"consumer.sqlite3"
    phases=[]

    def child(*command):
        return run([sys.executable,"-I","-B",str(PROGRAM),str(db),*command],capture_output=True,
                   text=True,timeout=120)

    def invoke(*args):
        result=child(*args)
        if result.returncode!=0:
            raise RuntimeError(result.stderr[-360:])
        return json.loads(result.stdout)

    def denied(result):
        return result.returncode==1 and result.stderr.strip()=="Denied expired or already consumed"

    def status(expected):
        actual=invoke("status")
        require(actual==expected,"durable status")
        phases.append(actual)

    start=clock()
    invoke("init",str(packet))
    status([0,0,0,0])
    prior=str(invoke("prepare"))
    fault=child("crash-before-commit",prior)
    require(fault.returncode==73,"child did not interrupt")
    status([0,0,1,0])
    invoke("consume",prior)
    require(denied(child("consume",prior)),"duplicate")
    status([0,0,0,1])
    invoke("allow-public-s",str(packet))
    learned=str(invoke("prepare"))
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses=list(pool.map(lambda _:child("consume",learned),range(2)))
    require(sum(x.returncode==0 for x in responses)==1 and sum(map(denied,responses))==1,"race")
    status([1,1,0,2])
    late=str(invoke("prepare"))
    invoke("revoke")
    status([2,0,0,2])
    require(denied(child("consume",late)),"withdrawal")
    restored=str(invoke("prepare"))
    invoke("consume",restored)
    status([2,0,0,3])
    invoke("allow-public-s",str(packet))
    require(denied(child("consume",late)),"stale after regrant")
    status([3,1,0,3])
    invoke("revoke")
    status([4,0,0,3])
    conn=sqlite3.connect(str(db))
    try:
        rows=conn.execute("SELECT id,epoch,service_result FROM history ORDER BY id").fetchall()
        require(conn.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"database")
    finally:
        conn.close()
    require([str(r[0]) for r in rows]==[prior,learned,restored] and
            [r[1] for r in rows]==[0,1,2] and all(len(r[2])==RESULT for r in rows),"history")
    require(rows[0][2]==rows[2][2],"changed baseline")
    return dict(packet=PIN,scope="controlled-public-menu-v1",platform=platform.system(),
                machine=platform.machine(),python=platform.python_version(),sqlite=sqlite3.sqlite_version,
                consumer=sha256(PROGRAM.read_bytes()).hexdigest(),
                driver=sha256(Path(__file__).read_bytes()).hexdigest(),
                elapsed_ns=clock()-start,phases=phases,crash=fault.returncode,
                race=sorted(r.returncode for r in responses),expired=int(late),
                results=[[i,e,b64encode(payload).decode("ascii")] for i,e,payload in rows])


if __name__=="__main__":
    output=Path(sys.argv[2])
    report=exercise(Path(sys.argv[1]),output)
    data=(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode()
    with (output/"receipt.json").open("xb") as f:
        f.write(data)
    print(report["platform"],report["machine"],report["elapsed_ns"],len(data),sha256(data).hexdigest())
