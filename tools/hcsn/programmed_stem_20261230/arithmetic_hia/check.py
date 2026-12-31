"""Offline v9 replay. Only this test code knows independent decimal arithmetic."""
from pathlib import Path
import ctypes as C
import json
import statistics
import subprocess
import sys
import tempfile
import time
import numpy as np
from native import ROOT, INPUT, OUTPUT, OP, WEIGHTS, Machine, encode, from_bytes, header, original, sha

sys.path.insert(0, str(ROOT.parent / "stem_capacity"))
import bank

HI, LO, Q = 434499, 134571, 2**20
SCALE = 129 * 2**42
CENTER = (HI + 9*LO) * 135 * 2**31


def maxabs(a):
    return float(np.abs(a).max())


def one_norm(a):
    return float(np.abs(a).sum(axis=1).max())


def js_reference():
    js = """
import {makeArithmetic,probeArithmetic} from "./arithmetic.js";
const w=makeArithmetic().weights(),scores=new Float32Array(w.length);
let k=0;
for(const op of ["add","sub","mul"]){
  for(let i=0;i<10;i++)for(let j=0;j<128;j++){
    const v=probeArithmetic(w,op,i,j).scores;
    for(let b=0;b<v.length;b++)scores[(k+b)*1280+128*i+j]=v[b];
  }
  k+=op==="mul"?8:5;
}
process.stdout.write(Buffer.from(scores.buffer));
"""
    raw = subprocess.check_output(["node", "--input-type=module", "-e", js],
                                  cwd=ROOT.parent/"arithmetic_cell")
    return np.frombuffer(raw, dtype="<f4").reshape(18, 10, 128).astype(float)


def expand(reader):
    U = np.full((10,10),LO,dtype=np.int64)
    np.fill_diagonal(U,HI)
    G = np.where(bank.HAM == 0,128,bank.HAM == 1).astype(np.int64)
    W = np.frombuffer(reader.snapshot()[:-4],dtype="<u4").reshape(18,10,128).astype(np.int64)-2**31
    actual = reader.project_all()-CENTER
    # Dense integer cross-check, including every discarded Hamming shell.
    exact = U @ W @ G.T
    assert np.array_equal(actual,exact)
    return actual/SCALE,U/2**22,W/Q,G/129


def profile(reader,w):
    native,Uq,Wq,Gq = expand(reader)
    live = np.zeros(w.shape,dtype=bool)
    live[:10,:,:20]=True
    live[10:,:,:100]=True
    U,G,scale=bank.factors(2048,30,10,np.float64)
    U*=scale
    assert (round(float(U[0,0])*2**22),round(float(U[0,1])*2**22)) == (HI,LO)
    real = U @ w.astype(float) @ G.T
    f32 = js_reference()
    error = dict(js_to_ideal=maxabs(real-f32),
                 state=one_norm(U-Uq)*maxabs(w)*one_norm(G),
                 output=one_norm(Uq)*maxabs(w.astype(float)-Wq)*one_norm(G),
                 shells=one_norm(Uq)*maxabs(Wq)*one_norm(G-Gq))
    bound = sum(error.values()) + 1.e-9
    measured=maxabs(native-f32)
    assert measured <= bound < .001
    assert np.all(np.sign(native[live])==np.sign(f32[live]))
    assert np.min(np.abs(native[live]))>.99 and maxabs(native[~live])<.001
    assert CENTER*2 < 2**63
    return native,dict(cells=native.size,assigned=int(live.sum()),unused=int((~live).sum()),
                       exact_integer_mismatches=0,source_minscore=float(np.min(np.abs(f32[live]))),
                       native_minscore=float(np.min(np.abs(native[live]))),
                       source_inactive=maxabs(f32[~live]),native_inactive=maxabs(native[~live]),
                       score_difference=measured,terms=error,conservative_bound=bound,
                       numerator_limit=2*CENTER,model=reader.quantized)


