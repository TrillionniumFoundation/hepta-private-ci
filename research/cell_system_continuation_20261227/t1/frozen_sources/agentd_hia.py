"""Opt-in, numeric-only HIA sidecar around the Agentd integration tests (Linux)."""
from collections import Counter
import ctypes
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import socket
import struct
import subprocess
import sys
import tempfile
import threading

PIN="c79bcc35c1e3ac912f3f981e76ef4fe3b33e11dfc619d5358e08e0e0ae01d641"
ONE=1<<32


def check(condition,reason):
    if not condition:
        raise ValueError(reason)


def mapped(folder,owned):
    manifest=(folder/"manifest.json").read_bytes()
    check(sha256(manifest).hexdigest()==PIN,"fixed package required")
    lock=json.loads(manifest)
    funcs={}
    for name,record in lock["artifacts"].items():
        data=(folder/(name+".so")).read_bytes()
        check(sha256(data).hexdigest()==record["elf"],"fixed library required")
        fd=os.memfd_create("hepta-numeric-test",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
        owned.append(fd)
        check(os.write(fd,data)==len(data),"write")
        fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        check(fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034))==15,"seals")
        check(os.pread(fd,len(data),0)==data,"readback")
        lib=ctypes.CDLL(f"/proc/self/fd/{fd}",mode=os.RTLD_NOW|os.RTLD_LOCAL)
        bases=set()
        for func,offset in record["symbols"].items():
            call=getattr(lib,func)
            call.argtypes=[ctypes.c_uint64]*lock["arguments_u64"][func]
            call.restype=ctypes.c_uint64
            bases.add(ctypes.cast(call,ctypes.c_void_p).value-offset)
            funcs[func]=call
        check(len(bases)==1,"addresses")
        actual=ctypes.string_at(bases.pop(),record["text_bytes"])
        check(sha256(actual).hexdigest()==record["text_sha256"],"code")
    check(sorted(funcs)==sorted(lock["arguments_u64"]),"ABI coverage")
    return funcs


def decide(ops,stage,old,new):
    check(stage in (1,2,3) and 0<=old<=ONE and 0<=new<=ONE,"test domain")
    if stage==2:
        check(old in (0,ONE) and new in (0,ONE),"exact-match outcomes")
        result=ops["verify"](0,old//ONE,1,new//ONE)
    else:
        result=ops["lineage_pick"](ONE-old,0,ONE-new,0,0)
    check(result in (0,1) and result==int(new>old),"strict preference")
    return result


def execute(crate,ops,owned):
    totals=Counter()
    errors=[]
    stop=threading.Event()
    with tempfile.TemporaryDirectory(prefix="h7-") as tmp, socket.socket(socket.AF_UNIX) as server:
        path=str(Path(tmp).resolve()/"gate")
        server.bind(path)
        server.listen(8)
        server.settimeout(0.25)
        def serve():
            while not stop.is_set():
                try:
                    conn,_=server.accept()
                except TimeoutError:
                    continue
                try:
                    with conn:
                        conn.settimeout(2.)
                        frame=bytearray()
                        while len(frame)<18:
                            block=conn.recv(18-len(frame))
                            if not block:
                                break
                            frame.extend(block)
                        stage,x,y=struct.unpack("<Bqq",frame)
                        result=decide(ops,stage,x,y)
                        conn.sendall(bytes([stage,result]))
                        label=("","predict","evaluate","recover")[stage]
                        totals[label]+=1
                        totals[label+("_accept" if result else "_retain")]+=1
                        totals[label+"_ties"]+=int(x==y)
                except Exception as error:
                    errors.append(type(error).__name__)
        worker=threading.Thread(target=serve)
        worker.start()
        try:
            env=dict(os.environ,HEPTA_TEST_HIA_SCORE_SOCKET=path)
            subprocess.run(["just","test","-p","codex-hepta-agentd","--locked"],cwd=crate,env=env,
                           stdout=sys.stderr,stderr=sys.stderr,check=True)
        finally:
            stop.set()
            worker.join()
    check(not errors,"invalid exchanges")
    check(totals["evaluate"]==10 and totals["evaluate_accept"]==5 and totals["evaluate_ties"]==3,
          "two held-out pairs per fixture")
    check(totals["recover"]==5 and totals["recover_accept"]==4,"missing recovered model")
    check(totals["predict"]==18 and totals["predict_accept"]==15,"candidate and parent projections")
    return dict(calls=totals,package=PIN,loaded=len(owned),available=len(ops),
                used=["verify","lineage_pick"],authority=False,fixture=True,
                code=sha256(Path(__file__).read_bytes()).hexdigest())


def main(crate,folder):
    check(platform.system()=="Linux" and platform.machine()=="x86_64","Linux x86-64")
    owned=[]
    try:
        return execute(crate,mapped(folder,owned),owned)
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
