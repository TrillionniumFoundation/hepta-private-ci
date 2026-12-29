"""HGN1 controls. No full trial data."""
from collections import Counter
import json
import struct
import sys
import numpy as np
from suffix_train import features
from tree_fit import Tree
from tree_native import descending,require
from tree_decoder import Decoder,IMAGE,LIMIT,message,unpack,FLOOR
from tree_scalar import scalar


def tests(image):
    host = Decoder(image)
    seen,refusals = [],[]
    def compare(tag,models,prefixes):
        raw = message(models,prefixes)
        y,code = host.generate(raw)
        a,b = scalar(models,prefixes)
        require(y.tobytes()==a.tobytes() and code.tobytes()==b.tobytes(),"scalar "+tag)
        seen.append(dict(case=tag,n=len(y),ends=int((y[:,7]==29).sum())))
        return y,unpack(code)
    urn = Tree({32:1})
    uniform = np.full((1,30),1./30)
    examples = [bytes(range(8)),bytes([28])*8,bytes(8)]
    tied,lead = compare("flat",[(urn,uniform)]*3,examples)
    require(int(tied.max())==0 and lead==[bytes(16)]*3,"ties")
    eos = np.full((1,30),1./64)
    eos[0,29] = 35./64
    out,c = compare("immediate EOS",[(urn,eos)]*3,examples)
    require(int(out.min())==29 and c==[bytes(9)]*3,"absorbing early stop")
    rare = np.full((1,30),FLOOR)
    rare[0,1] = 1.-29*FLOOR
    compare("tiny prefix",[(urn,rare),(urn,uniform),(urn,eos)],examples)
    compare("near extinction",[(urn,rare),(urn,uniform),(urn,eos)],[bytes([0])*8,bytes([1])*8])
    train = [bytes([28])*20,bytes(20),bytes(range(23))]
    forest = [Tree(Counter(features(s))) for s in train]
    models = [(t,descending(t,8)) for t in forest]
    compare("branches",models,examples)
    rng = np.random.default_rng(528643)
    for level in (1,4,16,64):
        current = []
        for k in (1,8,64):
            lines = [rng.integers(0,29,size=i%20+3,dtype=np.uint8).tobytes() for i in range(level)]
            t = Tree(Counter(f for x in lines for f in features(x)))
            current.append((t,descending(t,k)))
        batch = [rng.integers(0,29,size=8,dtype=np.uint8).tobytes() for i in range(33)]
        y,p = compare("random"+str(level),current,batch)
        z,q = compare("reverse"+str(level),current,batch[::-1])
        require(np.array_equal(y,z[::-1]) and q==p[::-1],"batch coupling")
    raw = message(models,examples)
    d = 8*len(examples)
    def reject(name,data,expect=2,adj=(0,0)):
        rc,_,_ = host.invoke(data,d+adj[0],d+adj[1])
        require(rc==expect,"refusal "+name+" "+str(rc))
        refusals.append([name,rc])
    def modify(index,u):
        x = 8*index
        return raw[:x]+struct.pack("<Q",u)+raw[x+8:]
    for i,x,tag in [(0,0,"magic"),(1,0,"first empty"),(2,0,"second empty"),
                    (3,0,"third empty"),(1,262145,"table overflow"),(4,0,"empty query"),
                    (4,LIMIT+1,"query cap"),(2,2**64-1,"oversize")]:
        reject(tag,modify(i,x),1)
    for tag,data in (("short",raw[:39]),("truncated",raw[:-1]),("appended",raw+b"\0")):
        reject(tag,data,1)
    for adj in ((-1,0),(0,-1),(1,1),(-1,-1)):
        reject(str(adj),raw,1,adj)
    for i,x,tag in [(5,0,"root"),(6,1,"root link"),(37,1,"repeat"),(37,61,"EOS history"),
                    (38,1,"cycle"),(70,0,"wrong parent"),(37,64,"marker"),
                    (7,0,"zero"),(7,2**63,"minus zero"),(7,2**64-1,"NaN"),
                    (7,0x7ff0000000000000,"infinite"),(7,0x3ff0000000000001,"too large"),
                    (7,0x3ff0000000000000,"bad sum"),(7,0x3c2fffffffffffff,"too small"),
                    ((len(raw)-d)//8-1,0,"last probability")]:
        reject(tag,modify(i,x))
    for v in [29,30,31,255]:
        reject("last byte "+str(v),raw[:-1]+bytes([v]))
    return dict(image=IMAGE,valid=seen,invalid=refusals,both_outputs_untouched=True)


if __name__=="__main__":
    print(json.dumps(tests(sys.argv[1]),sort_keys=True))
