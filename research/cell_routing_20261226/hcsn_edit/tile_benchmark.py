"""Real-system timings with preallocated native buffers and complete checked calls."""
import ctypes as ct
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import statistics
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import torch

from edit_trial import data, head, features, h
from edit_solve import fold, stats, matrices, ensure
import native_head as original

HERE=Path(__file__).resolve().parent
LANES=(1,2,4,8,16)
TRIALS=20


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def activate(temp):
    verify=HERE/"tiles.json"
    ensure(digest(verify)=="38f2c5c3cf08764b531ae8eb334ec01fd003401698735d72e2419c9b08d6798a","plan")
    receipt=json.loads(verify.read_bytes())
    base=HERE/"native_head.py"
    ensure(digest(base)=="670cd410e2b2d761bd44df8e50a5d833e4aa9a915aa0fd8abd3500b669451b7b","wrapper")
    original_source=base.read_text()
    ensure(original_source.count(original.PIN)==1,"identity")
    result={}
    for n in LANES:
        lib=HERE/f"w{n}.so"
        if n==1:
            module=original
        else:
            pin=receipt["results"][str(n)]["program"]["image"]
            ensure(digest(lib)==pin,"image")
            p=Path(temp)/f"solver_{n}.py"
            p.write_text(original_source.replace(original.PIN,pin))
            spec=importlib.util.spec_from_file_location(p.stem,p)
            module=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        op=module.Solver(lib)
        checks=module.synthetic(op)
        ensure(checks["image"]==digest(lib),"check binding")
        result[n]=op,checks
    return result


def observe(machine,a,b,expected):
    aa,bb=a.numpy(),b.numpy()
    ops={}
    validators=[]
    buffers=[]
    for n in LANES:
        op=machine[n][0]
        packet=original.np.concatenate((aa,bb),axis=1).tobytes(order="C")
        source=ct.create_string_buffer(packet)
        out=ct.create_string_buffer(len(packet))
        scratch=ct.create_string_buffer(1)
        args=(source,len(packet),out,len(packet),scratch,0)
        code,full=op.raw(packet)
        ensure(code==0 and full is not None,"raw")
        buffers.append(full)
        ensure(original.np.array_equal(op(aa,bb),expected),"warm start")
        def validate(out=out,full=full,source=source,packet=packet):
            ensure(out.raw==full and source.raw==packet+b"\0","buffer check")
        validators.append(validate)
        ops[f"k{n}"]=lambda op=op,args=args: op.run(*args)
        ops[f"w{n}"]=lambda op=op:op(aa,bb)
    ensure(len(set(buffers))==1,"full augmented output")
    framework=lambda:torch.linalg.solve(a,b)
    native_tensor=torch.from_numpy(expected)
    ensure(float((framework()-native_tensor).abs().max())<1e-9,"framework")
    names=list(ops)
    entries={k:[] for k in names+["fw"]}
    for iteration in range(TRIALS):
        i=iteration%len(names)
        cycle=names[i:]+names[:i]
        if iteration>=len(names):
            cycle.reverse()
        for name in cycle:
            fn=ops[name]
            start=perf_counter_ns()
            val=fn()
            end=perf_counter_ns()
            entries[name].append(end-start)
            if name[0]=="k":
                ensure(val==0,"kernel code")
            else:
                ensure(original.np.array_equal(val,expected),"wrapper result")
        start=perf_counter_ns()
        ans=framework()
        entries["fw"].append(perf_counter_ns()-start)
        ensure(float((ans-native_tensor).abs().max())<1e-9,"reference")
        for validate in validators:
            validate()
    return dict(ns=entries,median_ns={k:statistics.median(v) for k,v in entries.items()},
                result=sha256(buffers[0]).hexdigest())


def benchmark(repo,private,elf,corpus):
    h.setup(repo,private,elf)
    shards,_,dims=data(corpus)
    cases=[]
    with TemporaryDirectory() as folder:
        ops=activate(folder)
        for seed in h.spec["seeds"]:
            model,_=h.io.load_baseline(h.layers,h.baseline_dir,seed,h.spec)
            w=head(model)
            packets=[stats(*features(model,x)[0],w) for x in shards]
            for omit in (-1,0,1,2,3):
                a,b=matrices(fold([p for j,p in enumerate(packets) if j!=omit]))
                baseline=ops[1][0](a.numpy(),b.numpy())
                z=observe(ops,a,b,baseline)
                cases.append(dict(seed=seed,omit=omit,**z))
    return dict(cases=cases,repeats=TRIALS,controls={k:v[1] for k,v in ops.items()},
                threads=torch.get_num_threads(),sources=dims,program=digest(Path(__file__)))


if __name__=="__main__":
    doc=benchmark(*map(Path,sys.argv[1:]))
    with open("timed.json","x") as handle:
        print(json.dumps(doc,sort_keys=True,allow_nan=False,separators=(",",":")),file=handle)
