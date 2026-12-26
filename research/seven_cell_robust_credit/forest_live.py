"""Compile the immutable trained model into two-limb dyadic nodes. Execute with no float fallback."""
import ctypes as ct
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import struct

from pair_peer import image
from sense_prepare import HERE,check,digest

LOCK="ec7128960d4e001de4b0dafe8d3d3a788a7ea10ccb2c5070a3aebfc9540a9b99"
A="c9d4c3635f5e31c394bfd73fce1f670956789cba0a61da15a0a813dc898a2c7e"
MARK=1<<63
ONE=1<<64
BASE=1<<48
PAIR=struct.Struct("<QQ")
INPUT=struct.Struct("<15Q")
RESULT=struct.Struct("<3Q")
REJECT=(1<<32)-1


def parts(x,leaf):
    check(type(x) is float and math.isfinite(x) and -2<=x<=2,"finite leaf")
    n,d=x.as_integer_ratio()
    check(ONE%d==0,"lossless dyadic unit")
    high,low=divmod((n+2*d)*(ONE//d),BASE)
    return PAIR.pack(high+MARK*leaf,low)


def encode(forest):
    trees=forest["trees"]
    check(len(trees)==100,"tree count")
    data=bytearray(parts(forest["start"],False))
    for tree in trees:
        check(len(tree)==29,"tree shape")
        targets=[]
        for i,node in enumerate(tree):
            if len(node)==1:
                data.extend(parts(node[0],True))
                continue
            check(len(node)==4,"node shape")
            feature,cut,left,right=node
            check(all(type(k) is int for k in (feature,left,right)) and 0<=feature<15
                  and i<left<right<29,"strict descent")
            check(type(cut) is float and math.isfinite(cut) and 0<=cut<ONE,"threshold")
            data.extend(PAIR.pack(feature+(left<<4)+(right<<9),math.floor(cut)))
            targets.extend((left,right))
        check(sorted(targets)==list(range(1,29)),"spanning tree")
    check(len(data)==46416,"wire length")
    return bytes(data)


def read_model(folder):
    ref=HERE/"dialogue_a.json"
    check(digest(ref)==A,"A receipt")
    payload=(folder/"policy.json").read_bytes()
    check(sha256(payload).hexdigest()==json.loads(ref.read_bytes())["policy"],"fixed booster")
    return json.loads(payload)["boosting"]


class NativeForest:
    def __init__(self,module,prior):
        self.owned=[]
        lock=HERE/"forest_kernel.json"
        check(digest(lock)==LOCK,"forest receipt")
        q=json.loads(lock.read_bytes())
        check(digest(HERE/"forest_cells.hepta")==q["source"],"forest assembly")
        self.forest=read_model(prior)
        self.data=encode(self.forest)
        self.raw=ct.create_string_buffer(self.data,len(self.data))
        try:
            self.fn=image(module/"forest.so",q["entry"],"f0",self.owned)
            self.fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
        except Exception:
            self.close()
            raise

    def evaluate(self,x):
        check(len(x)==15 and all(type(i) is int and 0<=i<ONE for i in x),"integer feature set")
        packed=INPUT.pack(*x)
        inp=ct.create_string_buffer(packed,INPUT.size)
        out=ct.create_string_buffer(RESULT.size)
        ret=self.fn(self.raw,len(self.data),out,len(out),inp,len(inp))
        check(ret==24 and inp.raw==packed,"foreign call")
        high,low,buy=RESULT.unpack(out.raw)
        q=high*BASE+low-202*ONE
        check(low<BASE and buy==int(q>0),"action")
        return q,buy

    def close(self):
        while self.owned:
            os.close(self.owned.pop())
        check(self.raw.raw==self.data,"tree stability")
