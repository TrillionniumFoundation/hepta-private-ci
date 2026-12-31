"""An online 23-bit mixed-radix observer plus a sparse readout in unreachable R6 bits."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r8_receipt as receipt
import r8_long as long
import r8_transfer as tr
from r7_core import need,sha
c=receipt.c
SHORT=(0,1,2,4)
LONG=(3,5)
TRIALS=c.r.LAWS+tr.TEST
def laws(n):return [law for law in TRIALS if law[1]==n]
K=7
def tile(n):
    return (4, K) if n==64 else (17, 4)
def shape(n):
    g,k=tile(n)
    return 49*g,(17-k)<<k
def index(n,c,g,q,z):
    groups,k=tile(n)
    a,b=shape(n)
    h=q-z.bit_count()
    need(0<=c<=48 and 0<=g<groups and 0<=h<=16-k and 0<=z<1<<k,'coordinates')
    return (groups*c+g)*b+(h<<k)+z
def key(n,j):
    groups,k=tile(n);a,b=shape(n)
    need(type(j)is int and 0<=j<a*b,'active index')
    i,t=divmod(j,b)
    cc,g=divmod(i,groups)
    h,z=divmod(t,1<<k)
    return cc,g,h+z.bit_count(),z
def inherited(n,u,g,q,z):
    if n==64:return (u*4+g)*272+q*16+z%16,False
    return long.index(u,q),bool(u<=20 and q<=8)
def lift(n,B,j):
    addr,t=inherited(n,*key(n,j))
    return bool(B[addr])^t
NAMES=(64,96,128)
BASES={64:0}
for i,n in enumerate(NAMES):
    if i:
        a,b=shape(NAMES[i-1])
        BASES[n]=BASES[NAMES[i-1]]+a*b
COUNT=BASES[128]+shape(128)[0]*shape(128)[1]
need(COUNT<1<<20,'address width')
def origin():
    seed,first,second=receipt.installed(receipt.source())[0]
    need(sha(second)=='78b119eca40cf759ccf92e297963bc92b753dc7f7104101b07d31939561946ef','R8 path')
    return seed,first,second
