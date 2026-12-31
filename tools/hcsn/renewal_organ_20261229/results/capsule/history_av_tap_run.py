"""Explicit modes for synthetic transfer and one bounded external research panel."""
import argparse,hashlib,json,runpy,tempfile,sys,os,itertools,math
from pathlib import Path
from fractions import Fraction as F
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np
P=Path(__file__).resolve().parent
SOURCE="bc062b5e469e53a70e4829d291d29c3532567bf28ee1728eef083b67f0653b38"
MODEL="0ac2dd376cb9d4262bcbe9f8eb35587d482b6db01dd4c8ade8441a07df5b348e"
def need(q):
    if not q:raise ValueError("timing experiment")
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name,h):
    p=P/name
    need(p.is_file()and not p.is_symlink()and sha(p.read_bytes())==h)
    return runpy.run_path(str(p))
source=read("history_av_tap_source.py",SOURCE)
m=read("history_av_tap.py",MODEL)
ARMS=m["ARMS"]
CONTRASTS=(("clock_error","cold","main","err"),("chance",None,"main","dir"),
           ("cold","cold","main","dir"),("carry","cold_reset","carry","dir"),
           ("reset","reset","main","dir"),("ewma","ewma","main","dir"),
           ("level","level","main","dir"),("linear","linear","main","dir"),
           ("loose","loose","main","dir"),("wrong","wrong","main","dir"),("ungated","ungated","main","dir"))
