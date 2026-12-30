"""Matched Python API and prepared-input timings. No network or device I/O."""
import argparse
import base64
import gc
import json
import os
from pathlib import Path
import statistics
import sys
import time
import tracemalloc
import numpy as np
from make_hia import HERE, verify, source_files, canon, check
from reader import Reader, descriptors, seal, hia_theta
from audit import generated
from single import Decode, encode


def median(xs):
    return statistics.median(xs)


def one_case(d, reader, decoder, field, values, n, producer):
    r = d["role"]
    k = d["index"]
    weight = np.array(d["weights"],dtype=np.int64)
    matrix = np.array(values[:n],dtype=np.int64)
    rows = matrix.tolist()
    packed = seal(r,d,rows)
    embedded = encode(r,rows)
    expect = matrix @ weight
    def direct_checked():
        limits = d["limits"]
        out = []
        for v in rows:
            check(len(v)==len(limits),"shape")
            total = 0
            for m,a,x in zip(limits,d["weights"],v):
                check(type(x) is int and 0 <= x <= m,"feature")
                total+=a*x
            out.append(total)
        return out
    def read_compact():
        result, _, valid, _, _ = decoder.measure(field,k,embedded)
        check(valid.all(),"domain")
        return result
    ops = {
        "prepared_c_direct":lambda:reader.read(r,packed,"direct")[0],
        "prepared_c_hia":lambda:reader.read(r,packed,"hia")[0],
        "prepared_compact":read_compact,
        "prepared_numpy":lambda:matrix @ weight,
        "records_c_direct":lambda:reader.read(r,seal(r,d,rows),"direct")[0],
        "records_c_hia":lambda:reader.read(r,seal(r,d,rows),"hia")[0],
        "records_compact":lambda:decoder.predict(field,r,rows),
        "records_python":direct_checked,
    }
    if producer is not None:
        fast=producer.bind(r,d)
        check(fast(rows)==packed,"same bytes")
        ops["bound_direct"]=lambda:reader.read(r,fast(rows),"direct")[0]
        ops["bound_hia"]=lambda:reader.read(r,fast(rows),"hia")[0]
    timings = {key:[] for key in ops}
    peaks = {}
    for name, f in ops.items():
        for _ in range(3):
            check(np.array_equal(f(),expect),"warmup")
    gc.disable()
    try:
        for run in range(9):
            names = list(ops)
            s=(run+k)%len(ops)
            for name in names[s:]+names[:s]:
                f=ops[name]
                repeats = 16 if n==1 else (8 if n==16 else 2)
                t=time.perf_counter_ns()
                for _ in range(repeats):
                    result=f()
                dt=time.perf_counter_ns()-t
                check(np.array_equal(result,expect),"timed result")
                timings[name].append(dt/repeats)
    finally:
        gc.enable()
    for name,f in ops.items():
        tracemalloc.start()
        try:
            value=f()
            peaks[name]=tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        check(np.array_equal(value,expect),"memory result")
    return timings, peaks


def run(src,initial):
    check(all(os.environ.get(k)=="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS")),"thread pins")
    weights, fields, _ = verify(source_files(src))
    t=time.perf_counter_ns()
    reader=Reader()
    build=time.perf_counter_ns()-t
    t=time.perf_counter_ns()
    decode=Decode()
    make_book=time.perf_counter_ns()-t
    elf=next(p/hia_theta.ELF for p in HERE.parents if (p/hia_theta.ELF).is_file())
    res=dict(python=sys.version.split()[0],numpy=np.__version__,scale="0.1B",
             bridge_compile_load_and_hia_check_ns=build,book_generation_ns=make_book,
             bytes=dict(c_fixed_tables=reader.resident,bridge_file=reader.bridge_file_bytes,
                        retained_hia_elf=len(base64.b64decode(elf.read_bytes())),
                        compact_tables=10104+decode.table.nbytes+decode.half.nbytes,
                        compact_parameters=10104,compact_codebook=decode.table.nbytes,
                        compact_midpoints=decode.half.nbytes,dense_integer_rows_without_padding=2*122),
             observations_per_size=63,by_size={})
    producer=None
    if not initial:
        from session import Producer
        t=time.perf_counter_ns()
        producer=Producer()
        res["producer_compile_and_load_ns"]=time.perf_counter_ns()-t
        res["bytes"]["producer_file"]=producer.file_bytes
    all_values={k:v for k,_,v,_,_ in generated(weights)}
    for n in (1,16,512):
        cases=[one_case(d,reader,decode,fields["0.1B"],all_values[d["role"]],n,producer) for d in descriptors()]
        by_arm={}
        for name in cases[0][0]:
            timings=sorted(q for t,_ in cases for q in t[name])
            by_arm[name]=dict(median_batch_ns=median(timings),median_event_ns=median(timings)/n,
                              p10_batch_ns=timings[6],p90_batch_ns=timings[56],
                              max_traced_peak_bytes=max(p[name] for _,p in cases))
        res["by_size"][n]=dict(arms=by_arm,prepared_frame_bytes=32+16*n,
                               embedding_bytes=n*32*8,numpy_integer_bytes_web=18*n*8)
    return res


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("--initial",action="store_true")
    args=parser.parse_args()
    print(json.dumps(run(args.source,args.initial),indent=2))
