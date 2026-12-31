"""Replay only synthetic source/query events. Original frozen weights execute in every query arm."""
import json,sys,tempfile
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from cell import (Kernel,Cell,sense,ticks,DTYPES,READ,LOW,HIGH,UNIT,Q,MAX_GEN,DT,need,bank,MARGIN)
from controls import tier,events,sha

def panel(k):
    x,y=(v.astype(DT) for v in bank.events(11))
    baseline=k.h.physical(events()).reshape(11,128,23)
    need(tier.check(baseline)['pass'])
    expected=k.terminal(x,y)
    need(np.array_equal(expected,baseline))
    return x,y,expected
def faults():
    # Test fixture knows the original source. It only attacks the amplitude by narrowing its margin.
    sign=2*np.eye(11,dtype=DT)-1
    return sign*(2.**-16),sign*READ

def cases():
    mix=(np.arange(1025)*137+509)%1025+LOW
    need(len(set(mix))==1025)
    even=[LOW,HIGH]*512
    return [('min',[LOW]*1024),('max',[HIGH]*1024),('alternating',even),
            ('all_steps',mix.tolist()),('near_cross',[2027]*1024)]

def sweep(k,x,y,base,mode,seq,noisy=False):
    c=Cell(k,x,mode)
    kick,probe=faults() if noisy and mode not in ('register','replay') else (None,None)
    bad_read=[]
    first_failure=None
    period=[]
    intervals=[]
    worst=float('inf')
    low=1.
    target=tier.oracle()
    accepted=0
    calls=0
    seen=0
    mismatches=0
    t=0
    for j,delta in enumerate(seq,1):
        t+=delta
        run=c.run
        gen=c.gen
        local=c.local
        if not c.advance(t,kick=kick,probe=probe):
            first_failure=j
            break
        if mode=='hia':calls+=1
        if gen!=c.gen:
            period.append(run+1)
            intervals.append((local+delta)/UNIT)
        if mode not in ('register','replay'):
            code,gap=sense(c.a,probe)
            worst=min(gap,worst)
            if code is None:bad_read.append(j)
            elif not np.array_equal(code,np.arange(11)):mismatches+=1
        if j&(j-1)==0 or j==len(seq):
            v=c.read(t,y,probe=probe)
            seen+=1
            if v is not None:
                need(np.array_equal(v,base))
                accepted+=1
                low=min(low,float((v*target)[target!=0].min()))
            elif mode in ('hia','sum','fixed8','register','replay'):raise ValueError('lost source')
    if mode in ('hia','sum','fixed8','register','replay'):
        need(not mismatches and not first_failure and not bad_read)
    if mode=='hia':
        need(min(period)>=7 and max(period)<=14 and min(intervals)>27/8 and max(intervals)<=4)
    return dict(events=c.steps,covered=(first_failure is None and not bad_read and not mismatches),
          first_fail=first_failure,fail=c.failure,first_reject=min(bad_read,default=None),
          refused_while_active=len(bad_read),wrong_source_steps=mismatches,refreshes=c.gen,
          retained_arrays_bytes=c.bytes(),query_checks=seen,accepted=accepted,margin_min=low if accepted else None,
          minimum_post_observation=None if worst==float('inf') else worst,
          period=[min(period),max(period)] if period else [],
          span=[min(intervals),max(intervals)] if intervals else [],hia_lerp=calls)

def max_line(k,x,y,base):
    c=Cell(k,x)
    kick,probe=faults()
    checked=0
    ages=[]
    for j in range(7*MAX_GEN):
        need(c.advance(c.age+HIGH,kick=kick,probe=probe))
        if c.run==0:
            need(np.array_equal(c.read(c.age,y,probe=probe),base))
            checked+=1
            ages.append(c.age)
    need(checked==MAX_GEN==c.gen)
    for _ in range(6):need(c.advance(c.age+HIGH,kick=kick,probe=probe))
    need(not c.advance(c.age+HIGH,kick=kick,probe=probe))
    need(c.failure=='generation_limit' and c.read(c.age,y) is None)
    return dict(refreshes=checked,full_readbacks=checked,addresses=checked*11*128,
        valid_bit_repeats=checked*17040,last_accepted_generation_age=ages[-1]/UNIT,
        first_limit_step=c.steps,terminal_reason=c.failure)

def all_rates(k,x,y,base):
    # Every admissible constant tick gets its own actual signed pulse and a full first cycle.
    # Batch the independent transitions to test 1,025 clocks in parallel without retaining source IDs.
    seg=np.arange(LOW,HIGH+1)
    g,u,v=k.t.T
    b0,a0=k.start(x)
    cohort=len(seg)
    a=np.broadcast_to(a0,(cohort,11,11)).copy()
    b=np.broadcast_to(b0,a.shape).copy()
    z=np.full(cohort,Q,dtype=np.int64)
    kick,probe=faults()
    first=np.zeros(cohort,dtype=int)
    margin=1.
    count=0
    for n in range(1,15):
        dt=seg.astype(DT)[:,None,None]/UNIT
        b,ap=bank.step(np.zeros_like(a),dt,b,a)
        ap+=kick
        need(np.max(abs(ap.astype(float)-(u[:,None,None]*a.astype(float)+v[:,None,None])/Q))<=(2.**-15))
        a=ap
        active=first==0
        for idx in np.flatnonzero(active):
            z[idx]=k.tick(z[idx],g[idx])
            count+=1
        ak=a[active].reshape(-1,11)
        obs=ak.astype(float)+np.tile(probe,(int(active.sum()),1))
        need((obs.argmin(1)==np.tile(np.arange(11),int(active.sum()))).all())
        order=np.partition(obs,1,axis=1)
        margin=min(margin,float(np.min(order[:,1]-order[:,0])))
        alarm=active&(z<=Q//32)
        first[alarm]=n
    need((first>=7).all() and (first<=14).all() and margin>=MARGIN)
    return dict(cycles=cohort,native=count,steps_hist=np.bincount(first).tolist(),
                min_gap_before_reset=margin,min_age=float((first*seg).min()/UNIT),
                max_age=float((first*seg).max()/UNIT))
def run():
    k=Kernel()
    x,y,expected=panel(k)
    data={}
    for mode in DTYPES:
        arms={}
        for name,seq in cases():
            arms[name]=sweep(k,x,y,expected,mode,seq,False)
        arms['max_adverse']=sweep(k,x,y,expected,mode,[HIGH]*1024,True)
        arms['mixed_adverse']=sweep(k,x,y,expected,mode,cases()[3][1],True)
        data[mode]=arms
    return dict(replays=data,margin=tier.check(expected),scores=sha(expected.tobytes()),
                max_line=max_line(k,x,y,expected),all_durations=all_rates(k,x,y,expected))
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(run(),sort_keys=True,indent=1))
