"""Materialize the frozen synthetic TCV1 example. Standard library, Python 3.9+."""
import argparse
import base64
import errno
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import zlib

VECTOR="211a0bf9c7904d84161c53b1a30e4d7b5e0cc76f7044aa4b0cb6b0a9322d3e33"
WIRE="cec5a9f5ec7e4120dd6d9e7c6426539848229b3e160b09d1593e27b2576d18bb"
COMMIT=("2f621eadf542b1f8d67945509ea24582b7ce43abcc1d6c79041f4b243b2fd696"
        "7ec3776ad389193194362b974e7ba10eee9a6eb11431f30263d0d022cfad5959")
MODEL="d6de601f7577e452742d2eb3e1751b1f3f93187c77db6023c9c2db8962edc0a2"
ENV="5656ca37589a1555b6070499c39325fc6cc4539359ecf6d45f87dcc586d47215"
FILES=("libraries.bin","runtime.bin","base.bin","tokenizer.json")
PHYSICAL=("libraries.bin","runtime.bin","base.bin","tokenizer.bin")
HEADER=struct.Struct(">4sH32s64s")


def check(ok,label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).digest()


def domain(label,b):
    return sha(b"trnm.cell-"+label+b".v1\x00"+b)


class Parser:
    def __init__(self,blob,magic):
        self.b=blob
        self.i=0
        check(self.take(4)==magic,"wire format")

    def take(self,n):
        v=self.b[self.i:self.i+n]
        check(len(v)==n,"frame size")
        self.i+=n
        return v

    def number(self,n):
        return int.from_bytes(self.take(n),"big")

    def framed(self):
        return self.take(self.number(4))

    def refs(self):
        return tuple(self.number(2) for _ in range(self.number(2)))

    def context(self):
        family=self.take(self.number(1))
        parts=tuple(self.take(32) for _ in range(5))
        check(family==b"complete-version-test" and
              parts[:4]==tuple(bytes([j])*32 for j in range(1,5)),"synthetic context")
        return family,parts

    def done(self):
        check(self.i==len(self.b),"canonical extent")


def closure(b,generation,profile,runtime,root,expected):
    f=Parser(b,b"TCD1")
    check(f.number(8)==generation and f.take(32)==bytes([profile])*32,"component version")
    release=Parser(f.framed(),b"TCR1")
    context=release.context()
    check(context[1][-1]==runtime,"component binding")
    ids=[release.take(32) for _ in range(release.number(4))]
    release.done()
    check(f.refs()==(root,) and f.number(2)==len(expected),"dependency roots")
    rows=[]
    for name,role,deps in expected:
        check(f.take(f.number(2))==name.encode() and f.number(1)==role,"member order")
        rows.append((f.take(32),context,f.take(32),f.number(8)))
        check(f.refs()==deps,"dependency edges")
    f.done()
    check(ids==sorted(r[0] for r in rows) and len(set(ids))==2,"release membership")
    return rows


def parse(wire):
    check(len(wire)==2413 and sha(wire).hex()==WIRE,"frozen wire")
    version=hashlib.sha512(b"TRNM/Cell/CompleteVersion/v1\x00"+wire).hexdigest()
    check(version==COMMIT,"full version pin")
    root=Parser(wire,b"TCV1")
    model,env=root.framed(),root.framed()
    env_id=domain(b"dependency-closure",env)
    model_id=domain(b"model-release-root",model)
    check(env_id.hex()==ENV and model_id.hex()==MODEL,"component pins")
    model_reader=Parser(model,b"TMR1")
    graph=model_reader.framed()
    roster=domain(b"model-router-roster",bytes(2))
    check(model_reader.take(33)==roster+bytes(1),"empty router roster")
    model_reader.done()
    env_model=b"TMR1"+struct.pack(">I",len(env))+env+roster+bytes(1)
    env_model_id=domain(b"model-release-root",env_model)
    rows=closure(env,1,6,bytes([5])*32,1,[(FILES[0],6,()),(FILES[1],6,(0,))])
    rows+=closure(graph,2,7,env_id,0,[(FILES[2],1,(1,)),(FILES[3],2,())])
    check(len(set(r[0] for r in rows))==4 and root.number(2)==4,"four-member union")
    manifests={}
    for member,ctx,payload,size in sorted(rows):
        raw=root.framed()
        f=Parser(raw,b"TCM1")
        check(domain(b"manifest",raw)==member and f.context()==ctx,"manifest identity")
        check(f.number(8)==size==32769 and f.take(32)==payload,"declared payload")
        check(f.number(4)==16384 and f.number(4)==3,"chunking")
        chunks=[(f.number(4),f.take(32)) for _ in range(3)]
        check([c[0] for c in chunks]==[16384,16384,1],"chunk lengths")
        f.done()
        manifests[member]=(payload,chunks)
    root.done()
    proof=dict(commitment_sha512=version,wire_sha256=WIRE,model_root=MODEL,
               environment_closure=ENV,derived_empty_roster_environment_root=env_model_id.hex())
    return proof,[(m,)+manifests[m] for m,_,_,_ in rows]


