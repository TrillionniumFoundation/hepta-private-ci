"""Five-byte history buckets. This program only consumes a local byte stream."""
from collections import Counter
from struct import Struct
import sys
from time import perf_counter_ns,process_time_ns

LESSON = Struct(">HB")
SPAN = Struct(">H")
HISTORY = Struct(">H3B")
TIMES = Struct(">QQ")
SIZE = LESSON.size*8
N = 14*3


def require(flag):
    if not flag:
        raise ValueError("invalid device row or frame")


def unpack(raw,total):
    require(91<=len(raw)<=91+5*total and len(raw)==91+raw[90]*5)
    values = {}
    coarse = [0]*90
    last = -1
    for k,a,b,c in HISTORY.iter_unpack(raw[91:]):
        require(last<k<30*48 and a+b+c>0)
        last = k
        values[k] = [a,b,c]
        for j,n in enumerate(values[k]):
            coarse[3*(k//48)+j] += n
    require(sum(coarse)==total and bytes(coarse)==raw[:90])
    return tuple(coarse),values


def counts(data):
    require(len(data)==SIZE)
    full = Counter()
    coarse = bytearray(90)
    for k,y in LESSON.iter_unpack(data):
        require(k<30*48 and y<3)
        full[k,y] += 1
        coarse[3*(k//48)+y] += 1
    keys = sorted({k for k,y in full})
    body = bytes(coarse)+bytes([len(keys)])
    return body+b"".join(HISTORY.pack(k,full[k,0],full[k,1],full[k,2]) for k in keys)


def read(stream,n):
    raw = stream.read(n)
    require(len(raw)==n)
    return raw


def serve(inp,out):
    count, = SPAN.unpack(read(inp,SPAN.size))
    require(count==N*SIZE)
    data = read(inp,count)
    out.write(b"\x01")
    out.flush()
    started,clock = process_time_ns(),perf_counter_ns()
    while True:
        addr = read(inp,1)[0]
        if addr==255:
            out.write(TIMES.pack(process_time_ns()-started,perf_counter_ns()-clock))
            out.flush()
            return
        require(addr<N)
        body = counts(data[addr*SIZE:(addr+1)*SIZE])
        out.write(bytes([len(body)])+body)
        out.flush()


if __name__=="__main__":
    serve(sys.stdin.buffer,sys.stdout.buffer)
