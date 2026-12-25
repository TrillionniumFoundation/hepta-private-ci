"""Opt-in ordinary terminal dispatch of private test inputs. No labels or paid columns for C."""
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading

from agentd_hia import check, execute, mapped
from seven_roles import freeze, encode, names, pin, put, roles


def receive(sock,size):
    data=bytearray()
    while len(data)<size:
        part=sock.recv(size-len(data))
        check(part,"short order frame")
        data.extend(part)
    return bytes(data)


def exchange(conn,i,make):
    check(receive(conn,2)==bytes([1,i]),"out of order")
    row=make(i%42)
    request=int(row[3]>0)
    conn.sendall(bytes([i,request]))
    check(receive(conn,3)==bytes([2,i,request]) and not conn.recv(1),"unconfirmed")
    conn.sendall(bytes([i,request]))
    return row


def run(crate,folder,inputs,result):
    owned=[]
    old=os.environ.get("HEPTA_TEST_HIA_ORDER_SOCKET")
    try:
        ops=mapped(folder,owned)
        lock,counts,steps=freeze(inputs/"visible.json",ops)
        check(encode(lock)==(inputs/"seven_live_lock.json").read_bytes(),"same input and frozen policy")
        attempts=[]
        errors=[]
        stop=threading.Event()
        with tempfile.TemporaryDirectory(prefix="orders-") as tmp,socket.socket(socket.AF_UNIX) as server:
            path=str(Path(tmp).resolve()/"orders")
            server.bind(path)
            server.listen(4)
            server.settimeout(0.25)
            def serve():
                while not stop.is_set():
                    try:
                        sock,_=server.accept()
                    except TimeoutError:
                        continue
                    try:
                        with sock:
                            sock.settimeout(15)
                            i=len(attempts)
                            check(i<84,"unexpected order")
                            attempts.append(exchange(sock,i,steps[names[i//42]]))
                    except Exception as error:
                        errors.append(type(error).__name__)
                        return
            os.environ["HEPTA_TEST_HIA_ORDER_SOCKET"]=path
            worker=threading.Thread(target=serve)
            worker.start()
            try:
                report=execute(crate,ops,owned)
            finally:
                stop.set()
                worker.join()
                print("acknowledged",len(attempts),"errors",errors,file=sys.stderr)
        check(not errors and len(attempts)==84,"all orders must be acknowledged")
        check(set(counts)==set(roles) and counts["read_gate"]==84,"actual entry coverage")
        ack={name:attempts[i*42:(i+1)*42] for i,name in enumerate(names)}
        put(result,ack)
        report["acquisition"]=dict(counts=counts,acknowledged=len(attempts),lock=pin(encode(lock)),
                                   orders=pin(encode(ack)),script=pin(Path(__file__).read_bytes()),
                                   paid_bytes={k:sum(v[3] for v in vs) for k,vs in ack.items()})
        return report
    finally:
        if old is None:
            os.environ.pop("HEPTA_TEST_HIA_ORDER_SOCKET",None)
        else:
            os.environ["HEPTA_TEST_HIA_ORDER_SOCKET"]=old
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