def vector():
    raw=Path("vector449.json").read_bytes()
    check(sha(raw).hex()==VECTOR,"frozen projection")
    v=json.loads(raw)
    wire=zlib.decompress(base64.b64decode(v["wire_zlib_b64"],validate=True))
    check((v["schema"],v["wire_bytes"],v["payload_bytes"],v["chunk_scans"])==
          ("trnm-cell-complete-version-vector-v1",2413,131076,12),"counts")
    check((v["commitment_sha512"],v["model_root"],v["environment_closure"],v["wire_sha256"])==
          (COMMIT,MODEL,ENV,WIRE),"projection pins")
    return wire


def write_once(path,data):
    with path.open("xb") as out:
        check(out.write(data)==len(data),"write")
        out.flush()
        os.fsync(out.fileno())


def sync_dir(path):
    fd=os.open(str(path),os.O_RDONLY|getattr(os,"O_DIRECTORY",0))
    try:
        os.fsync(fd)
        return True
    except OSError as err:
        if err.errno in (errno.EINVAL,errno.ENOTSUP):
            return False
        raise
    finally:
        os.close(fd)


def scan(folder,wire,destination=None):
    proof,rows=parse(wire)
    contents=hashlib.sha256()
    files=[]
    device=folder.stat().st_dev
    for logical,physical,(member,expected,chunks) in zip(FILES,PHYSICAL,rows):
        path=folder/physical
        check(path.is_file() and not path.is_symlink() and path.stat().st_dev==device,"same-slot file")
        with path.open("rb") as f:
            parts=[]
            for size,pin in chunks:
                b=f.read(size)
                check(len(b)==size and sha(b)==pin,"piece readback")
                parts.append(b)
            check(not f.read(1),"whole length")
        data=b"".join(parts)
        check(len(data)==32769 and sha(data)==expected,"whole payload")
        if destination is not None:
            write_once(destination/physical,data)
        contents.update(data)
        files.append(dict(name=logical,manifest=member.hex(),payload=sha(data).hex(),bytes=len(data),
                          chunks=[sha(b).hex() for b in parts]))
    return dict(version=proof,files=files,ordered_payload_sha256=contents.hexdigest(),
                payload_B=sum(f["bytes"] for f in files),chunk_checks=sum(len(f["chunks"]) for f in files))


def active(slot):
    return HEADER.pack(b"R449",slot,bytes.fromhex(WIRE),bytes.fromhex(COMMIT))


def open_pointer(base,slot):
    data=(base/"ACTIVE").read_bytes()
    check(data==active(slot),"slot version")
    _,owner,key,_=HEADER.unpack(data)
    directory=base/key.hex()
    check(owner==slot and directory.is_dir() and not directory.is_symlink() and
          (base/"ACTIVE").stat().st_dev==directory.stat().st_dev==base.stat().st_dev,"slot binding")
    return directory


def run(mode,slot):
    base=Path("slot-%d"%slot)
    pointer=active(slot)
    sync=[]
    if mode=="install":
        wire=vector()
        parse(wire)
        base.mkdir(mode=0o700)
        sync.append(sync_dir(Path.cwd()))
        stage=base/"pending"
        stage.mkdir(mode=0o700)
        write_once(stage/"version.bin",wire)
        initial=scan(Path.cwd(),wire,stage)
        sync.append(sync_dir(stage))
        stored=scan(stage,(stage/"version.bin").read_bytes())
        check(initial==stored,"staged readback")
        generation=base/WIRE
        stage.rename(generation)
        sync.append(sync_dir(base))
        tmp=base/"next"
        write_once(tmp,pointer)
        os.replace(str(tmp),str(base/"ACTIVE"))
        sync.append(sync_dir(base))
        check(open_pointer(base,slot)==generation,"published")
    else:
        generation=open_pointer(base,slot)
        version=generation/"version.bin"
        check(version.stat().st_dev==generation.stat().st_dev,"metadata location")
        stored=scan(generation,version.read_bytes())
        check(open_pointer(base,slot)==generation,"same pointer after scan")
    return dict(schema="local-tcv1-physical-v1",mode=mode,slot=slot,
        agent_sha256=sha(Path(__file__).read_bytes()).hex(),python=".".join(map(str,sys.version_info[:3])),
        source_vector_pin=VECTOR,pointer_sha256=sha(pointer).hex(),pointer_B=len(pointer),version_B=2413,
        source_scans=int(mode=="install"),replica_scans=1,directory_sync=sync,
        payload_B_per_scan=stored["payload_B"],chunks_per_scan=stored["chunk_checks"],
        replica=stored,production_observation=False)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=("install","read"))
    ap.add_argument("slot",type=int,choices=(1,2,3))
    args=ap.parse_args()
    print(json.dumps(run(args.mode,args.slot),sort_keys=True,separators=(",",":")))
