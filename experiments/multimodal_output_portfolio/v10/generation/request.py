"""Train or load the small paid-audio controller and deliver one complete synthetic-domain request."""
from pathlib import Path
from contextlib import ExitStack
from tempfile import TemporaryDirectory
import argparse,hashlib,json,time,wave
from acoustic import fit_both,NAMES,extract,cheap,encode,read,np,signature,PAIRS,observation,TE
from replay import bank,render
from language import parse,fallback
from native import native,decide
from PIL import Image

ROOT=Path(__file__).resolve().parent


def save(path,stratified=False):
    if stratified:
        from spelling import fit_text,PICKS
        sites,variants=fit_text()
        enc,ctl=variants[1]
    else:
        sites,k,basis,enc,ctl=fit_both()[0]
        if NAMES[k]!="trim_linear" or basis is not None:
            raise ValueError("selected architecture differs")
    direct,a,b=ctl["ndu"]["ctl"]
    models=enc[0]+enc[1]+[direct,a]+b
    arrays={f"p{i}_{j}":z for i,m in enumerate(models) for j,z in enumerate(m)}
    if stratified:
        arrays["text_indices"]=np.array(PICKS)
    with path.open("xb") as f:
        np.savez_compressed(f,sites=sites,**arrays)


def restore(path):
    with np.load(path,allow_pickle=False) as data:
        sites=data["sites"].tolist()
        indices=data["text_indices"].tolist() if "text_indices" in data else None
        if indices is not None:
            from spelling import PICKS
            if indices!=PICKS:
                raise ValueError("unknown codebook indices")
        if len(sites)!=16 or len(set(sites))!=16 or not all(0<=x<576 for x in sites):
            raise ValueError("invalid pixel locations")
        models=[tuple(data[f"p{i}_{j}"] for j in range(4)) for i in range(14)]
    if not all(np.isfinite(t).all() for row in models for t in row):
        raise ValueError("invalid values")
    return sites,[models[:4],models[4:8]],models[8],models[9],models[10:],indices


def read_packet(directory):
    text=(directory/"count.txt").read_text().strip()
    with wave.open(str(directory/"color.wav")) as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes())!=(1,2,16000,8192):
            raise ValueError("expected 8192 mono 16-bit samples at 16 kHz")
        audio=np.frombuffer(f.readframes(8192),dtype="<i2")
    with Image.open(directory/"shape.png") as im:
        image=np.array(im.convert("L"))
    frames=np.load(directory/"motion.npy",allow_pickle=False)
    if (len(text.split())!=3 or not all(len(q)==5 for q in text.split())
            or image.shape!=(24,24) or frames.shape!=(12,14,14) or frames.dtype!=np.uint8):
        raise ValueError("packet shape")
    return text,audio,image,frames


def infer(raw,params,engine=None,commit=False):
    sites,enc,direct,a,b,indices=params
    t0=time.perf_counter_ns()
    def low(j):
        if j==0 and indices is not None:
            from spelling import sketch
            return sketch(raw[0])
        return cheap(raw,j,3,sites)
    draft=np.stack([read(enc[0][j],low(j)[None])[0] for j in range(4)])[None]
    seen=[]
    def fetch(j):
        if j in seen or len(seen)>=2:
            raise ValueError("illegal action")
        seen.append(j)
        x=extract(raw)[0] if j==1 else encode(raw,j,True)
        return read(enc[1][j],x[None])
    def choose(x,m,exclude=None):
        legal=[j for j in range(4) if j!=exclude]
        if engine is None:
            return legal[int(read(m,x).argmin())]
        dot,pick,meas=engine
        before=meas["near_tie"]
        choice=decide(x,m,exclude,dot,pick,meas)
        if meas["near_tie"]!=before:
            # Rank is uncertain at Q24. Recompute the unrounded affine comparison.
            return legal[int(read(m,x).argmin())]
        return choice
    x=signature(draft)
    if commit:
        i,j=PAIRS[read(direct,x).argmin()]
        u=fetch(i)
    else:
        i=choose(x,a)
        u=fetch(i)
        j=choose(signature(draft,i,u),b[i],i)
    draft[0,i]=u[0]
    draft[0,j]=fetch(j)[0]
    return dict(inferred=draft[0].argmax(1).tolist(),reads=seen,controller_ns=time.perf_counter_ns()-t0)


def phrase(code):
    lookup=bank(True)
    for r in map(json.loads,(ROOT/"last.jsonl").read_text().splitlines()):
        if "scene" in r:
            lookup[tuple(r["scene"])]=r["text"]
    if tuple(code) not in lookup:
        return fallback(code),"grammar"
    text=lookup[tuple(code)]
    if parse(text)!=list(code):
        raise ValueError("language readout mismatch")
    return text,"cached_qwen"


def run():
    cli=argparse.ArgumentParser()
    cli.add_argument("--weights",type=Path,default=ROOT/"controller.npz")
    cli.add_argument("--fit",action="store_true")
    cli.add_argument("--stratified",action="store_true",help="fit with entropy-ranked text positions")
    cli.add_argument("--input",type=Path)
    cli.add_argument("--case",type=int,choices=range(64),default=47)
    cli.add_argument("--out",type=Path)
    cli.add_argument("--hia",type=Path)
    cli.add_argument("--commit",action="store_true")
    args=cli.parse_args()
    if args.fit:
        save(args.weights,args.stratified)
        return
    if args.stratified:
        cli.error("use --weights to select the fitted architecture for inference")
    if args.out is None or (args.commit and args.hia):
        cli.error("use --out for inference and choose only one of --commit and --hia")
    i=args.case if args.input is None else 0
    packet=read_packet(args.input) if args.input is not None else observation(TE[i],40000000+i)
    params=restore(args.weights)
    with ExitStack() as stack:
        log={}
        engine=None
        if args.hia:
            stats=dict(dots=0,near_tie=0,switches=0,max_abs=0.)
            engine=(*native(args.hia,Path(stack.enter_context(TemporaryDirectory())),log),stats)
        result=infer(packet,params,engine,args.commit)
        if engine:
            result["native"]=dict(**stats,choices=log["machine"])
    code=result["inferred"]
    text,result["language"]=phrase(code)
    result["weights_sha256"]=hashlib.sha256(args.weights.read_bytes()).hexdigest()
    result["controller"]="precommit" if args.commit else "feedback"
    result["render"]=render((i,tuple(code),text),args.out,960,24)
    out=args.out/str(i)
    from verify import audit
    check=audit(out)
    if not check["valid"] or check["decoded"]!=code:
        raise ValueError("delivery failed")
    result["media"]=check
    (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    run()
