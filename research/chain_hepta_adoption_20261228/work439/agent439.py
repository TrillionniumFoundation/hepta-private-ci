"""Offline HSD2 role endpoint. Run in its own working directory. Python 3.9+."""
import base64
import hashlib
import json
from pathlib import Path
import runpy
import sys

CODEC="95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9"
REGISTRY="11f45133d15d5055c707352f24a8051da0a3e9aa7a9050cc575f0d64e420efdc"
ROOT=bytes.fromhex("bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785")
LAST=bytes.fromhex("3a776aac4745796083ffafc2bc83ee107142089c99434317acaa7cc88080f9d3")
ROLES={10:"A",20:"B",30:"C",15:"B"}
WAVES={1:(10,20,30),2:(10,20,30),3:(10,),4:(10,30),5:(15,),6:(10,30),7:(10,15)}
TIMES={1:(),2:(2,2,2,2),3:(3,),4:(4,),5:(),6:(6,6,6,8),7:(9,)}
HERE=Path(__file__).resolve().parent


def check(ok,label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def linear(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode("ascii")


def unpack(x):
    return base64.b64decode(x,validate=True)


def wire(b):
    return base64.b64encode(b).decode("ascii")


def modules(folder):
    out=[]
    for file,pin in (("stripe412.py",CODEC),("discovery434.py",REGISTRY)):
        path=folder/file
        check(sha(path.read_bytes())==pin,"dependency "+file)
        out.append(runpy.run_path(str(path)))
    return tuple(out)


def recover(node,c,s,proof):
    old=s["Entry"].parse(unpack(proof["missing"]))
    check((old.peer,old.role,old.mask)==(20,"B",63),"departed role")
    pair=proof["index"]
    qr,answer=map(unpack,pair)
    check(qr==s["KEY"].pack(b"HDQ1",ROOT) and
          answer[:36]==s["KEY"].pack(b"HDR1",ROOT),"index exchange")
    index=answer[36:]
    receiver=c["Receiver"](index,ROOT.hex())
    check(len(proof["pairs"])==2,"repair sources")
    for r,pair in zip(("A","C"),proof["pairs"]):
        req,reply=map(unpack,pair)
        check(req==receiver.request(r,63),"full surviving role")
        receiver.accept(reply,req)
    archive=receiver.full()
    idx,parts=c["pack"](archive,"parallel")
    check(idx==index and hashlib.sha256(parts["B"]).digest()==old.package,"exact repair")
    check(node.install(idx,parts["B"])=="B","install new role")
    return dict(archive=sha(archive),source_share_B=receiver.ledger["payload_B"],
                forwarded_B=sum(len(unpack(b)) for p in [proof["index"]]+proof["pairs"] for b in p)+43)


def step(node,c,s,peer,wave,job,prev,replayed,python_version):
    check(peer in WAVES[wave] and job["peer"]==peer and job["wave"]==wave,"route")
    role=ROLES[peer]
    out=dict(peer=peer,wave=wave,role=role,python=python_version,prior=prev,replayed=replayed,
             agent=sha(Path(__file__).read_bytes()),codec=CODEC,registry=REGISTRY,
             request=sha(linear(job)),replies=[])
    if wave==5:
        out["repair"]=recover(node,c,s,job["repair"])
    out["package"]=sha(node.packages[ROOT,role])
    out["index"]=sha(node.indices[ROOT])
    if wave in (1,4,5):
        out["offer"]=wire(node.offer(peer,ROOT,role,4,6 if wave==1 else 12).wire())
    calls=list(map(unpack,job["calls"]))
    check(len(calls)==len(TIMES[wave]),"call count")
    for now,req in zip(TIMES[wave],calls):
        reply=node.handle(now,req)
        out["replies"].append(wire(reply))
    return out


def create(path,data):
    with path.open("xb") as f:
        f.write(data)


def main(peer,wave,job):
    check(peer in WAVES[wave],"role schedule")
    base=Path.cwd()
    c,s=modules(HERE)
    node=s["Endpoint"](c)
    receipts=[i for i in range(1,wave) if peer in WAVES[i]]
    target=base/("receipt%d.json"%wave)
    packs=sorted(x.name for x in base.glob("*.pkg"))
    if peer==15 and wave==5 and not target.exists():
        check(not packs and not (base/"index.bin").exists() and
              not list(base.glob("receipt*.json")),"new holder starts empty")
    else:
        check(packs==[ROLES[peer]+".pkg"],"one installed role")
    if peer!=15:
        idx=(base/"index.bin").read_bytes()
        package=(base/packs[0]).read_bytes()
        check(sha(idx)==ROOT.hex() and node.install(idx,package)==ROLES[peer],"seed role")
    prev=None
    for count,n in enumerate(receipts):
        raw=(base/("receipt%d.json"%n)).read_bytes()
        record=json.loads(raw)
        check(raw==linear(record),"stored receipt")
        got=step(node,c,s,peer,n,record["input"],prev,count,record["output"]["python"])
        check(got==record["output"],"replay")
        prev=sha(raw)
    if peer==15 and wave==7:
        check((base/"B.pkg").read_bytes()==node.packages[ROOT,"B"] and
              (base/"index.bin").read_bytes()==node.indices[ROOT],"reopen repaired files")
    version=".".join(str(i) for i in sys.version_info[:3])
    out=step(node,c,s,peer,wave,job,prev,len(receipts),version)
    record=linear(dict(input=job,output=out))
    if target.exists():
        check(target.read_bytes()==record,"identical re-read")
        if wave==5:
            check((base/"B.pkg").read_bytes()==node.packages[ROOT,"B"] and
                  (base/"index.bin").read_bytes()==node.indices[ROOT],"re-read repaired files")
    else:
        if wave==5:
            create(base/"index.bin",node.indices[ROOT])
            create(base/"B.pkg",node.packages[ROOT,"B"])
        create(target,record)
    check(target.read_bytes()==record,"cold receipt")
    sys.stdout.buffer.write(linear(out))


if __name__=="__main__":
    main(int(sys.argv[1]),int(sys.argv[2]),json.load(sys.stdin))
