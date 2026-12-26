"""Relay and verify public training frames. Store only aggregate reports in the repository."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

from route_worker import LENGTH,ZERO,canonical,make,request,require,routes,shard,unpack,worker
from integer_verify import D,Block


def parents(packets):
    return {p:sha256(b).hexdigest() for p,b in packets.items()}


def receive(rank,ids,phase,packets,out):
    names = {s+str(rank) for s in routes(phase-1,str(rank))}
    require(names==set(out),"responses")
    result = {}
    for p,body in out.items():
        raw = b64decode(body,validate=True)
        before = sha256(packets[p[:-1]]).hexdigest() if len(p)>1 else ZERO
        unpack(ids,p,before,raw)
        result[p] = raw
    return result


def replay(parts,ids,packets):
    batch = []
    for raw in parts:
        batch.append([Block(*zip(*episode,strict=True)) for episode in shard(raw)])
    def reconstruct(sequence):
        q = [0]*D
        h = ZERO
        for rank,ch in enumerate(sequence):
            for b in batch[int(ch)]:
                b.apply(q)
            value = make(ids,sequence[:rank+1],h,q)
            h = sha256(value).hexdigest()
        return value
    verified = 0
    for p,v in packets.items():
        require(reconstruct(p)==v,"independent history")
        verified += 1
    removed = []
    for p in routes(3):
        for j in range(3):
            left = p[:j]+p[j+1:]
            require(reconstruct(left)==packets[left],"withdrawal")
            removed.append(left)
    require(verified==40 and len(removed)==72 and set(removed)==set(routes(2)),"coverage")
    return dict(cold=verified,withdrawals=len(removed),survivors=len(set(removed)))


def report(meta,packets,scores,checks):
    def add(rows):
        return [sum(x) for x in zip(*rows,strict=True)]
    pos = sum(s["positive"] for s in scores)
    neg = sum(s["positions"] for s in scores)-pos
    require((pos,neg)==(164,66),"held labels")
    def card(v):
        return dict(false_call=v[0],miss=v[1],perfect=v[2],balanced=1-(v[0]/neg+v[1]/pos)/2)
    fixed = {k:card(add([s["pooled"][k] for s in scores])) for k in scores[0]["pooled"]}
    require(fixed["last"]==fixed["mean1"],"terminal pooled baseline")
    variants = {}
    for depth in (1,2,3):
        byrank = [[s["per"][p] for p in routes(depth,str(i))] for i,s in enumerate(scores)]
        variants[str(depth)] = [card(add(rows)) for rows in zip(*byrank,strict=True)]
    total_out = 40
    total_in = 12+24+4*15
    return dict(partition=meta,hashes=parents(packets),local=checks,results=scores,summary=fixed,
                index_aligned=variants,bytes=dict(frame=LENGTH,readout=4*D,output=LENGTH*total_out,
                                                  input=LENGTH*total_in),
                paired=add([s["paired"] for s in scores]),
                disagreement=[sum(s["ambiguous"][str(j)] for s in scores) for j in (1,2,3)])


def simulate(folder):
    parts = [(folder/f"{i}.bin").read_bytes() for i in range(4)]
    meta = json.loads((folder/"public.json").read_bytes())
    ids = meta["ids"]
    packets = {}
    scores = []
    with tempfile.TemporaryDirectory() as storage:
        roots = [Path(storage)/str(j) for j in range(4)]
        for f in roots:
            f.mkdir(mode=0o700)
        for phase in (1,2,3,4):
            add = {}
            for rank in range(4):
                req = request(rank,ids,phase,packets,parents(packets))
                new,used = worker(roots[rank],parts[rank],rank,ids,req)
                old,again = worker(roots[rank],parts[rank],rank,ids,req)
                require(not used and again and new==old,"restart")
                if phase<4:
                    add.update(receive(rank,ids,phase,packets,new))
                else:
                    scores.append(new)
            packets.update(add)
    return report(meta,packets,scores,replay(parts,ids,packets))


if __name__=="__main__":
    print(json.dumps(simulate(Path(sys.argv[1])),sort_keys=True,indent=2))
