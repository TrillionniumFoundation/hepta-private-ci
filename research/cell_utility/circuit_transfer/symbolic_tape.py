"""A temporary text-free representation of a pinned public simulator for CPU replay."""
import base64
from hashlib import sha256
import json
import lzma
from pathlib import Path
from types import SimpleNamespace


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def bits(v):
    require(len(v)==64 and set(v)<={0,1},"input bits")
    return sum(int(b)<<j for j,b in enumerate(v))


def values(n):
    require(type(n) is int and 0<=n<1<<64,"unsigned")
    return tuple((n>>j)&1 for j in range(64))


def row(p):
    return [bits(p.step.x),bits(p.feedback),list(p.history),p.event.name]


def unpack(row,task):
    import feature_gap_fit as f
    left,right,names,label = row
    hist = tuple(names)
    last = f.e.bin_name(hist[-1]) if hist else None
    seen = sum(1<<i for i in set(map(f.e.bin_name,hist)) if i is not None)
    event = f.e.Event(SimpleNamespace(source=task,x=values(left)),last,seen,label)
    return f.Packet(event,hist,bytes(values(right)))


def wire(obj):
    return json.dumps(obj,separators=(",",":"),sort_keys=True).encode("ascii")


def pack(obj):
    return base64.b64encode(lzma.compress(wire(obj),preset=3)).decode("ascii")


def open_public(data):
    return json.loads(lzma.decompress(base64.b64decode(data,validate=True)))


def export(tele,folder,domain,mode):
    import feature_gap_fit as f
    src = f.modes.sources()
    td = f.td
    corpus = td.archive(tele)
    tasks = {key:i for i,key in enumerate(sorted(corpus[0]))}
    split,groups,examples = {},[],{}
    for topic in td.TOPICS:
        study = td.partition(corpus,topic)
        split[topic] = [[tasks[x] for x in block] for block in study.blocks]
        groups = [study.cluster[x] for x in sorted(tasks)]
    for teacher in f.e.TARGETS:
        bank = f.read(folder,src[domain,mode,teacher],teacher)
        rows = [[list(map(row,bank[k,t])) for t in range(4)] for k in sorted(tasks)]
        examples[teacher] = rows
    return dict(format=1,split=split,groups=groups,examples=examples,domain=domain,mode=mode)


def read(path):
    return open_public(Path(path).read_text("ascii").strip())


def training(tape,topic,target,n=128,recipe="even"):
    import feature_gap_fit as f
    require(tape["domain"]=="ordinary" and tape["mode"]=="no-user","train panel")
    other, = set(f.e.TARGETS)-{target}
    order = {"own":(target,target),"other":(other,other),
             "even":(target,other),"odd":(other,target)}[recipe]
    pool = sorted(tape["split"][topic][0])
    seq = [(k,j) for j in range(4) for k in pool][:n]
    require(len(seq)==n,"budget")
    for i,(k,j) in enumerate(seq):
        yield tape["examples"][order[i%2]][k][j]


def evaluation(tape,topic,target,block=2):
    require(block in (1,2),"validation or test")
    groups = dict(enumerate(tape["groups"]))
    rows = [unpack(row,k) for k in sorted(tape["split"][topic][block])
            for ep in tape["examples"][target][k] for row in ep]
    return groups,rows


def play(tape):
    import feature_gap_fit as f
    for topic in f.td.TOPICS:
        for target in f.e.TARGETS:
            episodes = training(tape,topic,target)
            yield topic,target,[[unpack(v,j) for v in ep] for j,ep in enumerate(episodes)]


def identify(tape):
    return dict(domain=tape["domain"],mode=tape["mode"],sha=sha256(wire(tape)).hexdigest(),
                tasks=len(tape["groups"]),n=sum(len(ep) for tasks in tape["examples"].values()
                                               for task in tasks for ep in task))


if __name__=="__main__":
    import sys
    tele,folder,domain,mode = sys.argv[1:]
    print(pack(export(Path(tele),Path(folder),domain,mode)))
