"""Research-only reader for V6 bundles with two groups of three sign channels."""
from fractions import Fraction
from hashlib import sha256,shake_256
from pathlib import Path
import json
import numpy as np
from lineage_source import check,digest
from reg93_memory import ROOT,Cell,canonical,encode,key_digest,restore
from reg102_read import W,ZERO,BAD,Q,K

HERE=Path(__file__).resolve().parent
for name,pin in json.loads((HERE/"reg104_sources.json").read_bytes()).items():
    check(sha256((ROOT/name).read_bytes()).hexdigest()==pin)
from v6.artifacts import ArtifactOwner
from v6.runtime import MemoryRuntime
from v6.store import EventStore,StaleSource

TAG="v6-hia-six-bit-v1"
BITS=np.array([[2*((i>>b)&1)-1 for b in range(6)] for i in range(64)],dtype=np.float64)


def fit(kind,rows):
    check(2<=len(rows)<=65 and kind in ("semantic","procedure"))
    keys=[r["entity"] for r in rows]
    ids=[r["source_id"] for r in rows]
    check(len(set(keys))==len(set(ids))==len(rows))
    values=[canonical(r["value"]) for r in rows]
    labels=sorted(set(values))
    check(2<=len(labels)<=64)
    x=np.column_stack((encode(keys,64),np.ones(len(keys))))
    y=np.array([labels.index(v) for v in values])
    target=np.arctanh(.5)*BITS[y]
    z,_,rank,_=np.linalg.lstsq(x,target,rcond=1.e-12)
    check(rank==len(keys))
    f=z.astype(np.float32)
    check(np.isfinite(f).all() and abs(x@f-target).max()<=1.e-3)
    c=Cell()
    c.kind,c.dimension,c.hidden=kind,64,6
    c.catalog=[json.loads(v) for v in labels]
    c.A,c.a=f[:-1],f[-1]
    c.B=(4*BITS[:len(labels)].T).astype(np.float32)
    c.b=np.zeros(len(labels),dtype=np.float32)
    c.threshold,c.calibration,c.acceptance_enabled=.5,None,True
    c.supports={key_digest(k):[s] for k,s in zip(keys,ids,strict=True)}
    c.lineage_sources=sorted(ids)
    c.training_receipt=dict(kind=TAG,steps=1,examples_seen=len(keys),rows=len(keys),source_bound=True,
                            parent_parameters=None,parameters=c.parameters_digest(),sources=digest(ids))
    return restore(c)


class Reader:
    def __init__(self,c,fn):
        check(c.kind in ("semantic","procedure") and c.dimension==64 and c.hidden==6)
        check(c.threshold==.5 and c.acceptance_enabled and c.calibration is None)
        n=len(c.catalog)
        check(2<=n<=64 and np.array_equal(c.B,4*BITS[:n].T) and not c.b.any())
        check(c.training_receipt["kind"]==TAG and c.training_receipt["parameters"]==c.parameters_digest())
        check(all(len(ids)==1 for ids in c.supports.values()))
        check(c.lineage_sources==sorted(v[0] for v in c.supports.values()))
        self.lineage_sources=tuple(c.lineage_sources)
        self.supports={k:v[0] for k,v in c.supports.items()}
        self.catalog=tuple(canonical(v) for v in c.catalog)
        a=np.rint(c.A.astype(float)*Q)
        check(abs(a).max()<=W)
        self.weights=tuple(tuple(row) for row in a.astype(np.int64).T.tolist())
        self.bias=tuple(round(K*Q*Fraction(float(b))) for b in c.a)
        check(max(map(abs,self.bias))<=W)
        self.step,self.decode=fn

    def read(self,key):
        address=key_digest(key)
        source=self.supports.get(address)
        if source is None:
            raise StaleSource("address outside fitted support")
        raw=shake_256(bytes.fromhex(address)).digest(64)
        accum=[]
        for vec,b in zip(self.weights,self.bias,strict=True):
            z=ZERO+b
            for u,v in zip(raw,vec,strict=True):
                z=self.step(z,u,v+W)
                if z==BAD:
                    raise StaleSource("invalid address operand")
            accum.append(z)
        low,high=self.decode(*accum[:3]),self.decode(*accum[3:])
        j=low+8*high
        if low>7 or high>7 or j>=len(self.catalog):
            raise StaleSource("invalid code or insufficient margin")
        return dict(abstain=None,value=json.loads(self.catalog[j]),support_ids=[source])


class NativeRuntime(MemoryRuntime):
    def __init__(self,source_path,artifact_directory,fn):
        super().__init__(source_path,artifact_directory,reader_kind="parameter")
        self.fn=fn

    def load(self,expected_digest=None):
        try:
            manifest,identity=super().load(expected_digest)
            for ref in manifest["cells"].values():
                name=ref["sha256"]
                cell=self.loaded[name]
                if not isinstance(cell,Reader):
                    self.loaded[name]=Reader(cell,self.fn)
            return manifest,identity
        except Exception:
            self.loaded.clear()
            raise


def publish(source_path,folder,scope,seed,expected,fn,fail=False):
    source=EventStore(source_path)
    owner=ArtifactOwner(folder)
    try:
        cut=source.cut
        cells,supports,receipts={},{},{}
        for kind in ("semantic","procedure"):
            rows=source.rows(scope,kind,cut=cut)
            cell=fit(kind,rows)
            native=Reader(cell,fn)
            for row in rows:
                for reader in (native,cell):
                    read=reader.read(row["entity"])
                    check(read["abstain"] is None and read["value"]==row["value"])
                    check(read["support_ids"]==[row["source_id"]])
            cells[kind]=owner.put(cell.to_bytes())
            supports[kind]={r["entity"]:r["source_id"] for r in rows}
            receipts[kind]=cell.training_receipt
        manifest=dict(schema="hepta.memory.bundle.v1",scope=scope,source_cut=cut,
                      source_frontier=source.frontier(scope,cut),cells=cells,supports=supports,
                      training_receipts=receipts,seed=seed,router_contract="hepta.memory.router.v1",
                      router_digest="0"*64,primitives="typed-arithmetic-v1")
        if cut!=source.cut:
            raise StaleSource("source moved during fit")
        return owner.publish(manifest,expected_generation=expected,fail_before_commit=fail)
    finally:
        owner.close()
        source.close()
