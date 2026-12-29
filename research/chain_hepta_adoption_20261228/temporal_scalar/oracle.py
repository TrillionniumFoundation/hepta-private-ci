"""Exact-integer reference for a scalar implicit Euler interpolation."""
from hashlib import sha256
import json
import itertools
import base64
import zlib

DAY = 86400 * 10**6
MAX = (1 << 64) - 1
H = 8 << 24


def project(a, b, bits):
    q,r = divmod(abs(a),b)
    if bits==48 and (r*2>b or (2*r==b and q%2==1)):
        q+=1
    if bits not in (0,37,48):
        raise ValueError('format')
    return -q if a<0 else q


def step(bits,tau,dt,x,d):
    scale=1<<bits
    # Form the entire numerator without a fixed width limit.
    y=project(tau*x + dt*d*scale, tau+dt, bits)
    return y,project(y,scale,bits)


def cases():
    for bits in (37,48):
        s=1<<bits
        states=[-H*s,-H*s+1,-s-1,-s,-s+1,-3,-2,-1,0,1,2,3,s-1,s,s+1,H*s-1,H*s]
        inputs=[-H,-H+1,-(1<<24),-1,0,1,1<<24,H-1,H]
        for t,dt,x,d in itertools.product([1,2,3,DAY-1,DAY],[1,2,3,DAY,DAY+1,1<<63,MAX-1,MAX],states,inputs):
            yield bits,t,dt,x,d
        # Same parameter and interval for rising and falling half-integer ties.
        for x in [-5,-3,-1,1,3,5]:
            for d in (-1,0,1):
                yield bits,7,7,x,d
        for sign in (1,-1):
            x=0
            for n in range(1,11001):
                d=sign*(1<<24)
                yield bits,DAY,1,x,d
                x=step(bits,DAY,1,x,d)[0]


def summary():
    p=sha256()
    r=sha256()
    count=outside=ties=0
    for b,t,dt,x,d in cases():
        y,q=step(b,t,dt,x,d)
        full=t*x+dt*(d<<b)
        if not -H*(1<<b)<=y<=H*(1<<b) or abs(q)>H:
            raise ValueError('outside')
        if not -(1<<127)<=full<(1<<127):
            outside+=1
        if b==48 and abs(full)%(t+dt)*2==t+dt:
            ties+=1
        p.update(f'{b} {t} {dt} {x} {d}\n'.encode())
        r.update(f'{y} {q}\n'.encode())
        count+=1
    tracks=[]
    for b,d in itertools.product((0,37,48),(1<<24,-(1<<24))):
        x=0
        first=None
        for i in range(1,11001):
            x,q=step(b,DAY,1,x,d)
            if q!=0 and first is None:
                first=i
        tracks.append(dict(bits=b,drive=d,first_shown_nonzero=first,step_count=i,shown=q,state=x))
    return dict(rows=count,input_sha=p.hexdigest(),output_sha=r.hexdigest(),outside_i128=outside,
                exact_internal_half_ties_in_48=ties,tracks=tracks)


if __name__=='__main__':
    data=json.dumps(summary(),sort_keys=True,separators=(',',':')).encode()
    with open('euler360.b64','xb') as f:
        f.write(base64.b64encode(zlib.compress(data,9)))
