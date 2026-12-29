"""Differential replay of the temporal HIA bank. All files are read offline."""
import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal, localcontext
from hashlib import sha256
import json
import math
from pathlib import Path
from random import Random
from struct import pack
from tempfile import TemporaryDirectory

from temporal import (Bank, wire, decoded, require, HERE, SIZE, LIMIT, MASS, Q, STEP, UNIT,
                      COARSE)

MAIN = '67d1d8a964d60d55c5470eb892e291830b723748'
SOURCE = HERE.parent/'analytic_target_20261229'/'RESULTS.portable_v2.json'
SOURCE_SHA = '51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b'
HISTORY = HERE.parent/'causal_prospect_20261229'/'history.json'
HISTORY_SHA = '1caf7b9f54ba95d4e3218bdb7f0574743c0031b030735b5633f6e2bde6777bdb'
COEFFICIENT_BOUND = 2.5e-16


def read(path,digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest()==digest,'source mismatch '+path.name)
    return json.loads(raw)


def rn(a,b):
    """Exact nearest-even rounding via floor, including negative numerators."""
    n,r = divmod(a,b)
    return n+int(r+r>b or (r+r==b and n%2==1))


def coefficient(rate,dt):
    # Independent dyadic decomposition by Python frexp and exact integer ratios.
    if dt==0:
        return Q
    degree = math.frexp(rate)[1]+math.frexp(dt)[1]-2
    if degree>=6:
        return 0
    n = max(0,degree+5)
    a,b = rate.as_integer_ratio()
    c,d = dt.as_integer_ratio()
    z = rn(a*c*Q,(b*d)<<n)
    r = Q
    for k in range(14,0,-1):
        r = Q-rn(rn(z*r,Q),k)
    for _ in range(n):
        r = rn(r*r,Q)
    return r


def scalar_state(x,u,r,feedback):
    y = rn(x*r+u*(Q-r),Q)
    return STEP*rn(y,STEP) if feedback else y


