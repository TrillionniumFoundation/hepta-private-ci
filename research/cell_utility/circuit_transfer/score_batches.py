"""Produce cell bundles and independently recompute the expected reply for every assigned block."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
import sparse_score as s
import sparse_replay as experiment
import score_worker as worker

check = s.check
m = experiment.m


def round_data(data,epoch,state):
    pr,w = s.weights(*experiment.model_at(data,state))
    z = s.encode_inputs(data[5][472:])
    exact = s.scores(z,pr,w)
    cells = s.owners(4)
    tag = s.version(pr,w,state,epoch,4)
    indices = [np.flatnonzero(cells==cell) for cell in range(4)]
    packets = []
    for cell,ix in enumerate(indices):
        head = s.META.pack(tag,state,cell,epoch)
        matrix = head+pr[:,ix].T.astype("<i4").tobytes()+w[:,ix].T.astype("<i4").tobytes()
        check(len(matrix)==worker.LENGTH)
        packets.append(dict(model=worker.encode(matrix),model_sha256=sha256(matrix).hexdigest(),
                            version=tag.hex(),requests={}))
    routing = {}
    for b in (8,12):
        _,low,high = s.interval(z,pr,s.quantize(w,b))
        choices = s.admit(low,high)
        edges = s.dispatch(choices,4)
        for cell,packet in enumerate(packets):
            stream = b"".join(s.REQUEST.pack(tag,int(i),cell,*z[i]) for i in np.flatnonzero(edges[:,cell]))
            packet["requests"][str(b)] = worker.encode(stream)
        routing[str(b)] = choices,edges,low,high
    return packets,routing,tag,indices,exact


def prepare(paths,out):
    data = experiment.dataset(*paths)
    docs = [dict(cell=j,waves=[]) for j in range(4)]
    for epoch,state in ((1,7),(2,3)):
        groups,*_ = round_data(data,epoch,state)
        for doc,wave in zip(docs,groups):
            doc["waves"].append(wave)
    out.mkdir(exist_ok=False)
    for j,doc in enumerate(docs):
        (out/f"send{j}.json").write_bytes(m.encode(doc)+b"\n")
    return [len(m.encode(d))+1 for d in docs]


if __name__=="__main__":
    print(prepare(list(map(Path,sys.argv[1:5])),Path(sys.argv[5])))
