"""Train-only E5 projection; publish bounded public CC BY 3.0 derivatives."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import sys
import zlib
import numpy as np

from clinc_panel import SIZES,TRAIN,extract
from massive_data import PIECE,unpack
from massive_encoder import VERSION,load
from massive_panel import body,require
from massive_second import encode


def reduce(x,n):
    require(np.isfinite(x).all() and 63<n<len(x),"embedding set")
    centered=x-x[:n].mean(axis=0)
    norm=np.linalg.norm(centered,axis=1,keepdims=True)
    require((norm>0).all(),"norm")
    a=centered*(4/norm)
    cov=a[:n].T@a[:n]
    eig,axes=np.linalg.eigh(cov)
    require(eig[-63]>1e-7,"projection rank")
    directions=axes[:,-63:][:,::-1].copy()
    for col in directions.T:
        left=a[:n]@col
        if left[np.argmax(abs(left))]<0:
            col*=-1
    require(np.max(abs(directions.T@directions-np.eye(63)))<1e-10,"orthogonal")
    z=np.rint((a@directions)*31)
    require(np.isfinite(z).all() and np.max(abs(z))<=124,"coordinate")
    return z.astype(np.int8),sha256(directions.astype("<f8").tobytes()).hexdigest()


def save(out,stem,x):
    raw=x.tobytes()
    stored=zlib.compress(raw,9)
    info=dict(file=stem+".z",stored_bytes=len(stored),shape=list(x.shape),
              unpacked_sha256=sha256(raw).hexdigest(),stored_sha256=sha256(stored).hexdigest())
    for j in range(0,len(stored),PIECE):
        chunk=stored[j:j+PIECE]
        row=[j,sha256(chunk).hexdigest(),b64encode(chunk).decode("ascii")]
        with (out/(stem+"_%02d.json"%(j//PIECE))).open("xb") as f:
            f.write(body(row)+b"\n")
    require(unpack(out,stem,info,x.shape,"i1",True).tobytes()==raw,"readback")
    return info


def run(src,model,out):
    meta,texts,_=extract(src)
    network,tok,versions=load(model)
    groups,profiles=[],[]
    k=0
    for n in SIZES:
        x,counts=encode(texts[k:k+n],tok,network)
        print(k,counts,flush=True)
        groups.append(x)
        profiles.append(counts)
        k+=n
    require(k==len(texts),"extent")
    names,counts=encode([name.replace("_"," ") for name in meta["actions"]],tok,network)
    z,axes=reduce(np.vstack([*groups,names]),TRAIN)
    out.mkdir()
    packet=dict(manifest=meta,versions=versions,encoder=VERSION,axes=axes,profiles=profiles+[counts],
                features=save(out,"clinc_x",z))
    with (out/"clinc_inputs.json").open("xb") as f:
        f.write(body(packet)+b"\n")
    print("ok",z.shape,packet["features"],flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
