"""Drive interval, reject and exact F64-word HIA kernels on a retained E6 study."""
from pathlib import Path
import sys,struct,json,ctypes,hashlib,random,tempfile
from collections import Counter

HERE=Path(__file__).resolve().parent
NAN=9221120237041090560
LIMIT=23552
ONE=1<<40
KERNEL="f671f546852fc0f0ba2551d230cbbcc6eb557ef4c32c8d1a4056604136ae1484"


def word(q):
    return struct.unpack("<q",struct.pack("<d",q/ONE))[0]


def plan(rows,mod,call):
    # Each intersection is independently checked in ray.solve. Python controls
    # loop order and the finite number of relaxations, not the native min/max.
    def bounds(values):
        return mod.solve([("trusted_axis",0,0)]+values,LIMIT,call)["bounds"]
    protected=[[] for _ in range(3)]
    edges=[]
    for i,(k,safe,a,gaps) in enumerate(rows):
        if not safe:
            protected[a].append((i,-1,k-1))
        for b,d in gaps:
            edges.append((i,a,b,d))
    cap=[bounds(axis)[1] for axis in protected]
    top=cap[:]
    for _ in range(3):
        for a in range(3):
            box=[("previous",-1,top[a])]
            box.extend((i,-1,top[b]+d) for i,j,b,d in edges if j==a)
            top[a]=bounds(box)[1]
    fixed=[[] for _ in range(3)]
    for i,(k,safe,a,_) in enumerate(rows):
        if safe and k<=top[a]:
            fixed[a].append((i,1,-k))
    selected=[bounds(axis)[0] for axis in fixed]
    for _ in range(3):
        for b in range(3):
            box=[("previous",1,-selected[b])]
            box.extend((i,1,d-selected[a]) for i,a,j,d in edges if j==b)
            selected[b]=bounds(box)[0]
    assert all(selected[a]-selected[b]<=d for i,a,b,d in edges)
    assert all(x<=y for x,y in zip(selected,top))
    for k,safe,a,gaps in rows:
        assert (selected[a]>=k)==(safe and k<=top[a])
    return dict(cap=cap,top=top,selected=selected,count=sum(map(len,fixed)))


def driver(inp, native, tmp):
    import ray,qualify
    import hepta.hia_agent_assembly as assembly
    import hepta.hia_program_native as compiler
    lib,core=qualify.build(native,tmp)
    source=(HERE/"bias.hia").read_bytes()
    checked=assembly.assemble_program(source)
    mach=compiler.emit_program_machine(checked)
    path=tmp/"words.so"
    compiler.compile_program_machine(mach,program=checked,output=path,linker="ld",timeout_seconds=30)
    if qualify.digest(path)!=KERNEL:
        raise RuntimeError("unexpected word image")
    fn=ctypes.CDLL(str(path)).wsp_bias_word
    fn.argtypes=[ctypes.c_int64]*4
    fn.restype=ctypes.c_int64
    counts=Counter()
    transcript=hashlib.sha256()
    def run(label,f,args):
        r=int(f(*args))
        transcript.update(qualify.canonical([label,args,r])+b"\n")
        counts[label]+=1
        return r
    def intersect(*args):
        return run("intersection",lib.wsp_intersect,args)
    def bias(*args):
        return run("word",fn,args)
    # Direct comparison with independently packed exact dyadics, including
    # exponent changes and values on either side of zero.
    rng=random.Random(20261226)
    cases=[(q,t) for q in [-ONE,-1,0,1,ONE-1,ONE] for t in (0,1,LIMIT)]
    cases.extend((rng.randint(-ONE,ONE),rng.randint(0,LIMIT)) for _ in range(4096))
    for i,(q,t) in enumerate(cases):
        parent=word(q)
        child=word(q-t*(1<<24))
        assert bias(parent,q,t,0)==child
        assert bias(child,q,t,1+i%31)==parent
        assert bias(parent^1,q,t,0)==NAN
        assert bias(child^1,q,t,1)==NAN
    for args in [(0,-ONE-1,0,0),(0,ONE+1,0,0),(0,0,-1,0),(0,0,LIMIT+1,0),
                 (0,0,0,-1),(0,0,0,32)]:
        assert bias(*args)==NAN
    data=json.loads(inp)
    proposal=plan(data["rows"],ray,intersect)
    pairs=list(zip(data["anchors"],proposal["selected"],strict=True))
    parent=[word(q) for q,t in pairs]
    candidate=[bias(w,q,t,0) for w,(q,t) in zip(parent,pairs,strict=True)]
    assert all(v!=NAN for v in candidate)
    if candidate!=data["expected_evaluated_words"]:
        raise RuntimeError("historical evaluation does not belong to these words")
    mask=run("rejection",lib.wsp_reject,data["gate"])
    if mask!=ray.reject(*data["gate"]) or not 1<=mask<=31:
        raise ValueError("this replay requires verified rejection")
    restored=[bias(w,q,t,mask) for w,(q,t) in zip(candidate,pairs,strict=True)]
    assert restored==parent
    def ashex(words):
        return [struct.pack("<q",x).hex() for x in words]
    return dict(proposal=proposal,mask=mask,gate=data["gate"],calls=counts,
                transcript_sha256=transcript.hexdigest(),original_le=ashex(parent),
                candidate_le=ashex(candidate),restored_le=ashex(restored),
                input_sha256=hashlib.sha256(inp).hexdigest(),
                word_core_sha256=checked.sha256,word_elf_sha256=KERNEL,
                interval_elf_sha256=qualify.SHARED,interval_core_sha256=core,
                driver_sha256=qualify.digest(Path(__file__)),hia_sha256=hashlib.sha256(source).hexdigest(),
                experiments_replayed=1,new_forward_passes=0,production_adopted=False)


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit("run with assertions: execute.py native_dir hepta_dir input.json")
    native,compiler,inputs=[Path(k).resolve(strict=True) for k in sys.argv[1:]]
    sys.path[:0]=[str(native),str(compiler)]
    with tempfile.TemporaryDirectory(prefix="bias-word-") as temp:
        print(json.dumps(driver(inputs.read_bytes(),compiler,Path(temp)),indent=2,sort_keys=True))
