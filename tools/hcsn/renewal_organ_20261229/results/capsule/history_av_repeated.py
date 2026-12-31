"""Paired repeated recordings. Equal absolute windows and a causal blockwise HIA head."""
import argparse, hashlib, io, json, math, os, pathlib, runpy, wave
os.umask(0o077)
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
SOURCE = "bf27374f71132cc406ae70f4138a5403f2df3d70a351383086cd48fd23165054"
# Voice and motion curves are treated identically.
POOL = np.array([1,1,1],np.int8)
DIFF = np.array([1,0,0,-1],np.int8)
W = np.array([[1,-1,1,-1],[1,-1,-1,1]],np.int8)
OUT = np.array([1,-1],np.int8)
HIGH = np.array([6,-1],np.int8)
WEIGHTS = b"".join(m.tobytes() for m in (POOL,DIFF,W,OUT,HIGH))
TESTS = ("chance","phase","static","unprojected")

PROGRAM = """hia-asm.v1 hepta.hia.program.v9 repeated_event
fn pulse(x:i64,a:i64,b:i64,c:i64) -> (i64) effects(trap) entry(start)
block start(x:i64,a:i64,b:i64,c:i64)
  zero:i64 = const() {"value":0}
  one:i64 = const() {"value":1}
  neg:i64 = int.sub.checked(zero,one)
  ma:bool = compare.lt(x,a)
  pa:bool = compare.lt(a,x)
  mb:bool = compare.lt(x,b)
  pb:bool = compare.lt(b,x)
  mc:bool = compare.lt(x,c)
  pc:bool = compare.lt(c,x)
  ua:i64 = select(ma,neg,zero)
  sa:i64 = select(pa,one,ua)
  ub:i64 = select(mb,neg,zero)
  sb:i64 = select(pb,one,ub)
  uc:i64 = select(mc,neg,zero)
  sc:i64 = select(pc,one,uc)
  ab:i64 = int.add.checked(sa,sb)
  abc:i64 = int.add.checked(ab,sc)
  ret(abc)
end
fn turn(now:i64,past:i64) -> (i64) effects(trap) entry(start)
block start(now:i64,past:i64)
  d:i64 = int.sub.checked(now,past)
  ret(d)
end
fn pair(x:i64,y:i64,a:i64,b:i64) -> (i64) effects(trap) entry(start)
block start(x:i64,y:i64,a:i64,b:i64)
  v:i64 = int.sub.checked(x,y)
  z:i64 = int.sub.checked(a,b)
  p:i64 = int.add.checked(v,z)
  n:i64 = int.sub.checked(v,z)
  r:i64 = int.mul.checked(p,p)
  s:i64 = int.mul.checked(n,n)
  t:i64 = int.sub.checked(r,s)
  ret(t)
end
fn high(total:i64,coarse:i64) -> (i64) effects(trap) entry(start)
block start(total:i64,coarse:i64)
  m:i64 = const() {"value":6}
  all:i64 = int.mul.checked(m,total)
  d:i64 = int.sub.checked(all,coarse)
  ret(d)
end
"""


def check(value,msg="event contract"):
    if not value:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(name,digest):
    p = ROOT/name
    check(p.is_file() and not p.is_symlink() and sha(p.read_bytes())==digest)
    return runpy.run_path(str(p))


src = load("history_av_repeated_source.py",SOURCE)


