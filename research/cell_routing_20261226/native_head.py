"""Native HIA Q24 action, value, risk and defer output on binary 64-coordinate inputs."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory

import numpy as np

from count_gate import kernel
from head_eval import PIN, register, prepare
from head_profile import B,Q,evaluate_checked,shared,receipt,verify_sources,rust_fixture
from native_residual import PINS
from prefix import BASE,DOMAINS,HERE,require


def wire(w,z,t):
    require(w.shape[1]==65 and 3<=len(w)<=18 and np.all(np.abs(w)<=B),"parameters")
    require(z.dtype==np.uint8 and z.shape==(len(z),64) and (z<=1).all(),"features")
    return pack("<BI",len(w)-2,t)+(w+B).astype("<u4").tobytes()+z.tobytes()


def call(fn,buf,rows,width,short=0,invalid=False):
    guard = b"\x82\xc8\x30\x37\x4a\x6e\xc8\x9a"
    size = rows*(4*width+1)
    payload = (buf,bytes([163])*(size-1 if short==1 else size+7),
               bytes([87])*(size-1 if short==2 else size+17))
    buffers = [ct.create_string_buffer(guard+x+guard) for x in payload]
    params = [(ct.addressof(b)+len(guard),len(x)) for b,x in zip(buffers,payload,strict=True)]
    status = fn(*(a for pair in params for a in pair))
    require(status==int(invalid),"return value")
    for i,(b,x) in enumerate(zip(buffers,payload,strict=True)):
        n = 0 if i==0 or (i==1 and invalid) else min(size,len(x))
        require(b.raw[:len(guard)]==guard and b.raw[len(guard)+n:]==x[n:]+guard+b"\0",
                "outside write")
    if invalid:
        return
    raw = ct.string_at(params[1][0],size)
    out = np.frombuffer(raw,np.uint8).reshape(rows,4*width+1)
    scores = out[:,:-1].copy().view("<u4").astype(np.int64)-B
    flags = out[:,-1]
    require((flags<=1).all(),"defer flag")
    return scores,flags


def checks(fn):
    g = np.random.default_rng(1062626)
    cases = 0
    for actions in range(1,17):
        for count in (1,3,103):
            w = g.integers(-Q//12,Q//12,size=(actions+2,65))
            w[-1] = np.abs(w[-1])
            z = g.integers(2,size=(count,64),dtype=np.uint8)
            exact = z.astype(np.int64)@w[:,:64].T+w[:,64]
            t = int(exact[-1,-1])
            scores,flags = call(fn,wire(w,z,t),len(z),len(w))
            require(np.array_equal(exact,scores) and np.array_equal(exact[:,-1]>t,flags),"numeric")
            cases += 1
    # Capacity, signed cancellation through an out-of-range partial sum, and exact ties.
    w = np.zeros((18,65),dtype=np.int64)
    w[0,:32] = -B
    w[0,32:64] = B
    w[0,-1] = -B
    w[-1,-1] = B
    z = np.ones((8192,64),np.uint8)
    scores,flags = call(fn,wire(w,z,B),len(z),len(w))
    require(np.array_equal(scores,np.broadcast_to(w[:,-1],scores.shape)) and
            not flags.any(),"boundary")
    x = np.zeros((2,64),np.uint8)
    x[-1,-1] = 1
    w = np.zeros((3,65),dtype=np.int64)
    buf = wire(w,x,0)
    bad = [(b"",0),(buf,1),(buf,2),(buf[:-1],0),(buf+b"0",0),
           (bytes([0])+buf[1:],0),(bytes([17])+buf[1:],0),
           (buf[:1]+pack("<I",B+1)+buf[5:],0),(buf[:5]+pack("<I",2*B+1)+buf[9:],0),
           (buf[:-1]+bytes([2]),0),(wire(w,np.zeros((8193,64),np.uint8),0),0)]
    for i,v,bias in ((0,1,B),(0,-1,-B),(2,-1,0),(2,1,B)):
        badw = w.copy()
        badw[i,63] = v
        badw[i,64] = bias
        bad.append((wire(badw,x,0),0))
    for raw,short in bad:
        call(fn,raw,len(x),len(w),short,True)
    return dict(valid=cases+1,invalid=len(bad))


def panel(fn,root,folder,reg,d):
    roster,p,x,scores = prepare(root,folder,d,reg)
    base = roster["50"]
    # Bind the entire representation to the same source input across the three thresholds.
    for h in roster.values():
        h.check()
        require((h.cell,h.epoch,h.encoder,h.weights,h.bias)==(
                 base.cell,base.epoch,base.encoder,base.weights,base.bias),"non-threshold edit")
    m = np.column_stack((np.array(base.weights).reshape(-1,64),base.bias))
    activations = {}
    for level,h in roster.items():
        received,deferred = call(fn,wire(m,x[:,:64],h.threshold),len(x),len(m))
        require(np.array_equal(received,scores) and
                np.array_equal(deferred,scores[:,-1]>h.threshold),"native result")
        activations[level] = (received,deferred,sha256())
    for i,(raw,v) in enumerate(zip(p.x,x,strict=True)):
        values = tuple(int(n)*Q for n in v[:-1])
        inputs = tuple(int(n)*Q for n in raw[:BASE])
        batch = shared(base.epoch,base.encoder,(base.cell,),inputs,values)
        ref,(ref_flag,ref_hash) = evaluate_checked(base,batch)
        require(ref==tuple(map(int,scores[i])),"reference")
        for level,(out,flag,tracker) in activations.items():
            record = tuple(map(int,out[i]))
            verdict,key = receipt(roster[level],batch,record)
            require(ref==record and verdict==bool(flag[i]),"receipt")
            if level=="50":
                require(verdict==ref_flag and key==ref_hash,"action identity")
            tracker.update(key)
    return {"positions":len(x),"heads":len(roster),"scores_per_call":len(m),
            "levels":{k:{"accepted":int((flag==0).sum()),"actions_sha256":h.hexdigest()}
                      for k,(_,flag,h) in activations.items()}}


def main(root,weights,rust,chain,upstream,boot,checkout):
    verify_sources(rust)
    reg = register()
    require(json.loads(json.dumps(rust_fixture()))==reg["fixture"],"source comparison")
    file = checkout/"hia_residual_probe.py"
    require(sha256(file.read_bytes()).hexdigest()==PINS[file.name],"loader")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as loader
    _,exe,_ = loader.pinned_source(chain,upstream,boot/"native-compiler")
    src = (HERE/"bounded_head.hepta").read_bytes()
    result = {"pin":PIN,"code":{f:sha256((HERE/f).read_bytes()).hexdigest() for f in
                                ("native_head.py","bounded_head.hepta","head_eval.py")}}
    with TemporaryDirectory() as t:
        lib,result["build"] = loader.build_kernel(src,exe,Path(t))
        fn = kernel(lib,"f0")
        result["controls"] = checks(fn)
        for d in DOMAINS:
            result[d] = panel(fn,root,weights,reg,d)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
