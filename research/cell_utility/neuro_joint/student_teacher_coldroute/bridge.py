"""Two local processes. The receiver sees no archive, topic ordering, scores or future outcomes."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from struct import pack,unpack
import json
import subprocess
import sys

from .routes import CASES,PERMITS,HERE,SIZES,valid
from .leaf import Selector,Leaf

BUS=("reads","packet_bytes","binding_ids","updates","state_writes","persistent",
     "selector","ready","requests","current_keys","answers","family_ends","harness")
TAGS=tuple((name,arm) for name in CASES for arm in PERMITS if arm!="silent")
METRICS="<HIII"


def read_exact(handle,size):
    content=handle.read(size)
    valid(len(content)==size)
    return content


def receive():
    registry=json.loads((HERE/"choices.json").read_bytes())["routes"]
    incoming=sys.stdin.buffer
    outgoing=sys.stdout.buffer
    while True:
        op=read_exact(incoming,1)[0]
        if op==255:
            return
        name,arm=TAGS[op]
        mode,threshold=CASES[name][5:7]
        allow=not arm.startswith("basic_")
        gate=Selector(registry[name][arm],mode,threshold,consent=True,bind=allow)
        current=None
        while True:
            if not gate.ready:
                choice=gate.observe(read_exact(incoming,1))
                if choice is not None:
                    current=Leaf(gate.choice,consent=True,bind=allow)
                    token=unpack("<H",choice)[0]|int(current.index)<<15
                    outgoing.write(pack("<H",token))
                    outgoing.flush()
            size=read_exact(incoming,1)[0]
            if size==255:
                valid(current is not None)
                outgoing.write(pack(METRICS,gate.choice,*current.footprint()))
                outgoing.flush()
                break
            if gate.ready:
                current.accept(bytes([size])+read_exact(incoming,size*5))
            else:
                valid(size==0)
            result=bytearray()
            while True:
                key=read_exact(incoming,2)
                if key==b"\xff\xff":
                    break
                if gate.ready:
                    result.extend(current.proposal(key))
                else:
                    gate.cold_query()
                    result.append(0)
            outgoing.write(result)
            outgoing.flush()
            if gate.ready:
                current.finish(read_exact(incoming,len(result)*2) if current.index else b"")


@contextmanager
def receiver():
    # One fresh learner per run. The process survives only to reduce repeated imports.
    with subprocess.Popen([sys.executable,"-B","-m",__package__+".bridge"],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE) as process:
        try:
            yield process
            process.stdin.write(b"\xff")
            process.stdin.flush()
            valid(process.wait(timeout=30)==0)
        finally:
            if process.poll() is None:
                process.terminate()


def prepare(groups):
    # Build sender-side history. Only the requested rows of older families go on the wire.
    banks=[[],[],[]]
    stream=[]
    for family in groups:
        active=min(map(len,banks))>=24
        cells=[]
        if active:
            for old in banks:
                menu=[b""]
                for k in range(1,13):
                    menu.append(b"".join(old[len(old)*(2*j+1)//(2*k)] for j in range(k)))
                cells.append(menu)
        keys,bindings=bytearray(),bytearray()
        for h,t,_,yes in family:
            bank=banks[t]
            valid(len(bank)<16384 and h<1440 and yes in (0,1))
            sid=t*16384+len(bank)
            bank.append(pack("<HBH",sid,yes,h))
            bindings.extend(pack("<H",sid))
            keys.extend(pack("<H",h))
        stream.append((cells,bytes(keys),bytes(bindings)))
    return stream


def operate(process,stream,case,arm):
    valid(arm!="silent")
    process.stdin.write(bytes([TAGS.index((case,arm))]))
    digest=sha256()
    estimates=[0]*len(BUS)
    estimates[6]=7 if arm not in ("left","right") and not arm.startswith("fixed_") else 2
    estimates[12]=1+14
    selected=None
    forecasts=bytearray()
    def send(body):
        digest.update(body)
        process.stdin.write(body)
    def reply(n):
        process.stdin.flush()
        answer=read_exact(process.stdout,n)
        digest.update(answer)
        return answer
    for choices,keys,bindings in stream:
        if selected is None:
            send(bytes([int(bool(choices))]))
            estimates[7]+=1
            if choices:
                requested=unpack("<H",reply(2))[0]
                selected=SIZES[requested&32767]
                needs=requested>>15
                estimates[8]+=2
        if selected is None:
            packet=b"\0"
        else:
            packet=bytes([sum(selected)])+b"".join(
                choices[j][k] for j,k in enumerate(selected))
        estimates[0]+=packet[0]
        estimates[1]+=len(packet)
        send(packet)
        send(keys)
        send(b"\xff\xff")
        estimates[9]+=len(keys)
        estimates[11]+=2
        actions=reply(len(keys)//2)
        forecasts.extend(actions)
        estimates[10]+=len(actions)
        if selected is not None and needs:
            send(bindings)
            estimates[2]+=len(bindings)
    valid(selected is not None)
    send(b"\xff")
    estimates[1]+=1
    process.stdin.flush()
    code,*tail=unpack(METRICS,read_exact(process.stdout,14))
    valid(SIZES[code//12]==selected and needs==int(code%12>=4))
    estimates[3:6]=tail
    return code,bytes(forecasts),estimates,digest.hexdigest()


if __name__=="__main__":
    receive()
