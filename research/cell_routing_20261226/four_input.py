"""Project only the public training dictionary. Each device receives one named partition."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from four_build import VOCAB
from open_decoder import BASE,body,require
from open_tasks import LETTERS,examples,extract,features,fingerprint
from open_teacher import report

CONTROL = ("gold","script","single")
TEACHER = ("free","once")


def mask(s):
    require(set(s)<=set(LETTERS[:4]) and len(s)==len(set(s)),"set")
    return sum(1<<LETTERS.index(a) for a in s)


def public():
    items = list(examples())
    vocab,_ = features(items)
    fp = fingerprint()
    require(fp["vocab"]==VOCAB and body(fp)+b"\n"==(BASE/"open_tasks.json").read_bytes(),"inputs")
    shards = {}
    for node in range(4):
        entries = vocab[node::4]
        require(len(entries)<=63,"bits")
        encoded = []
        for _,text,_ in items:
            tokens = extract(text)
            x = 1+sum(2<<j for j,t in enumerate(entries) if t in tokens)
            encoded.append(x)
        shards[node] = encoded
    return items,shards


def training(items,mode,logs=None):
    require(mode in (*CONTROL,*TEACHER) and len(items)==64 and
            all(v[0]=="train" for v in items),"boundary")
    labels = []
    for i,(_,text,goal) in enumerate(items):
        expected = mask(goal)
        if mode=="gold":
            labels.append([expected,0])
        elif mode in ("script","single"):
            labels.append([expected*int(i%3!=0 and mode=="script"),expected*int((i+1)%3!=0)])
        else:
            pair = []
            for key in ("s","q"):
                calls,end,passed,_ = logs[key][mode][i]
                require(type(passed) is bool and passed==(end=="finish" and
                        sorted(calls)==list(goal)),"verification")
                pair.append(mask(calls) if passed else 0)
            labels.append(pair)
    return labels


def packets(modes,logs=None):
    items,shards = public()
    if logs is not None:
        for key in ("s","q"):
            report(logs[key])
    accepted = {m:training(items[:64],m,logs) for m in modes}
    return [dict(view=i,profile=VOCAB,words=shards[i],train=accepted) for i in range(4)]


def locked(folder,key):
    path = Path(folder)
    lock = json.loads((path/"report.json").read_bytes())
    b = (path/"actions.json").read_bytes()
    logs = json.loads(b)
    require(lock["key"]==key and sha256(b).hexdigest()==lock["traces"] and
            report(logs)==lock["counts"],"teacher")
    return logs


if __name__=="__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(mode=0o700)
    if len(sys.argv)==2:
        packet = packets(CONTROL)
    else:
        s,q = sys.argv[2:]
        packet = packets(TEACHER,dict(s=locked(s,"s"),q=locked(q,"q")))
    for p in packet:
        (dest/f"input_{p['view']}.json").write_bytes(body(p)+b"\n")
