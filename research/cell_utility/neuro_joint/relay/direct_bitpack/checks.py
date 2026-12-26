"""Edge data, independent bit reconstruction, native image and interpreter tests."""
from hashlib import sha256
from resource import RUSAGE_CHILDREN,getrusage

import numpy as np

from ..direct_history.wire import stats
from ..direct_moments.replay import delta,tick
from ..model import check
from .build import EXPORTS,compile_c,compile_hia
from .codec import CAP,MAX_BITS,NATIVE,SCRATCH,WORD,arguments,invoke,reference


def cases():
    rng = np.random.default_rng(87054)
    extreme = np.repeat([[0]*17,[1]*17],256,axis=0)
    arrays = [np.zeros((1,17)),np.ones((1,17)),extreme,np.zeros((512,17)),np.ones((512,17))]
    arrays += [rng.integers(0,2,(n,17)) for n in [*range(2,33),47,128,255,256,511,512]]
    for values in arrays:
        a = np.c_[np.ones(len(values)),values[:,:16]]
        state = stats(a,values[:,16])
        # Independent column count loop, no position table or integer packing helper.
        n = len(a)
        columns = values.astype(int).T
        m = [int(c.sum()) for c in columns]
        fields = [(v,n) for v in m]
        for i,x in enumerate(columns):
            for j in range(i+1,17):
                low = max(0,m[i]+m[j]-n)
                fields.append((int(x@columns[j])-low,min(m[i],m[j])-low))
        seq = [int((d>>b)&1) for d,span in fields for b in range(span.bit_length())]
        wire = np.packbits(seq,bitorder="little").tobytes()
        yield state,len(seq),wire


def invalid(state,bits,raw):
    n = int(state[0])
    yield b""
    yield raw[:-1]
    yield raw+b"\0"
    for bit in range(bits%8,8) if bits%8 else ():
        yield raw[:-1]+bytes([raw[-1]|(1<<bit)])
    if n+1<1<<n.bit_length():
        value = int.from_bytes(raw,"little")|((1<<n.bit_length())-1)
        yield value.to_bytes(len(raw),"little")


def assert_rejected(call,**args):
    try:
        call(**args)
    except ValueError:
        return
    raise ValueError("accepted malformed record")


def core(program,fn,case,expected):
    from hepta.hia_agent_buffers import reference_observation
    test = dict(function=fn,arguments=[dict(bytes_hex=data.hex()) for data in case])
    actual = reference_observation(program,test,EXPORTS,steps=100000,heap=16*1024*1024)
    check(actual["status"]=="returned" and actual["values"]==[expected[0]],"Core status")
    wanted = [sha256(x).hexdigest() for x in (*case[:-1],expected[1])]
    check([r["sha256"] for r in actual["buffers"]]==wanted,"Core buffers")
    return actual["ledger"]["steps"]


def compare(kernels,program=None):
    positive,negative,core_cases = 0,0,[]
    offsets,terminal = set(),set()
    for t,(z,bits,wire) in enumerate(cases()):
        n = int(z[0])
        check((bits,wire)==reference(n,state=z),"independent bit sequence")
        if t==2:
            check(bits==MAX_BITS and len(wire)==CAP,"maximum")
        if t in (0,2,11):
            a = arguments(n,True,z.tobytes())
            b = arguments(n,False,wire)
            core_cases.extend([("pack_counts",a,(bits,wire.ljust(SCRATCH,b"\0"))),
                               ("unpack_counts",b,(bits,z.tobytes()))])
        offsets.add(bits%8)
        terminal.add(len(wire)%8)
        positive += 1
        bad = list(invalid(z,bits,wire))
        negative += len(bad)
        for name,kernel in kernels.items():
            check(kernel(n,state=z)==(bits,wire),"pack "+name)
            width,value = kernel(n,raw=wire)
            check(width==bits and value.tobytes()==z.tobytes(),"unpack "+name)
            for raw in bad:
                assert_rejected(kernel,n=n,raw=raw)
    check(offsets==terminal==set(range(8)),"tail coverage")
    state = stats(np.ones((2,17)),np.ones(2))
    # Truncated vectors, inconsistent diagonal, margin and intersection.
    damaged = [state[:-1]]
    for k,v in [(1,3),(1,-1),(17,0),(18,1),(153,3),(169,-1)]:
        z = state.copy()
        z[k] = v
        damaged.append(z)
    for call in kernels.values():
        for z in damaged:
            assert_rejected(call,n=2,state=z)
        # 2-row marginal 3 is an unused combination.
        assert_rejected(call,n=2,raw=bytes([3])+bytes(4))
        for n in (0,513):
            assert_rejected(call,n=n,state=state)
    initial = arguments(2,True,state.tobytes())
    corrupted = list(initial)
    corrupted[1] = WORD.pack(0)
    core_cases.append(("pack_counts",tuple(corrupted),(0,initial[-1])))
    rejected = 0
    for name in NATIVE:
        kernel = kernels[name]
        for write,example in ((True,initial),(False,arguments(2,False,reference(2,state=state)[1]))):
            fn = kernel.write if write else kernel.read
            for i in range(4):
                for value in (b"",example[i][:-1],example[i]+b"\0"):
                    invalid_buffer = list(example)
                    invalid_buffer[i] = value
                    code,_ = invoke(fn,invalid_buffer)
                    check(code==0,"shape")
                    rejected += 1
                    if i==2 and value==b"":
                        entry = ("pack_counts" if write else "unpack_counts",
                                 tuple(invalid_buffer),(0,invalid_buffer[-1]))
                        if entry not in core_cases:
                            core_cases.append(entry)
    interpreter = [core(program,*sample) for sample in core_cases] if program is not None else []
    return dict(cases=positive,invalid=negative+len(damaged)+3,native_shapes=rejected,
                bit_offsets=sorted(offsets),byte_offsets=sorted(terminal),steps=interpreter)


def children():
    info = getrusage(RUSAGE_CHILDREN)
    return round(1.e9*(info.ru_utime+info.ru_stime))


def build(tmp):
    info,elapsed,kernels = {},{},dict(python=reference)
    start = children()
    h,program,info["hia"],elapsed["hia"] = compile_hia(tmp/"moments-hia.so")
    after = children()
    c,info["c"],elapsed["c"] = compile_c(tmp/"moments-c.so")
    elapsed["children_cpu"] = dict(hia=after-start,c=children()-after)
    kernels.update(hia=h,c=c)
    stamp = tick()
    info["tests"] = compare(kernels,program)
    elapsed["checks"] = delta(stamp,tick())
    return kernels,info,elapsed