class Hia:
    def __init__(self,path):
        z = load("history_rls_q23_hia.py","778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
        self.compiler = z["deps"](path)
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine,execute_program
        self.f = assemble_program(PROGRAM)
        self.vm = _Machine(self.f,1_000_000,4096,None,256)
        self.public = self.calls = 0
        for name,values in [("pulse",[0,0,0,0]),("pulse",[2**38,0,1,2]),("pulse",[0,2**38,1,2]),
                            ("turn",[-3,3]),("turn",[3,-3]),("pair",[-36,36,36,-36]),
                            ("pair",[36,-36,36,-36]),("high",[3456,-20736])]:
            check(self.call(name,*values)==execute_program(self.f,name,values)["result"])
            self.public += 1

    def call(self,name,*values):
        self.calls += 1
        return self.vm.invoke(self.vm.functions[name],tuple(map(int,values)))[0]

    def pair(self,values):
        check(np.max(np.abs(values))<=72)
        score = self.call("pair",*values)
        check(score==int(((W@values)**2)@OUT))
        return score

    def receipt(self):
        return dict(compiler=self.compiler,steps=self.vm.steps,calls=self.calls,public=self.public,
                    program_sha256=sha(PROGRAM.encode()),weights_sha256=sha(WEIGHTS))


class Increment:
    """Sequential head. Exactly four input scalars arrive at each step."""
    def __init__(self,h):
        self.h = h
        self.samples = []
        self.pulses = []
        self.block = []
        self.prefix = []
        self.score = 0
        self.raw = 0

    def push(self,current):
        check(current.shape==(4,) and current.dtype==np.int64 and np.all((0<=current)&(current<=2**38)))
        self.samples = (self.samples+[current.copy()])[-4:]
        if len(self.samples)<4:
            return None
        history = np.array(self.samples[::-1])
        pulse = np.array([self.h.call("pulse",*row) for row in history.T],np.int64)
        check(np.array_equal(pulse,POOL@np.sign(history[0]-history[1:])))
        self.pulses = (self.pulses+[pulse])[-4:]
        if len(self.pulses)<4:
            return None
        past = self.pulses[0]
        z = np.array([self.h.call("turn",i,j) for i,j in zip(pulse,past)],np.int64)
        check(np.array_equal(z,DIFF@np.array(self.pulses[::-1])) and np.max(np.abs(z))<=6)
        self.block.append(z)
        self.raw += self.h.pair(z)
        if len(self.block)==6:
            coarse = self.h.pair(np.sum(self.block,axis=0))
            refined = self.h.call("high",self.raw,coarse)
            check(refined==int(HIGH@np.array([self.raw,coarse])))
            self.score += refined
            self.prefix.append(self.score)
            self.raw = 0
            self.block = []
        return z


def centered(x):
    return (x[:,None,:]>x[None,:,:]).sum(1)-(x[:,None,:]<x[None,:,:]).sum(1)


def decision(x):
    return .5+.5*float(np.sign(x))


def curves(block,h,shift):
    raw = coarse = fine = 0
    for b in block.reshape(3,6,4):
        u = b.copy()
        u[:,2:] = np.roll(b[:,2:],shift,axis=0)
        value = sum(h.pair(row) for row in u)
        total = h.pair(u.sum(axis=0))
        diff = h.call("high",value,total)
        x,y = u[:,0]-u[:,1],u[:,2]-u[:,3]
        check(diff==4*(6*int(x@y)-int(x.sum()*y.sum())))
        raw += value
        coarse += total
        fine += diff
    return raw,coarse,fine


def evaluate(x,h):
    check(x.shape==(24,4) and x.dtype==np.int64)
    stream = Increment(h)
    turn = []
    for row in x:
        z = stream.push(row)
        if z is not None:
            turn.append(z)
    series = np.stack(turn)
    check(series.shape==(18,4) and len(stream.prefix)==3)
    phase = [curves(series,h,j) for j in range(6)]
    raw,coarse,match = phase[0]
    check(sum(p[2] for p in phase)==0 and all(p[1]==coarse for p in phase))
    check(stream.score==match and 6*raw==match+coarse)
    levels = centered(x)
    static = sum(h.pair(row) for row in levels)
    width = (24*x>x.sum(axis=0)).sum(axis=0)
    return dict(fine=decision(match),unprojected=decision(raw),static=decision(static),
                phase=sum(decision(p[2]) for p in phase[1:])/5,
                coarse=decision(coarse),active_width=decision(h.pair(width)),
                duration=decision(h.pair(np.full(4,24,np.int64))),
                prefix_12=decision(stream.prefix[0]),prefix_18=decision(stream.prefix[1]),
                tie=float(match==0))


def infer(repetitions,h):
    check(len(repetitions)==2 and all(len(s)==2 for s in repetitions))
    results = []
    for j in range(2):
        v,a = repetitions[0][j]
        w,b = repetitions[1][j]
        results.append(evaluate(np.stack([v,w,a,b],axis=1),h))
    main,warp = results
    main.update(warp=warp["fine"],warp_static=warp["static"],warp_unprojected=warp["unprojected"])
    return main

def sensor_test():
    def pcm(channels,extension,noise):
        signal = np.arange(115200+extension,dtype=np.int64)%521-260
        if noise:
            signal[:52800] = 29000
            signal[110400:] = -29000
        b = io.BytesIO()
        with wave.open(b,"wb") as f:
            f.setparams((channels,2,48000,0,"NONE","uncompressed"))
            f.writeframes(np.repeat(signal.astype("<i2"),channels).tobytes())
        return src["audio"](b.getvalue())
    a = pcm(1,0,False)
    for variant in (pcm(2,0,False),pcm(1,10000,True),pcm(2,20000,True)):
        check(np.array_equal(variant,a))
    def track(extension,noise):
        rows = ["timestamp,confidence,x_48,y_48,x_54,y_54,x_62,y_62,x_66,y_66"]
        for j in range(80+extension):
            v = j%5
            if noise and (j<33 or j>=69):
                v = 50
            rows.append("%.8f,1,0,0,40,0,0,0,0,%d"%(j/30,v))
        return src["visual"](("\n".join(rows)+"\n").encode())
    v = track(0,False)
    check(np.array_equal(v,track(30,True)))
    check(np.array(a).shape==np.array(v).shape==(2,24))
    check(not np.array_equal(a[0],a[1]) and not np.array_equal(v[0],v[1]))
    return dict(equal_length=True,changed_tails_invariant=True,duplicated_channel_invariant=True)


def combine(actor_rows):
    check(len(actor_rows)==5)
    # Each person contributes two within-statement repetition pairs.
    grouped = []
    for pair in actor_rows:
        check(len(pair)==2)
        grouped.append({k:sum(z[k] for z in pair)/2 for k in pair[0]})
    summary = dict(n=5,pairs=10,sums={k:math.fsum(row[k] for row in grouped) for k in grouped[0]})
    tests = {}
    for key in TESTS:
        diffs = [r["fine"]-(.5 if key=="chance" else r[key]) for r in grouped]
        p = sum(x>1e-12 for x in diffs)
        n = sum(x< -1e-12 for x in diffs)
        tests[key] = [p,n,len(diffs)-p-n]
    summary["tests"] = tests
    return summary


def synthetic(h):
    rng = np.random.default_rng(440823)
    samples = rng.integers(0,1024,size=(24,4),dtype=np.int64)
    # Identical prefixes must be consistent under changes to future bins.
    for end in (12,18,24):
        results = []
        for j in (0,1):
            data = samples.copy()
            if j:
                data[end:] = 0
            stream = Increment(h)
            for row in data:
                stream.push(row)
            results.append(stream.prefix[:(end-6)//6])
        check(results[0]==results[1])
    for _ in range(8):
        x = rng.integers(0,64,size=(24,4),dtype=np.int64)
        a = evaluate(x,h)
        b = evaluate(x[:,[0,1,3,2]],h)
        # Strictly increasing, channel-specific transformations preserve signs.
        y = x**2+np.arange(4)
        c = evaluate(y,h)
        for tag in ("fine","unprojected","static","coarse","phase","prefix_12","prefix_18"):
            check(a[tag]==c[tag] and abs(a[tag]+b[tag]-1.)<1e-12)
        u = rng.integers(-6,7,size=(18,4),dtype=np.int64)
        offsets = np.repeat(rng.integers(-4,5,size=(3,4),dtype=np.int64),6,axis=0)
        check(curves(u,h,0)[2]==curves(u+offsets,h,0)[2])
    x = np.arange(24,dtype=np.int64)
    ramp = np.stack([x,x[::-1],x,x[::-1]],axis=1)
    y = evaluate(ramp,h)
    check(y["fine"]==.5 and y["static"]==1. and y["duration"]==.5)
    # Explicit activity with known perfect pairing, then replace the audio order.
    s = rng.integers(0,128,size=(24,2),dtype=np.int64)
    z = np.column_stack([s,s])
    check(evaluate(z,h)["fine"]==1. and evaluate(z[:,[0,1,3,2]],h)["fine"]==0.)
    check(combine([[y,y] for _ in range(5)])["tests"]["chance"]==[0,0,5])
    return dict(seed=440823,prefixes=[12,18,24],paired_reversal=True,monotone_intensity=True,
                coarse_invariance=True,pure_ramp_tie=True,sensor_contract=sensor_test())


def write(out,h,data):
    data.update(program_sha256=sha(pathlib.Path(__file__).read_bytes()),source_sha256=SOURCE,
                hia=h.receipt())
    raw = json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    with out.open("xb") as f:
        f.write(raw)
    print("group receipt",out.name,len(raw),sha(raw),flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",type=pathlib.Path,required=True)
    p.add_argument("--mode",choices=["synthetic","public"],required=True)
    p.add_argument("--output",type=pathlib.Path,required=True)
    p.add_argument("--emit",action="store_true")
    p.add_argument("--blocks",type=int,nargs="+",default=[0,1,2,3])
    args = p.parse_args()
    for suffix,data in ((".i8",WEIGHTS),(".hepta",PROGRAM.encode())):
        path = pathlib.Path(__file__).with_suffix(suffix)
        if args.emit:
            check(args.mode=="synthetic")
            with path.open("xb") as f:
                f.write(data)
        check(path.read_bytes()==data)
    if args.mode=="synthetic":
        h = Hia(args.hia_deps)
        write(args.output,h,synthetic(h))
        return
    check(args.output.is_dir() and sorted(set(args.blocks))==args.blocks and set(args.blocks)<=set(range(4)))
    paths = {i:args.output/("history_av_repeated_%d.json"%i) for i in args.blocks}
    check(not any(p.is_symlink() or p.exists() for p in paths.values()))
    reader = src["Data"]()
    for block in args.blocks:
        h = Hia(args.hia_deps)
        reader.seal = hashlib.sha256()
        before = reader.received
        rows = [[infer(pair,h) for pair in reader.collect(person)] for person in range(5+5*block,10+5*block)]
        report = dict(block=block,summary=combine(rows),source=reader.receipt(),
                      member_request_bytes=reader.received-before,segments=20)
        write(paths[block],h,report)


if __name__=="__main__":
    main()
