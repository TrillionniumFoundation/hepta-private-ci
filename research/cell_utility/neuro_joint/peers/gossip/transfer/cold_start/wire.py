"""Two small sufficient statistics for a passive cold-start consumer."""
from dataclasses import dataclass

import numpy as np

from ..calendar.tree import children, roster
from ..compact.fields import N
from ..compact.version import HEADER
from ..selector import check


SCALE = 65534  # Nearest-point coding that preserves p == 1/2 exactly.
KINDS = (b"RP", b"RE", b"RB")


def counts(model):
    out = np.zeros((2,2),dtype=np.int64)
    if model is not None:
        for key,n in model.counts.items():
            out[key[0]] += (n,model.positive[key])
    return out


def smooth(table):
    return (table[...,1]+2)/(table[...,0]+4)


def code(probability):
    check(np.all((probability>=0) & (probability<=1)), "probability")
    return np.rint(probability*SCALE).astype(np.int64)


def validate(kind, direction, size, data):
    check(kind in KINDS and direction in (b"U",b"D") and 1<=size<=N, "wire role")
    check(data.dtype.kind in "iu" and (data>=0).all(), "negative or fractional")
    if direction == b"D":
        check(data.shape==(2,) and (data<=SCALE).all(), "posterior")
        if kind==b"RB":
            check(data[0]==data[1],"not blind")
    elif kind==b"RE":
        check(data.shape==(2,) and (data<=size*SCALE).all(),"posterior sum")
    else:
        check(data.shape==(2,2) and (data<=65535).all() and
              (data[:,0]>=data[:,1]).all() and data[:,0].sum()>=size,"count overflow or range")


def encode(kind,direction,active,epoch,size,data):
    check(size<=active<=N and 0<=epoch<=65535, "population or epoch")
    validate(kind,direction,size,data)
    dtype = "<u4" if kind==b"RE" and direction==b"U" else "<u2"
    body = data.astype(dtype).tobytes()
    return HEADER.pack(kind,direction,b"cold-001",active,epoch,len(body))+body


def decode(packet,kind,direction,active,epoch,size):
    expected = 8 if direction==b"U" else 4
    check(len(packet)==HEADER.size+expected, "length")
    header = HEADER.unpack_from(packet)
    check(header==(kind,direction,b"cold-001",active,epoch,expected),"channel or version")
    dtype = "<u4" if kind==b"RE" and direction==b"U" else "<u2"
    values = np.frombuffer(packet[HEADER.size:],dtype=dtype).astype(np.int64)
    if len(values)==4:
        values = values.reshape(2,2)
    check(encode(kind,direction,active,epoch,size,values)==packet, "noncanonical")
    return values


def contribution(table,kind):
    if kind==b"RE":
        return code(smooth(table))
    return table.copy()


def forecast(total,kind,size):
    if kind==b"RE":
        return np.rint(total/size).astype(np.int64)
    if kind==b"RB":
        return code(np.repeat(smooth(total.sum(axis=0)),2))
    return code(smooth(total))


def oracle(tables):
    """Audit only. No central contributor table reaches a consumer."""
    if not len(tables):
        return np.full((3,2),.5)
    pooled = tables.sum(axis=0)
    individual = code(smooth(tables))
    q = code(smooth(pooled))
    average = np.rint(individual.mean(axis=0))
    flat = code(np.repeat(smooth(pooled.sum(axis=0)),2))
    return np.stack((q,average,flat))/SCALE


@dataclass(frozen=True)
class Packet:
    priors: np.ndarray
    bill: dict


def reduce(tables,active,epoch):
    """Use existing live contributors as the ordered tree, omit val membership."""
    n = int(active.sum())
    check(tables.shape==(n,2,2),"fit source count")
    directory = roster(active,epoch)
    up,down = 0,0
    if n==0:
        return Packet(np.full((3,2),.5),
                      dict(up=0,down=0,extra=0,directory=directory,alone=directory,active=0))
    priors = []
    for kind in KINDS:
        sent,received = 0,0
        sums,sizes = [None]*n,[0]*n
        for i in range(n-1,-1,-1):
            validate(b"RP",b"U",1,tables[i])
            data = contribution(tables[i],kind)
            sizes[i] = 1
            for j in children(i,n):
                data += sums[j]
                sizes[i] += sizes[j]
            validate(kind,b"U",sizes[i],data)
            if i:
                frame = encode(kind,b"U",n,epoch,sizes[i],data)
                sent += len(frame)
                sums[i] = decode(frame,kind,b"U",n,epoch,sizes[i])
            else:
                sums[i] = data
        check(sizes[0]==n, "lost contributor")
        root = forecast(sums[0],kind,n)
        validate(kind,b"D",n,root)
        # Direct downlink only to non-fit endpoints, whether or not they have
        # validation rows. If all are active, no consumer needs a cold prior.
        for _ in range(N-n):
            raw = encode(kind,b"D",n,epoch,n,root)
            received += len(raw)
            view = decode(raw,kind,b"D",n,epoch,n)
            check(np.array_equal(view,root),"recipient mismatch")
        check(sent==27*(n-1) and received==23*(N-n), "incorrect traffic")
        priors.append(root/SCALE)
        up,down = sent,received
    p = np.stack(priors)
    check(np.array_equal(p,oracle(tables)), "different aggregate")
    return Packet(p,dict(up=up,down=down,extra=up+down,directory=directory,
                         alone=up+down+directory,active=n))
