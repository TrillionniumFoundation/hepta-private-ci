"""Independent full-grid checks, including actual HCSN F32 response and HIA projection."""
from collections import Counter
import ctypes as C
from itertools import product
import numpy as np
from bake import bank,planes
from unit_hia import DEN,MARGIN,WEIGHTS,FRAME,HEADER,RESPONSE,sha,read_planes

Z=(0,)*6

def rule(kind,x,y):
    if kind in (0,1):
        if x!=y:return 2,None,None
        unit=x
    elif kind==2:unit=tuple(a+b for a,b in zip(x,y))
    else:unit=tuple(a-b for a,b in zip(x,y))
    if max(map(abs,unit))>8:return 3,None,None
    return 0,kind,unit

def axes(axis):
    for op,x,y in product(range(4),range(-8,9),range(-8,9)):
        def at(i):return (0,)*axis+(i,)+(0,)*(5-axis)
        yield (op,at(x),at(y))

def project(m):
    w=planes()
    assert w.shape==(8,17,128) and w.dtype==np.dtype("<f4") and w.tobytes()==read_planes()
    layout=(2560,38,17)
    # True physical F32 integration over both events and every hidden coordinate.
    fs=bank.factors(*layout)
    hi,lo=bank.restrict(fs[0])
    assert tuple(np.rint(np.array([hi,lo])*fs[2]*2**22))==RESPONSE
    def apply(factors):
        return np.array([bank.physical_score(factors,head)*4096 for head in w])
    floating=apply(fs)
    q=np.frombuffer(m.src.raw,dtype='<u4',count=w.size,offset=24).reshape(w.shape).astype('i8')-2**31
    assert np.array_equal(q,np.rint(w.astype('f8')*2**32))
    u=np.full((17,17),RESPONSE[1],dtype='i8')
    np.fill_diagonal(u,RESPONSE[0])
    g=np.where(bank.HAM==0,128,(bank.HAM==1).astype('i8'))
    exact=u@q@g.T
    native=np.empty_like(exact)
    for addr in np.ndindex(native.shape):native[addr]=m.projection(*addr)
    assert np.array_equal(native,exact)
    expected=np.zeros((8,17,68),'i1')
    for op,x,y in axes(0):
        rc,kind,out=rule(op,x,y)
        qid=17*op+y[0]+8
        code=op*64+(31 if rc else 32+out[0]+8)
        expected[:,x[0]+8,qid]=[1 if code&(1<<i) else -1 for i in range(8)]
    def metrics(z):
        signed=z[:,:,:68]*expected
        inactive=np.abs(z[:,:,68:])
        return dict(valid=int(np.sum(signed>=.9)),opposite=int(np.sum(signed<=-.9)),
                    uncertain=int(np.sum(abs(signed)<.9)),unused_confident=int(np.sum(inactive>=.9)),
                    signed_min=round(float(signed.min()),7),unused_max=round(float(inactive.max()),7))
    numeric=metrics(native/DEN)
    fp=metrics(floating)
    assert numeric["valid"]==fp["valid"]==expected.size and not (numeric["unused_confident"] or fp["unused_confident"])
    assert np.all(abs(native[:,:,:68])>=MARGIN) and np.all(abs(native[:,:,68:])<MARGIN)
    ablations={"reset":metrics(apply(bank.factors(*layout,reset=True))),
               "one_extra_zero_event":metrics(apply(bank.factors(*layout,gap=1))),
               "constant_gate":metrics(apply((fs[0],np.ones_like(fs[1]),fs[2])))}
    return dict(hidden=17*128,planes=w.size,nonzero=int(np.count_nonzero(w)),active=expected.size,
                unused=w.size-expected.size,all_native_exact=native.size,
                score_sha256=sha(native.tobytes()),native=numeric,f32=fp,
                max_float_disagreement=round(float(abs(floating-native/DEN).max()),8),
                f32_ablation=ablations)

def native_faults(m):
    msg=HEADER+bytes([2])+bytes([8])*12+bytes(3)
    assert m.invoke(msg)==(0,bytes([8])*6+bytes([2,9]))
    trials=0
    def invalid(data):
        nonlocal trials
        assert m.invoke(msg)[0]==0
        assert m.invoke(data)==(1,bytes(8))
        trials+=1
    for pos in range(24):
        for bad in ([0,255] if pos<8 else [4,255] if pos==8 else [17,255] if pos<21 else [1,255]):
            invalid(msg[:pos]+bytes((bad,))+msg[pos+1:])
    for n in (0,23,FRAME-1):
        assert m.invoke(msg)[0]==0
        assert m.lib.unitgate(m.src,n,m.dst,8)==1 and m.dst.raw==bytes(8)
        trials+=1
    scratch=C.create_string_buffer(WEIGHTS)
    for bad in (np.inf,np.nan,-np.inf,.5,-.5):
        packet=np.zeros(WEIGHTS//4,dtype='<f4')
        packet[-1]=bad
        assert m.lib.quantize(packet.tobytes(),WEIGHTS,scratch,WEIGHTS)==1
        trials+=1
    # Test-only in-memory edits bypass the loader; restore after every arm.
    buf=C.addressof(m.src)+24
    raw=C.string_at(buf,WEIGHTS)
    assert sha(raw)==m.identity["model"]
    centered=np.frombuffer(raw,dtype='<u4').reshape(8,-1).astype('i8')-2**31
    corrupt={}
    for mode in ("neutral","opcode","permit","low"):
        temp=centered.copy()
        if mode=="neutral":temp[:]=0
        else:temp[{"low":0,"permit":5,"opcode":6}[mode]]*=-1
        try:
            C.memmove(buf,(temp+2**31).astype('<u4').tobytes(),WEIGHTS)
            counts=Counter()
            for event in axes(0):
                got=m.gate(*event)
                right=rule(*event)
                if got==right:counts["same"]+=1
                elif got[0]==4:counts["fault"]+=1
                elif not got[0]:counts["wrong_accept"]+=1
                else:counts["changed_rejection"]+=1
            corrupt[mode]=dict(counts)
        finally:
            C.memmove(buf,raw,WEIGHTS)
            assert m.invoke(msg)==(0,bytes([8])*6+bytes([2,9]))
    assert all(corrupt[k]=={"fault":1156} for k in ("neutral","opcode","permit"))
    assert corrupt["low"]["wrong_accept"]>0
    return {"malformed":trials,"mutations":corrupt,"restored":C.string_at(buf,WEIGHTS)==raw}

def verify(m):
    counts=Counter()
    for axis in range(6):
        for event in axes(axis):
            r=m.gate(*event)
            assert r==rule(*event)
            counts[("ok","invalid","unit_mismatch","exponent_overflow")[r[0]]]+=1
            if r[0]:assert not any(m.dst.raw)
    assert sum(counts.values())==6936
    return dict(per_axis=1156,all_axes=counts,projection=project(m),fault=native_faults(m))
