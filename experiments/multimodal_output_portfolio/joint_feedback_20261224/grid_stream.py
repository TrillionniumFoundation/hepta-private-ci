"""Replay the authenticated GRID split in subject-sized batches before building the public book."""
from pathlib import Path
import numpy as np
from hashlib import sha256

from syntax_data import SPLIT,confirm,references,fetch,grammar,require
from pooled_data import quantize
from pooled import DIGEST


def blocks(root,part):
    require(part in ("train","dev"),"scope")
    old=confirm(root,part)
    refs=references(root)
    for i in SPLIT[part]:
        d,meta=fetch(root,i,refs,True)
        x=np.concatenate((d["x"],d["valid"],d["band"].reshape(-1,8,64)),2).astype(np.float32)
        y=d["y"]
        first,colors,_=grammar().panel(x,y)
        data=dict(x=x,y=y[:,216:].astype(np.float32),first=first,colors=colors,
                  text=y[:,:216].reshape(-1,8,27).argmax(2))
        yield i,quantize(data,np.arange(len(x)))


def panels(root,train_only=False):
    rng=np.random.default_rng(90271)
    result={}
    for part,take in (("train",384),("dev",768)):
        bits=[]
        people=[]
        for i,q in blocks(root,part):
            bits.append(q)
            people.append(np.full(len(q),i,int))
        raw=np.vstack(bits)
        g=np.concatenate(people)
        use=np.concatenate([rng.choice(np.flatnonzero(g==i),take,replace=False)for i in np.unique(g)])
        rng.shuffle(use)
        rest=np.setdiff1d(np.arange(len(g)),use)
        result[part]=(raw[use],g[use])
        result[part+"_more"]=(raw[rest],g[rest])
        require(len(rest)==dict(train=11732,dev=796)[part],"counts")
        if train_only:
            return result
    data=np.vstack([result[k][0]for k in ("train","dev")]).T.copy()
    require(sha256(data.tobytes()).hexdigest()==DIGEST,"paired draw")
    return result


def groups(root):
    from tree_policy import read
    import lzma,runpy,base64
    from av_data import digest
    root=Path(root)
    path=root/"tree_public.py"
    require(digest(path)==read("tree-source.json")["program"],"content")
    encoded=runpy.run_path(str(path))["PUBLIC_NUMBERS"]
    data=np.frombuffer(lzma.decompress(base64.b64decode(encoded)),np.uint8).reshape(22,-1).T
    rows,ids=panels(root,True)["train"]
    require(len(ids)==7680 and np.array_equal(rows,data[:7680]),"same training law")
    return np.unique(ids,return_inverse=True)[1]
