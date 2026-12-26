"""Addressed fast overwrite with a local two-sample observer and no access to h."""
from pathlib import Path
import sys
import json
import numpy as np
from implicit.cell import R0
from .observer import estimate,proof,ERR_SLOT
from .replay import advance,address,distort,check_read,norm
from reset import policy


def run(bits=5,banks=16,rounds=24):
    rng=np.random.default_rng(25117)
    slots=2**bits
    rows=np.arange(banks)
    truth=rng.integers(0,2,(banks,slots)).astype(bool)
    s=np.zeros_like(truth,dtype=float)
    h=np.full_like(s,R0)
    zero=np.zeros_like(s)
    # Force some first writes into the startup transient, including its largest swing.
    truth[:,0]=True
    delays=rng.integers(0,152,s.shape)
    delays[:,0]=151-np.arange(banks)%32
    for t in range(152):
        s,h=advance(s,h,-.5*(truth&(delays==t)),rng)
    high_norm=0.;largest=0.;observed=0.;sensor=0.;initial=0.
    count=np.zeros((2,2),int)
    copies=0
    for t in range(rounds):
        dst=rng.integers(slots,size=banks) if t else np.zeros(banks,dtype=int)
        src=(dst+rng.integers(1,slots,size=banks))%slots
        if t%2:
            y=(distort(s,truth)*address(src,bits,rng)).sum(axis=1)
            for _ in range(34+t%5):
                s,h=advance(s,h,zero,rng)
            z=(distort(s,truth)*address(src,bits,rng)).sum(axis=1)
            payload=truth[rows,src].copy()
            trigger=check_read(y,z,payload)
            copies+=banks
        else:
            payload=rng.integers(0,2,banks).astype(bool)
            trigger=-.5*payload
        np.add.at(count,(truth[rows,dst].astype(int),payload.astype(int)),1)
        def local(states):
            v=states+rng.choice([-1,1],size=states.shape)*float(ERR_SLOT)
            return (v*address(dst,bits,rng)).sum(axis=1)
        initial=max(initial,float(abs(s[rows,dst]).max()))
        prev=local(s)
        cmd=np.zeros(banks)
        # Probe one hold tick. All other slots keep evolving every tick.
        s,h=advance(s,h,zero,rng)
        for i in range(policy.STEPS):
            now=local(s)
            slow=estimate(prev,now,cmd)
            # The policy inputs above contain neither h nor the true destination index.
            cmd=policy.command(i,now,slow)
            observed=max(observed,float(abs(slow-h[rows,dst]).max()))
            sensor=max(sensor,float(abs(now-s[rows,dst]).max()))
            largest=max(largest,float(abs(cmd).max()))
            s,h=advance(s,h,cmd[:,None]*address(dst,bits,rng),rng)
            prev=now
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
    assert largest<.53 and observed<6.402e-6 and sensor<1.e-6 and np.min(count)>0
    return dict(banks=banks,slots_per_bank=slots,rounds=rounds,
                observer_ticks=1,clear_ticks=policy.STEPS,
                writes=banks*rounds,analog_copies=copies,
                transitions_00_01_10_11=count.ravel().tolist(),
                reads_all=truth.size*rounds,reads_addressed=banks*rounds,
                other_slot_checks=(slots-1)*banks*rounds,errors=0,
                max_pre_write_norm=high_norm,max_abs_clear_command=largest,
                max_fast_error=sensor,max_slow_error=observed,max_initial_abs_s=initial)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions are required')
    proof()
    data=run()
    path=Path(__file__).with_suffix('.json')
    if '--write' in sys.argv:
        path.write_text(json.dumps(data,indent=2)+'\n')
    else:
        old=json.loads(path.read_text())
        for key in list(old):
            if key.startswith('max_'):
                assert abs(old[key]-data[key])<1.e-9
                old[key]=data[key]
        assert data==old
    print(json.dumps(data,sort_keys=True))
