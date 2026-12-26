"""Input prefixes for call timing. Raw text never enters the feature archive."""
from array import array
from dataclasses import dataclass
import gzip
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter_ns as clock
from zlib import crc32

import numpy as np
from scipy.sparse import csr_matrix

from prefix import DOMAINS,HERE,file_bytes,partition,require

PIN = "9d42818b25d65fd79b4545fef9feffd9967b6707ff18ac187eb93e30a1bc50d3"
VOCAB = 32768
WORDS = re.compile(r"[a-z]+|[0-9]+")
TOPICS = tuple(frozenset(s.split()) for s in (
    "yes yeah yep sure okay ok correct right fine perfect great sounds",
    "no not never don won isn can t nope wrong",
    "please need want would like looking help",
    "what how why where when who which could can",
    "more else other another different alternatives instead",
    "thanks thank goodbye bye appreciate all done",
    "any anything doesn matter preference whatever either",
    "first second third last one two three four five people person",
    "it that this those them option ones same",
    "confirm confirmed confirmation proceed ahead continue go",
    "find search check show available availability get list recommend",
    "book booking reserve reservation purchase buy order schedule appointment",
    "cancel change update reschedule return refund exchange modify",
    "price much cost expensive money cheap cheapest budget dollar dollars free",
    "day date tomorrow today tonight week weekend monday tuesday wednesday thursday friday saturday sunday",
    "time am pm morning afternoon evening night arrive arrival leave departure",
    "place address location city near area destination from to between",
    "number name email phone id account code zip",
    "flight travel ticket airport train bus car hotel restaurant room",
    "need required information details provide tell give specify",
    "found have here there offer matches options available",
    "sorry cannot unable failed unfortunately nothing try"
))
require(len(TOPICS)==22, "dictionary")


def tokens(s):
    return WORDS.findall(s.lower())


def side(s,words):
    inventory = set(words)
    return ["?" in s,any(w[0].isdigit() for w in words),
            *(not inventory.isdisjoint(g) for g in TOPICS)]


def features(u,a,turns,calls):
    user,system = tokens(u),tokens(a)
    bits = [*(turns>=n for n in (1,2,3,4,6,9)),
            *(calls>=n for n in (1,2,3)),
            *(len(user)>=n for n in (2,4,8,16)),
            *(len(system)>=n for n in (5,12,22)),
            *side(u,user),*side(a,system),True]
    return bits,user,system


def lexical(user,previous):
    indices = {VOCAB}
    for p,seq in (("u:",user),("a:",previous)):
        last = None
        for word in seq:
            indices.add(crc32((p+word).encode())%VOCAB)
            if last is not None:
                indices.add(crc32((p+last+" "+word).encode())%VOCAB)
            last = word
    return sorted(indices)


