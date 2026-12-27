"""Independent loader for the derived arrays at ef593cece29e2701f52e49e5081eabf75ee11407."""
from base64 import b64decode
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import zlib
import numpy as np

PIN = {
    "panel":"9a57c12addfde172fa08c6af60cd93bd0ec8c3b81e1de939b0c8cf0e535d8705",
    "s":"b356f8b371208f17661a2f362a6ad7d96b052afc694af471f00bda0b2000e9e3",
    "q":"ee411323b8925a4221d44948a93a88f1384faec0a2a49c0085362e76613866f6",
    "m":"cdf7aad045496ea3b714f5fd689b5cb96a365f74d865f0e7e65ba6e138763410"}
N,D,T = 712,1184,3504


def need(ok,why):
    if not ok:
        raise ValueError(why)


def code(v):
    return json.dumps(v,separators=(",",":"),sort_keys=True,allow_nan=False)


def digest(v):
    return sha256(code(v).encode()).hexdigest()


def checked(root,k):
    raw = (Path(root)/f"massive_{k}.json").read_bytes()
    need(sha256(raw).hexdigest()==PIN[k],k)
    return json.loads(raw)


def panel(root,include_test):
    doc = checked(root,"panel")
    seen = set()
    labels,langs = [],[]
    for split,width in (("train",1),("dev",4),("test",10)):
        if not include_test and split=="test":
            break
        offsets = Counter()
        batch = []
        for idx,label in doc["ids"][split]:
            need(idx not in seen,"source reuse")
            seen.add(idx)
            for j in range(width):
                lang = j if width>1 else offsets[label]%4
                batch.append((str(idx),lang,label))
            offsets[label]+=1
        batch.sort(key=lambda x:(sha256(("massive-528c-93/"+x[0]).encode()).digest(),x[1]))
        need(digest(batch)==doc["samples"][split]["selection"],"panel")
        labels.extend(y for i,j,y in batch)
        langs.extend(j for i,j,y in batch)
    need(len(labels)==(T if include_test else D),"splits")
    return np.array(labels),np.array(langs),np.array(doc["owners"])


def read_array(root,key,name,record,shape):
    meta = record["streams"][name]
    need(list(shape)==meta["shape"],"dimensions")
    dtype = np.dtype("i1" if name=="features" else "<i4")
    size = int(np.prod(shape))*dtype.itemsize
    n = meta["stored_bytes"]
    need(0<n<size+1024,"size")
    data = bytearray()
    for start in range(0,n,33000):
        path = Path(root)/f"massive_{key}_{name}_{start//33000:02d}.json"
        offset,h,b = json.loads(path.read_bytes())
        chunk = b64decode(b,validate=True)
        need(offset==start and len(chunk)==min(33000,n-start) and sha256(chunk).hexdigest()==h,"piece")
        data.extend(chunk)
    need(sha256(data).hexdigest()==meta["stored_sha256"],"packed")
    inflater = zlib.decompressobj()
    raw = inflater.decompress(data,size+1)
    need(len(raw)==size and inflater.eof and not inflater.unused_data and
         sha256(raw).hexdigest()==meta["unpacked_sha256"],"features")
    return np.frombuffer(raw,dtype=dtype).reshape(shape)


def centered(x,ref):
    if len(ref)<2:
        return x.argmax(axis=1)
    return (len(ref)*x.astype(np.int64)-ref.sum(axis=0,dtype=np.int64)).argmax(axis=1)


def teacher(root,key,owner):
    record = checked(root,key)
    need(record["panel"]==PIN["panel"],"binding")
    raw = read_array(root,key,"domain",record,(T,18))
    menu = read_array(root,key,"action",record,(T,2,9))
    service = np.column_stack((raw.argmax(1),centered(raw,raw[:N])))
    acts = np.full(service.shape,-1)
    for i in range(18):
        options = np.flatnonzero(owner==i)
        calibration = menu[:N,1,:len(options)][service[:N,1]==i]
        need(len(calibration)==record["calibration"][i],"count")
        for j in range(2):
            mask = service[:,j]==i
            rows = menu[mask,j,:len(options)]
            need(not menu[mask,j,len(options):].any(),"padding")
            pick = centered(rows,calibration) if j else rows.argmax(axis=1)
            acts[mask,j] = options[pick]
    need(digest(acts.tolist())==record["teacher"],"teacher")
    return acts


def data(root,include_test=False):
    y,lang,owner = panel(root,include_test)
    raw = read_array(root,"m","features",checked(root,"m"),(T,63))
    x = np.column_stack((raw[:len(y)]/31.,np.ones(len(y))))
    preds = np.stack([teacher(root,k,owner) for k in "sqm"],axis=-1)
    flags = (preds[:N,:,:]==y[:N,None,None])@np.array([1,2,4])
    return x,y,lang,owner,flags,preds[:len(y)]


def admit(y,lang,flags,peers=15,sources=7,mode=1):
    need(0<peers<16 and 0<sources<8 and mode in (0,1),"selection")
    rows = np.flatnonzero(((flags[:,mode]&sources)>0)&(((1<<lang[:N])&peers)>0))
    return rows,y[rows]
