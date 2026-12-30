"""Split or reconstruct canonical prediction bytes. No access to reference labels."""
from pathlib import Path
from hashlib import sha256
import json
import argparse


def encode(item):
    return (json.dumps(item,sort_keys=True,separators=(",",":"))+"\n").encode()


def check(ok):
    if not ok:
        raise ValueError("prediction bundle")


def archive(source,dest):
    check(not dest.exists())
    stamp=(source/"seal.json").read_bytes()
    raw=(source/"predictions.json").read_bytes()
    check(sha256(raw).hexdigest()==json.loads(stamp)["sha256"])
    rows=json.loads(raw)
    keys=sorted(rows)
    check(keys==["%03d"%n for n in range(1,21)] and raw==encode(rows))
    dest.mkdir()
    for k in range(0,len(keys),4):
        data={name:rows[name] for name in keys[k:k+4]}
        (dest/("block_%02d.json"%(1+k//4))).write_bytes(encode(data))
    (dest/"seal.json").write_bytes(stamp)


def recover(source,dest=None):
    rows={}
    ids=[source/("block_%02d.json"%n) for n in range(1,6)]
    for j,path in enumerate(ids):
        blob=path.read_bytes()
        mapping=json.loads(blob)
        check(blob==encode(mapping) and sorted(mapping)==
              ["%03d"%n for n in range(1+4*j,min(5+4*j,21))])
        rows.update(mapping)
    blob=encode(rows)
    seal=(source/"seal.json").read_bytes()
    stamp=json.loads(seal)
    check(sha256(blob).hexdigest()==stamp["sha256"] and len(rows)==stamp["files"]==20)
    size=sum(len(bytes.fromhex(v["rows"])) for v in rows.values())
    check(size==stamp["rows"]*(14 if 'arms' in stamp else 10) and not stamp["authority"])
    if dest:
        dest.mkdir()
        (dest/"predictions.json").write_bytes(blob)
        (dest/"seal.json").write_bytes(seal)
    return stamp


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("archive","recover"))
    p.add_argument("source",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    if a.action=="archive":
        archive(a.source,a.out)
        print(recover(a.out)["sha256"])
    else:
        print(recover(a.source,a.out)["sha256"])