def floor_fixed(r,coarse):
    """Greatest fixed point reachable from +1 under constant zero drive."""
    a = Q-r
    if a==0:
        return UNIT
    if not coarse:
        m = min(UNIT,Q//(2*a))
        return m-int(m%2==1 and m*2*a==Q)
    # A Q24 state n is first rounded to Q61 and then rounded back to Q24.
    even = min(COARSE,((STEP+1)*Q)//(2*a*STEP))
    odd = min(COARSE,((STEP-1)*Q-1)//(2*a*STEP))
    return STEP*max(even-even%2,odd-(1-odd%2))


class Replay:
    def __init__(self,bank,rates,weights):
        self.h,self.rates,self.weights = bank,rates,weights
        self.max_coeff = self.max_state = self.max_local = 0.
        self.measurements = Counter()
        self.transcript = sha256()

    def readout(self,packet):
        acc,out,q24 = self.h.readout(packet)
        require(acc==sum(q*x for q,x in zip(self.h.q,decoded(packet),strict=True)), 'Q48 dot')
        require(out==rn(acc,MASS) and q24==rn(out,STEP),'Q61 and Q24 conversion')
        self.measurements['readouts'] += 1
        self.measurements['direct_q24_disagreements'] += int(q24!=rn(acc,MASS*STEP))
        self.projection_changed = q24*STEP!=out
        self.transcript.update(acc.to_bytes(16,'little',signed=True)+q24.to_bytes(8,'little',signed=True))
        return out/UNIT,q24/COARSE

    def step(self,previous,dt,target,feedback=False):
        packet,coeff = self.h.advance(previous,dt,target,feedback)
        self.transcript.update(packet+pack('<151Q',*coeff))
        before,after = decoded(previous),decoded(packet)
        for rate,r,x,y in zip(self.rates,coeff,before,after,strict=True):
            require(0<=r<=Q and coefficient(rate,dt)==r,'coefficient')
            require(scalar_state(x,target,r,feedback and dt!=0)==y,'state')
            if not feedback:
                require(min(x,target)<=y<=max(x,target),'convex range')
            require(abs(y)<=LIMIT,'state bound')
            mul = rate*dt
            fp = math.exp(-mul)
            self.max_coeff = max(self.max_coeff,abs(r/Q-fp))
            expected = fp*(x/UNIT)-math.expm1(-mul)*(target/UNIT)
            if not feedback:
                self.max_local = max(self.max_local,abs(y/UNIT-expected))
        if dt==0:
            require(previous==packet and min(coeff)==Q,'zero interval identity')
        self.measurements['steps']+=1
        self.measurements['mode_updates']+=len(coeff)
        return packet,coeff

    def curve(self,grid):
        dates = grid['dates']
        require(len(dates)==2002 and dates[0]==0 and dates[-1]==1e12,'dates')
        initial = wire([UNIT]*SIZE)
        metrics = Counter()
        for date,reference,target in zip(dates,grid['predictions'],grid['closed_form'],strict=True):
            packet,_ = self.step(initial,float(date),0)
            y,c = self.readout(packet)
            raw = [math.exp(-rate*date) for rate in self.rates]
            float_original = math.fsum(r*w for r,w in zip(raw,self.weights))
            float_compiled = math.fsum(r*q for r,q in zip(raw,self.h.q))/MASS
            comparisons = dict(
                source_fp64_replay=abs(float_original-reference),
                fp64_original_to_compiled=abs(float_original-float_compiled),
                native_to_fp64_compiled=abs(y-float_compiled),
                native_to_fp64_original=abs(y-float_original),
                q24_to_native=abs(y-c),q24_to_fp64_original=abs(c-float_original),
                native_to_analytic=abs(y-target),q24_to_analytic=abs(c-target))
            for k,v in comparisons.items():
                metrics[k]=max(metrics[k],v)
        require(metrics['source_fp64_replay']<1e-14 and metrics['native_to_fp64_compiled']<1e-15,
                'kernel replay')
        return dict(points=len(dates),max_absolute=dict(metrics))

    def history(self,streams):
        def timestamp(row):
            return datetime.fromisoformat(row['updated_at'].replace('Z','+00:00'))
        groups = ('q61','q24_feedback','coalesced_q61','coalesced_q24_feedback')
        errors = {k:Counter() for k in groups}
        times = []
        changed,failures,ticks = 0,0,0
        for stream in streams:
            events = sorted(stream['events'],key=lambda e:(timestamp(e),e['run_id']))
            prev = anchor = timestamp(events[0])
            held = 0
            start = wire([0]*SIZE)
            modes = {k:start for k in groups}
            reference = [0.]*SIZE
            for i,row in enumerate(events):
                current = timestamp(row)
                dt = (current-prev).total_seconds()
                elapsed = (current-anchor).total_seconds()
                if i:
                    times.append(dt)
                require(dt>=0 and row['updated_at']<'2026-12-29T08:00:00Z','history bound')
                reference = [math.exp(-rate*dt)*last-math.expm1(-rate*dt)*(held/UNIT)
                             for rate,last in zip(self.rates,reference)]
                ref = math.fsum(w*v for w,v in zip(self.weights,reference))
                compiled = math.fsum(q*v for q,v in zip(self.h.q,reference))/MASS
                packets = {}
                for name in groups:
                    span = elapsed if name.startswith('coalesced') else dt
                    packet,_ = self.step(modes[name],span,held,name.endswith('feedback'))
                    packets[name]=packet
                    y,c = self.readout(packet)
                    values = decoded(packet)
                    d = errors[name]
                    if not name.endswith('feedback'):
                        self.max_state = max(self.max_state,max(abs(v/UNIT-r) for v,r in zip(values,reference)))
                    for k,v in [('mode',max(abs(v/UNIT-r) for v,r in zip(values,reference))),
                                ('out_to_fp64',abs(y-ref)),('out_to_fp64_q48',abs(y-compiled)),
                                ('q24_to_fp64',abs(c-ref)),('projection',abs(c-y))]:
                        d[k] = max(d[k],v)
                    d['sum_abs_output'] += abs(y-ref)
                    d['sum_abs_q24'] += abs(c-ref)
                    d['projected_changed'] += int(self.projection_changed)
                # Only here does the record at the interval endpoint become the held input.
                value = UNIT if row['y']==1 else -UNIT
                if value!=held:
                    changed += int(i>0)
                    anchor = current
                    modes = packets.copy()
                else:
                    modes.update({k:v for k,v in packets.items() if not k.startswith('coalesced')})
                held,prev = value,current
                ticks += 1
                failures += row['y']
        for d in errors.values():
            d['mae_output']=d.pop('sum_abs_output')/ticks
            d['mae_q24']=d.pop('sum_abs_q24')/ticks
        require((len(streams),ticks,len(times),times.count(0))==(26,530,504,1),'panel')
        return dict(streams=len(streams),events=ticks,failures=failures,drive_changes=changed,
              intervals=len(times),zero_intervals=times.count(0),min_positive_seconds=min(t for t in times if t),
              max_seconds=max(times),metrics=errors)

    def residual(self):
        start = wire([UNIT]*SIZE)
        rows = []
        for dt in [0.,1e-25,1e-12,1e-9,1e-6,1e-3,1.,60.,3600.,86400.,1e12,1e20]:
            one,r = self.step(start,dt,0)
            y,c = self.readout(one)
            row = dict(seconds=dt,exact_unit_coefficients=sum(v==Q for v in r),
                       zero_coefficients=sum(v==0 for v in r),one_step=y,one_step_q24=c)
            for coarse,kind in ((False,'q61'),(True,'q24_feedback')):
                limits = [floor_fixed(v,coarse) for v in r]
                fixed = wire(limits)
                step,_ = self.step(fixed,dt,0,coarse)
                require(fixed==step,'fixed residual')
                for j in (1,2):
                    larger = [min(UNIT,v+j*(STEP if coarse else 1)) for v in limits]
                    moved,_ = self.step(wire(larger),dt,0,coarse)
                    require(all(next_x<old_x or old_x==f for next_x,old_x,f
                                in zip(decoded(moved),larger,limits)),'maximal fixed point')
                out,projection = self.readout(fixed)
                row[kind]=dict(limit=out,projected_limit=projection,modes_nonzero=sum(x!=0 for x in limits),
                               modes_unchanged=sum(x==UNIT for x in limits),largest=max(limits)/UNIT)
            rows.append(row)
        return rows

    def held_runs(self):
        # Both total durations are exactly representable. Endpoint diagnostics only.
        start = wire([UNIT]*SIZE)
        rows = []
        for dt,count in ((2.**-40,2048),(1.,3600)):
            span = dt*count
            reference = [math.exp(-rate*span) for rate in self.rates]
            expected = math.fsum(w*v for w,v in zip(self.weights,reference))
            row = dict(seconds=dt,repetitions=count,total_seconds=span,fp64=expected)
            for coarse,kind in ((False,'q61'),(True,'q24_feedback')):
                current = start
                for _ in range(count):
                    current,_ = self.step(current,dt,0,coarse)
                once,_ = self.step(start,span,0,coarse)
                for name,packet in [(kind,current),('coalesced_'+kind,once)]:
                    y,c = self.readout(packet)
                    row[name] = dict(output=y,q24=c,absolute=abs(y-expected),
                        mode=max(abs(x/UNIT-v) for x,v in zip(decoded(packet),reference)))
            require(row['coalesced_q61']['absolute']<2e-13,'anchor endpoint')
            rows.append(row)
        return rows

    def guards(self):
        start = wire([0]*SIZE)
        packet = pack('<Qd3Q',0,1.,0,0,0)+self.h.rates+start
        def replaced(offset,value):
            return packet[:offset]+value+packet[offset+len(value):]
        invalid = [packet[1:],packet+b'0',replaced(0,pack('<Q',2)),
                   replaced(16,pack('<3Q',1,0,0)),replaced(16,pack('<3Q',1,1,1)),
                   replaced(1248,pack('<3Q',0,2,0)),replaced(4872-24,pack('<3Q',2,0,1))]
        for dt in (-1.,float('nan'),float('inf'),-0.):
            invalid.append(replaced(8,pack('<d',dt)))
        for rate in (0.,-1.,float('inf'),float('nan'),2.**-46,2.**45):
            invalid.append(replaced(40,pack('<d',rate)))
        for sample in invalid:
            code,out = self.h.invoke('q48_advance',sample)
            require(code in (1,2,3) and out is None,'invalid accepted')
        for n in (0,4831,4833):
            require(self.h.invoke('q48_advance',packet,n)==(1,None),'shape')
        for sample in [b'',pack('<5Q',2,0,1,0,0),pack('<5Q',1,1,1,0,0)]:
            require(self.h.invoke('q24_output',sample)==(1,None),'q24 invalid')
        return len(invalid)+6

    def boundary(self):
        # High precision reference also catches binary64 subtraction near one.
        peak = Decimal(0)
        rng = Random(2026122915)
        points = 0
        with localcontext() as ctx:
            ctx.prec=70
            for dt in [0.,5e-324,1e-30,1e-25,1e-12,1e-9,1e-6,1e-3,1.,60.,86400.,1e12,1e20,1e290]:
                packet,rs = self.step(wire([LIMIT]*SIZE),dt,-LIMIT)
                self.step(wire([-LIMIT]*SIZE),dt,LIMIT)
                self.step(wire([rng.randrange(-LIMIT,LIMIT+1) for _ in range(SIZE)]),dt,-UNIT)
                self.readout(packet)
                for v,rate in zip(rs,self.rates):
                    x = Decimal.from_float(dt)*Decimal.from_float(rate)
                    if x>=64:
                        # No exponential evaluation for astronomically large arguments.
                        require(v==0,'large argument saturation')
                        continue
                    err = abs(Decimal(v)/Q-(-x).exp())
                    peak = max(peak,err)
                    points+=1
        require(peak<Decimal('2.5e-16'),'coefficient bound')
        return dict(decimal_non_saturated_checks=points,decimal_peak=float(peak),precision=70)


def run(path):
    raw = read(path,SOURCE_SHA)
    histories = read(HISTORY,HISTORY_SHA)
    rates,w = raw['weights']['rates'],raw['weights']['final_positive']
    with TemporaryDirectory(dir=HERE) as tmp:
        bank = Bank(tmp,rates,w)
        r = Replay(bank,rates,w)
        invalid = r.guards()
        boundaries = r.boundary()
        stream = r.history(histories)
        residual = r.residual()
        curve = r.curve(raw['fixed_grid'])
        held_runs = r.held_runs()
        require(r.max_coeff<4e-16 and r.max_local<8e-15 and r.max_state<1e-13,'reference bounds')
        return dict(schema='hepta.local.temporal-decay.v1',main=MAIN,
            analytic_sha256=SOURCE_SHA,history_sha256=HISTORY_SHA,clock='one model time unit per UTC second',
            rule='lowpass_step',build=bank.build,calls=bank.calls,evidence=r.measurements,
            invalid_rejected=invalid,decimal=boundaries,history=stream,grid=curve,residual=residual,held_runs=held_runs,
            max_coefficient_vs_fp64=r.max_coeff,max_single_step_vs_fp64=r.max_local,
            max_history_mode_vs_fp64=r.max_state,coefficient_analytic_error_bound=COEFFICIENT_BOUND,
            io_sha256=r.transcript.hexdigest(),actions=0,gpu=False,real_user_or_deployment_claim=False)


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,default=SOURCE)
    print(json.dumps(run(ap.parse_args().source),indent=2,sort_keys=True,allow_nan=False))
