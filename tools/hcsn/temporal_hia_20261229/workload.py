"""Derive complete expected bytes independently from the arbitrary precision mean."""
import json
from .native import NAME,H,F,T,U,sha,pack,outcome


def cases():
    for x in [-H*F,-1,0,1,H*F]:
        for d in [-H,0,H]:
            for tau,dt in [(1,1),(1,U),(T,1),(T,U-T+1),(T,U)]:
                yield pack(x,d,tau,dt),24,0,outcome(x,d,tau,dt)
    for args in [(1,1,1,1),(-1,-1,1,1),(-H*F+1,-H,T,U-1),(H*F-1,H,T,U-1)]:
        yield pack(*args),24,0,outcome(*args)
    p=pack(0,0,1,1)
    for n in (0,1,7,16,24,39):
        yield p[:n],24,1,b"\xa5"*24
    for n in (0,8,20,23,25,40):
        yield p,n,1,b"\xa5"*n
    for i,row in [(2,(-H*F-1,-H,T,U)),(2,(H*F+1,H,T,1)),(2,(-(1<<127),0,1,1)),
                  (2,((1<<127)-1,0,1,U)),(3,(0,-H-1,1,1)),(3,(0,H+1,1,1)),
                  (3,(0,-(1<<63),1,1)),(3,(0,(1<<63)-1,1,1)),(4,(0,0,0,U)),
                  (4,(0,0,T+1,1)),(4,(0,0,U,0)),(5,(0,0,1,0)),(2,(H*F+1,H+1,T+1,0))]:
        yield pack(*row),24,i,b"\xa5"*24


def make():
    items=[]
    for p,n,s,b in cases():
        buffers=[dict(argument=i,kind=k,byte_length=len(y),sha256=sha(y)) for i,(k,y) in
                 enumerate([("readbuf",p),("mutbuf",b)])]
        items.append(dict(function=NAME,arguments=[dict(bytes_hex=p.hex()),dict(byte_length=n,fill_byte=165)],
                     expected=dict(status="returned",values=[s],buffers=buffers)))
    return dict(schema="hepta.hia.agent.workload.v2",
                foreign_buffer_exports=[dict(function=NAME,max_buffer_bytes=40)],cases=items,
                warmup_iterations=0,repetitions=1)


if __name__=="__main__":
    print(json.dumps(make(),sort_keys=True,separators=(",",":")))
