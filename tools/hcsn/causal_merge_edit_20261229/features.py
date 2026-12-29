"""Extract deterministic CPU keys from old event encodings and the unmodified native Stem."""
from pathlib import Path
import sys
import hashlib
import json
import tempfile
import time
import numpy as np

HERE = Path(__file__).resolve().parent
STEM = HERE.parent/"causal_stem_20261229"
sys.path.insert(0,str(STEM))
from stem import Stem, F, check, digest, HEADS
from program import episodes
from native import Native

TAGS = ("0.1B","0.5B","1B")
REPOS = ("Trillionnium-Chain","Hepta","HeptaTorch","hepta-runtime","HeptaKernel")
CORPUS = STEM/"commit_trial"/"commits.json"
PIN = "90177c8a746ea3fc07b8201c9e3155d355d5a084a89d976e7e1c56c155964854"
VERIFY = slice(16,20)


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def examples():
    raw = CORPUS.read_bytes()
    check(sha(raw)==PIN,"commit event source")
    records = json.loads(raw)
    # Discard the original category. Every valid timestep, including silence, is counted.
    records = [(REPOS.index(r["repo"]),r["sha"],r["events"]) for r in records]
    check(len(records)==130 and len(set(i for _,i,_ in records))==130,"commit joins")
    x = np.zeros((len(records),max(len(x) for _,_,x in records),32),dtype=F)
    used = np.zeros(x.shape[:-1],bool)
    ids,groups,seen,labels = [],[],[],[]
    prefixes = set()
    for i,(g,token,e) in enumerate(records):
        n = len(e)
        x[i,:n,:4] = e
        x[i,:n,4:8] = x[i,:n,:4]>0
        used[i,:n] = True
        mem = np.zeros(4)
        for k,y in enumerate(e):
            # The contract is half the surviving mass from strictly earlier evidence.
            labels.append(.5*.75*mem)
            mem = .75*mem+.25*np.array(y)
            groups.append(g)
            ids.append(int(sha((token+"#"+str(k)).encode())[:15],16))
            key = tuple(map(tuple,e[:k+1]))
            seen.append(key in prefixes)
            if g<4:
                prefixes.add(key)
    check(len(set(ids))==len(ids) and len(ids)==1042,"event identity")
    return x,used,np.array(ids),np.array(groups),np.array(seen),np.array(labels)


def probes():
    # 0..3 positive unit evidence, then half evidence, negative evidence, confidence only.
    # 16..39 each unrelated input channel once, row 40 all zeros.
    x = np.zeros((41,8,32),F)
    for i,v in enumerate((1,.5,-1,0)):
        a = slice(4*i,4*i+4)
        x[a,0,:4] = v*np.eye(4)
        x[a,0,4:8] = np.eye(4)
    x[16:40,0,8:32] = np.eye(24)
    u = episodes(2612297,40,8)
    u[:,:,:8] = 0
    return np.concatenate((x,u))


def subspace(keys):
    # The explicit intercept coordinate is fixed, never transformed.
    keep = np.vstack((keys[:41,0],keys[41:49,-1])).astype("d")
    _,s,v = np.linalg.svd(keep[:,:-1],full_matrices=False)
    rank = int((s>s[0]*1e-12).sum())
    protect = v[:rank].T
    impulse = (keys[:4,1:7,:-1].astype("d")-keys[40,1:7,:-1]).reshape(24,-1)
    projected = impulse-(impulse@protect)@protect.T
    _,a,t = np.linalg.svd(projected,full_matrices=False)
    p = int((a>a[0]*1e-8).sum())
    z = np.pad(t[:p].T,((0,1),(0,0)))
    check(np.max(abs(z.T@z-np.eye(p)))<1e-10 and np.max(abs(keep@z))<1e-8,"basis orthogonality")
    return keep,z,np.pad(protect,((0,1),(0,0))),s,a


def get_keys(tag,op):
    x,used,*_ = examples()
    u = probes()
    root = STEM/"results"/tag
    src = root/"weights.npz"
    m = Stem.load(src)
    check(HEADS[4]=="VERIFY" and m.materialize()==json.loads((root/"manifest.json").read_bytes()),"original")
    a,s = m.run(x,native=op)
    h = np.ascontiguousarray(a[used])
    source = dict(release=sha(src.read_bytes()),inputs=digest(x),hidden=digest(h),final=digest(s),
                  probes=digest(u),artifact=op.report["artifact_sha256"])
    del a,s
    cal,b = m.run(u,native=op)
    source.update(calibration=digest(cal),calibration_state=digest(b))
    del b
    return h,cal,source


def extract(folder):
    folder.mkdir(mode=0o700,exist_ok=False)
    timings = {}
    with tempfile.TemporaryDirectory(dir=folder) as build:
        op = Native(build)
        for tag in TAGS:
            start = time.process_time()
            t = time.monotonic()
            h,cal,src = get_keys(tag,op)
            timings[tag] = dict(cpu=time.process_time()-start,elapsed=time.monotonic()-t)
            np.savez(folder/(tag+".npz"),h=h,cal=cal,source=json.dumps(src,sort_keys=True))
            keep,z,p,s,a = subspace(cal)
            print(tag,timings[tag],h.shape,keep.shape,z.shape,p.shape,a[[0,-1]],flush=True)
    return timings


if __name__=="__main__":
    extract(Path(sys.argv[1]))
