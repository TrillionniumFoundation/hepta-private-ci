"""Observe the actual B payment worker. Do not replace the database or the fsync calls."""
from contextlib import closing,contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns as now,process_time_ns as cpu

from cache_tasks import encoded,require
import settle_chain
from settle_chain_socket import provider,query
from settle_chain import First


def measure(rows,kind,op,*args):
    t,c = now(),cpu()
    try:
        return op(*args)
    finally:
        rows[kind].append([now()-t,cpu()-c])


class Device:
    def __init__(self,owner):
        self.owner = owner

    def pread(self,*args):
        return measure(self.owner.times,"read",os.pread,*args)

    def write(self,*args):
        return measure(self.owner.times,"append",os.write,*args)

    def fsync(self,*args):
        return measure(self.owner.times,"sync",os.fsync,*args)


class Database:
    def __init__(self,db,owner):
        self.owner = owner
        self.db = db

    def commit(self):
        return measure(self.owner.times,"commit",self.db.commit)

    def __getattr__(self,method):
        return getattr(self.db,method)


class Timed(settle_chain.Chain):
    def __init__(self,folder,pin):
        super().__init__(folder,pin)
        self.events = []
        self.db = Database(self.db,self)

    def panel(self,base,first):
        t,c = now(),cpu()
        self.times = {k:[] for k in ("read","append","sync","commit")}
        reply = super().panel(base,first)
        row = dict(panel=base//10,wall=now()-t,cpu=cpu()-c,measures=self.times)
        require([len(a) for a in self.times.values()]==[5,5,5,6],"fresh complete panel")
        require(all(not value[-1] for value in reply),"replayed")
        self.events.append(row)
        return reply


def write(path,value):
    with path.open("xb") as fp:
        fp.write(encoded(value))


@contextmanager
def active(folder,pin,address):
    require(len(os.fsencode(address))<108,"socket length")
    q = [sys.executable,"-B","-S",Path(__file__).resolve(),folder,pin,address]
    with subprocess.Popen(q,stdout=subprocess.PIPE) as proc:
        try:
            require(proc.stdout.readline()==b"listening\n","reader start")
            yield address
            n = query(address,[])
            require(proc.wait(timeout=15)==0 and not proc.stdout.read(1),"reader exit")
            rows = json.loads((folder/"payments_ns").read_bytes())
            require(n==5*len(rows),"count")
            write(folder/"invocations",n)
        finally:
            if proc.poll() is None:
                proc.terminate()


def client(address,pin,waits):
    require(not waits,"empty")
    waits.extend([[0,0] for _ in range(8)])
    def payment(i,a):
        require(i%10==0 and 0<=i<80 and waits[i//10]==[0,0],"new panel")
        t,c = now(),cpu()
        result = query(address,[i,a])
        waits[i//10] = [now()-t,cpu()-c]
        return result
    return First(pin,payment)


def validate(folder,waits,service):
    rows = json.loads((folder/"payments_ns").read_bytes())
    expected = [i for i,(cost,_) in enumerate(waits) if cost]
    require([v["panel"] for v in rows]==expected and len(waits)==8 and len(service)==16,"order")
    require(all(0<=waits[i][0]<=service[2*i] and 0<=waits[i][1] for i in range(8)),"IPC")
    for event in rows:
        m = event["measures"]
        require(set(m)=={"read","append","sync","commit"},"measured")
        require(all(len(v)==5+int(k=="commit") for k,v in m.items()),"event counts")
        require(all(t>=0 and c>=0 for seq in m.values() for t,c in seq),"negative")
        require(sum(t for seq in m.values() for t,c in seq)<=event["wall"]<=waits[event["panel"]][0],
                "payment bounds")
    return rows


if __name__=="__main__":
    os.umask(0o077)
    folder,pin,address = sys.argv[1:]
    with closing(Timed(Path(folder),pin)) as owner:
        # Only the dedicated, single-threaded payment process binds these three operations.
        require(settle_chain.os is os,"already installed")
        settle_chain.os = Device(owner)
        try:
            provider(owner,address)
        finally:
            settle_chain.os = os
        require(not owner.repairs and owner.reads==5*len(owner.events),"recovery in first run")
        write(Path(folder)/"payments_ns",owner.events)
