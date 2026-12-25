"""Pin all M4 quarterly members. Labels can be materialized separately after selection."""
from decimal import Decimal
from hashlib import sha1
from pathlib import Path
import csv
import json
import struct
import subprocess
import sys
from sense_prepare import SOURCE,BIAS,HERE,check,digest,pin,put

OBJECTS={"Train":"94ce474ab74463e3db3edb616b5948be6af5079c","Test":"841cd91e32a95756e1d8a639997eafa448de9150"}
PLAN="8b2305b8c51853ac49b8c3fc6712a4366dd1f37b708cb847faa6e01d46552f99"
N=24000
BLOCK=3000
FEE=64
HORIZON=8


def layout(n):
    check(n in (16,32,48,64),"window")
    k=n//16
    h=4*k+1
    a=range(h,h+8*k-4)
    b=range(a.stop+1,n-2)
    check(len(b)==4*k and b.stop+1==n-1,"chronology")
    return h,a,b


def rows(repo,role):
    path=f"Dataset/{role}/Quarterly-{role.lower()}.csv"
    base=["git","-C",str(repo)]
    def git(*args):
        return subprocess.check_output([*base,*args]).decode().strip()
    key=git("rev-parse",SOURCE+":"+path)
    check(key==OBJECTS[role],"object")
    size=int(git("cat-file","-s",key))
    proof=sha1(f"blob {size}\0".encode())
    def feed(f):
        for line in f:
            proof.update(line)
            yield line.decode("utf-8-sig")
    count=0
    with subprocess.Popen([*base,"cat-file","blob",key],stdout=subprocess.PIPE) as p:
        data=csv.reader(feed(p.stdout))
        next(data)
        for count,record in enumerate(data,1):
            check(record[0]=="Q"+str(count),"identity")
            while record[-1]=="":
                record.pop()
            size=len(record)-1
            if role=="Train":
                take=min(size//16,4)*16
                layout(take)
            else:
                check(size==HORIZON,"C size")
                take=HORIZON
            row=[round(Decimal(v)*1000000) for v in record[-take:]]
            check(max(map(abs,row))<=BIAS,"range")
            yield row
    check(p.returncode==0 and count==N and proof.hexdigest()==key,"file")


def prepare(repo,role,root):
    check(digest(HERE/"QUARTER_PLAN.md")==PLAN,"preregistered")
    root.mkdir()
    if role=="Train":
        visible=bytearray()
        hidden=bytearray()
        sizes=[0]*4
        for row in rows(repo,role):
            n=len(row)
            sizes[n//16-1]+=1
            visible+=struct.pack(f"<B{n-1}q",n,*row[:-1])
            hidden+=struct.pack("<q",row[-1])
        (root/"visible").mkdir()
        (root/"unseen").mkdir()
        put(root/"visible"/"history.bin",visible)
        put(root/"unseen"/"first.bin",hidden)
        return dict(visible=pin(visible),hidden=pin(hidden),windows=sizes)
    labels=b"".join(struct.pack("<8q",*v) for v in rows(repo,role))
    put(root/"labels.bin",labels)
    return dict(test=pin(labels))


def read_history(folder,expected):
    raw=(folder/"history.bin").read_bytes()
    check(pin(raw)==expected,"prefix")
    pos=0
    for _ in range(N):
        n=raw[pos]
        layout(n)
        yield struct.unpack_from(f"<{n-1}q",raw,pos+1)
        pos+=1+8*(n-1)
    check(pos==len(raw),"all series")


if __name__=="__main__":
    _,repo,role,root=sys.argv
    print(json.dumps(prepare(Path(repo),role,Path(root)),sort_keys=True))
