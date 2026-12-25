"""Stream the pinned M4 daily objects. The fit directory has no paid C inputs."""
import csv
from decimal import Decimal
from hashlib import sha1,sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

SOURCE="6c1067e5a57161249b17289a565178dc7a3fb3ca"
OBJECTS={"Train":"2393f4c26e7e002b3df8d173d83902ab26596928","Test":"141594f92a932b99000c0566d94f0130ee3ec635"}
N=4227
BIAS=1<<50
HERE=Path(__file__).resolve().parent


def check(value,name):
    if not value:
        raise ValueError(name)


def pin(data):
    return sha256(data).hexdigest()


def digest(path):
    return pin(path.read_bytes())


def dump(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()


def put(path,data):
    with path.open("xb") as f:
        f.write(data)


def load(file,width):
    raw=file.read_bytes()
    check(len(raw)==N*width*8,"extent")
    return list(struct.iter_unpack("<"+"q"*width,raw))


def rows(repo,kind):
    name=f"Dataset/{kind}/Daily-{kind.lower()}.csv"
    command=["git","-C",str(repo)]
    def git(*args):
        return subprocess.check_output([*command,*args]).decode().strip()
    key=git("rev-parse",SOURCE+":"+name)
    check(key==OBJECTS[kind],"object")
    length=int(git("cat-file","-s",key))
    fingerprint=sha1(f"blob {length}\0".encode())
    count=0
    def lines(raw):
        for line in raw:
            fingerprint.update(line)
            yield line.decode("utf-8-sig")
    size=88 if kind=="Train" else 14
    with subprocess.Popen([*command,"cat-file","blob",key],stdout=subprocess.PIPE) as task:
        parsed=csv.reader(lines(task.stdout))
        next(parsed)
        for count,record in enumerate(parsed,1):
            check(record[0]=="D"+str(count),"ID")
            while record[-1]=="":
                record.pop()
            check(len(record)>size and (kind=="Train" or len(record)==size+1),"horizon")
            sample=[round(Decimal(v)*1000000) for v in record[-size:]]
            check(max(map(abs,sample))<=BIAS,"micro units")
            yield sample
    check(task.returncode==0 and count==N and fingerprint.hexdigest()==key,"complete object")


def create(repo,kind,dest):
    dest.mkdir()
    if kind=="Train":
        a=bytearray()
        future=bytearray()
        for data in rows(repo,kind):
            a+=struct.pack("<87q",*data[:87])
            future+=struct.pack("<q",data[87])
        (dest/"visible").mkdir()
        (dest/"unseen").mkdir()
        put(dest/"visible"/"prefix.bin",a)
        put(dest/"unseen"/"first.bin",future)
        return dict(prefix=pin(a),withheld=pin(future))
    truth=b"".join(struct.pack("<14q",*row) for row in rows(repo,kind))
    put(dest/"labels.bin",truth)
    return dict(truth=pin(truth))


if __name__=="__main__":
    _,repo,kind,directory=sys.argv
    print(json.dumps(create(Path(repo),kind,Path(directory)),sort_keys=True))
