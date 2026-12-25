"""One test-only process for signed acquisition, learning comparisons and CJ06.
The parent owns the table. This worker receives the visible features only.
"""
from collections import Counter
import ctypes as ct
import json
import os
from pathlib import Path
import socket
import struct
import sys
import threading

import agentd_hia
import pair_peer
from price_peer import HERE,MODES,issued
from seven_roles import check,pin,put
from stream_votes import load

PIN="57c57185b3f57bd2cdd6ce5edbd71772c4aa33eaf0257f052b721b729131823e"


class Joint(pair_peer.Kernels):
    def __init__(self,folder):
        raw=(folder/"manifest.json").read_bytes()
        check(pin(raw)==PIN,"candidate distribution")
        lock=json.loads(raw)
        names={key+".so" for key in lock["scalar"]["artifacts"]}|{"register_live.so","manifest.json"}
        check({p.name for p in folder.iterdir()}==names,"library inventory")
        self.fds=[]
        self.ops={}
        self.text=0
        for name,item in lock["scalar"]["artifacts"].items():
            # Verify the immutable mapped section, then check each other
            # symbol against its offset in that same section.
            primary=next(iter(item["symbols"]))
            fn=pair_peer.image(folder/(name+".so"),item,primary,self.fds)
            origin=ct.cast(fn,ct.c_void_p).value-item["symbols"][primary]
            library=ct.CDLL(f"/proc/self/fd/{self.fds[-1]}",mode=os.RTLD_LOCAL|os.RTLD_NOW)
            for symbol,offset in item["symbols"].items():
                entry=getattr(library,symbol)
                check(ct.cast(entry,ct.c_void_p).value==origin+offset,"export location")
                entry.argtypes=[ct.c_uint64]*lock["scalar"]["arguments_u64"][symbol]
                entry.restype=ct.c_uint64
                self.ops[symbol]=entry
            self.text+=item["text_bytes"]
        spec=lock["buffer"]["entry"]
        self.register=pair_peer.image(folder/"register_live.so",spec,"f0",self.fds)
        self.register.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.temporal=self.ops["temporal_q24"]
        self.text+=spec["text_bytes"]
        check((len(set(self.fds)),len(self.ops),self.text)==(21,24,57894),"complete package")
        self.crosschecks=0

    def step(self,body):
        result=super().step(body)
        old,drive,t,d=struct.unpack("<qqQQ",body)
        check(t==d and d>0,"equal clock test")
        h=pair_peer.H
        # Independently check a forced write for the same drive. The actual
        # decision continues to use the original temporal kernel.
        check(self.ops["event_write"](drive+h,old+h,0)==int(drive!=old),"shadow gate")
        both=self.ops["event_step"](drive+h,old+h,old+h,old+h,1,2*h+1)
        expected=struct.unpack("<q",result)[0]
        check(both==((1<<58)|((old+h)<<29)|(expected+h)),"shadow time step")
        self.crosschecks+=1
        return result


def comparisons(server,ops,stop):
    result=Counter()
    server.settimeout(0.20)
    while not stop.is_set():
        try:
            client,_=server.accept()
        except TimeoutError:
            continue
        with client:
            client.settimeout(5)
            frame=struct.Struct("<Bqq")
            stage,x,y=frame.unpack(pair_peer.read(client,frame.size))
            check(client.recv(1)==b"","score frame length")
            vote=agentd_hia.decide(ops,stage,x,y)
            client.sendall(bytes([stage,vote]))
            key=("","predict","evaluate","recover")[stage]
            result[key]+=1
            result[key+"_accept"]+=vote
            result[key+"_ties"]+=int(x==y)
    check(all(result[key]>0 for key in ("predict","evaluate","recover")),"three score stages")
    return dict(result)


def run(library,folder,visible,output):
    api=Joint(library)
    stop=threading.Event()
    rows=[]
    results={}
    errors=[]
    def serve(name,fn,*args):
        try:
            results[name]=fn(*args)
        except Exception as exc:
            errors.append(exc)
    def listen(key):
        sock=socket.socket(socket.AF_UNIX)
        sock.bind(str(folder/key))
        sock.listen(8)
        sock.settimeout(200)
        return sock
    with listen("scores") as scores,listen("pair") as pair,listen("finish") as done:
        tasks=[("scores",comparisons,scores,api.ops,stop),
               ("pair",pair_peer.serve,pair,api,rows)]
        tasks.extend((mode,issued,mode,folder,visible,api.ops,True) for mode in MODES)
        threads=[threading.Thread(target=serve,args=task,daemon=True) for task in tasks]
        for t in threads:
            t.start()
        with done.accept()[0] as client:
            client.settimeout(5)
            check(pair_peer.read(client,1)==b"D","complete")
        stop.set()
        for t in threads:
            t.join(timeout=3)
        if errors:
            raise errors[0]
        check(len(results)==5 and api.crosschecks==2 and len(rows)==4,"all hosts")
        put(output,dict(package=PIN,text=api.text,loaded=len(api.fds),scores=results["scores"],
                        pair=rows,shadow_checks=api.crosschecks,modes={k:results[k] for k in MODES}))
    api.close()


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
