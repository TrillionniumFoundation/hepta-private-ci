"""Read pinned results from byte streams or from the repository's bounded JSON pieces."""
from base64 import b64decode,b64encode
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np

from massive_capture import PANEL,TOTAL,N,DIM,menu,reconstruct
from massive_panel import LANG,SPLITS,body,digest,flatten,require

ROOT = Path(__file__).resolve().parent
KEYS = "sqm"
FRONT = N+472
PIECE = 33000
META = {"s":"b356f8b371208f17661a2f362a6ad7d96b052afc694af471f00bda0b2000e9e3","q":"ee411323b8925a4221d44948a93a88f1384faec0a2a49c0085362e76613866f6","m":"cdf7aad045496ea3b714f5fd689b5cb96a365f74d865f0e7e65ba6e138763410"}


def checked(path,pin):
    b = path.read_bytes()
    require(sha256(b).hexdigest()==pin,"digest "+path.name)
    return json.loads(b)


@dataclass(frozen=True)
class Task:
    doc:dict
    examples:list
    action:np.ndarray
    peer:np.ndarray
    owner:np.ndarray
    groups:list
    repeated:np.ndarray


def catalog(path=ROOT):
    doc = checked(Path(path)/"massive_panel.json",PANEL)
    examples = flatten(doc)
    require(len(examples)==TOTAL and tuple(doc["locales"])==LANG,"layout")
    require([t[0] for t in examples]==["train"]*N+["dev"]*(FRONT-N)+["test"]*(TOTAL-FRONT),
            "partition")
    labels = np.array([t[3] for t in examples],dtype=np.int64)
    languages = np.array([t[2] for t in examples],dtype=np.int64)
    owner = np.array(doc["owners"],dtype=np.int64)
    require(owner.shape==(60,) and len(doc["domains"])==18 and set(owner)==set(range(18)),"actions")
    require(doc["normalized"]==doc["exact"] and doc["exact"].count("1")==2,"duplicates")
    repeated = np.zeros(TOTAL,dtype=bool)
    repeated[FRONT:] = [v=="1" for v in doc["exact"]]
    for left,right,width in ((N,FRONT,4),(FRONT,TOTAL,10)):
        for i in range(left,right,width):
            block = examples[i:i+width]
            require(len({t[1] for t in block})==1 and [t[2] for t in block]==list(range(width))
                    and len({t[3] for t in block})==1,"aligned block")
    return Task(doc,examples,labels,languages,owner,menu(doc)[1],repeated)


def parts(folder,stem,length):
    buf = bytearray()
    expected = []
    for offset in range(0,length,PIECE):
        path = folder/(stem+"_%02d.json"%(offset//PIECE))
        expected.append(path)
        x = path.read_bytes()
        row = json.loads(x)
        j,h,s = row
        require(x==body(row)+b"\n" and type(j) is int and j==offset,"offset")
        d = b64decode(s,validate=True)
        require(b64encode(d).decode()==s and sha256(d).hexdigest()==h and
                len(d)==min(PIECE,length-offset),"chunk")
        buf.extend(d)
    require(sorted(folder.glob(stem+"_*.json"))==expected,"parts")
    return bytes(buf)


def unpack(folder,stem,record,shape,dtype,split):
    size = int(np.prod(shape))*np.dtype(dtype).itemsize
    stored = record["stored_bytes"]
    require(record["shape"]==list(shape) and record["file"]==stem+".z" and
            0<stored<size+1024,"packaging")
    pkt = parts(folder,stem,stored) if split else (folder/record["file"]).read_bytes()
    require(len(pkt)==stored and sha256(pkt).hexdigest()==record["stored_sha256"],"archive")
    z = zlib.decompressobj()
    raw = z.decompress(pkt,size+1)
    require(z.eof and not z.unused_data and not z.unconsumed_tail and len(raw)==size and
            sha256(raw).hexdigest()==record["unpacked_sha256"],"array")
    return np.frombuffer(raw,dtype=dtype).reshape(shape)


@dataclass(frozen=True)
class Capture:
    record:dict
    domain:np.ndarray
    action:np.ndarray
    features:np.ndarray
    choices:np.ndarray


def fetch(task,key,path=ROOT,split=True):
    root = Path(path)
    stem = "massive_"+key
    record = checked(root/(stem+".json"),META[key])
    require(record["key"]==key and record["panel"]==PANEL,"identity")
    def pull(role,shape,dtype="<i4"):
        return unpack(root,stem+"_"+role,record["streams"][role],shape,dtype,split)
    first = pull("domain",(TOTAL,18))
    second = pull("action",(TOTAL,2,max(map(len,task.groups))))
    x = pull("features",(TOTAL,DIM),"i1")
    require(np.max(np.abs(x.astype(int)))<=124 and (first[:,0]==0).all(),"range")
    pred,counts = reconstruct(task.doc,first,second)
    require(counts==record["calibration"] and digest(pred.tolist())==record["teacher"],"actions")
    return Capture(record,first,second,x,pred)


def dataset(path=ROOT,split=True):
    task = catalog(path)
    bank = {k:fetch(task,k,path,split) for k in KEYS}
    return task,bank


if __name__=="__main__":
    task,bank = dataset(*sys.argv[1:2],split=len(sys.argv)<3)
    for k,cap in bank.items():
        print(k,cap.record["teacher"],cap.features.shape)
