"""Replay the frozen external panel in bounded CJ06 owner batches on Linux."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import zlib

from forecast_hia_peer import read
from outside_fit import Modules,H,Q,SPECS,check,dump,train,trunc,dot,inputs
from outside_hia import packets,words,finish_packet,step_packet

SOURCE="5d96c415e690046e054d2a766e55629f01f8dcaa12012a84320fd79f2f48f5ba"
CASES="rolling_series_preserves_signed_history_and_rechecks_after_reopen"
DOMAIN=b"hepta.cj06.forecast.readout.q24.v1\0"


def unpack(path):
    data=path.read_bytes()
    check(sha256(data).hexdigest()==SOURCE,"panel")
    buf=memoryview(zlib.decompress(data))
    out=[]
    for g,(n,length,horizon) in SPECS.items():
        for seq in range(1,n+1):
            hist=struct.unpack_from("<80q",buf,0)
            k,b,u=struct.unpack_from("<HBB",buf,640)
            sse=int.from_bytes(buf[644:660],"little")
            protocol=bytes(buf[660:692])
            labels=struct.unpack_from("<"+"q"*horizon,buf,692)
            out.append((g[0]+str(seq),length,hist,labels,k,b,u,sse,protocol))
            buf=buf[692+8*horizon:]
    check(len(out)==773 and len(buf)==0,"panel size")
    return out


def clip(x):
    return max(-H,min(H,x))


class Reference:
    @staticmethod
    def state(m,z):
        return trunc(m+z,2)

    @staticmethod
    def proposal(rows):
        prior=(0,0)
        for j,((x,phi),(following,_)) in enumerate(zip(rows,rows[1:])):
            _,_,prior=step_packet(j,phi,trunc(following-x,16),prior)
        return finish_packet(len(rows)-1,prior)[2],None


def play(sock,api,index,case):
    key,season,history,labels,k,base,use,sse,protocol=case
    count=Counter()
    digest=sha256()

    def recv(tag):
        check(read(sock,1)==tag,"phase "+tag.decode())
        digest.update(tag)
    def exchange(tag,n,call):
        recv(tag)
        v=read(sock,n)
        result=call(v)
        sock.sendall(result)
        count[tag.decode()]+=1
        digest.update(v+result)

    fit,observations=train(Reference(),history)
    for t,(m,_) in enumerate(observations):
        recv(b"N")
        sock.sendall(struct.pack("<i",m))
        count["N"]+=1
        for _ in range(5 if t==0 else 4):
            exchange(b"M",136,lambda x:api.joint.transition(x[:68],x[68:]))
        for _ in range(2):
            exchange(b"T",32,api.joint.step)

    recv(b"C")
    spec=json.loads((Path(__file__).parent/"outside_kernel.json").read_bytes())["artifacts"]["outside_readout"]
    sock.sendall(bytes.fromhex(api.numeric.spec["elf"]+spec["elf"]))
    transcript=sha256()
    for req,answer in packets(observations):
        size=int.from_bytes(read(sock,8),"little")
        check(size==len(req) and read(sock,size)==req,"witnessed training request")
        status,payload=api.numeric.invoke(req)
        check(status==80 and payload==answer,"native credit")
        count["step" if size==216 else "project"]+=1
        envelope=words([status])+payload
        transcript.update(req+envelope)
        sock.sendall(envelope)
    check(transcript.digest()==protocol,"credit stream")

    def readout(features,rate):
        recv(b"D")
        operand=read(sock,40)
        args=struct.unpack("<5Q",operand)
        expected=tuple(x+Q for x in (*features,*fit["d"]))
        check(args[:4]==expected and args[4]<=4096 and (rate is None or rate==args[4]),"readout inputs")
        actual=api.read(features,fit["d"],args[4])
        encoded=struct.pack("<Q",actual+32*Q)
        digest.update(operand+encoded)
        sock.sendall(encoded)
        return args[4],actual

    searched={}
    pairs=[(phi,y-m) for (m,phi),(y,_) in zip(observations,observations[1:])]
    while sock.recv(1,socket.MSG_PEEK)==b"D":
        rate=None
        value=0
        for phi,target in pairs:
            rate,estimate=readout(phi,rate)
            count["fit"]+=1
            value+=(estimate-target)**2
        check(rate not in searched and len(searched)<4097,"one probe per rate")
        searched[rate]=value
    recv(b"F")
    rate,work=struct.unpack("<2H",read(sock,4))
    before=int.from_bytes(read(sock,16),"little")
    after=int.from_bytes(read(sock,16),"little")
    credit,model=read(sock,32),read(sock,32)
    check(work==len(searched) and rate==k and min((val,u) for u,val in searched.items())==(after,k),"exact integer fit")
    check(before==sum(y*y for _,y in pairs) and before>=after,"initial risk")
    binding=DOMAIN+credit+b"".join(words([*phi,y]) for phi,y in pairs)+words(fit["d"])+struct.pack("<H",rate)
    check(sha256(binding).digest()==model,"full residual binding")
    sock.sendall(struct.pack("<q",history[47]))
    past=list(history[:48])
    old=fit["trace"]
    a,b,c=fit["ridge"]
    chosen=None
    budget=[0]*5
    held=0
    for is_test,portion in ((False,history[48:]),(True,labels)):
        for i in range(len(portion)):
            recv(b"V")
            current=past[-1]
            m=clip(current)
            phi=inputs(m,old)
            offers=[0,trunc(m+old,2)-current,trunc(dot(phi,(a,b)),c),
                    past[-season]-current if len(past)>=season else 0]
            sock.sendall(words(offers[1:]))
            if not is_test or chosen==4:
                _,pred=readout(phi,k)
                count["use" if is_test else "select"]+=1
            else:
                pred=offers[chosen]
            recv(b"P")
            submitted=read(sock,8)
            check(struct.unpack("<q",submitted)[0]==pred,"prediction before reveal")
            digest.update(submitted)
            target=portion[i]
            sock.sendall(words([target]))
            if is_test:
                held+=(current+pred-target)**2
            else:
                for j,proposal in enumerate([*offers,pred]):
                    budget[j]+=(current+proposal-target)**2
            def trace(data):
                check(data==words([old,m,10,10]),"subsequent state")
                return api.joint.step(data)
            exchange(b"T",32,trace)
            old=trunc(old+m,2)
            past.append(target)
            count["C" if is_test else "B"]+=1
        if not is_test:
            recv(b"S")
            winner,chosen=read(sock,2)
            costs=[int.from_bytes(read(sock,16),"little") for _ in range(5)]
            check(costs==budget and base==winner==budget.index(min(budget[:4])),"all incumbent scores")
            better=budget[4]<budget[base] and budget[4]*20<=budget[base]*19
            check(bool(use)==better and chosen==(4 if better else base),"choice")
    recv(b"E")
    check(int.from_bytes(read(sock,16),"little")==held==sse,"held-out sum")
    sock.sendall(b"Y")
    check(not sock.recv(1),"end")
    return dict(i=index,key=key,update=bool(use),k=k,probed=work,digest=digest.hexdigest(),
                train=credit.hex(),model=model.hex(),calls=dict(count))


def batch(api,crate,cases,start,length):
    items=[]
    errors=[]
    done=threading.Event()
    def listen(server):
        try:
            while len(items)<length and not done.is_set():
                try:
                    sock,_=server.accept()
                except TimeoutError:
                    continue
                with sock:
                    sock.settimeout(25)
                    local=read(sock,1)[0]
                    check(local==len(items),"series order")
                    items.append(play(sock,api,start+local,cases[start+local]))
        except Exception as err:
            errors.append(err)
    with tempfile.TemporaryDirectory(prefix="q-") as d,socket.socket(socket.AF_UNIX) as server:
        path=str(Path(d)/"reads")
        server.bind(path)
        server.listen(1)
        server.settimeout(.2)
        th=threading.Thread(target=listen,args=(server,))
        th.start()
        env=dict(os.environ,HEPTA_TEST_OUTSIDE_SERIES=path,HEPTA_TEST_PAIR_EDIT="live",
                 HEPTA_TEST_READOUT_PANEL=f"{start},{length}")
        try:
            run=subprocess.run(["just","test","-p","codex-hepta-neuron","--locked","--lib",CASES],
                               cwd=crate,env=env,stdout=sys.stderr,stderr=sys.stderr)
        finally:
            done.set()
            th.join(28)
        check(not th.is_alive(),"thread termination")
        if errors:
            raise errors[0]
        check(run.returncode==0 and len(items)==length,"complete batch")
    return items


def main(crate,package,credit,extension,feed,out,first,count,size):
    rows=unpack(feed)
    check(0<=first<773 and count>=1 and count+first<=773 and 1<=size<=24,"range")
    api=Modules(package,credit,extension)
    out.mkdir()
    try:
        for start in range(first,first+count,size):
            length=min(size,first+count-start)
            items=batch(api,crate,rows,start,length)
            data=dump(items)
            path=out/f"{start:04}.json"
            with path.open("xb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            print("completed",start,length,sha256(data).hexdigest(),flush=True)
    finally:
        api.close()


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:7]),*(int(x) for x in sys.argv[7:]))
