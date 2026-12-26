"""Materialize only the public history for fitting, one record at a time."""
import csv
from decimal import Decimal
from hashlib import sha1,sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
from sense_prepare import BIAS,HERE,SOURCE,check,digest,pin,put

OBJECTS={"Train":"d956904cd5991422f70598453571572f5e6ba7f3","Test":"c27ca44ca20b15a40da9e96ca1867f1fff7aeecb"}
RULE="de0ef7c0eb1cc92165f78d8b0339e8f3556221e45e99407dda134396d0bb0ece"
N=48000
C=18
GROUP=6000


def window(c):
    check(2<=c<=12,"periods")
    b=max(1,c//3)
    return 16+12*c,13+12*(c-b),b


def stream(repo,part):
    args=["git","-C",str(repo)]
    name=SOURCE+f":Dataset/{part}/Monthly-{part.lower()}.csv"
    blob=subprocess.check_output([*args,"rev-parse",name]).decode().strip()
    check(blob==OBJECTS[part],"object")
    size=int(subprocess.check_output([*args,"cat-file","-s",blob]))
    h=sha1(f"blob {size}\0".encode())
    def feed(src):
        for line in src:
            h.update(line)
            yield line.decode("utf-8-sig")
    seen=0
    with subprocess.Popen([*args,"cat-file","blob",blob],stdout=subprocess.PIPE) as child:
        src=csv.reader(feed(child.stdout))
        next(src)
        for seen,record in enumerate(src,1):
            check(record[0]=="M"+str(seen),"identity")
            while record[-1]=="":
                record.pop()
            if part=="Train":
                c=min(12,(len(record)-17)//12)
                n,_,_=window(c)
            else:
                check(len(record)==1+C,"horizon")
                n,c=C,0
            values=[round(Decimal(v)*1000000) for v in record[-n:]]
            check(max(map(abs,values))<=BIAS//5,"numeric domain")
            yield c,values
    check(child.returncode==0 and seen==N and h.hexdigest()==blob,"complete")


def materialize(repo,part,dest):
    check(digest(HERE/"MONTH_PLAN.md")==RULE,"registration")
    dest.mkdir()
    if part=="Test":
        h=sha256()
        with (dest/"labels.bin").open("xb") as out:
            for _,row in stream(repo,part):
                data=struct.pack("<18q",*row)
                h.update(data)
                out.write(data)
        return dict(labels=h.hexdigest())
    (dest/"visible").mkdir()
    (dest/"hidden").mkdir()
    withheld=bytearray()
    h=sha256()
    counts=[0]*13
    with (dest/"visible"/"past.bin").open("xb") as out:
        for c,row in stream(repo,part):
            counts[c]+=1
            data=struct.pack(f"<B{len(row)-1}q",c,*row[:-1])
            out.write(data)
            h.update(data)
            withheld+=struct.pack("<q",row[-1])
    put(dest/"hidden"/"paid.bin",withheld)
    return dict(counts=counts,visible=h.hexdigest(),hidden=pin(withheld))


def prefixes(folder,key):
    h=sha256()
    with (folder/"past.bin").open("rb") as f:
        for i in range(N):
            raw=f.read(1)
            c=raw[0]
            n,_,_=window(c)
            data=f.read(8*(n-1))
            h.update(raw+data)
            yield c,struct.unpack(f"<{n-1}q",data)
        check(not f.read(1) and h.hexdigest()==key,"fit input")


if __name__=="__main__":
    _,repo,part,dest=sys.argv
    print(json.dumps(materialize(Path(repo),part,Path(dest)),sort_keys=True,indent=2))
