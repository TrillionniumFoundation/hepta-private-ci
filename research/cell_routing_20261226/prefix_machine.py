"""Exercise the independently compiled strict oracle and HIA shared entry."""
import ctypes as ct
from hashlib import sha256
import json
import math
from pathlib import Path
import shutil
from struct import Struct
import subprocess
import sys

from prefix_build import PLAN,CAP,N,LOW,STEP,check,digest,program

ROOT = Path(__file__).resolve().parent
MANIFEST = "49935aa75385d95e6b3ed7889e5bae222eaf7ba80abd4835c26d0084ee101bf4"
C = "af813cfeb4a5b1770a24172f5653bc516079daed00f82facd9340813167c06b1"
FLAGS = "-std=c11 -Wall -Wextra -Werror -fPIC -shared -O3 -fno-fast-math -ffp-contract=off -fexcess-precision=standard -Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none".split()
HEAD = Struct("<Q")
ROW = Struct("<Q7d")
OUT = Struct("<d")
CANARY = b"\x7a"*32


def pure(blob):
    n, = HEAD.unpack_from(blob)
    result = bytearray(8*n)
    w = None
    for j,t in enumerate(ROW.iter_unpack(blob[8:])):
        if t[0]:
            w = [1/N]*N
        a = [x*y for x,y in zip(w,t[1:],strict=True)]
        total = a[0]
        for b in a[1:]:
            total += b
        OUT.pack_into(result,8*j,total)
        w = [(1-STEP)*x/total+STEP/N for x in a]
    return bytes(result)


def load(path,expected):
    path = Path(path).resolve(strict=True)
    check(digest(path)==expected,"image")
    f = ct.CDLL(str(path)).f0
    f.argtypes = [ct.c_void_p,ct.c_uint64]*3
    f.restype = ct.c_uint64
    return f


def prepare(folder):
    proof = folder/"prefix_image.json"
    check(digest(proof)==MANIFEST and digest(ROOT/"prefix_ref.c")==C,"kernel sources")
    d = json.loads(proof.read_bytes())
    check(d["plan"]==PLAN and digest(ROOT/"prefix_build.py")==d["source"] and
          sha256(program()).hexdigest()==d["image"]["source"],"provenance")
    images = [folder/("route"+str(i))/"kernel.so" for i in (0,1)]
    check(all(digest(x)==d["image"]["image"] for x in images),"builds")
    exe = Path(shutil.which("gcc")).resolve()
    version = subprocess.check_output([exe,"-dumpfullversion"],text=True).strip()
    dest = Path("strict.so")
    check(not dest.exists(),"fresh output")
    subprocess.run([exe,*FLAGS,ROOT/"prefix_ref.c","-o",dest],check=True)
    check(ct.CDLL(None).fegetround()==0 and sys.byteorder=="little","rounding")
    return {"H":load(images[0],d["image"]["image"]),"C":load(dest,digest(dest))},dict(
        plan=PLAN,image=MANIFEST,c_source=C,c_image=digest(dest),compiler=digest(exe),
        version=version,flags=FLAGS,machine=digest(Path(__file__)))


class Packet:
    def __init__(self,blob,size):
        self.initial = blob+CANARY
        self.source = ct.create_string_buffer(self.initial,len(self.initial))
        self.fill = b"\xd9"*size+CANARY
        self.dst = ct.create_string_buffer(self.fill,len(self.fill))
        self.tmp = ct.create_string_buffer(CANARY,len(CANARY))
        self.args = (self.source,len(blob),self.dst,size,self.tmp,0)

    def read(self,n):
        check(self.source.raw==self.initial and self.dst.raw[n:]==self.fill[n:] and
              self.tmp.raw==CANARY,"buffer change")
        return self.dst.raw[:n]


def check_batch(funcs):
    valid = []
    invalid = []
    row = ROW.pack(1,*([1.]*7))
    small = ROW.pack(0,*([LOW]*7))
    mix = ROW.pack(1,LOW,.3,LOW,1.,.2,.6,LOW)
    for rows in (row,row+small,mix+small+row,(row+small+mix+small)*(CAP//4)):
        n = len(rows)//64
        valid.append((HEAD.pack(n)+rows,n*8+9,0))
    for blob,n in ((b"",0),(HEAD.pack(0),0),(HEAD.pack(1),8),(HEAD.pack(1)+row,7),
                   (HEAD.pack(1)+row+b"x",8),(HEAD.pack(CAP+1)+row*(CAP+1),8*(CAP+1)),
                   (HEAD.pack(2**64-1)+row,8)):
        invalid.append((blob,n,1))
    invalid += [(HEAD.pack(1)+small,8,2),(HEAD.pack(2)+row+HEAD.pack(2)+row[8:],16,2)]
    for v in (-0.,0.,-1.,float("inf"),float("-inf"),float("nan"),
              math.nextafter(LOW,0.),math.nextafter(1.,2.)):
        for i in range(7):
            bad = [.125]*7
            bad[i] = v
            invalid.append((HEAD.pack(3)+row+small+ROW.pack(0,*bad),24,2))
    for blob,capacity,code in valid+invalid:
        expected = b"" if code else pure(blob)
        for f in funcs.values():
            batch = Packet(blob,capacity)
            check(f(*batch.args)==code and batch.read(len(expected))==expected,"probe")
    return dict(valid=len(valid),invalid=len(invalid),steps=sum((len(x)-8)//64 for x,_,_ in valid))


if __name__=="__main__":
    handlers,identity = prepare(Path(sys.argv[1]))
    print(json.dumps(dict(build=identity,checks=check_batch(handlers)),sort_keys=True))
