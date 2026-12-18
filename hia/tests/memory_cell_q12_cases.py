"""Deterministic original-domain inputs for the HIA Memory Cell Q12 gate."""

import array
import random
import struct
import sys

def i16bytes(values):
 a=array.array("h",values)
 if sys.byteorder!="little":a.byteswap()
 return a.tobytes()
def words(values):return b"".join(struct.pack("<Q",v) for v in values)
def case(name,n,h,b,features,weights):
 assert len(features)==n and len(weights)==(n+1)*h+(h+1)*b
 return {"name":name,"n":n,"h":h,"b":b,"features":features,"weights":weights}
def corpus():
 rows=[]
 for b in (1,5,32):rows.append(case("zero-bit-boundary-"+str(b),1,1,b,[0],[0]*(2+2*b)))
 for x in (-4096,-2049,-2048,-2047,-1,0,1,2047,2048,2049,4096):
  rows.append(case("round-half-"+str(x),1,1,3,[x],[1,0,1,-1,32767,0,0,0]))
 corners=(-32768,-32767,-4096,-1,0,1,4096,32767)
 rows.append(case("boundary-base",2,3,4,[-4096,4096],[corners[i%len(corners)] for i in range(25)]))
 for n,h,b in ((512,1024,32),(512,1024,1),(1,1024,32),(512,1,32)):
  count=(n+1)*h+(h+1)*b
  rows.append(case("maximum-"+str((n,h,b)),n,h,b,[(-4096,0,4096)[i%3] for i in range(n)],[corners[i%len(corners)] for i in range(count)]))
 rng=random.Random(0x484d43454c4c33)
 for i in range(128):
  n=rng.randint(1,32);h=rng.randint(1,64);b=rng.randint(1,32)
  bound=8 if i%2 else 32768
  weights=[rng.randrange(-bound,bound) for _ in range((n+1)*h+(h+1)*b)]
  rows.append(case("random-"+str(i),n,h,b,[rng.randint(-4096,4096) for _ in range(n)],weights))
 for x in (-32768,-4097,4097,32767):
  rows.append(case("invalid-feature-"+str(x),1,1,1,[x],[1,0,1,0]))
 return rows
def frame(row):
 n,h,b=row["n"],row["h"],row["b"];w=row["weights"];first=n*h
 prefix=words([1,n,h,b,first,(h+1)*b,0,4096]+[x&65535 for x in row["features"]]+[x&65535 for x in w[first:]])
 source=i16bytes(w[:first]);workspace=prefix+b"\x6b"*((h+1+b)*8)
 return source,workspace,len(prefix),32+8*b
