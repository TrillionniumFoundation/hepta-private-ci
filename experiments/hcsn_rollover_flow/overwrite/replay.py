"""Addressed erase, overwrite, and copy in the same recurrent state arrays."""
from pathlib import Path
import json
import sys
import numpy as np
from implicit.cell import R0,step,preactivation
from implicit.link import transfer
from implicit.tube import A,B,C1,R1
from .certify import K,STEPS


def norm(s,h):
    a,b,c,d=map(float,(-2*A*(C1+R1),2*A,2*B*R1,-2*B))
    w=(a-d)/2
    q=h-R0
    return np.sqrt((-c*s*s+2*w*s*q+b*q*q)/(-c-w*w/b))


def address(word,bits,rng):
    # Each bank produces its own independently perturbed address vector.
    j=np.arange(bits)
    target=(word[:,None]>>j)&1
    address=target+rng.choice([-1.e-9,1.e-9],size=target.shape)
    bank=(np.arange(2**bits)[:,None]>>j)&1
    return np.prod(np.where(bank[None],address[:,None],1-address[:,None]),axis=2)


def field(command,rng):
    raw=preactivation(command,1.)
    return .55*np.tanh(raw)+rng.choice([-4.e-7,4.e-7],size=command.shape)


def advance(s,h,u,rng):
    t,g=step(s,h,field(u,rng),.45,1.)
    e=rng.choice([-1.e-11,1.e-11],size=(2,)+s.shape)
    return t+e[0],g+e[1]


def distort(s,truth):
    # Only the stress harness uses labels, to point observations toward errors.
    v=np.expm1(s)
    e=.006999
    return np.copysign(np.where(truth,np.maximum(0.,abs(v)-e),abs(v)+e),v)


def check_read(y,z,truth):
    trigger=transfer(y,z)
    # Use a decision only to score the physical relay, not in its feedback.
    assert np.all(abs(trigger[~truth])<=3.516e-8)
    assert np.all(-trigger[truth]>.48888)
    return trigger


def run(bits=5,banks=16,rounds=24):
    rng=np.random.default_rng(35732)
    slots=2**bits
    rows=np.arange(banks)
    truth=rng.integers(0,2,(banks,slots)).astype(bool)
    s=np.zeros_like(truth,dtype=float)
    h=np.full_like(s,R0)
    zero=np.zeros_like(s)
    # Initialize only once. Each lane launches once at a different tick.
    delays=rng.integers(0,152,s.shape)
    for t in range(254):
        u=-.5*(truth&(delays==t))
        s,h=advance(s,h,u,rng)
    high_norm=0.
    largest=0.
    count=np.zeros((2,2),int)
    copy_count=0
    measured=0
    addressed=0
    for t in range(rounds):
        dst=rng.integers(slots,size=banks)
        src=(dst+rng.integers(1,slots,size=banks))%slots
        selected=np.zeros_like(truth)
        selected[rows,dst]=True
        payload=rng.integers(0,2,banks).astype(bool)
        # On alternating rounds copy from an actual, distinct slot via two analog reads.
        if t%2:
            y=(distort(s,truth)*address(src,bits,rng)).sum(axis=1)
            for _ in range(34+t%5):
                s,h=advance(s,h,zero,rng)
            z=(distort(s,truth)*address(src,bits,rng)).sum(axis=1)
            payload=truth[rows,src].copy()
            trigger=check_read(y,z,payload)
            copy_count+=banks
        else:
            trigger=-.5*payload
        before=truth[rows,dst].copy()
        np.add.at(count,(before.astype(int),payload.astype(int)),1)
        for _ in range(STEPS):
            # Neither h nor the ideal word mask is used in the controller.
            obs=s+rng.choice([-1.e-6,1.e-6],size=s.shape)
            u=-float(K)*obs*address(dst,bits,rng)
            largest=max(largest,float(abs(u).max()))
            s,h=advance(s,h,u,rng)
        high_norm=max(high_norm,float(norm(s[rows,dst],h[rows,dst]).max()))
        assert high_norm<.0003
        s,h=advance(s,h,trigger[:,None]*address(dst,bits,rng),rng)
        truth[rows,dst]=payload
        for _ in range(102+t%7):
            s,h=advance(s,h,zero,rng)
        y=distort(s,truth)
        read=rng.integers(slots,size=banks)
        first=(address(read,bits,rng)*y).sum(axis=1)
        for _ in range(34+t%5):
            s,h=advance(s,h,zero,rng)
        z=distort(s,truth)
        second=(address(read,bits,rng)*z).sum(axis=1)
        check_read(first,second,truth[rows,read])
        check_read(y,z,truth)
        measured+=truth.size
        addressed+=banks
    assert largest<.53 and np.min(count)>0
    return dict(banks=banks,slots_per_bank=slots,rounds=rounds,
                writes=banks*rounds,analog_copies=copy_count,
                transitions_00_01_10_11=count.ravel().tolist(),
                reads_all=measured,reads_addressed=addressed,
                other_slot_checks=measured-banks*rounds,errors=0,
                max_pre_write_norm=high_norm,max_abs_clear_command=largest)


def shortcut():
    # Negative control. At every phase request a zero bit by omitting its launch.
    size=151
    s,h=step(np.zeros(size),np.full(size,R0),np.full(size,-.5),.45,1.)
    for _ in range(102):
        s,h=step(s,h,0.,.45,1.)
    ss=[];hh=[]
    for _ in range(size):
        ss.append(s[0]);hh.append(h[0])
        s,h=step(s,h,0.,.45,1.)
    s=np.array(ss);h=np.array(hh)
    out={}
    for name,cmd in [('zero_command',0.),('counter_pulse',.5)]:
        x,y=step(s,h,cmd,.45,1.)
        for _ in range(102):
            x,y=step(x,y,0.,.45,1.)
        first=np.expm1(x)
        for _ in range(36):
            x,y=step(x,y,0.,.45,1.)
        pulse=transfer(first,np.expm1(x))
        out[name]=dict(phases=size,still_high=int(np.sum(pulse<-.48)),
                       valid_low=int(np.sum(abs(pulse)<=5.e-7)))
    return out


if __name__=='__main__':
    data=dict(addressed=run(),shortcut=shortcut())
    p=Path(__file__).with_suffix('.json')
    if '--write' in sys.argv:
        p.write_text(json.dumps(data,indent=2)+'\n')
    else:
        old=json.loads(p.read_text())
        for key in ('max_pre_write_norm','max_abs_clear_command'):
            assert abs(old['addressed'].pop(key)-data['addressed'][key])<1.e-9
            old['addressed'][key]=data['addressed'][key]
        assert data==old
    print(json.dumps(data,sort_keys=True))
