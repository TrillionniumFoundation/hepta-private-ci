"""Only fixed public object generations and bounded byte ranges."""
from pathlib import Path
from urllib.request import Request,urlopen
import argparse,hashlib,json,time

HERE=Path(__file__).resolve().parent
META=json.loads((HERE/"SOURCE.json").read_bytes())


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def location(root,info):
    return Path(root)/("part%02d.gz"%info["shard"])


def fetch(root,i):
    info=next(o for o in META["prefixes"] if o["shard"]==i)
    dest=location(root,info)
    total=info["mib"]*(1<<20)
    url=META["base"]+META["file"].format(shard=i)+"?generation="+info["generation"]
    if not dest.exists():
        tmp=dest.with_suffix(".part")
        with tmp.open("ab") as f:
            offset=f.tell()
            check(0<=offset<=total and offset%(1<<20)==0,"unfinished block")
            while offset<total:
                for trial in range(6):
                    try:
                        right=min(total,offset+(16 if trial<2 else 4 if trial<4 else 1)*(1<<20))-1
                        q=Request(url,headers={"Range":f"bytes={offset}-{right}","Accept-Encoding":"identity"})
                        with urlopen(q,timeout=55) as r:
                            check(r.status==206,"range")
                            check(r.headers.get("x-goog-generation")==info["generation"],"version")
                            check(r.headers.get("Content-Range")==f'bytes {offset}-{right}/{info["size"]}',"range")
                            data=r.read(right-offset+2)
                            check(len(data)==right-offset+1,"size")
                        break
                    except Exception as err:
                        if trial==5:
                            raise
                        print("retry",i,offset,type(err).__name__,flush=True)
                        time.sleep(1)
                f.write(data)
                f.flush()
                offset+=len(data)
        check(not dest.exists(),"no replace")
        tmp.rename(dest)
    data=dest.read_bytes()
    check(len(data)==total and data[:2]==b"\x1f\x8b","wrong gzip prefix")
    return dict(shard=i,bytes=total,sha256=sha(data))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory")
    p.add_argument("shard",type=int)
    a=p.parse_args()
    print(json.dumps(fetch(a.directory,a.shard)))
