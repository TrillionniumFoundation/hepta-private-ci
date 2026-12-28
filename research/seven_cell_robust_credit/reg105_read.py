"""Six-channel HIA reader using eight u8 features and eight signed 21-bit weights per call."""
from hashlib import sha256,shake_256
from itertools import product
from pathlib import Path
from random import Random
import json,struct
from lineage_source import check
from lineage_arithmetic import sealed_load
from reg104_core import NativeRuntime,Reader,StaleSource,key_digest
from reg102_read import ZERO,BAD,RANGE

HERE=Path(__file__).resolve().parent
HALF=1<<20


def load_block(folder,handles):
    manifest=(folder/"manifest.json").read_bytes()
    check(manifest==(HERE/"reg105_native.json").read_bytes())
    check(sha256(manifest).hexdigest()=="f4f048d373ba1f5bbe3bb5e1d8c4b09a09ad799672bbdf643a2e0d76f6979c1c")
    item=json.loads(manifest)["artifacts"]["memblock"]
    check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
    return sealed_load(folder/"memblock.so",item,handles,{"memblock":5})["memblock"]


def pack(weights):
    check(len(weights)==8 and all(type(v) is int and -HALF<=v<HALF for v in weights))
    return tuple(sum((v+HALF)<<(21*j) for j,v in enumerate(weights[i:i+3])) for i in (0,3,6))


def boundaries(fn):
    low,high=ZERO-RANGE,ZERO+RANGE
    checks=rejects=0
    for z,x,a,b,c in product([0,low-1,low,ZERO,high,high+1,BAD],[0,1,1<<63,BAD],
             [0,(1<<63)-1,1<<63,BAD],[0,(1<<63)-1,1<<63,BAD],[0,(1<<42)-1,1<<42,BAD]):
        ok=low<=z<=high and max(a,b)<1<<63 and c<1<<42
        ws=[((v>>(21*j))%(2*HALF))-HALF for v,n in ((a,3),(b,3),(c,2)) for j in range(n)]
        truth=sum((2*u-255)*v for u,v in zip(x.to_bytes(8,"little"),ws,strict=True))
        check(fn(z,x,a,b,c)==(z+truth if ok else BAD))
        checks+=1
        rejects+=int(not ok)
    rng=Random(20532)
    for _ in range(8192):
        x=rng.randbytes(8)
        w=[rng.randrange(-HALF,HALF) for _ in range(8)]
        z=rng.randrange(low,high+1)
        truth=sum((2*u-255)*v for u,v in zip(x,w,strict=True))
        check(fn(z,int.from_bytes(x,"little"),*pack(w))==z+truth)
        checks+=1
    for value in (-HALF-1,HALF,True):
        try:
            pack([0]*7+[value])
        except ValueError:
            pass
        else:
            raise AssertionError("packing")
    return dict(checks=checks,rejected=rejects,invalid_weights=3)


class PackedReader(Reader):
    def __init__(self,original,block):
        self.lineage_sources=original.lineage_sources
        self.supports=original.supports
        self.catalog=original.catalog
        self.decode=original.decode
        self.bias=original.bias
        self.chunks=tuple(tuple(pack(w[i:i+8]) for i in range(0,64,8)) for w in original.weights)
        self.block=block

    def read(self,key):
        addr=key_digest(key)
        src=self.supports.get(addr)
        if src is None:
            raise StaleSource("address outside fitted support")
        raw=struct.unpack("<8Q",shake_256(bytes.fromhex(addr)).digest(64))
        sums=[]
        for weights,bias in zip(self.chunks,self.bias,strict=True):
            z=ZERO+bias
            for x,(u,v,w) in zip(raw,weights,strict=True):
                z=self.block(z,x,u,v,w)
                if z==BAD:
                    raise StaleSource("invalid packed operand")
            sums.append(z)
        first,second=self.decode(*sums[:3]),self.decode(*sums[3:])
        code=first+8*second
        if first>=8 or second>=8 or code>=len(self.catalog):
            raise StaleSource("unresolved code")
        return dict(abstain=None,value=json.loads(self.catalog[code]),support_ids=[src])


class PackedRuntime(NativeRuntime):
    def __init__(self,source,folder,fn,block):
        super().__init__(source,folder,fn)
        self.block=block

    def load(self,expected_digest=None):
        try:
            manifest,identity=super().load(expected_digest)
            for name,reader in list(self.loaded.items()):
                if not isinstance(reader,PackedReader):
                    self.loaded[name]=PackedReader(reader,self.block)
            return manifest,identity
        except Exception:
            self.loaded.clear()
            raise
