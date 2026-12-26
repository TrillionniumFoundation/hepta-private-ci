"""Standalone worker. Inputs are one compressed frame and an optional native probability kernel."""
import ctypes
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import resource
import sys
from time import perf_counter_ns,process_time_ns
import zlib

import numpy as np

SIZE,COUNT,CELLS=1<<48,96,19600
F=np.longdouble


def check(value):
    if not value:
        raise ArithmeticError("invalid four-letter packet")


def load(body,n):
    check(len(body)==n*10 and np.finfo(F).nmant==63)
    words=np.frombuffer(body,dtype="<u8",count=n)
    shifts=np.frombuffer(body,dtype="<i2",offset=n*8).astype(np.int32)
    check((words>=1<<63).all() and shifts.min()>=-3000 and shifts.max()<=1)
    values=np.ldexp(words.astype(F),shifts-64).reshape(-1,COUNT)
    check((values.max(axis=1)==1).all() and values.min()>0)
    return values


def open_frame(frame,kind,digest):
    check(kind in ("PKM1","PKS1") and sha256(frame).hexdigest()==digest)
    length=18816008 if kind=="PKM1" else 47816
    state=zlib.decompressobj()
    body=state.decompress(frame,length+1)
    check(state.eof and not state.unused_data and not state.unconsumed_tail)
    check(len(body)==length and body[:8]==kind.encode()+bytes([1,2,6,0]))
    return body[8:]


def recover(body,library,digest):
    check(sha256(library.read_bytes()).hexdigest()==digest)
    correction=load(body[1728:],48*COUNT)
    weights=np.zeros((COUNT,4),dtype=np.uint64)
    for z in range(COUNT):
        for j in range(3):
            left=18*z+6*j
            weights[z,j+1]=int.from_bytes(body[left:left+6],"little")
        tails=int(weights[z].sum())
        check(tails<=SIZE)
        weights[z,0]=SIZE-tails
    check(weights[0,0]==SIZE and weights[1:].min()>0)
    kernel=ctypes.CDLL(str(library)).table
    pointer=lambda t:np.ctypeslib.ndpointer(t,flags="C_CONTIGUOUS")
    kernel.argtypes=[ctypes.c_int]*4+[pointer(np.uint64),pointer(np.uint64),pointer(np.uint16),pointer(np.uint8)]
    kernel.restype=ctypes.c_int
    words=np.empty((CELLS,COUNT),dtype=np.uint64)
    shifts=np.empty((CELLS,COUNT),dtype=np.uint16)
    coarse=np.empty((COUNT,48,352),dtype=np.uint8)
    check(kernel(16,4,3,CELLS,weights,words,shifts,coarse)==0)
    check(words.min()>0 and shifts.max()<2816)
    check(all(sum(int.from_bytes(row.tobytes(),"little") for row in column)==3*(576*SIZE)**47
              for column in coarse))
    values=np.ldexp(words.astype(F),shifts.astype(np.int32)-shifts.max(axis=1,keepdims=True))
    del words,shifts,coarse
    values/=values.max(axis=1,keepdims=True)
    # For J flags in the top category there are C(47-J+2,2) consecutive rows.
    h=0
    for j in range(47,-1,-1):
        right=h+comb(49-j,2)
        values[h:right]*=correction[j]
        h=right
    check(h==CELLS and values.min()>0)
    values/=values.max(axis=1,keepdims=True)
    return values


def encode(values):
    fraction,shift=np.frexp(values)
    mantissa=np.ldexp(fraction,64).astype("<u8")
    check(shift.min()>=-3000 and shift.max()<=1 and (mantissa>=1<<63).all())
    return mantissa.tobytes()+shift.astype("<i2").tobytes()


def main():
    check(sys.flags.isolated and len(sys.argv)==5)
    kind,digest,library,binary=sys.argv[1:]
    start=perf_counter_ns(),process_time_ns()
    frame=sys.stdin.buffer.read()
    body=open_frame(frame,kind,digest)
    verified=perf_counter_ns(),process_time_ns()
    values=load(body,CELLS*COUNT) if kind=="PKM1" else recover(body,Path(library),binary)
    del body
    ready=perf_counter_ns(),process_time_ns()
    result=sha256(encode(values)).digest()
    done=perf_counter_ns(),process_time_ns()
    timings=dict(peak_linux_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,live=values.nbytes)
    for label,instant in (("verified",verified),("ready",ready),("complete",done)):
        timings[label]=dict(wall=instant[0]-start[0],cpu=instant[1]-start[1])
    print(json.dumps(timings,sort_keys=True),file=sys.stderr)
    sys.stdout.buffer.write(result)


if __name__=="__main__":
    main()