def jobs(split):
    raw = (HERE/"dialogue_sources.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN, "source manifest")
    require(split in ("train","dev","test"), "split")
    return [row for row in json.loads(raw)["objects"] if row[0].startswith(split+"/")]


def read(root,spec):
    name,n,oid = spec
    path = root/name
    raw = path.read_bytes() if path.is_file() else gzip.decompress(Path(str(path)+".gz").read_bytes())
    require(len(raw)==n and sha1(b"blob %d\0"%n+raw).hexdigest()==oid, "dialogue file")
    return json.loads(raw)


def catalog(root,split):
    spec, = [r for r in jobs(split) if r[0].endswith("/schema.json")]
    return sorted(s["service_name"] for s in read(root,spec))


def pairs(dialogue):
    user,previous = None,""
    turns = calls = 0
    for row in dialogue["turns"]:
        if row["speaker"]=="USER":
            require(user is None, "expected response")
            user = row["utterance"]
        else:
            require(row["speaker"]=="SYSTEM" and user is not None, "turn sequence")
            # Finish the feature vector before looking at current system content or annotations.
            context = features(user,previous,turns,calls)
            invoked = any(frame.get("service_call") for frame in row["frames"])
            yield context,invoked,{f["service"] for f in row["frames"]}
            turns += 1
            calls += int(invoked)
            user,previous = None,row["utterance"]
    require(user is None, "dangling user")


@dataclass
class Panel:
    x: np.ndarray
    y: np.ndarray
    group: np.ndarray
    source: np.ndarray
    known: np.ndarray
    held: np.ndarray
    wide: csr_matrix


def make(root,split):
    names = catalog(root,"train")
    ids = {s:i for i,s in enumerate(names)}
    services = set(catalog(root,split))
    groups = set()
    x = bytearray()
    y = bytearray()
    meta = [array("i") for _ in range(4)]
    ptr,ind = array("i",[0]),array("i")
    for spec in jobs(split):
        if spec[0].endswith("/schema.json"):
            continue
        for row in read(root,spec):
            uid = row["dialogue_id"]
            require(uid not in groups,"duplicate dialogue")
            g = len(groups)
            groups.add(uid)
            anchor = row["turns"][0]["frames"][0]["service"]
            i = ids.get(anchor,-1)
            held = int.from_bytes(sha256(("edges-v1/"+uid).encode()).digest(),"big")%5==0
            for (bits,u,last),value,active in pairs(row):
                require(active and active<=services,"system services")
                x.extend(bits)
                y.append(int(value))
                for seq,n in zip(meta,[g,i,int(active<=ids.keys()),int(held)],strict=True):
                    seq.append(n)
                ind.extend(lexical(u,last))
                ptr.append(len(ind))
    wide = csr_matrix((np.ones(len(ind),dtype=np.float32),np.asarray(ind),np.asarray(ptr)),
                      shape=(len(y),VOCAB+1))
    return Panel(np.frombuffer(x,np.uint8).reshape(-1,65),np.frombuffer(y,np.uint8),
                 *(np.asarray(v) for v in meta),wide)


def tau(root,d):
    files = json.loads((HERE/"sources.json").read_bytes())["objects"]
    samples = []
    for f in [r for r in files if f"_{d}_" in r["name"]][:3]:
        data = json.loads(file_bytes(root,f))
        cuts = partition(d,{e["id"] for e in data["tasks"]})
        for episode in data["simulations"]:
            if cuts[episode["task_id"]][1]!="train" or episode["reward_info"]["reward"]!=1:
                continue
            turns = calls = 0
            last_user,previous = None,""
            for row in episode["messages"]:
                role = row["role"]
                if role=="user" and not row.get("tool_calls"):
                    last_user = row.get("content") or ""
                    continue
                if role=="assistant":
                    invoked = int(bool(row.get("tool_calls")))
                    if last_user is not None:
                        bits,_,_ = features(last_user,previous,turns,calls)
                        samples.append(bytes([*bits,invoked]))
                    calls += invoked
                    if row.get("content"):
                        previous = row["content"]
                if last_user is not None:
                    turns += 1
                last_user = None
    arr = np.frombuffer(b"".join(samples),np.uint8).reshape(-1,66)
    return arr[:,:-1],arr[:,-1]


def record(panel):
    return {**{k:getattr(panel,k) for k in ("x","y","group","source","known","held")},
            "indices":panel.wide.indices,"indptr":panel.wide.indptr}


def fingerprint(values):
    return {k:sha256(v.tobytes()).hexdigest() for k,v in values.items()}


def load(folder,split,expected):
    with np.load(folder/(split+".npz"),allow_pickle=False) as stream:
        data = {k:stream[k] for k in stream.files}
    require(fingerprint(data)==expected["digests"],"archive")
    ind,ptr = data.pop("indices"),data.pop("indptr")
    wide = csr_matrix((np.ones(len(ind),dtype=np.float32),ind,ptr),
                      shape=(len(data["y"]),VOCAB+1))
    return Panel(**data,wide=wide)


def stage(root,folder,split):
    start = clock()
    panel = make(root,split)
    data = record(panel)
    before = clock()
    np.savez_compressed(folder/(split+".npz"),**data)
    out = dict(digests=fingerprint(data),positions=len(panel.y),positive=int(panel.y.sum()),
               dialogues=len(np.unique(panel.group)),services=len(catalog(root,split)),
               known=int(panel.known.sum()),nonzero=panel.wide.nnz)
    require(len(load(folder,split,out).x)==len(panel.y),"round trip")
    return out,dict(extract=before-start,storage_verify=clock()-before)


def prepare(root,tau_root,folder):
    folder.mkdir(exist_ok=False)
    report = dict(manifest=PIN,program=sha256(Path(__file__).read_bytes()).hexdigest(),ns={})
    for split in ("train","dev"):
        report[split],report["ns"][split] = stage(root,folder,split)
    for d in DOMAINS:
        start = clock()
        x,y = tau(tau_root,d)
        np.savez(folder/(d+".npz"),x=x,y=y)
        report[d] = dict(positions=len(y),positive=int(y.sum()),digests=fingerprint(dict(x=x,y=y)))
        report["ns"][d] = clock()-start
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__=="__main__":
    prepare(*(Path(a).resolve() for a in sys.argv[1:]))
