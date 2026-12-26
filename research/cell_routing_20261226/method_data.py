"""Catalog-relative, causal features for service and method selection."""
from array import array
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import re

import numpy as np
from scipy.sparse import csr_matrix

from dialogue_data import TOPICS,jobs,read,tokens
from prefix import require

Q = 4096
PAST = 4
FIELDS = 5
WORDS = PAST*FIELDS*2
FLAGS = 1+2*len(TOPICS)
HISTORY = 10
WIDTH = WORDS+FLAGS+HISTORY
NONE,OUT,MULTI = -1,-2,-3


def normalize(s):
    return tuple(w for w in tokens(re.sub(r"([a-z])([A-Z])",r"\1 \2",s)) if not w[0].isdigit())


@lru_cache(65536)
def grams(w):
    s = "^"+w+"$"
    return tuple(s[j:j+4] for j in range(len(s)-3))


def terms(ws,char):
    if not char:
        return set(ws)
    return {g for w in ws for g in grams(w)}


@dataclass(frozen=True)
class Action:
    service: str
    method: str
    transactional: bool
    fields: tuple

    @property
    def pair(self):
        return self.service,self.method


def actions(schema):
    out = []
    for s in schema:
        name = s["service_name"]
        info = {k["name"]:k["description"] for k in s["slots"]}
        first = normalize(name+" "+s["description"])
        def slots(keys):
            return normalize(" ".join(k+" "+info[k] for k in sorted(keys)))
        for x in s["intents"]:
            fields = (first,normalize(x["name"]+" "+x["description"]),
                      slots(x["required_slots"]),slots(x["optional_slots"]),slots(x["result_slots"]))
            out.append(Action(name,x["name"],x["is_transactional"],fields))
    require(len(out)==len({a.pair for a in out})>2,"catalog")
    return tuple(sorted(out,key=lambda a:a.pair))


def directory(root,split):
    spec, = [t for t in jobs(split) if t[0].endswith("/schema.json")]
    return actions(read(root,spec))


def relation(catalog):
    n = len(catalog)
    r = np.zeros((n+1,n,HISTORY),np.uint16)
    for i,a in enumerate(catalog):
        for j,b in enumerate(catalog):
            same = a.service==b.service
            family = a.service.split("_")[0]==b.service.split("_")[0]
            r[i,j] = [1,same,family,a.method==b.method,i==j,a.transactional,
                      a.transactional==b.transactional,same and b.transactional,
                      same and a.transactional,family and b.transactional]
    r[-1] = 0
    return r*Q


@dataclass
class Index:
    vocab: dict
    weight: np.ndarray
    projection: np.ndarray
    char: bool

    def project(self,docs):
        ind = array("i")
        ptr = array("i",[0])
        for d in docs:
            ind.extend(sorted(self.vocab[s] for s in terms(d,self.char) if s in self.vocab))
            ptr.append(len(ind))
        indices = np.asarray(ind)
        x = csr_matrix((self.weight[indices],indices,np.asarray(ptr)),shape=(len(docs),len(self.vocab)))
        norm = np.sqrt(np.asarray(x.multiply(x).sum(axis=1)).ravel())
        values = (x@self.projection)/np.maximum(norm,1)[:,None]
        q = np.rint(Q*values)
        require(q.min()>=0 and q.max()<=Q,"cosine range")
        return q.astype(np.uint16)


def index(catalog,char):
    fields = [terms(ws,char) for a in catalog for ws in a.fields]
    vocab = {w:i for i,w in enumerate(sorted(set().union(*fields)))}
    x = np.zeros((len(vocab),len(fields)))
    for j,f in enumerate(fields):
        for t in f:
            x[vocab[t],j] = 1
    w = 1+np.log((len(fields)+1)/(1+x.sum(axis=1)))
    x *= w[:,None]
    x /= np.maximum(1,np.linalg.norm(x,axis=0))
    return Index(vocab,w,x,char)


