"""Process one bounded frame in a clean interpreter. Recover the complete table or key 8748."""
from hashlib import sha256
from math import comb
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import runpy
import sys
import zlib


def clock():
    return perf_counter_ns(),process_time_ns()


def interval(start):
    wall,cpu=clock()
    return dict(wall=wall-start[0],cpu=cpu-start[1])


def check(condition):
    if not condition:
        raise ArithmeticError("projection frame failed")


def expand(body,maximum):
    stream=zlib.decompressobj()
    result=stream.decompress(body,maximum+1)
    check(len(result)<=maximum and stream.eof and not stream.unused_data and not stream.unconsumed_tail)
    return result


def decode(kind,frame,zipped,digest):
    bound={"PKM1":18816008,"PKS1":47816,"PXA1":7496,"PXT1":272,"PXL1":8}[kind]
    check(len(frame)<=bound and sha256(frame).hexdigest()==digest)
    body=expand(frame,bound) if zipped else frame
    check(body[:8]==kind.encode()+bytes([1,2,6,0]))
    check(kind=="PXT1" or len(body)==bound)
    return body


def query(env,body,path,digest):
    np=env["np"]
    corr,lib,ptr=env["prepare"](body,path,digest)
    try:
        key=8748
        index=47
        while index>0 and comb(50-index,3)<=key:
            index-=1
        head=np.empty((1,96),dtype=np.uint64)
        shift=np.empty((1,96),dtype=np.uint16)
        stats=np.zeros(2,dtype=np.uint64)
        check(lib.read_rows(ptr,1,np.array([key],dtype=np.uint16),head,shift,stats)==0 and stats[0]==766)
        row=np.ldexp(head.astype(np.longdouble),shift.astype(np.int32)-int(shift.max()))
        row/=row.max()
        row*=corr[index]
        return row/row.max()
    finally:
        lib.release(ptr)


def main():
    check(sys.flags.isolated)
    kind,mode,packed,digest,kernel,reference=sys.argv[1:]
    check(mode in ("table","point") and packed in ("0","1"))
    probe=runpy.run_path("peak_probe.py")
    worker=probe["receiver"]
    rss=probe["rss"]
    log=dict(initial=rss())
    start=clock()
    data=decode(kind,sys.stdin.buffer.read(18816009),bool(int(packed)),digest)
    log["decoded"]=interval(start)
    mark=clock()
    if kind[:2]=="PX":
        formula=runpy.run_path("formula.py")
        preload=Path("teachers.bin").read_bytes() if kind=="PXL1" else None
        data=formula["open_model"](data,preload)
    check(sha256(data).hexdigest()==reference)
    body=data[8:]
    del data
    log["parameters"]=interval(mark)
    mark=clock()
    if kind=="PKM1":
        values=worker["load"](body,19600*96)
        if mode=="point":
            values=values[8748:8749].copy()
    elif mode=="point":
        values=query(probe,body,Path("kernel.so").resolve(),kernel)
    else:
        values=worker["recover"](body,Path("kernel.so").resolve(),kernel)
    del body
    log["integrate"]=interval(mark)
    log["ready"]=interval(start)
    log["memory"]=rss()
    result=sha256(worker["encode"](values)).digest()
    log["checked"]=interval(start)
    log["verified_memory"]=rss()
    print(json.dumps(log,sort_keys=True),file=sys.stderr)
    sys.stdout.buffer.write(result)


if __name__=="__main__":
    main()