def emit(p,z):
    b=(json.dumps(z,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    p.open("xb").write(b)
    print(p.name,len(b),sha(b),flush=True)
class Material(source["Data"]):
    def segment(self,idx):
        v=source["voice"](self.member(0,idx))[0]
        u=source["mouth"](self.member(1,idx))[0]
        return np.stack((u,v))
def pack(pair):
    return np.stack([pair[r][j]for j in (0,1)for r in (0,1)],1)

def evaluate(pair,h=None):
    rows=[]
    for a,b in (pair,pair[::-1]):
        for d in range(-4,5):
            s,q=m["observe"](a,d),m["observe"](b,d)
            r=m["infer"](s,q,h)
            w=r["main"][0]
            # Different delays across utterances invalidate the common-link assumption.
            changed=m["views"](m["observe"](b,0),False)["clock"]
            z=m["direction"](changed,w)
            rows.append((d,{k:(y,round(256*abs(d-m["offset"](v))))for k,(v,y)in r.items()},z))
    need(len(rows)==18)
    return rows
def hist(pairs):
    return [[sum(x==i and y==j for x,y in pairs)for j in (-1,0,1)]for i in (-1,0,1)]
def stats(people,kind):
    selected=dict(shift=lambda d:d!=0,clean=lambda d:d==0,odd=lambda d:d%2==1)[kind]
    by_person=[[z for z in row if selected(z[0])]for row in people]
    total=list(itertools.chain.from_iterable(by_person))
    count=len(total)
    need(count==dict(shift=16,clean=2,odd=8)[kind]*len(people))
    arms={}
    for key in ARMS:
        y,e=zip(*(z[key]for _,z,_ in total))
        arms[key]=[y.count(-1),y.count(0),y.count(1),sum(e)]
    tests={}
    for key,a,b,metric in CONTRASTS:
        j=int(metric=="err")
        values=[]
        for group in by_person:
            diff=sum(z[b][j]-(0 if a is None else z[a][j])for _,z,_ in group)
            values.append(diff if j==0 else -diff)
        signs=[sum(x>0 for x in values),sum(x<0 for x in values),values.count(0)]
        match=hist([(z[b][0],z[a][0] if a else 0)for _,z,_ in total])
        tests[key]=[sum(values),*signs,match]
    # Report the case of instantaneous return to the original timing between utterances.
    original=[z["cold"][0]for row in people for d,z,_ in row if d==0]
    width=count//len(original)
    drift=hist([(u,original[j//width])for j,(_,z,u)in enumerate(total)])
    return dict(n=count,arms=arms,tests=tests,drift=drift)
def summarize(people):
    return dict(people=len(people),**{k:stats(people,k)for k in ("shift","clean","odd")})

def stamp(sensors,h):
    return dict(clock=sensors.info(),editor=h.report(),source=SOURCE,model=MODEL,runner=sha(Path(__file__).read_bytes()))
def public(args,tmp):
    need(args.output.is_dir() and not args.output.is_symlink())
    paths=[args.output/("history_av_tap_%d.json"%i)for i in range(4)]
    need(not any(p.exists() or p.is_symlink()for p in paths))
    sensors=m["Sensors"](args.lib,args.baseline,tmp)
    h=m["Compiler"](args.tools,args.hepta,tmp)
    # Mark this invocation before requests to prevent accidental duplicate starts.
    (args.output/".history_av_tap_started").open("xb").write(bytes.fromhex(MODEL))
    reader=Material()
    for i,p in enumerate(paths):
        reader.seal=hashlib.sha256()
        h.clear()
        start=reader.received
        people=[]
        for j in range(5+5*i,10+5*i):
            channels=[sensors.emit(pack(pair))for pair in reader.collect(j)]
            people.append(evaluate(channels,h))
        record=dict(block=i,summary=summarize(people),transport=reader.receipt(),member_bytes=reader.received-start)
        record.update(stamp(sensors,h))
        emit(p,record)

def synthetic(sensors,rng,lag,scale=0.):
    # Independent envelope generator state for each utterance. Shared lag before crop.
    return [sensors.emit(m["flow"]["synthetic"](rng,lag+rng.normal()*scale)[1])for _ in range(2)]
def swap(obs,order):return {k:z[:,order]for k,z in obs.items()}
def equivariance(samples,h):
    n=0
    for i,(a,b) in enumerate(samples):
        for d in (-4,-1,0,3):
            s,q=m["observe"](a,d),m["observe"](b,d)
            initial=m["infer"](s,q,h)
            for order in ([1,0,2,3],[0,1,3,2],[1,0,3,2]):
                need(m["infer"](swap(s,order),q)==initial)
                rev=m["infer"](s,swap(q,order))
                sign=1 if order==[1,0,3,2] else -1
                need(all(rev[k]==(w,sign*y)for k,(w,y)in initial.items()))
                n+=2
    return n

def edge(sensors,h):
    flat=sensors.emit(np.full((44,4),1<<38,np.int64))
    u=m["observe"](flat,0)
    need(all(z==(m["SEED"],0)for z in m["infer"](u,u,h).values()))
    t=np.arange(44,dtype=np.int64)
    x=((8<=t)&(t<=16)|(25<=t)&(t<=30)).astype(np.int64)
    y=np.roll(x,5)
    z=np.stack((x,x,y,y),1)
    src=sensors.emit(z)
    alt=sensors.emit(z*np.arange(1,5)+np.arange(5,9))
    need(all(np.array_equal(src[k],alt[k])for k in src))
    r=t%8<4
    v=r.astype(np.int64)
    a=np.roll(v,1)
    q=sensors.emit(np.stack((v,1-v,a,1-a),1))
    trial=m["infer"](m["observe"](src,0),m["observe"](q,0),h)
    need(trial["main"][1]==-1 and trial["cold"][1]==1)
    support=m["views"](m["observe"](src,0),True)
    gain={}
    for k in ("clock","reset"):
        u,Y=support[k]
        gain[k]=[float(m["signed"](u,m["direct"](w,Y)))for w in (m["SEED"],trial["main"][0])]
        need(gain[k][0]<gain[k][1])
    return dict(flat=True,affine=True,counterexample=dict(weights=trial["main"][0],gain=gain,cold=1,main=-1))
def control(args,tmp):
    sensors=m["Sensors"](args.lib,args.baseline,tmp)
    h=m["Compiler"](args.tools,args.hepta,tmp)
    seed=34061328
    rng=np.random.default_rng(seed)
    checks=edge(sensors,h)
    checks["swaps"]=equivariance([synthetic(sensors,rng,1)for _ in range(3)],h)
    report={}
    for key,scale in (("common",0.),("unstable",1.5)):
        people=[]
        for i in range(64):
            pair=synthetic(sensors,rng,rng.uniform(.25,1.75),scale)
            people.append(evaluate(pair,h if i<2 else None))
        report[key]=summarize(people)
        print(key,report[key]["shift"]["arms"],flush=True)
    emit(args.output,dict(seed=seed,checks=checks,summaries=report,**stamp(sensors,h)))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("control","public"))
    for field in ("tools","hepta","lib","baseline","output"):
        p.add_argument("--"+field,type=Path,required=True)
    args=p.parse_args()
    with tempfile.TemporaryDirectory()as folder:
        (control if args.mode=="control"else public)(args,Path(folder))