def units(reader):
    n=bad=0
    diffs=[]
    for op in OP:
        for x in range(10):
            for y in range(10):
                for c in range(10 if op=="mul" else 2):
                    n+=1
                    target={"add":x+y+c,"sub":x-y-c,"mul":x*y+c}[op]
                    high,low=divmod(target,10)
                    reference=f"{abs(high)}{low}"
                    actual=reader.run(op,str(x),str(y),c)
                    if reference!=actual:
                        bad+=1
                        if len(diffs)<3:
                            diffs.append(dict(op=op,x=x,y=y,c=c,expected=reference,actual=actual))
    return dict(tested=n,bad=bad,examples=diffs)


def inputs(extra):
    for i in range(100):
        for j in range(100):
            yield str(i),str(j)
    if not extra:
        return
    state=0x8159da3c
    def sample(n):
        nonlocal state
        out=[]
        for _ in range(n):
            state^=(state<<13)&0xffffffff
            state^=state>>17
            state^=(state<<5)&0xffffffff
            out.append(str(state%10))
        return ''.join(out)
    for n in range(1,33):
        nine,zero,ten='9'*n,'0'*n,'1'+'0'*(n-1)
        yield from [(nine,'1'),('1',nine),(ten,'1'),('1',ten),(zero,nine),
                    (nine,nine),(zero,zero),(nine,zero),(ten,nine)]
        for r in range(5):
            yield sample(n),sample(1+(n*7+3*r)%32)


def full(reader,extra):
    stats={op:dict(n=0,wrong=0,declined=0,steps=0,first=None) for op in OP}
    for x,y in inputs(extra):
        a,b=int(x),int(y)
        for op,ref in zip(OP,(a+b,a-b,a*b)):
            got=reader.run(op,x,y)
            sub=stats[op]
            sub['n']+=1
            sub['steps']+=3*len(x)*len(y) if op=="mul" else max(len(x),len(y))*(1+(ref<0))
            if got is None:
                sub['declined']+=1
            elif got!=str(ref):
                sub['wrong']+=1
            if got!=str(ref) and sub['first'] is None:
                sub['first']=dict(x=x,y=y,result=got,reference=str(ref))
    return stats


def conversion(machine, reader, w):
    assert reader.snapshot()==encode(w)
    patterns=[]
    for sign in (0,1):
        for e in range(138):
            mantissas={0,1,2,3,2**22-1,2**22,2**23-1}
            if 106 <= e <= 129:
                d=130-e
                for parity in range(2):
                    for delta in (-1,0,1):
                        mantissas.add((parity*(1<<d)+(1<<(d-1))+delta)%(1<<23))
            patterns.extend((sign<<31)|(e<<23)|m for m in sorted(mantissas))
    rng=np.random.Generator(np.random.PCG64(765412))
    bits=rng.integers(0,138<<23,size=23040,dtype='<u4')
    bits |= (rng.integers(0,2,size=23040,dtype='<u4')<<31)
    bits[:len(patterns)]=patterns
    expected=encode(bits.view('<f4').reshape(w.shape))
    assert machine.convert(bits.tobytes())==expected
    count=0
    for sign in (0,1):
        for e in range(138,256):
            for f in (0, 1):
                value=(sign<<31)|(e<<23)|f
                altered=bits.copy()
                altered[0 if f==0 else -1]=value
                assert machine.convert(altered.tobytes()) is None
                count+=1
    assert machine.convert(w.tobytes()[:-1]) is None
    return dict(trusted_words=23040,synthetic_words=23040,chosen_bits=len(patterns),
                exponent_min=0,exponent_max=137,bad_frames=count,wrong_length=1)


