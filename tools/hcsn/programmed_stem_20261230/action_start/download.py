"""Read a single frozen public generation. Resume only verified blocks."""
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from pathlib import Path
import sys,hashlib,json,time
from source16 import SPEC,enable,gate,META,location
from evaluate_start import lock
from fetch import sha,check
from integrity import audit

BLOCK=8<<20
URL=META["base"]+META["file"].format(shard=SPEC["shard"])+"?generation="+SPEC["generation"]


def pull(offset,total):
    for trial in range(3):
        try:
            end=offset+total-1
            q=Request(URL,headers={"Range":f"bytes={offset}-{end}","Accept-Encoding":"identity"})
            with urlopen(q,timeout=65) as r:
                check(r.status==206,"HTTP")
                check(r.headers.get("x-goog-generation")==SPEC["generation"],"generation")
                check(r.headers.get("Content-Range")==f'bytes {offset}-{end}/{SPEC["size"]}',"range")
                data=r.read(total+1)
                check(len(data)==total,"length")
            return data
        except Exception as e:
            print("retry",offset,total,type(e).__name__,file=sys.stderr,flush=True)
            if trial<2:
                time.sleep(1)
    check(total>1<<20,"range unavailable")
    return pull(offset,total//2)+pull(offset+total//2,total//2)


def get(root):
    enable()
    lock()
    gate()
    dest=location(root,SPEC)
    if not dest.exists():
        root.mkdir(exist_ok=True)
        def block(i):
            f=root/("block-%03d"%i)
            if not f.exists():
                data=pull(i*BLOCK,BLOCK)
                payload=hashlib.sha256(data).digest()+data
                with f.open("xb") as w:
                    w.write(payload)
            x=f.read_bytes()
            check(len(x)==BLOCK+32 and hashlib.sha256(x[32:]).digest()==x[:32],"block")
            print("block",i,file=sys.stderr,flush=True)
            return f
        with ThreadPoolExecutor(max_workers=3) as pool:
            pieces=list(pool.map(block,range((SPEC["mib"]<<20)//BLOCK)))
        part=dest.with_suffix(".assemble")
        with part.open("xb") as w:
            for piece in pieces:
                d=piece.read_bytes()
                check(hashlib.sha256(d[32:]).digest()==d[:32],"changed block")
                w.write(d[32:])
        check(part.stat().st_size==(SPEC["mib"]<<20),"prefix")
        part.rename(dest)
        for p in pieces:
            p.unlink()
    return audit(root,"new")


if __name__=="__main__":
    print(json.dumps(get(Path(sys.argv[1])),indent=2))
