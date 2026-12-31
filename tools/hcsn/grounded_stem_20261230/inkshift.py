"""Blind inference. All comparisons use the same hand-authored gallery; no labels or corpus flags."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
PROFILES = {"base":(0,0),"align":(1,0),"morph":(0,1),"joint":(1,1)}
GATE = "c059d80932bb29f31c1b5057aaf1aaedd1babfb337a46f3ce6113eee72f8cbeb"
PROGRAM = "09b9a9506d4d0fc29bc8b1d45b99e0b89ab99eb33536adca806b74fa1a83657e"


def need(ok, k):
    if not ok:
        raise ValueError(k)


def digest(b):
    return sha256(b).hexdigest()


def key(x):
    return json.dumps(x,sort_keys=True,allow_nan=False,separators=(",",":")).encode("ascii")


def register(raw):
    # Row/column coordinates at cell centers, same warp for paper and bank.
    x = raw.astype(float)/16
    yy,xx = np.indices((8,8),dtype=float)
    mass = np.maximum(x.sum((1,2),keepdims=True),1.e-12)
    def avg(z):
        return (x*z).sum((1,2),keepdims=True)/mass
    cy,cx = avg(yy),avg(xx)
    ry,rx = yy-cy,xx-cx
    vy = avg(ry*ry)
    shear = np.clip(.5*avg(rx*ry)/np.maximum(vy,.25),-.25,.25)
    xxdev = np.sqrt(avg((rx-shear*ry)**2))
    sx = np.clip(1.6/np.maximum(xxdev,.25),.72,1.12)
    sy = np.clip(2.15/np.maximum(np.sqrt(vy),.25),.90,1.12)
    # Invert the affine map, sample with bilinear interpolation and zero extension.
    dy = (yy-3.5)/sy
    y = cy+dy
    u = cx+(xx-3.5)/sx+shear*dy
    top,left = np.floor(y).astype("i8"),np.floor(u).astype("i8")
    batch = np.arange(len(x))[:,None,None]
    z = np.zeros_like(x)
    for i in (0,1):
        for j in (0,1):
            a,b = top+i,left+j
            valid = (a>=0)&(b>=0)&(a<8)&(b<8)
            weight = (1-np.abs(a-y))*(1-np.abs(b-u))
            z += valid*weight*x[batch,np.clip(a,0,7),np.clip(b,0,7)]
    return np.clip(z*16,0,16)


def morphology(raw):
    # A foreground of at least half ink has zero cost. All other sites start at
    # unit cost. Three min-plus steps saturate a truncated 8-neighbor distance.
    x = raw.astype(float)/16
    mask = x >= .5
    d = (~mask).astype(float)
    for _ in range(3):
        b = np.pad(d, ((0,0),(1,1),(1,1)),constant_values=1.)
        for i in (-1,0,1):
            for j in (-1,0,1):
                if i or j:
                    d = np.minimum(d, b[:,1+i:9+i,1+j:9+j]+(7 if i and j else 5)/15.)
    # Give each foreground point equal weight. A faint nonblank patch without
    # any half-ink pixels falls back to its intensity distribution.
    weights = np.where(mask.any((1,2),keepdims=True),mask.astype(float),x)
    weights /= np.maximum(weights.sum((1,2),keepdims=True),1.e-12)
    return weights.reshape(len(x),64),d.reshape(len(x),64)


def comparisons(base, raw):
    return base.features(raw),morphology(raw)


def costs(batch, references, starts):
    (features,(ink,d)) = batch
    (bank,(anchors,dist)) = references
    optical = sum(w*np.rint(4096*np.clip(1-a @ b.T,0,2)).astype("i8")
                  for w,a,b in zip((6,4,3),features,bank,strict=True))
    # Compute both directions on the same candidate template before reducing.
    spatial = np.rint(2048*(ink @ dist.T + d @ anchors.T)).astype("i8")
    return (np.minimum.reduceat(optical,starts,axis=1),
            np.minimum.reduceat(optical+8*spatial,starts,axis=1))


def geometry_controls():
    x = np.zeros((3,8,8))
    x[0,3,3]=16
    x[1,3,4]=16
    x[2,4,4]=16
    a,d = morphology(x)
    m = np.rint((a@d.T)*15).astype("i8")
    need(m.tolist()==[[0,5,7],[5,0,5],[7,5,0]],"chamfer")
    need(d[0,0]==1 and d[0,63]==1,"distance cutoff")
    need(not register(np.zeros_like(x)).any(),"blank")
    c = np.zeros_like(x)
    c[:,1:7,2:6]=16
    y = register(c)
    need(np.allclose(y,y[:,:,::-1]) and np.allclose(y,y[:,::-1,:]) and y.max()<=16,"registration")
    return dict(mask=m.tolist(),symmetry=True,paper=True)


def run(root, profile, data):
    need(digest((HERE/"audcard_gate.py").read_bytes())==GATE,"rank source")
    sys.path.insert(0,str(HERE))
    import audcard_gate as g
    for k,v in g.PINS.items():
        need(digest((HERE/k).read_bytes())==v,k)
    import audcard_predict as base
    for k,v in base.PINS.items():
        if k!="human_digit.py":
            need(digest((HERE/k).read_bytes())==v,k)
    import optical_bank as pen
    need(len(data) in (1593*64,2007*64),"rows")
    raw = np.frombuffer(data,dtype="u1").reshape(-1,8,8)
    need(raw.max()<=16,"grayscale")
    images,starts = pen.bank()
    call,log,src = g.compile_ops(root)
    need(log["program"]==PROGRAM,"rank identity")
    names = list(PROFILES) if profile=="all" else [profile]
    rows = {k:[] for k in names}
    traces = {k:sha256() for k in names}
    for align in (0,1):
        names_here = [k for k in names if PROFILES[k][0]==align]
        if not names_here:
            continue
        high = comparisons(base,register(images) if align else images)
        for offset in range(0,len(raw),32):
            x = raw[offset:offset+32]
            features = comparisons(base,register(x) if align else x)
            tables = costs(features,high,starts)
            for name in names_here:
                for input_image,vec in zip(x,tables[PROFILES[name][1]],strict=True):
                    values = vec.tolist()
                    traces[name].update(key(values)+b"\n")
                    exists = int(input_image.any())
                    r = call("rank",values+[exists,0,0,g.V_MAX])
                    i,j = sorted(range(10),key=values.__getitem__)[:2]
                    need(r==[i if exists else 10,i,values[i],values[j]],"rank")
                    rows[name].append([r[0],r[2],r[3]])
    need(log["rank"]==len(names)*len(raw) and log["denied"]==0 and log["bind"]==0,"calls")
    src.check()
    return dict(signal=digest(data),source=digest(Path(__file__).read_bytes()),vm=log,
                gallery=len(images),costs={k:v.hexdigest() for k,v in traces.items()},predictions=rows)


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode,"use -IB")
    if sys.argv[1:]==["--selftest"]:
        result = geometry_controls()
    else:
        need(len(sys.argv)==3 and sys.argv[2] in (*PROFILES,"all"),"VM_ROOT PROFILE")
        result = run(Path(sys.argv[1]),sys.argv[2],sys.stdin.buffer.read(2007*64+1))
    sys.stdout.buffer.write(key(result)+b"\n")
