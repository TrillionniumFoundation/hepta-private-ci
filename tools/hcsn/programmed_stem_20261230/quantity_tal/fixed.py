"""Shared constants and published receipts. No network access."""
from pathlib import Path
import sys,json,hashlib,os
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E),str(E/"quantity_external")]
from protocol import sha,need,display,pack,verified,put,check,BITS
SOURCE=json.loads((D/"SOURCES.json").read_bytes())
SIZE=SOURCE["count"]
MAIN="complete"
ARMS=(MAIN,"legacy","symbolic","parent","bridge","strict","initial","zero","direct","parent_formula")
LAYER="018d5b94b365ae728e9582def8473a66d1ff3da140821ab12efb05f9a60f85cf"
PAGE="b334c2d8f2956ff5266b6a39da354d5172f911a05d349abb8997da87a77d0bf4"
BRIDGE="0fdfc3a743021991bc7ab219a7d1c8ed41e6495e3951a1e0983cc08f6a542878"
PREVIOUS={
    "quantity_external/REVIEW.sha256":"e7c3ea9303fabfcefd75ef419e7571978d05de8e6c10951d9666096114a3190e",
    "quantity_bridge/REVIEW.sha256":"b2b0ec41eeba43844e85383935dae3f5e724032ac8bf13ee1116b8f99a443d98",
    "quantity_chain/REVIEW.sha256":"6b18f0d50a7fe73a3c3ca82d8cf01bfc98e25521c57adb40210fd95bedb2c8f0",
    "quantity_fusion/MODEL.sha256":"62643070171dce9c57af58167d757909fd443d5c08d986939750c38a4b328beb",
    "quantity_symbolic/MODEL.sha256":"566d4111d188386d0804da7d1600f2e3123e7a01781e1d8b268d2d137fa0130c",
}

def paths(w):
    z=w/"quantity_tal"
    return z/"private",z/"panel"

def fields(w):
    b=w/"binding"
    bits=verified(b/"chain34.u8",LAYER)
    need(len(bits)==71680 and set(bits)=={0,1})
    out=[]
    for offset,n,name,pin in [(35840,1062,"symbolic",BITS),(56296,486,"bridge",BRIDGE),(60184,160,"chain",PAGE)]:
        v=bytes(sum(bits[offset+8*i+j]<<j for j in range(8)) for i in range(n))
        need(v==verified(b/(name+".bin"),pin))
        out.append(v)
    return tuple(out)

def previous(w):
    need(__debug__)
    for path,pin in PREVIOUS.items():check(E/path,pin)
    fields(w)

def lock(w):
    previous(w)
    b=(D/"PLAN.sha256").read_bytes()
    check(D/"PLAN.sha256",sha(b))
    return sha(b)

def read_fixed(folder,item):
    body=(folder/Path(item["path"]).name).read_bytes()
    need(len(body)==item["size"])
    header=b"blob "+str(len(body)).encode()+b"\0"
    need(hashlib.sha1(header+body).hexdigest()==item["oid"],"source object")
    return body