class Encoder:
    def __init__(self,catalog):
        self.catalog = catalog
        self.views = [index(catalog,char) for char in (False,True)]
        self.flags = np.array([a.transactional for a in catalog],np.uint16)*Q

    def encode(self,contexts):
        size,n = len(contexts),len(self.catalog)
        out = np.empty((size,n,WORDS+FLAGS),np.uint16)
        for j,items in enumerate(zip(*contexts,strict=True)):
            for k,v in enumerate(self.views):
                start = (j*2+k)*FIELDS
                out[:,:,start:start+FIELDS] = v.project(items).reshape(size,n,FIELDS)
        bits = np.array([[1,*(not t.isdisjoint(words) for words in row[:2] for t in TOPICS)]
                         for row in contexts],np.uint16)
        out[:,:,WORDS:] = self.flags[None,:,None]*bits[:,None,:]
        return out


def parse(row,ids):
    calls = [(f["service"],f["service_call"]["method"]) for f in row["frames"] if f.get("service_call")]
    if not calls:
        return NONE
    if len(calls)>1:
        return MULTI
    return ids.get(calls[0],OUT)


def events(dialogue,ids):
    user,reply = None,()
    users,replies = [],[]
    last = NONE
    for row in dialogue["turns"]:
        if row["speaker"]=="USER":
            require(user is None,"response expected")
            user = normalize(row["utterance"])
            continue
        require(row["speaker"]=="SYSTEM" and user is not None,"user expected")
        context = user,reply,tuple(users),tuple(replies)
        y = parse(row,ids)
        yield context,last,y
        if y!=NONE:
            last = y if y>=0 else NONE
        users.extend(user)
        replies.extend(reply)
        user,reply = None,normalize(row["utterance"])
    require(user is None,"missing reply")


def sha(a):
    return sha256(memoryview(np.ascontiguousarray(a)).cast("B")).hexdigest()


@dataclass
class Batch:
    catalog: tuple
    base: np.ndarray
    prev: np.ndarray
    label: np.ndarray
    group: np.ndarray
    depth: np.ndarray

    def identity(self):
        fields = ("base","prev","label","group","depth")
        return dict(catalog=sha256(repr(self.catalog).encode()).hexdigest(),
                    digests={k:sha(getattr(self,k)) for k in fields},
                    n=len(self.label),m=len(self.catalog),multi=int((self.label==MULTI).sum()),
                    outside=int((self.label==OUT).sum()),calls=int((self.label!=NONE).sum()),
                    groups=len(np.unique(self.group)))


def build(root,split,only_calls):
    catalog = directory(root,split)
    ids = {a.pair:i for i,a in enumerate(catalog)}
    encoder = Encoder(catalog)
    labels,previous,groups,depths = [array("i") for _ in range(4)]
    uids,buffer,parts = set(),[],[]
    def flush():
        if buffer:
            parts.append(encoder.encode(buffer))
            buffer.clear()
    for s in jobs(split):
        if s[0].endswith("/schema.json"):
            continue
        for d in read(root,s):
            group = len(uids)
            require(d["dialogue_id"] not in uids,"duplicate")
            uids.add(d["dialogue_id"])
            for depth,(context,prior,y) in enumerate(events(d,ids)):
                if only_calls and y==NONE:
                    continue
                buffer.append(context)
                labels.append(y)
                previous.append(prior)
                groups.append(group)
                depths.append(depth)
                if len(buffer)==1024:
                    flush()
    flush()
    return Batch(catalog,np.concatenate(parts),np.asarray(previous),np.asarray(labels),
                 np.asarray(groups),np.asarray(depths))


def join(base,rel,prior,mode="full"):
    require(base.ndim==3 and base.shape[2]==WIDTH-HISTORY and len(base)==len(prior) and
            np.all((prior>=NONE)&(prior<base.shape[1])),"feature shape")
    raw = np.concatenate((base,rel[prior]),axis=2)
    if mode=="no_action":
        raw[:,:,-HISTORY:] = 0
    elif mode=="no_overlap":
        raw[:,:,:WORDS] = 0
    else:
        require(mode=="full","mode")
    return raw
