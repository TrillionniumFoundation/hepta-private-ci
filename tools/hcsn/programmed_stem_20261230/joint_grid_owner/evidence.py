"""Minimal evidence consumer. Reconstruct all numerical head bytes on an independent host path."""
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import physical as ph
import review
import replay

Q=1<<24
P=1_000_000
HASH=lambda b:hashlib.sha256(b).digest()


def head(key,generation,encoder,width,n,weights,bias):
    def seq(xs):
        return struct.pack(">Q"+"q"*len(xs),len(xs),*xs)
    blob=b"hepta.neuron.cell-head.v1"+struct.pack(">Q",len(key))+key
    return HASH(blob+struct.pack(">Q",generation)+encoder+
                struct.pack(">QQq",width,n,0)+seq(weights)+seq(bias))


def packed(bits):
    return bytes(sum(v<<j for j,v in enumerate(bits[k:k+8])) for k in range(0,len(bits),8))


def detector(grid):
    raw=packed(grid[70816:71008])
    magic,limit,*cells=struct.unpack("<4sH7H4B",raw)
    assert magic==b"SGN1"
    payload=bytearray(raw)
    for j,step in enumerate(cells[:7]):
        assert 1<=step<=1024 and step & (step-1)==0
        weights=[]
        for lane in range(5):
            for i in range(24):
                a = (i in (0,1)) or (4<=i<14 and (1<<(i-4))<step)
                b = (i==2) or (14<=i and (1<<(i-14))<step)
                weights.append(Q*(int(lane==2 and i==3)-int(lane==0 and a)-int(lane==1 and b)))
        payload.extend(head(f"grid-role-{j}".encode(),1,HASH(b"low-ten"),24,3,weights,[limit,0,0,0,0]))
    return HASH(payload)


def expected(page,index):
    code=packed(page[70328:71008])
    scale=struct.unpack_from("<I",code,4)[0]
    mode=code[18]
    assert all(code[18+7*j]==mode for j in range(7))
    assert index in (0,1,2,4)
    def at(r,i):
        if i==0:
            return Q*P//scale if mode==0 and r==0 else 0
        if i==1:
            return Q*int(r==1)
        block,k=divmod(i-2,4)
        route=2 if mode==0 else 0 if mode==1 else code[81+k]
        if route==0 and block==0:
            return (P,0,Q)[r]
        return Q*int(route!=0 and r==1 and block+route==3)
    return [at(r,i) for r in range(3) for i in range(14)]


def verify(work,folder,proof):
    assert len(proof)==68 and proof[:4]==b"HGO1"
    pages,_=ph.physical(work)
    raw=pages+b"".join(map(review.encode,review.ROWS))
    assert proof[4:36]==HASH(raw)
    split=[pages[i:i+71680] for i in range(0,len(pages),71680)]
    pin=detector(split[4])
    encoder=HASH(b"JRC1.SGN1.evidence.v1"+pin)
    (folder/"site").mkdir()
    replay.build_api(folder).prepare(folder/"site",work)
    exe,_=replay.compile_one(folder)
    result=review.invoke(exe,folder,"create",pages,review.ROWS)
    assert pin.hex()==result["detector"]
    root=HASH(b"HGO1"+proof[4:36]+pin)
    prior=None
    for g,(idx,step) in enumerate(zip([0,1,2,4,2],result["steps"],strict=True),1):
        page=split[idx]
        weights=expected(page,idx)
        encoded=struct.pack("<42q",*weights)
        assert step["page"]==HASH(page).hex() and step["weights"]==HASH(encoded).hex()
        assert step["head"]==head(b"decision",g,encoder,14,1,weights,[0,0,0]).hex()
        assert (folder/f"g-{g}.q24").read_bytes()==encoded
        if prior is not None:
            assert result["edits"][g-2]["masked"]==sum(x!=y for x,y in zip(prior,weights))
        prior=weights
        assert step["review"]["abstentions"]==step["actions"].count("2")
        material=json.dumps(step,sort_keys=True,separators=(",",":")).encode()
        root=HASH(root+material)
    assert root==proof[36:] and (folder/"witness.bin").read_bytes()==proof
    assert result["seal"]==HASH(proof).hex()
    return dict(size=len(proof),generation_count=5,route_coefficient_checks=5*42,
                guard_coefficients_including_bias=7*5*25,root=root.hex())


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit("python3 -IB evidence.py WORK_ROOT")
    os.environ.update(TMPDIR=str(D), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", CARGO_NET_OFFLINE="true")
    with tempfile.TemporaryDirectory(dir=D) as folder:
        data=bytes.fromhex((D/"HGO1.hex").read_text().strip())
        print(json.dumps(verify(Path(sys.argv[1]).resolve(),Path(folder),data),sort_keys=True))
