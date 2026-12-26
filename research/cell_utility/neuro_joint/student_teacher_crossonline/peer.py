"""Three simultaneous players, private reward bits, and direct peer IPC for the two public runs."""
from functools import lru_cache
from hashlib import sha256
import json
import socket
from struct import Struct
import sys
from time import process_time_ns,perf_counter_ns

import numpy as np

from . import gate as g

check=g.check
MODEL=Struct("<4B340i")
INPUT=Struct("<595sQB")
FRAME=Struct("<HBBHHH")
# Four separate algorithmic worlds sharing read-only features and common random numbers.
# A hit bit from one world never enters the update of another.
METHODS=("local","shared","local_restart","shared_restart","frozen","pooled","equal","attribute")
LIVE=(0,1,2,3)
PEER=(1,3)


def deserialize(data):
    parts=MODEL.unpack(data)
    check(all(k<8 for k in parts[:4]))
    frozen=parts[:4]
    coefficients=np.array(parts[4:],np.int64).reshape(4,85)
    check(abs(coefficients).max()<=8<<24)
    branches=[coefficients[0]]
    for n in range(1,8):
        branches.append(sum(coefficients[j+1] for j in range(3) if n>>j&1))
    arrays=np.array(branches,np.int64)

    @lru_cache(maxsize=4096)
    def answers(matrix):
        x=np.frombuffer(matrix,dtype="u1").astype(np.int64).reshape(7,85)
        category=int(x[0,16]>0)+2*int(x[0,3]>0)
        votes=tuple(map(int,(arrays@x.T).argmax(axis=1)))
        # The attribute rule uses only the three singleton rows of the same projection.
        points=x[:3,[20,40,45,60]]@np.array([8,4,2,1])
        keep=tuple(i for i in range(3) if points[i]==points.max())
        subset=keep if x[0,3] else keep[:1]
        fixed=((0,),(1,),(2,),(0,1),(0,2),(1,2),(0,1,2)).index(subset)
        return category,votes,(votes[frozen[category]],votes[0],votes[7],fixed)
    return answers


def propose(algorithms,visible,coin,granted):
    category,votes,passive=visible
    if not granted:
        return bytes([passive[0]]*4+list(passive)),None
    item=g.draw(category,votes,coin)
    moves,masks=zip(*(gate.predict(item) for gate in algorithms),strict=True)
    return bytes([votes[k] for k in moves]+list(passive)),(category,masks)


def sync(peers,here,test,order,index,encoded,stamp):
    body=FRAME.pack(test,order,here,index,*encoded)
    stamp.update(body)
    for channel in peers.values():
        check(channel.send(body)==FRAME.size)
    others=[]
    for src,channel in peers.items():
        message=channel.recv(FRAME.size+1)
        trial,kind,who,seq,u,v=FRAME.unpack(message)
        check((trial,kind,who,seq)==(test,order,src,index))
        others.append((g.inspect(u),g.inspect(v)))
    return others


def finish(gates,proposals,private,responses):
    if proposals is None:
        check(private==255 and not responses)
        return
    check(0<=private<16 and len(responses)==2)
    c,masks=proposals
    for i in LIVE:
        own=(c,masks[i],(private>>i)&1)
        extra=[] if i not in PEER else [row[PEER.index(i)] for row in responses]
        gates[i].adjust((own,*extra))


def run(count,here,others):
    source=sys.stdin.buffer
    sink=sys.stdout.buffer
    peers={j:socket.socket(fileno=fd) for j,fd in zip(
                [k for k in range(3) if k!=here],others,strict=True)}
    for channel in peers.values():
        channel.settimeout(120)
    answered=deserialize(source.read(MODEL.size))
    transcript=sha256()
    clocks=[0]*4
    start=process_time_ns()
    wall=perf_counter_ns()
    sent=0
    for t in range(count):
        for order in range(3):
            gates=[g.Gate(rate) for rate in g.RATES]
            for i in range(g.HORIZON):
                packet=source.read(INPUT.size)
                matrix,coin,active=INPUT.unpack(packet)
                check(active in (0,1))
                if i and i%g.EPOCH==0:
                    for k in (2,3):
                        gates[k].reset()
                ts=process_time_ns()
                visible=answered(matrix)
                clocks[0]+=process_time_ns()-ts
                ts=process_time_ns()
                selected,info=propose(gates,visible,coin,active)
                clocks[1]+=process_time_ns()-ts
                sink.write(selected)
                sink.flush()
                reply=source.read(1)
                check(len(reply)==1)
                private=reply[0]
                ts=process_time_ns()
                if info is not None:
                    cat,masks=info
                    encoded=[g.report(cat,masks[k],(private>>k)&1) for k in PEER]
                    received=sync(peers,here,t,order,i,encoded,transcript)
                    sent+=2*FRAME.size
                else:
                    received=[]
                clocks[2]+=process_time_ns()-ts
                ts=process_time_ns()
                finish(gates,info,private,received)
                clocks[3]+=process_time_ns()-ts
            transcript.update(json.dumps([gate.costs for gate in gates],separators=(",",":")).encode())
    check(not source.read(1))
    for channel in peers.values():
        channel.close()
    print(json.dumps(dict(digest=transcript.hexdigest(),sent=sent,stages=clocks,
                          cache=list(answered.cache_info()),total=[process_time_ns()-start,perf_counter_ns()-wall])),
          file=sys.stderr)


if __name__=="__main__":
    check(len(sys.argv)==5)
    run(int(sys.argv[1]),int(sys.argv[2]),list(map(int,sys.argv[3:])))
