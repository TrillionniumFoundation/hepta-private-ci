"""Compile compact Rust inference, compare byte outputs and count actual linear MACs."""
from train import (np,Path,json,sys,subprocess,load,tag,SEEDS,WIDTH,ETA,packet,inputs,
                   read_checkpoint,deploy,hash_model,roll,errors,balanced)
from network import policy,HERE,m
from repair import edit
from tempfile import TemporaryDirectory
import hashlib

RESULT=np.dtype([("states","<f8",(3,2,32)),("action","u1"),("pi","<f8",(4,)),
                 ("text","<f8",(4,)),("media","u1",(1660,))])
SCHEDULE=np.array([0,1,0,1,1,0,1,0,0,1])
BASE=3*54*32+(32+24)*4+32*1664
FULL=BASE+32*1664


def model_bytes(p,prep):
    assert int(prep["projection"])==1
    record=[]
    for k in ("0","1","2"):
        record.extend([prep["mu"+k],prep["sd"+k],p["w"+k],p["b"+k]])
    record.extend([p["threshold"],prep["mu3"],prep["sd3"],p["actor"],p["prior"],
                   prep["variance"],prep["sound"],p["head"],p["base"]])
    return b"HV10EV01"+b"".join(np.asarray(a,dtype="<f8").tobytes() for a in record)


def request_bytes(words,audio,video):
    n=len(words)
    assert audio.shape==(n,20,40) and video.shape==(n,5,10,10)
    def quantize(a):
        b=np.rint(a*255.).astype("u1")
        assert np.array_equal(b/255.,a)
        return b
    a,v=quantize(audio),quantize(video)
    token={"DFA":0,"TIE":1,"IOM":2}
    requests=bytearray(n.to_bytes(4,byteorder="little"))
    for i,w in enumerate(words):
        requests.append(token.get(w,3))
        for lo,hi in [(0,1),(1,3),(3,5)]:
            requests.extend(a[i,4*lo:4*hi].tobytes())
            requests.extend(v[i,lo:hi].tobytes())
    assert len(requests)==4+1301*n
    return bytes(requests)


def check(binary,p,prep,row):
    _,words,_,audio,video=row
    request=request_bytes(words,audio[:,:20],video[:,:5])
    wire=model_bytes(p,prep)+request
    done=subprocess.run([str(binary)],input=wire,capture_output=True,check=True)
    native=np.frombuffer(done.stdout,dtype=RESULT)
    n=len(words)
    assert len(native)==n
    actors,x,y=packet(row)
    feat=inputs(prep,x)
    history=roll(p,"event",feat)
    states=np.stack([np.stack([h[0],h[1]],1) for h in history],1)
    pi,_=policy(p,feat,history)
    out,actions,cnt=deploy(p,prep,"event",feat)
    media=np.rint(np.column_stack(out[1:])*255).astype("u1")
    gap=[float(abs(native[f]-expected).max())
         for f,expected in [("states",states),("pi",pi),("text",out[0])]]
    assert max(gap)<1.e-10,gap
    assert np.array_equal(native["action"],actions)
    assert np.array_equal(native["media"],media)
    sparse,dense,timing=done.stderr.decode().splitlines()
    sparse_mac=n*BASE+32*int(cnt@np.array(WIDTH))
    fired=int(np.count_nonzero(states[:,:,1]))
    assert sparse==f"sparse {sparse_mac} {fired}"
    assert dense==f"dense {n*FULL} {fired}"
    clock=timing.split()
    assert clock[0]=="ns" and len(clock)==11
    ns=np.array(list(map(int,clock[1:])))
    pred=[native["text"],*np.split(native["media"]/255.,[960,1060],axis=1)]
    quality=np.exp(-errors(pred,y,prep["variance"],True)[0])
    loss=1.-.15*quality.sum(1)-.4*quality.prod(1)+2*m.FEE
    ce=float(np.log(balanced(actors)@np.exp(ETA*loss))/ETA)
    return dict(n=n,ce=ce,counts=cnt.tolist(),sparse_mac=sparse_mac,dense_mac=n*FULL,
                fired=fired,gap=gap,ns=ns.tolist(),action_errors=0,media_byte_errors=0,
                output_sha256=hashlib.sha256(done.stdout).hexdigest())


def aggregate(rows):
    n=sum(a["n"] for a in rows)
    mac=sum(a["sparse_mac"] for a in rows)
    clocks=np.array([a["ns"] for a in rows])
    schedule=SCHEDULE[2:]
    def selected(branch):
        return clocks[:,2:][:,schedule==branch]
    sparse,dense=selected(0),selected(1)
    return dict(calls=n,media_bytes=1660*n,counts=np.sum([v["counts"] for v in rows],axis=0).tolist(),
            max_gap=np.max([a["gap"] for a in rows],axis=0).tolist(),
            active=sum(a["fired"] for a in rows)/(96*n),mean_mac=mac/n,dense_mac=FULL,
            fraction_saved=1-mac/(n*FULL),sparse_us=float(sparse.sum()/(n*4000)),
            dense_us=float(dense.sum()/(n*4000)),
            paired_faster=int((sparse<dense).sum()),paired_count=int(sparse.size),
            time_ratio=float(sparse.sum()/dense.sum()))


def compile_in(path):
    binary=path/"compact_event"
    source=HERE/"joint_forward.rs"
    subprocess.run(["rustc","--edition=2021","-C","opt-level=3",str(source),"-o",str(binary)],check=True)
    return binary


def main(cache,extra,folder):
    splits=load(cache,extra)[2:]
    archive=json.loads((folder/"repair_average.json").read_text())
    result={"rustc":subprocess.check_output(["rustc","--version"],text=True).strip(),
            "source_sha256":hashlib.sha256((HERE/"joint_forward.rs").read_bytes()).hexdigest(),
            "schedule":SCHEDULE.tolist(),"warmups":2}
    with TemporaryDirectory(dir=folder) as tmp:
        binary=compile_in(Path(tmp).resolve())
        result["binary_sha256"]=hashlib.sha256(binary.read_bytes()).hexdigest()
        every=[]
        for name,data in zip(("reference","additional"),splits,strict=True):
            rows={}
            for seed in SEEDS:
                key=tag("event",seed,ETA)
                p,prep,kind,_=read_checkpoint(folder/("model-"+key+".npz"))
                assert kind=="event"
                p=edit(p,prep,"average")
                assert hash_model(p)==archive["audit"]["models"][key]["digest"]
                row=check(binary,p,prep,data)
                assert abs(row["ce"]-archive[name]["runs"][key]["ce"][0])<1.e-12
                rows[key]=row
                every.append(row)
            result[name]=dict(summary=aggregate(list(rows.values())),runs=rows)
        result["overall"]=aggregate(every)
    return result


if __name__=="__main__":
    print(json.dumps(main(*[Path(a).resolve() for a in sys.argv[1:4]]),allow_nan=False))
