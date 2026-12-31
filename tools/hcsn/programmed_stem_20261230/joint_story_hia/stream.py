"""One separate process, two ordered streams. Child accepts bytes and lengths, never labels."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
PROGRAM="d716f42f8dea63e030d206cabf81ccdf36350e8074e2cbe83f863f332a248c56"
OBJECT="1e54c897da59bacc8a473b697c594899fea598398eced41abd20daff7ff2de5d"
MODELS={
    "2941": "33e3a07b0d8934137c069990adb25e8e07f59ac765cdd29e274ec95528a6e9b2",
    "2942": "4f293e36e5324e274f96f08d2804e39b8433dc37e986a1f197721db921d2bea0",
    "2943": "2e7e85a064015a40b823c84c63e46539c00a843f4fdc0d0dcd01db6c6a15a954",
    "2944": "cac4e0fda5198e71b4f57bcd4fea1c6c3d4c22dde77fd6b7bb17ef7284f5f74e"
}
COUNTS={"test":23638,"validation":26149}
TAG=b"STYQ4401"
ORDER=("test","validation")


def child(work):
    # This path only opens its compiler dependencies and the prescribed model files.
    # It never imports the corpus or reference scoring scripts.
    if (work/'np').exists():
        sys.path.insert(0,str(work/'np'))
    import numpy as np
    import engine_hia as h
    f=sys.stdin.buffer
    if f.read(8)!=TAG:
        raise ValueError("version")
    raw=f.read(52)
    if h.sha(raw)!=PROGRAM:
        raise ValueError("control")
    report={}
    with tempfile.TemporaryDirectory(dir=D) as folder:
        k=h.Native(work,Path(folder))
        assert k.identity["object"]==OBJECT
        models={}
        for seed,pin in MODELS.items():
            image=(work/'story31/fit01'/(seed+'.col')).read_bytes()
            w=h.Weights(raw,PROGRAM,image,pin)
            assert k.inspect(w.a,len(w.a),w.b,len(w.b))==0
            models[seed]=w
        for name in ORDER:
            owners={s:sha256() for s in MODELS}
            gaps={s:h.Q for s in MODELS}
            count=0
            while count<COUNTS[name]:
                size=struct.unpack("<H",f.read(2))[0]
                if not 1<=size<=448 or count+size>COUNTS[name]:
                    raise ValueError("width")
                # Each observation contains exactly its causal ordinal and current byte.
                pair=np.frombuffer(f.read(2*size),"u1").reshape(size,2)
                for s,w in models.items():
                    out=k.predict(w,pair[:,0],pair[:,1],2)
                    owners[s].update(out.tobytes())
                    rivals=np.partition(out[:,:256],-2,axis=1)[:,-2:]
                    gaps[s]=min(gaps[s],int((rivals[:,1]-rivals[:,0]).min()))
                count+=size
            report[name]={"n":count,"native":{s:t.hexdigest() for s,t in owners.items()},"minimum_gap_units":gaps}
    assert not f.read(1)
    return report


def parent(work):
    import verify as v
    ref=v.admitted(work)
    program,_=v.measure(work,ref)
    cmd=[sys.executable,"-IB",str(Path(__file__).resolve()),str(work),"child"]
    proc=subprocess.Popen(cmd,cwd=D,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        proc.stdin.write(TAG+program)
        lib=v.story.corpus_loader(work/"story31/corpus.py")
        chapters,_=lib.load_book(work/"story31/source.txt",ref["source"])
        for name in ORDER:
            batches=list(lib.evaluation_batches(chapters,lib.SPLITS[name],8,64))
            count=0
            widths=sorted(set(x.shape[-1] for x,_ in batches),reverse=True)
            for width in widths:
                for x,_ in batches:
                    if x.shape[-1]!=width:
                        continue
                    z=x.reshape(-1)
                    n=v.story.sizes(x)
                    assert n.shape==z.shape
                    for i in range(0,len(z),448):
                        s=slice(i,i+448)
                        req=v.np.column_stack([n[s],z[s]]).astype("u1")
                        assert req[0,0]==1
                        proc.stdin.write(struct.pack("<H",len(req))+req.tobytes())
                        count+=len(req)
            assert count==COUNTS[name]
        proc.stdin.close()
        output=proc.stdout.read()
        assert proc.wait(timeout=30)==0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    report=json.loads(output)
    previous=json.loads((D/"RESULTS.json").read_bytes())
    for name in ORDER:
        for s in MODELS:
            assert report[name]["native"][s]==previous["scores"][name]["metrics"][s]["native"]
            assert report[name]["minimum_gap_units"][s]>3
    return report


if __name__=="__main__":
    if not __debug__ or len(sys.argv) not in (2,3):
        raise SystemExit("python3 -IB stream.py WORK_ROOT")
    os.environ.update(TMPDIR=str(D),OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    work=Path(sys.argv[1]).resolve()
    if len(sys.argv)==3:
        assert sys.argv[2]=="child"
        result=child(work)
    else:
        result=parent(work)
    print(json.dumps(result,sort_keys=True,indent=2))
