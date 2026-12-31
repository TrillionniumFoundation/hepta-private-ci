"""Synthetic probes and local release tests. No authority or operational publication."""
from pathlib import Path
import os
import json
import struct
import sys
import tempfile

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import verify as v


def shards(program,data):
    return program+data[:980004],data[980004:]


def shape(k,program,data):
    a,b=shards(program,data)
    return k.inspect(a,len(a),b,len(b))


class Local:
    def __init__(self,k,program,ref):
        self.k=k
        self.pin=v.sha(program)
        self.pins={s:item["file"] for s,item in ref["edits"].items()}
        self.epoch=0
        self.active=None

    def switch(self,expected_epoch,seed,program,raw):
        if self.epoch!=expected_epoch or seed not in self.pins or type(raw)!=bytes or type(program)!=bytes:
            return False
        try:
            model=v.engine.Weights(program,self.pin,raw,self.pins[seed])
        except ValueError:
            return False
        if shape(self.k,program,raw):
            return False
        self.active=model
        self.epoch+=1
        return True


def bad_candidates(k,owner,raw,program,n,x):
    # Every malformed image lives only in this process and is never selected by Local.
    def altered(blob,index):
        a=bytearray(blob)
        a[index]^=1
        return bytes(a)
    empty=bytearray(raw)
    struct.pack_into("<I",empty,14,0)
    duplicate=bytearray(raw)
    duplicate[18:32]=duplicate[4:18]
    swapped=bytearray(raw)
    i=14
    j=28
    while swapped[i:i+4]==swapped[j:j+4]:
        j+=14
    assert swapped[j-10]==0
    swapped[i:i+4],swapped[j:j+4]=swapped[j:j+4],swapped[i:i+4]
    cases=[
        ("bad_magic",program,altered(raw,0),1),
        ("tail_missing",program,raw[:-1],1),
        ("last_byte",program,altered(raw,-1),1),
        ("zero_coefficient",program,bytes(empty),1),
        ("duplicate_key",program,bytes(duplicate),1),
        ("bad_depth",altered(program,5),raw,1),
        ("manual_mass_changed",altered(program,16),raw,0),
        ("same_total_changed_coefficients",program,bytes(swapped),0),
    ]
    good=owner.active
    result={}
    for name,c,d,expected in cases:
        code=shape(k,c,d)
        assert code==expected
        assert not owner.switch(1,"2941",c,d)
        assert owner.active is good and owner.epoch==1
        result[name]=code
    # Check if shape-only acceptance would have made a numerical difference.
    raw2=bytes(swapped)
    trial=v.engine.Weights(program,v.sha(program),raw2,v.sha(raw2))
    primary=k.predict(good,n,x,2)
    temp=k.predict(trial,n,x,2)
    changed=int(v.np.count_nonzero(primary[:,:256]!=temp[:,:256]))
    assert changed>0
    return dict(native_shape_code=result,owner_rejections=len(result),changed_classes_without_pin=changed)


def bad_queries(k,w):
    import ctypes as ct
    rejects=0
    for mode,event in [(1,[(2,0)]),(2,[(1,5),(3,2)]),(2,[(1,1),(2,256)]),
                       (3,[(1,4)]),(0,[(65,0)]),(1,[(0,0)])]:
        req=struct.pack("<Q",mode)+b"".join(struct.pack("<QQ",*e) for e in event)
        out=ct.create_string_buffer(len(event)*2072)
        ct.memset(out,127,len(out))
        code=k.fn(w.a,len(w.a),w.b,len(w.b),req,len(req),out,len(out))
        assert code==1 and not any(out.raw)
        rejects+=1
    return rejects


def experiment(work):
    ref=v.admitted(work)
    program,physical=v.measure(work,ref)
    data={s:(work/"story31/fit01"/(s+".col")).read_bytes() for s in ["2941","2942"]}
    np=v.np
    x=np.arange(256,dtype="<u8")
    n=1+(x%64)
    keys=v.Clock(program).contexts(x.reshape(4,64))[0]
    history=keys[np.minimum(n,8).astype(int)-1,np.arange(len(x))]
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        kernel=v.engine.Native(work,Path(tmp))
        owner=Local(kernel,program,ref)
        assert owner.switch(0,"2941",program,data["2941"])
        first=kernel.predict(owner.active,n,x,2)
        assert np.array_equal(first,kernel.predict(owner.active,n,x,1))
        assert np.array_equal(first,kernel.predict(owner.active,n,history,0))
        assert np.array_equal(first[:,258],history)
        faults=bad_candidates(kernel,owner,data["2941"],program,n,x)
        faults["bad_queries_zeroed"]=bad_queries(kernel,owner.active)
        assert not owner.switch(1,"2942",program,data["2941"])
        assert not owner.switch(1,"unknown",program,data["2941"])
        assert owner.epoch==1
        assert np.array_equal(kernel.predict(owner.active,n,x,2),first)
        assert owner.switch(1,"2942",program,data["2942"])
        second=kernel.predict(owner.active,n,x,2)
        assert not np.array_equal(first,second)
        assert not owner.switch(1,"2941",program,data["2941"])
        assert owner.epoch==2
        assert np.array_equal(second,kernel.predict(owner.active,n,x,2))
        assert owner.switch(2,"2941",program,data["2941"])
        restored=kernel.predict(owner.active,n,x,2)
        assert owner.epoch==3 and np.array_equal(first,restored)
        return dict(program=kernel.identity,projection=physical,faults=faults,
            stale_rejected=True,unknown_rejected=True,wrong_model_rejected=True,
            cases=len(x),direct_shift_exact=True,synthetic_ternary_exact=True,
            distribution_changes=int(np.count_nonzero(np.any(first[:,:256]!=second[:,:256],axis=1))),
            top1_changes=int(np.count_nonzero(first[:,256]!=second[:,256])),
            revision=owner.epoch,restored=True,
            outputs=[v.sha(t.tobytes()) for t in (first,second,restored)])


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit("python3 -IB drills.py WORK_ROOT")
    os.environ.update(TMPDIR=str(D),OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    print(json.dumps(experiment(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
