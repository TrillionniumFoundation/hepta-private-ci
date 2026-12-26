"""Read fixed numerical packets and solve all nonempty subsets separately."""
from base64 import b64decode,b64encode
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from host_pack import get,bytes_for
from host_peer import D,STAT,SCALE,frame,unwrap,valid


def deliver(table,rank,packet,stage,bindings):
    valid(isinstance(rank,int) and rank in range(4) and stage in (0,2))
    unwrap(packet,stage,rank,bindings[rank])
    if rank in table:
        valid(table[rank]==packet)
        return False
    table[rank] = bytes(packet)
    return True


def collect(folder,stage,bindings):
    packets = [b64decode((folder/f"{j}.b64").read_bytes().strip(),validate=True) for j in range(4)]
    previous = None
    for order in ([0,1,2,3],[3,1,2,0]):
        table = {}
        for j in order:
            valid(deliver(table,j,packets[j],stage,bindings))
            valid(not deliver(table,j,packets[j],stage,bindings))
        out = finish(table)
        if previous is not None:
            valid(previous==out)
        previous = out
    return previous


def finish(table):
    valid(sorted(table)==list(range(4)))
    return [table[j] for j in range(4)]


def solve(G,b):
    mat = 4*np.eye(D)+G
    w = np.linalg.solve(mat,b)
    packed = np.rint(w*SCALE)
    valid(np.isfinite(packed).all() and np.max(np.abs(packed))<2**31)
    # Check half-integer distance against the minimum-curvature residual bound
    # entirely in scaled integer arithmetic, using a finer solution as witness.
    scale = 1<<88
    M = G.astype(object)+4*np.eye(D,dtype=np.int64).astype(object)
    rhs = b.astype(object)*scale
    witness = np.array([round(float(z)*scale) for z in w],dtype=object)
    for _ in range(2):
        r = M@witness-rhs
        delta = np.linalg.solve(mat,r.astype(float))
        witness -= np.array([round(float(d)) for d in delta],dtype=object)
    r = M@witness-rhs
    margin = min((1<<63)-abs(z-(int(q)<<64)) for z,q in zip(witness,packed,strict=True))
    valid(margin>0 and sum(int(x)**2 for x in r)<16*margin**2)
    return packed.astype("<i4")


def stats(train,folder):
    pins = [sha256(bytes_for(train,i)).digest() for i in range(4)]
    messages = collect(folder,0,pins)
    matrices = np.zeros((4,2,D,D),np.int64)
    y = np.zeros((4,2,D),np.int64)
    tri = np.triu_indices(D)
    for i,msg in enumerate(messages):
        body = unwrap(msg,0,i,pins[i])
        counts = np.frombuffer(body,"<u2").reshape(2,STAT)
        for h in range(2):
            matrices[i,h][tri] = counts[h,:-D]
            matrices[i,h][tri[::-1]] = counts[h,:-D]
            y[i,h] = counts[h,-D:]
    return messages,matrices,y


def verify_stats(train,g,b):
    for i in range(4):
        for h in range(2):
            use = (train.source%4==i)&(train.held==h)
            x = train.x[use].astype(np.float64)
            valid(np.array_equal(x.T@x,g[i,h]) and np.array_equal(x.T@train.y[use],b[i,h]))


def assemble(messages,g,b):
    total = g[:,0].sum(0)
    models = [solve(total,g[i,0,:,64]) for i in range(4)]
    for mask in range(1,16):
        take = [i for i in range(4) if mask&(1<<i)]
        models.append(solve(g[take,0].sum(0),b[take,0].sum(0)))
    weights = np.stack(models)
    msg = frame(1,255,sha256(b"".join(messages)).digest(),weights.tobytes())
    return weights,msg


def main(root,folder,index):
    train = get(root,"train")
    messages,g,b = stats(train,folder/("fourstats"+index))
    verify_stats(train,g,b)
    weights,broadcast = assemble(messages,g,b)
    (folder/("candidates"+index+".b64")).write_bytes(b64encode(broadcast))
    print(index,len(broadcast),sha256(broadcast).hexdigest())


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
