"""Pinned numerical peer for two CJ06 fixtures. No model or journal access."""
from collections import Counter
import ctypes as ct
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import struct
import sys
import tempfile
import threading

from pair_peer import GUARD,check,image,read

HERE=Path(__file__).resolve().parent
PIN="8164d1dba2f179abd71b1915a989eace34db358f906ef95c64466dffe04b0d19"
NAME="neuron_temporal_credit"


class Kernel:
    def __init__(self,library):
        raw=(HERE/"forecast_hia_lock.json").read_bytes()
        check(sha256(raw).hexdigest()==PIN,"manifest")
        variants=json.loads(raw)["variants"]
        self.spec=variants["candidate"]
        check(all(self.spec[k]==variants["joint"][k] for k in
                  ("object","elf","text_bytes","text_sha256","symbols","core")),"same credit module")
        self.owned=[]
        self.f=image(library,self.spec,"f0",self.owned)
        self.f.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.f.restype=ct.c_uint64

    def invoke(self,source,size=80):
        check(0<=size<=2112 and len(source)<=544960,"bounds")
        def frame(data):
            body=GUARD+data+GUARD
            return ct.create_string_buffer(body,len(body))
        payload,reply,space=frame(source),frame(b"\xa5"*size),frame(b"")
        ptr=lambda b:ct.addressof(b)+len(GUARD)
        status=self.f(ptr(payload),len(source),ptr(reply),size,ptr(space),0)
        check(payload.raw==GUARD+source+GUARD and space.raw==2*GUARD,"preserve input")
        check(reply.raw.startswith(GUARD) and reply.raw.endswith(GUARD),"reply extent")
        return status,reply.raw[len(GUARD):-len(GUARD)]

    def close(self):
        for fd in self.owned:
            os.close(fd)
        self.owned.clear()


def conversation(channel,api):
    channel.settimeout(15)
    scenario=read(channel,1)[0]
    check(scenario in (1,2),"case")
    channel.sendall(bytes.fromhex(api.spec["elf"]))
    counts=Counter()
    trail=sha256()
    while True:
        first=channel.recv(1)
        if not first:
            break
        size=int.from_bytes(first+read(channel,7),"little")
        check(size in (216,144),"length")
        data=read(channel,size)
        v,kind,g=struct.unpack_from("<3Q",data)
        check((v,kind,g)==(1,1 if size==216 else 2,2),"layout")
        status,reply=api.invoke(data)
        packet=struct.pack("<Q",status)+reply
        trail.update(data)
        trail.update(packet)
        counts[kind]+=1
        channel.sendall(packet)
    expected={1:(3,4),2:(56,8)}
    check((counts[1],counts[2])==expected[scenario],"expected matched contributions and projections")
    return scenario,dict(step=counts[1],project=counts[2],digest=trail.hexdigest())


def serve(listener,api,done,output,errors):
    try:
        while len(output)<2 and not done.is_set():
            try:
                channel,_=listener.accept()
            except TimeoutError:
                continue
            with channel:
                scenario,result=conversation(channel,api)
                check(scenario not in output,"distinct case")
                output[scenario]=result
    except Exception as error:
        errors.append(error)


def main(crate,package,visible,store,library):
    import candidate_host
    api=Kernel(library)
    done=threading.Event()
    stats={}
    errors=[]
    key="HEPTA_TEST_FORECAST_PEER"
    with tempfile.TemporaryDirectory(prefix="hf-") as temp,socket.socket(socket.AF_UNIX) as server:
        path=str(Path(temp)/"credits")
        check(key not in os.environ,"preexisting test endpoint")
        server.bind(path)
        server.listen(2)
        server.settimeout(0.4)
        th=threading.Thread(target=serve,args=(server,api,done,stats,errors))
        th.start()
        os.environ[key]=path
        try:
            trial=candidate_host.main(crate,package,visible,store)
        finally:
            os.environ.pop(key)
            done.set()
            th.join(18)
            check(not th.is_alive(),"peer still active")
            api.close()
        if errors:
            raise errors[0]
        check(sorted(stats)==[1,2],"both native calls")
    return dict(code=sha256(Path(__file__).read_bytes()).hexdigest(),image=api.spec["elf"],
                manifest=PIN,credit=stats,baseline=trial)


if __name__=="__main__":
    print(json.dumps(main(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
