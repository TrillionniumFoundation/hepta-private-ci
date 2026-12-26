"""A narrow independent reader of the fixed Rust CellHeadV1 byte and arithmetic rules."""
from dataclasses import dataclass, replace
from hashlib import sha256
import re
from struct import pack

from prefix import require

Q = 1<<24
B = 8*Q
FILES = {
    "hepta-neuron/src/cell_head.rs":"1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7",
    "hepta-neuron/src/shared_encoder.rs":"95695915cc1c71ae9523d8f521e5ad40aeff450846d1d98d55b314295ab7e886",
    "hepta-neuron/src/cell_head_tests.rs":"e6e3c30ce9245ed4b61ebb9cfffee3d2ca1f5d59ad974655508a9232fe5fc39a",
    "hepta-types/src/identity.rs":"b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d",
    "hepta-types/src/digest.rs":"76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1",
}


def verify_sources(folder):
    for p,h in FILES.items():
        require(sha256((folder/p).read_bytes()).hexdigest()==h,"source version")


def stable(name):
    require(type(name) is str and re.fullmatch(r"[A-Za-z0-9._:-]{1,128}",name),"cell identifier")
    return pack(">Q",len(name))+name.encode("ascii")


def integer(x,left,right):
    return type(x) is int and left<=x<=right


def vector(v):
    require(type(v) is tuple and all(integer(n,-B,B) for n in v),"Q24 vector")
    return pack(">Q",len(v))+pack(">"+"q"*len(v),*v)


def sha(b):
    return sha256(b).digest()


def binding(cell,epoch,encoder):
    require(integer(epoch,1,2**64-1),"generation")
    require(type(encoder) is bytes and len(encoder)==32 and any(encoder),"encoder")
    return stable(cell)+pack(">Q",epoch)+encoder


@dataclass(frozen=True)
class Shared:
    epoch: int
    encoder: bytes
    cells: tuple
    features: tuple
    request: bytes
    emitted: bytes

    def validate(self):
        require(type(self.cells) is tuple and 0<len(self.cells)<=4096 and
                len(set(self.cells))==len(self.cells),"batch members")
        for cell in self.cells:
            binding(cell,self.epoch,self.encoder)
        require(type(self.request) is bytes and len(self.request)==32 and any(self.request),
                "input digest")
        require(1<=len(self.features)<=4096 and self.emitted==sha(
            b"hepta.neuron.shared-encoder.feature.q24.v1"+vector(self.features)),"feature digest")


def shared(epoch,encoder,cells,raw,features):
    require(1<=len(raw)<=4096,"input")
    b = Shared(epoch,encoder,cells,features,sha(b"hepta.neuron.shared-encoder.input.q24.v1"+vector(raw)),
               sha(b"hepta.neuron.shared-encoder.feature.q24.v1"+vector(features)))
    b.validate()
    return b


@dataclass(frozen=True)
class Head:
    cell: str
    epoch: int
    encoder: bytes
    inputs: int
    actions: int
    weights: tuple
    bias: tuple
    threshold: int
    key: bytes = b""

    def canonical(self):
        require(integer(self.inputs,1,4096) and integer(self.actions,1,16),"dimensions")
        p = self.inputs*(self.actions+2)
        require(p<=262144 and len(self.weights)==p and len(self.bias)==self.actions+2,"layout")
        require(integer(self.threshold,0,B),"threshold")
        header = binding(self.cell,self.epoch,self.encoder)
        shape = pack(">QQq",self.inputs,self.actions,self.threshold)
        return sha(b"hepta.neuron.cell-head.v1"+header+shape+vector(self.weights)+vector(self.bias))

    def sealed(self):
        require(self.key==b"","immutable")
        return replace(self,key=self.canonical())

    def check(self):
        require(type(self.key) is bytes and self.key==self.canonical() and any(self.key),"parameters")

    def evaluate(self,batch):
        self.check()
        return evaluate_checked(self,batch)


def evaluate_checked(h,batch):
    """Caller has validated an immutable Head once for the entire run."""
    batch.validate()
    require(batch.encoder==h.encoder and batch.epoch==h.epoch and h.cell in batch.cells,"binding")
    require(len(batch.features)==h.inputs,"width")
    x = batch.features
    scores = []
    for j,b in enumerate(h.bias):
        p = j*h.inputs
        accumulator = b*Q+sum(h.weights[p+i]*v for i,v in enumerate(x))
        # All products and sums fit i128 by the shape bounds.
        raw = (1 if accumulator>=0 else -1)*(abs(accumulator)//Q)
        require(-B<=raw<=B,"result range")
        scores.append(raw)
    values = tuple(scores)
    return values,receipt(h,batch,values)


def receipt(h,batch,scores):
    require(len(scores)==h.actions+2 and integer(scores[-1],0,B)
            and integer(scores[-2],-B,B),"value or uncertainty")
    defer = scores[-1]>h.threshold
    head = b"hepta.neuron.cell-head.action.v1"+binding(h.cell,h.epoch,h.encoder)
    q = head+h.key+batch.request+batch.emitted+vector(scores[:-2])
    return defer,sha(q+pack(">qqB",scores[-2],scores[-1],int(defer)))


def rust_fixture():
    encoder = sha(b"cell-head-test-encoder")
    artifact = shared(7,encoder,("cell:0","cell:1"),(1,2,3),(11,12,13))
    h = Head("cell:0",7,encoder,3,2,(Q,0,0,0,Q,0,Q,Q,0,0,0,Q),(0,0,0,0),12).sealed()
    result,(defer,action) = h.evaluate(artifact)
    require(result==(11,12,23,13) and defer,"source fixture")
    other = replace(h,cell="cell:1",key=b"").sealed()
    require(other.evaluate(artifact)[1][1]!=action and other.key!=h.key,"private heads")
    return {"head":h.key.hex(),"action":action.hex(),"output":result,"defer":defer}
