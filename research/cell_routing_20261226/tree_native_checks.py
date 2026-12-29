"""Format, path and numerical controls for HTR1."""
import json
from collections import Counter
import struct
import sys
import numpy as np
from tree_native import Native,encode,descending,require,MAGIC,MAX_E
from tree_fit import Tree
from suffix_train import features


def controls(image):
    t0 = Tree({32:1,33:5,34:17})
    rng = np.random.default_rng(528642)
    data = [bytes(rng.integers(0,29,i%21+1,dtype=np.uint8)) for i in range(50)]
    forest = [t0,Tree({32:MAX_E}),Tree(Counter(features(bytes([28])*12)))]
    for q in (1,3,9,19,50):
        forest.append(Tree(Counter(k for x in data[:q] for k in features(x))))
    machine = Native(image)
    pos = []
    for tree in forest:
        for k in (1,8,64):
            got = machine.solve(encode(tree,k))
            exact = descending(tree,k)
            expected = tree.solve(k)
            require(exact.tobytes()==got.tobytes(),"scalar parity")
            require(np.max(abs(got-expected))<2e-13,"batched reference")
            require(tree.verify(got,k)<=1e-8,"gradient")
            pos.append([k,tree.size])

    neg = []
    def reject(name,data,n,expected,adj=(0,0)):
        code,res = machine.invoke(data,n*240+adj[0],n*248+adj[1])
        require(code==expected and res is None,"expected refusal "+name)
        neg.append([name,code])

    t = Tree(Counter(features(b"\x00\x01\x02\x03\x04\x05\x06")))
    data = encode(t,8)
    n = t.size
    def replace(word,value):
        raw = bytearray(data)
        struct.pack_into("<Q",raw,word*8,value)
        return bytes(raw)
    for i,s in enumerate((b"",data[:31],data[:-1],data+b"\x00")):
        reject("length"+str(i),s,n,1)
    for j,x in enumerate(((-1,0),(1,0),(0,-1),(0,1))):
        reject("shape"+str(j),data,n,1,x)
    for word,value,rc,name in [
          (0,MAGIC+1,1,"magic"),(1,0,1,"empty"),(1,262145,1,"row count"),
          (2,0,1,"zero lambda"),(2,2,1,"unknown lambda"),
          (3,0,1,"no events"),(3,MAX_E+1,1,"event cap"),
          (3,int(t.n.sum())+1,2,"event count"),(4,0,2,"root id"),
          (5,1,2,"root parent"),(6,2**64-1,2,"symbol cap"),
          (36,1,2,"key repeat"),(36,63,2,"illegal digit"),
          (37,1,2,"self loop"),(37,2**64-1,2,"parent range"),
          (4+32*(n-1),2**31,2,"depth"),(5+32*(n-1),0,2,"wrong suffix")]:
        reject(name,replace(word,value),n,rc)
    # Explicit invalid last histories are still sorted and in range.
    for name,key in (("EOS in key",61),("wrong marker",65),("invalid oldest",1952)):
        raw = [MAGIC,2,8,2,1,0,1]+[0]*29+[key,0,1]+[0]*29
        reject(name,struct.pack("<68Q",*raw),2,2)
    raw = [MAGIC,2,8,2,1,0,2]+[0]*29+[32,0]+[0]*30
    reject("empty subtree",struct.pack("<68Q",*raw),2,2)
    return dict(valid=pos,invalid=neg,output_untouched_on_rejection=True)


if __name__=="__main__":
    print(json.dumps(controls(sys.argv[1]),sort_keys=True))