def transactions(machine,reader,baseline,original_weights):
    signature=reader.quantized
    draft=reader.branch(signature,0,7,5,1)
    assert draft and reader.quantized==signature
    assert draft.branch(draft.quantized,0,7,5,1) is None
    try:
        draft.branch(signature,0,7,5,0)
    except ValueError:
        pass
    else:
        raise AssertionError("stale accepted")
    broken=units(draft)
    assert broken['bad']==1 and broken['examples'][0]==dict(op='add',x=7,y=5,c=0,expected='12',actual='13')
    score,_,words,_=expand(draft)
    delta=score-baseline
    key=(0,7,5)
    shift=float(delta[key])
    delta[key]=0
    assert maxabs(delta)<.016
    affected=int(np.count_nonzero(np.rint(original_weights.astype(float)*Q)!=words*Q))
    assert affected==10
    collateral=full(draft,False)
    assert [collateral[k]['wrong'] for k in OP]==[155,0,100]
    assert not sum(v['declined'] for v in collateral.values())
    fixed=draft.branch(draft.quantized,0,7,5,0)
    assert fixed.snapshot()==reader.snapshot()==encode(original_weights)
    assert fixed.quantized==reader.quantized
    repaired=units(fixed)
    assert repaired['bad']==0
    assert fixed.run("mul","11","57")=="627" and draft.run("mul","11","57")=="637"
    assert reader.run("mul","11","57")=="627"
    assert np.array_equal(fixed.project_all(),reader.project_all())
    return dict(original=signature,corrupt=draft.quantized,corrected=fixed.quantized,
                changed_words=affected,delta=shift,off_target=maxabs(delta),
                raw_wire_undo=True,score_replay_equal=True,
                bad=broken,corrected_units=repaired,cross_effect=collateral)


def validation(machine,reader,w):
    wire=header("mul","9","9")+reader.snapshot()
    changes=[(0,0),(8,6),(9,0),(10,33),(11,1),(12,10),(13,1),(44,10),(45,1)]
    failures=0
    for idx,val in changes:
        msg=bytearray(wire)
        msg[idx]=val
        assert machine.raw(bytes(msg))==(1,None)
        failures+=1
    for msg,length in [(wire[1:],66),(wire+b'\0',66),(wire,65),(wire,67),
                       (header('sub','1','2',2)+reader.snapshot(),66),
                       (header('mul','12','2',1)+reader.snapshot(),66)]:
        assert machine.raw(msg,length)==(1,None)
        failures+=1
    for where in [(18,0,0,0),(0,10,0,1),(0,0,128,0),(0,0,0,2),(0,7,20,0),(17,4,100,1)]:
        assert reader.branch(reader.quantized,*where) is None
    packet=w.copy()
    packet[0,0,0]=0
    try:
        machine.attach(packet,WEIGHTS)
    except ValueError:
        pass
    else:
        raise AssertionError("identity ignored")
    # A failed native calculation can leave partial scratch output. raw() suppresses all of it.
    blank=encode(np.zeros_like(w))
    for op in OP:
        assert machine.raw(header(op,"13","57")+blank)==(2,None)
    return dict(wire_rejections=failures,invalid_edits=6,wrong_source=1,zero_weights=3)


def speed(reader):
    out={}
    cases=[('add','13','57',250),('sub','1','9'*32,30),
           ('mul','13','57',100),('mul','9'*32,'8'*32,1)]
    for op,x,y,n in cases:
        want=reader.run(op,x,y)
        times=[]
        for _ in range(9):
            t=time.perf_counter_ns()
            for _ in range(n):
                assert reader.run(op,x,y)==want
            times.append((time.perf_counter_ns()-t)/n/1000)
        out[op+str(max(len(x),len(y)))]=dict(batch=n,min=min(times),median=statistics.median(times),max=max(times))
    return out


def main(deps,timing=False):
    w=original()
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        m=Machine(deps,Path(tmp))
        reader=m.attach(w,WEIGHTS)
        if timing:
            return dict(units="microseconds",repeats=9,including_host_frame=True,times=speed(reader))
        conversion_test=conversion(m,reader,w)
        scores,report=profile(reader,w)
        base=units(reader)
        assert base["tested"]==1400 and base["bad"]==0
        malformed=validation(m,reader,w)
        whole=full(reader,True)
        assert all(t["n"]==10448 and t["wrong"]==0 and t["declined"]==0 for t in whole.values())
        assert sum(t["steps"] for t in whole.values())==485381
        edit=transactions(m,reader,scores,w)
        return dict(native=m.identity,source=sha(w.tobytes()),quantization=report,units=base,
                    whole=whole,validation=malformed,quantizer=conversion_test,transaction=edit)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    print(json.dumps(main(Path(sys.argv[1]).resolve(),"--timing" in sys.argv),indent=2,sort_keys=True))
