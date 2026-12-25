"""HIA order and stopping logic. The numeric side reads no paid file or C target."""
import ctypes
import fcntl
import json
import os
from pathlib import Path
import platform
import socket
import sys
import threading
import time

from batch_price import Charge,schedule
from rank_boxes import Guard
from seven_roles import check,encode,freeze,names,pin,put
from stream_votes import ask,load

PIN="08e5bbd5617c650101f23c72e6500dba10f3ac985077acceb446945b7b134434"
MODES=("full","fixed","dynamic")
HERE=Path(__file__).resolve().parent


def libraries(folder,fds):
    raw=(folder/"manifest.json").read_bytes()
    check(pin(raw)==PIN,"full bundle required")
    lock=json.loads(raw)
    functions={}
    size=0
    for key,item in lock["artifacts"].items():
        payload=(folder/(key+".so")).read_bytes()
        check(pin(payload)==item["elf"],"published module")
        fd=os.memfd_create("numeric-stream",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
        fds.append(fd)
        check(os.write(fd,payload)==len(payload),"copy")
        fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        check(fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034))==15,"sealed")
        check(os.pread(fd,len(payload),0)==payload,"bytes")
        lib=ctypes.CDLL(f"/proc/self/fd/{fd}",mode=os.RTLD_LOCAL|os.RTLD_NOW)
        bases=set()
        for func,off in item["symbols"].items():
            fn=getattr(lib,func)
            fn.argtypes=[ctypes.c_uint64]*lock["arguments_u64"][func]
            fn.restype=ctypes.c_uint64
            bases.add(ctypes.cast(fn,ctypes.c_void_p).value-off)
            functions[func]=fn
        check(len(bases)==1,"coherent code")
        code=ctypes.string_at(bases.pop(),item["text_bytes"])
        check(pin(code)==item["text_sha256"],"loaded code")
        size+=len(code)
    check(sorted(functions)==sorted(lock["arguments_u64"]),"every export")
    return functions,size


class Meter:
    def __init__(self,conn):
        self.conn=conn
        self.sent=self.recv=0

    def send(self,values):
        self.conn.sendall(bytes(values))
        self.sent+=len(values)

    def take(self,count):
        buf=bytearray()
        while len(buf)<count:
            data=self.conn.recv(count-len(buf))
            check(data,"partial frame")
            buf.extend(data)
        self.recv+=len(buf)
        return bytes(buf)


class Ranked(Guard):
    def __init__(self,ops):
        self.calls=0
        self.fn=ops["rank_guard"]


class Price(Charge):
    def __init__(self,ops):
        self.calls=0
        self.fn=ops["batch_cost"]


def issued(mode,folder,visible,ops,compact):
    public=load(visible)
    selection,counts,tickets=freeze(visible,ops)
    # Compare the prior fit metadata only. The actual package ID is PIN.
    same=load(HERE/"seven_live_lock.json")
    check(selection==same,"predecessor selection")
    charge=Price(ops)
    guard=Ranked(ops)
    policy={}
    for name,record in load(HERE/"batch_price_lock.json")["choices"].items():
        lengths=[i for i,n in enumerate(record["counts"]) for _ in range(n)]
        tables=schedule(record["width"],lengths,4,charge)
        check(tables==record["rules"]["4"],"recomputed schedule")
        policy[name]=tables[mode]
    reports=[]
    decisions={name:[] for name in names}
    outputs={name:[] for name in names}
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(folder/mode))
        server.listen(4)
        server.settimeout(105)
        for i in range(84):
            name=names[i//42]
            src=public[name]
            j=i%42
            sock,_=server.accept()
            with sock:
                sock.settimeout(12)
                wire=Meter(sock)
                check(wire.take(2)==bytes([1,i]),"index")
                start=time.monotonic_ns()
                row=tickets[name](j)
                decisions[name].append(row)
                amount=row[3]
                buy=int(amount>0)
                wire.send([i,buy])
                check(wire.take(3)==bytes([2,i,buy]),"missing signed host acknowledgment")
                approved=time.monotonic_ns()
                x=list(src["c"][j])
                rounds=used=0
                if not buy:
                    answer=row[2]
                else:
                    answer=ask(src["bank"],x,guard)
                    for end in policy[name]:
                        if answer is not None:
                            break
                        check(used<end<=amount,"entitlement")
                        if compact:
                            if rounds:
                                wire.send([3])
                            x.extend(wire.take(end-used))
                        else:
                            wire.send([3,i,end])
                            part=wire.take(3+end-used)
                            check(part[:3]==bytes([5,i,end]),"column interval")
                            x.extend(part[3:])
                        used=end
                        rounds+=1
                        answer=ask(src["bank"],x,guard)
                    check(answer is not None and used>0,"completion")
                wire.send([4,i,answer])
                check(wire.take(3)==bytes([6,i,answer]),"final receipt")
                elapsed=time.monotonic_ns()
                check(not sock.recv(1),"trailing data")
                outputs[name].append(answer)
                overhead=(rounds-buy) if compact else 6*rounds
                check(wire.sent+wire.recv==13+overhead+used,"all bytes counted")
                reports.append([buy,rounds,used,wire.sent,wire.recv,elapsed-start,elapsed-approved])
    counts.update(rank_guard=guard.calls,batch_cost=charge.calls)
    return dict(calls=dict(counts),orders=pin(encode(decisions)),predictions=pin(encode(outputs)),rows=reports)


def main(library,folder,visible,output,*,compact=False):
    check(platform.system()=="Linux" and platform.machine()=="x86_64","target")
    fds=[]
    try:
        ops,n=libraries(library,fds)
        outcomes={}
        def run(mode):
            outcomes[mode]=issued(mode,folder,visible,ops,compact)
        threads=[threading.Thread(target=run,args=(k,)) for k in MODES]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        check(sorted(outcomes)==sorted(MODES),"missing strategy")
        put(output,dict(modes=outcomes,package=PIN,libraries=len(fds),exports=len(ops),text_bytes=n,
                        source=pin(Path(__file__).read_bytes())))
    finally:
        for fd in fds:
            os.close(fd)


if __name__=="__main__":
    args=sys.argv[1:]
    compact=args[-1]=="--compact"
    if compact:
        args.pop()
    main(*map(Path,args),compact=compact)
