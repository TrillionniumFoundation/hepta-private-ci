"""Exact 40-slot utility on all paired action paths from the one-channel reconstruction."""
from fractions import Fraction as Q
from hashlib import sha256
import math
import os
from pathlib import Path
import struct
import sys
import json
for var in ('OPENBLAS_NUM_THREADS','BLIS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[var]='1'
HERE = Path(__file__).resolve().parent
DORM = HERE.parent/'dormant'
sys.path.insert(0, str(DORM))
from partition import END, criterion, partition, real
from program import Circuit, compile_edits, gelu, law, np, replay, render

FEES = [Q(0), Q(1,10), Q(1,4), Q(1,2)]
FAMILIES = ('unit','linear_positive','linear_negative')


def reconstruct(a, d, channel, patch):
    """Tabulate each maximal gain interval separately, then follow inventory on all of them."""
    row = patch[0].astype('<f4').astype(float)
    activated = gelu(a.Z@row[:-2] + row[-2])
    assert np.isfinite(activated).all() and np.all(a.Hcur[:,:,channel] == 0.)
    segments = {}
    start = set()
    for i,s in enumerate(d['Y_ix']):
        if s < 120: continue
        for b in (1,2):
            spans,_,_ = partition(a.z0[i], activated[i], criterion(d,i,b))
            assert spans[0][0]==-END and spans[-1][1]==END
            assert all(u[1]+1==v[0] and u[2]!=v[2] for u,v in zip(spans,spans[1:]))
            start.update(r[0] for r in spans)
            segments[int(s)-120,b] = np.asarray(spans,dtype=np.int64)
    assert len(segments)==464
    starts = np.array(sorted(start),dtype=np.int64)
    ends = np.r_[starts[1:]-1, END]
    assert np.all(ends>=starts) and starts[0]==-END
    table = np.zeros((len(start),240,3),np.int8)
    for (s,b),spans in segments.items():
        idx = np.searchsorted(spans[:,0],starts,side='right')-1
        assert np.all(spans[idx,1]>=ends)
        table[:,s,b] = spans[idx,2]
    all_actions = np.zeros(table.shape[:2],np.int8)
    rights = np.full((len(start),60),2,np.int8)
    for j in range(4):
        acts = np.take_along_axis(table[:,j::4,:],rights[:,:,None],axis=2)[:,:,0]
        rights -= np.abs(acts)
        all_actions[:,j::4] = acts
    assert np.min(rights)>=0
    # Evaluate each endpoint independently through the production-shaped cached v8 rule.
    # No use of the batched path_search routine here.
    groups = [np.arange(j,j+40) for j in range(120,360,40)]
    edges = 0
    for interval, (l,r) in enumerate(zip(starts,ends)):
        for code in (int(l),int(r)):
            z = a.z0 + real(code)*activated
            panel = law.panel({**d,'Y_z':z},'Y')
            assert np.array_equal(panel.base[120:],table[interval])
            path = np.concatenate([law.decide(panel,g,None,'v8') for g in groups])
            assert np.array_equal(path,all_actions[interval])
            edges += 1
    unique, inverse = np.unique(all_actions,axis=0,return_inverse=True)
    inverse = inverse.ravel()
    counts = np.zeros(len(unique),np.int64)
    np.add.at(counts,inverse,ends-starts+1)
    assert int(counts.sum())==2*END+1 and np.min(counts)>0
    code = int(struct.unpack('<I',struct.pack('<f',abs(float(row[-1]))))[0])
    code *= 1 if row[-1] >= 0 else -1
    assert abs(code)<=END and float(row[-1])==real(code)
    j = inverse[np.searchsorted(starts,code,side='right')-1]
    return unique, counts, j, len(start), edges


def integer_day(acts, marks, fee, scale):
    """Integer cash, day NDU, sum of ten hourly NDUs, missing trades."""
    assert len(acts)==len(marks)==40 and scale%fee.denominator==0
    cash = day = hour = total = missing = 0
    for j in reversed(range(40)):
        if j%4 == 3: hour = 0
        if acts[j] and marks[j] is None:
            day = hour = -4*scale
            missing += 1
        else:
            payoff = 0
            if acts[j]:
                move,cost = marks[j]
                payoff = int(acts[j])*move-cost-fee.numerator*(scale//fee.denominator)
                cash += payoff
            assert day%16==0 and hour%16==0
            day = max(-4*scale,min(4*scale,payoff+15*(day//16)))
            hour = max(-4*scale,min(4*scale,payoff+15*(hour//16)))
        if j%4==0:total += hour
    return cash,day,total,missing


def rational_day(acts, marks, fee):
    """Independent fractions with exact composition of clipped affine maps, left to right."""
    def zero():
        return (Q(0),Q(1),Q(-4),Q(4))
    def append(f,y):
        b,a,L,U = f
        clamp = lambda t:max(L,min(U,t))
        if y is None:
            fixed = clamp(b-4*a)
            return fixed,Q(0),fixed,fixed
        return b+a*y, a*Q(15,16), clamp(b-4*a), clamp(b+4*a)
    def evaluate(f):
        b,a,L,U=f
        return max(L,min(U,b))
    day = hour = zero()
    cash = total = Q(0)
    missing = 0
    for j,(action,mark) in enumerate(zip(acts,marks,strict=True)):
        if action == 0: y = Q(0)
        elif not all(map(math.isfinite,mark)):
            y = None
            missing += 1
        else:
            move,cost = map(lambda x:Q(float(x)),mark)
            y = int(action)*move-cost-fee
            cash += y
        day = append(day,y)
        hour = append(hour,y)
        if j%4==3:
            total += evaluate(hour)
            hour = zero()
    return cash,evaluate(day),total,missing


def settlements(paths, pay):
    D = max(float(v).as_integer_ratio()[1] for v in pay.ravel() if np.isfinite(v))
    scale = 20*D*16**39
    def integer(v):
        p,q = float(v).as_integer_ratio()
        assert scale%q==0
        return p*(scale//q)
    def marks(k):
        return [tuple(map(integer,row)) if np.isfinite(row).all() else None for row in k]
    n = len(paths)
    data = np.empty((n,6,12,4),dtype=object)
    seen = 0
    error = 0.
    for day in range(6):
        active = slice(40*day,40*(day+1))
        unique,inv = np.unique(paths[:,active],axis=0,return_inverse=True)
        block = np.empty((len(unique),12,4),dtype=object)
        for lag in range(3):
            raw = pay[active,lag]
            ints = marks(raw)
            for j,acts in enumerate(unique):
                for f,fee in enumerate(FEES):
                    res = integer_day(acts,ints,fee,scale)
                    alt = rational_day(acts,raw,fee)
                    assert all(Q(m,scale)==t for m,t in zip(res[:3],alt[:3]))
                    assert res[-1]==alt[-1]
                    score = replay.score(acts,pay[active],lag,float(fee))
                    assert score[4] == res[3]
                    e = max(abs(float(alt[k])-float(score[o])) for k,o in enumerate((0,1,3)))
                    assert e < 1e-10
                    error = max(error,e)
                    block[j,4*lag+f,:] = res
                    seen += 1
        data[:,day] = block[inv.ravel()]
    return data,seen,error


def evaluate(data,counts,original,horizon):
    # The cash-only relaxation removes both utility checks without changing paths.
    col = {'day':1,'hour':2,'cash_only':0}[horizon]
    both = []
    per = {}
    for name,side in [('C',data[:,:3]),('F',data[:,3:])]:
        t = side.sum(1)
        def passed(values):
            return (values[...,0]>0)&(values[...,col]>0)&(values[...,3]==0)
        full = passed(t)
        drop = full & np.all(passed(t[:,None]-side),axis=1)
        drop2 = drop & np.all(passed(side),axis=1)
        total = full.sum(1)
        per[name] = dict(maximum=int(total.max()),complete_paths=int((total==12).sum()),
                     complete_gains=int(counts[total==12].sum()),delete_one_paths=int(drop.all(1).sum()),
                     delete_two_paths=int(drop2.all(1).sum()),original=int(total[original]))
        both.append((full,drop,drop2))
    joint = {}
    for order,tag in enumerate(('full','delete_one','delete_two')):
        C,F = both[0][order],both[1][order]
        worst = np.minimum(C.sum(1),F.sum(1))
        shared = (C&F).sum(1)
        joint[tag] = dict(best_minimum=int(worst.max()),shared_max=int(shared.max()),
          complete_paths=int((shared==12).sum()),complete_gains=int(counts[shared==12].sum()),
          original_minimum=int(worst[original]),original_shared=int(shared[original]),
          histogram=np.bincount(worst,minlength=13).tolist())
    return dict(phases=per,joint=joint)


def study(path):
    for file,pin in [
        ('partition.json','a0d2331d06f8eeb5c868d1842ebeb20d0254925d4604c44e69487a7440787351'),
        ('results.json','fcf462bb4f6c57dce36c251ed3b70680378bced350b2f24b79f0d0fe879a16b9')]:
        assert sha256((DORM/file).read_bytes()).hexdigest()==pin
    ref = json.loads((DORM/'partition.json').read_text())
    orig = json.loads((DORM/'results.json').read_text())['arms']
    c = Circuit(path)
    d = law.load(path/'R13/control/sample.npz')
    assert np.all(np.isfinite(d['Y_pay']) | np.isnan(d['Y_pay']))
    assert np.array_equal(d['Y_t'][d['Y_ix']]//law.DAY,c.a.day)
    result = {}
    for k,ix,patch in compile_edits(c):
        if k not in FAMILIES: continue
        paths,counts,idx,n,edges = reconstruct(c.a,d,ix,patch)
        assert n==ref[k]['intervals'] and len(paths)==ref[k]['unique_paths']
        raw,_ = render(c,k,ix,patch)
        panel = law.panel({**d,'Y_z':raw},'Y')
        check = np.concatenate([law.decide(panel,np.arange(j,j+40),None,'v8') for j in range(120,360,40)])
        assert np.array_equal(paths[idx],check)
        data,seen,error = settlements(paths,d['Y_pay'][120:])
        day = evaluate(data,counts,idx,'day')
        hour = evaluate(data,counts,idx,'hour')
        cash = evaluate(data,counts,idx,'cash_only')
        for label in ('full','delete_one','delete_two'):
            for key in ('best_minimum','shared_max','complete_paths','complete_gains'):
                assert max(day['joint'][label][key],hour['joint'][label][key])<=cash['joint'][label][key]
        for j,name in enumerate(('C','F')):
            assert day['phases'][name]['original']==orig[k]['control'][name]['passes']
            assert hour['phases'][name]['maximum']==ref[k]['phases'][j]['max_pass']
            assert hour['phases'][name]['complete_paths']==ref[k]['phases'][j]['all_pass']
        assert hour['joint']['full']['best_minimum']==ref[k]['best_minimum']
        assert hour['joint']['full']['complete_gains']==ref[k]['both_gains']
        assert hour['joint']['delete_one']['complete_paths']==ref[k]['joint_delete_one']
        result[k] = dict(intervals=n,paths=len(paths),endpoint_checks=edges,
            gains=int(counts.sum()),settlement_checks=seen,max_binary64_difference=error,
            day=day,hour=hour,cash_only=cash)
        print(k,n,len(paths),day['joint']['full'],file=sys.stderr,flush=True)
    assert tuple(result)==FAMILIES
    return result


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(study(Path(sys.argv[1])),indent=2,allow_nan=False))
