"""Replay synthetic tasks through the pinned Rust library, with a Python differential."""
from pathlib import Path
import hashlib,sys,os,json,subprocess,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_organ as world
import hepta_q24 as abi

p=world.p
check=p.check
Q=abi.Q
NAMES=("modality:audio","modality:image","modality:text")


def make_row(frame):
    v=p.unframe(frame)
    pitches=p.b.tones.unpack(v[9])
    channels=[[Q*int(i==k) for k,_ in pitches for i in range(7)],
              [v[10]<<21]+[x<<15 for x in v[11:25]],
              [x<<22 for x in v[25:35]]]
    return dict(generation=v[1]+1,permutation=v[2:9],channels=channels)


def reference(row):
    specs=[]
    for channel,(name,values) in enumerate(zip(NAMES,row["channels"],strict=True)):
        n=len(values)
        w=[0]*(n*n)
        for i in range(n):
            j=(i//7)*7+row["permutation"][i%7]-1 if channel==0 else i
            w[j*n+i]=Q
        specs.append(abi.Projector(name,n,tuple(w),(0,)*n))
    for mask in range(7):
        inputs=[(k,x) for i,(k,x) in enumerate(zip(NAMES,row["channels"],strict=True)) if not (mask>>i)&1]
        z=abi.project(row["generation"],specs,inputs)
        z['feature_vector_q24']=list(z['feature_vector_q24'])
        yield z


def read(result):
    f=result["feature_vector_q24"]
    check(len(f)==49,"width")
    if result["missing_mask"] or any(f[-3:]):
        return None
    keys=[]
    for i in range(3):
        x=f[7*i:7*(i+1)]
        check(x.count(Q)==1 and x.count(0)==6,"one hot")
        keys.append(x.index(Q)+1)
    check(1<=f[21]>>21<=7,"initial highlight")
    xy=[(f[i]>>15,f[i+1]>>15) for i in range(22,36,2)]
    tape=[x>>22 for x in f[36:46]]
    n=tape.index(0) if 0 in tape else len(tape)
    check(n>0 and not any(tape[n:]) and all(1<=x<=3 for x in tape[:n]),"pointer")
    return [(keys[j-1],xy[keys[j-1]-1]) for j in tape[:n]]


def verify(kit,example):
    parent=world.process
    previous=p.dispatch
    plans={}
    proof={}
    def relay(path,frames):
        received=parent(path,frames)
        rows=[make_row(x) for x in received['out']]
        a=subprocess.run([str(example.resolve())],input=json.dumps(rows).encode(),
                         stdout=subprocess.PIPE,timeout=90,check=True)
        actual=json.loads(a.stdout)
        check(len(actual["rows"])==7*len(rows) and actual["rejected"]==22*len(rows),"counts")
        for i,row in enumerate(rows):
            for mask,ref in enumerate(reference(row)):
                item=actual["rows"][7*i+mask]
                check(item==ref,"native differential")
                plan=read(item)
                if mask:
                    check(plan is None,"absent modality")
                else:
                    plans[i+1]=plan
        proof.update(exact_records=len(actual["rows"]),rejections=actual["rejected"],
                    missing_deferred=6*len(rows),ordered=len(actual["rows"]),
                    result_sha256=hashlib.sha256(a.stdout).hexdigest(),plans_from_rust=0)
        return received
    def dispatch(board,h_plan,i):
        idx=i-10000 if i>10000 else i
        proposed=plans[idx]
        check(proposed==h_plan,"action disagreement")
        if idx==i:
            proof["plans_from_rust"]+=1
        return previous(board,proposed,i)
    try:
        world.process=relay
        p.dispatch=dispatch
        result=world.run(kit)
    finally:
        p.dispatch=previous
        world.process=parent
    frozen=json.loads((ROOT/"results/av_organ.json").read_bytes())
    check(result==frozen,"whole carrier receipt")
    return dict(typed_projection=proof,metrics=result['metrics'],external_actions=0,
                trajectory=result['trajectory'],native_example=hashlib.sha256((ROOT/'av_native.rs').read_bytes()).hexdigest())


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        os.environ["XDG_RUNTIME_DIR"]=d
        print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
