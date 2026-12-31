"""Two unpaired sums identify a cone of permissible timing edits. No time markers or network."""
import os,sys,struct,runpy,hashlib,json,math
from fractions import Fraction as F
from pathlib import Path
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def need(q):
    if not q:raise ValueError("timing certificate")
def module(name,h):
    p=P/name
    need(p.is_file()and not p.is_symlink()and sha(p.read_bytes())==h)
    return runpy.run_path(str(p))
TAP="0ac2dd376cb9d4262bcbe9f8eb35587d482b6db01dd4c8ade8441a07df5b348e"
tap=module("history_av_tap.py",TAP)
np=tap["np"]
clock=tap["clock"]
HEADS=tap["HEADS"]
AXIS=tuple(range(-4,5))
OLD=(0,0,0,0,1,0,0,0,0)
def field(w):
    need(len(w)==9 and all(type(v)is int and 0<=v<=65535 for v in w)and sum(w)>0)
    return struct.pack("<9H",*w)
def centroid(w):return F(sum(k*v for k,v in zip(AXIS,w)),sum(w))
def sign(x):return int(x>0)-int(x<0)
def views(z,p):
    need(z.shape==(34,4)and z.dtype==np.int64 and abs(z).max()<=393216 and p in (1,-1))
    v=z[:,0]+p*z[:,1]
    a=z[:,2]+p*z[:,3]
    return v[2:28]+2*v[3:29]+v[4:30],np.stack([a[i:i+26]for i in range(9)])

def signal(z):
    u,y=views(z,1)
    return tuple(round(255*tap["signed"](u,v))for v in y)
def direction(z):
    u,y=views(z,-1)
    return tuple(tap["centered"](u,v)for v in y)
def read(d,w):return sign(sum(x*y for x,y in zip(d,w)))
def observe(pair,a,b):
    return (tap["observe"](pair[0],a),tap["observe"](pair[1],b))

def region(r,abs_tol,rel):
    top=max(r)
    return {i for i,v in enumerate(r)if top-v<=max(abs_tol,top//rel)}
def select(left,right,dots,params):
    # Each signal supplies a set of candidates. Retain their union, never only their intersection.
    minimum,abs_tol,rel,exclusion,spread=params
    if min(max(left),max(right))<minimum:return 1,0,OLD
    a,b=region(left,abs_tol,rel),region(right,abs_tol,rel)
    both=a|b
    mask=sum(1<<i for i in both)
    if any(abs(i-4)<exclusion for i in both):return 2,mask,OLD
    if max(both)-min(both)>spread or min(both)<4<max(both):return 3,mask,OLD
    signs={sign(dots[i])for i in both}
    if len(signs)!=1 or 0 in signs:return 4,mask,OLD
    # Support-only magnitudes. A unit floor keeps every retained hypothesis alive.
    w=tuple(max(1,t)**2 if i in both else 0 for i,t in enumerate(left))
    field(w)
    need(read(dots,w)==next(iter(signs)))
    return 0,mask,w
