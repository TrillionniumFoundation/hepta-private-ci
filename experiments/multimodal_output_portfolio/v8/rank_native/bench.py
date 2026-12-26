"""Rebuild the scalar-moment cases locally. No training, model checkpoint or remote service."""
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'control'))
import sweep
from recourse import TILES,bits,combos,product_prob,conditional_choices,late_actions

FROZEN=HERE.parent/'recursive'/'certify_input.json'
PREVIOUS=HERE.parent/'results'/'sweep_local.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Native:
    def __init__(self,root):
        dest=Path(root)/'rank'
        subprocess.run(['rustc','--edition=2024','-D','warnings','-C','opt-level=3',
                        str(HERE/'main.rs'),'-o',str(dest)],check=True)
        self.proc=subprocess.Popen([dest],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)

    def call(self,line,good=True):
        t=perf_counter_ns()
        self.proc.stdin.write(line+'\n')
        self.proc.stdin.flush()
        raw=self.proc.stdout.readline()
        assert raw
        reply=json.loads(raw)
        wall=perf_counter_ns()-t
        assert ('error' not in reply)==good,reply.get('error')
        return reply,wall

    def close(self):
        self.proc.stdin.close()
        self.proc.stdout.close()
        assert self.proc.wait(timeout=5)==0


def message(arrays):
    return ' '.join(repr(float(x)) for a in arrays for x in np.asarray(a).flat)


def header(tab,prices,h,cap,limit=12870):
    return f'{len(tab[0])} {h} {cap} {limit} {len(prices)} '+message([prices,*tab])


def sweeps(rng,native):
    worst=0.
    count=0
    for j in range(24):
        n,h,k=9,6,1+j%6
        g=rng.integers(-4,5,(n,2)).astype(float)
        p=rng.random(n)
        p[:2]=[0.,1.]
        sets=combos(n,h)
        ref=(np.sort(g[sets[:,None,:],bits(h)],axis=2)[:,:,-k:].sum(-1)*product_prob(p[sets])).sum(-1)
        ans=native.call(f'SWEEP {n} {h} {k} '+message((g,p)))[0]
        worst=max(worst,float(abs(ref-ans['values']).max()),
                  float(abs(ref-sweep.sweep(g,p,sets,k)).max()))
        count+=len(ref)
    assert worst<1.e-10
    return dict(sets=count,worst=worst)


def cases(rng):
    # Match control/sweep.py after the 24 independent expectation tests.
    for j in range(8):
        n=16
        p=rng.uniform(.1,.9,n)
        q=rng.uniform(.1,.9,(n,2))
        e=rng.uniform(1.8,3.,n)
        m=e[:,None]+rng.uniform(-.5,.3,(n,2))
        scale=[.002,.01,.05,.2][j%4]
        l=m[:,:,None,None]+rng.uniform(-.4,.2,(n,2,2,1))
        l=l+scale*(rng.normal(size=(n,2,2,8))-.5*TILES/305)
        yield f'sweep{j}',(e,m,l,p,q),(0.,scale/256.,scale/128.),8,772
    frozen=tuple(np.array(x) for x in json.loads(FROZEN.read_bytes()))
    yield 'frozen',frozen,(0.,.0001,.001),8,772
    # An intentionally weak price relaxation. Cheap legal actions are very different
    # from the candidates the zero price initially favors.
    n=11
    e=rng.normal(size=n)
    m=rng.normal(size=(n,2))
    l=rng.normal(size=(n,2,2,8))
    l[:,:,:,7]-=40
    p=rng.random(n)
    q=rng.random((n,2))
    p[:2]=[0,1]
    q[:2]=[[0,1],[1,0]]
    yield 'stress',(e,m,l,p,q),(0.,),7,5
    n=8
    tie=tuple(np.full(shape,0.5) for shape in ((n,),(n,2),(n,2,2,8),(n,),(n,2)))
    yield 'ties',tie,(0.,.05),5,1220
    for i,cap in enumerate((4,19,20,52,116,373,771,772,787,788,1219,1220)):
        n=4+i%4
        tab=(rng.normal(size=n),rng.normal(size=(n,2)),rng.normal(size=(n,2,2,8)),
             rng.random(n),rng.random((n,2)))
        yield f'capacity{cap}',tab,(0.,.001),min(n,4+i%3),cap


    # A strictly smaller half-sum rounds back to the same full sum. The
    # global lexicographic optimum must keep action zero on either side.
    for name,i in (('round_right',2),('round_left',0)):
        l=np.ones((4,2,2,8))
        l[i+1]=0.
        l[i,:,:,1]=np.nextafter(1.,0.)
        tab=np.ones(4),np.ones((4,2)),l,np.full(4,.5),np.full((4,2),.5)
        yield name,tab,(0.,),4,1220


def rounding(native):
    # Exercise every distinct compressed capacity. Score competitors are often
    # one ulp apart within each half, including signed and subnormal values.
    rng=np.random.default_rng(32117)
    histories=changes=0
    codes=[]
    u=bits(4)
    for d in range(77):
        cap=4+16*d
        base=rng.choice([-1.,1.],size=(4,2,2,1))
        scales=np.array([1.,.125,2.,.5]) if d%2 else np.array([2.,.5,.125,1.])
        base*=scales[:,None,None,None]
        if d%11==0:
            base[2:]=0.0
        move=rng.choice([-1.,0.,1.],size=(4,2,2,8))
        l=np.where(move==0,base,np.nextafter(base,np.where(move<0,-np.inf,np.inf)))
        tab=np.ones(4),np.ones((4,2)),l,np.full(4,.5),np.full((4,2),.5)
        request=header(tab,(0.,),4,cap)
        policy=native.call('SOLVE '+request)[0]
        assert policy['finished']
        a=np.array(policy['actions']).reshape(16,16,1)//[512,64,8,1]%8
        v=l[np.arange(4),u[:,None,:],u[None,:,:]]
        expected=late_actions(v,cap)
        assert np.array_equal(expected,a)
        # Check exact terminal occupancy at dyadic probabilities. This also
        # verifies that reverse accumulation reads the same canonical actions.
        grad=native.call('GRAD '+request)[0]
        dl=np.zeros_like(l)
        np.add.at(dl,(np.arange(4),u[:,None,:],u[None,:,:],expected),1/256)
        assert np.array_equal(grad['gradient'][2],dl)
        codes.append(np.asarray(policy['actions'],dtype='<u2').tobytes())
        histories+=256
        changes+=int(np.sum((a!=0).any(2)))
    return dict(capacities=77,terminal=histories,nonzero_codes=changes,digest=digest(b''.join(codes)))


def trace(tab,h,cap,ref,plan):
    # Recover all middle and final decisions directly from Python. Check realized
    # branch probabilities and recompute the value without using the sweep formula.
    e,m,l,p,q=tab
    s=np.array(plan['S'])
    assert len(s)==h and np.array_equal(s,ref['S'])
    b=bits(h)
    t,unused=conditional_choices(ref['T_table'],len(e),s,b)
    assert np.array_equal((1<<t).sum(1),plan['T'])
    g=np.take_along_axis(b,np.searchsorted(s,t),axis=1)
    codes=np.array(plan['actions']).reshape(len(b),16)
    a=(codes[:,:,None]//np.array([512,64,8,1]))%8
    assert (TILES[a].sum(2)<=cap).all()
    options=l[t[:,None,:],g[:,None,:],bits(4)]
    direct=np.vstack([late_actions(chunk,cap) for chunk in np.array_split(options,max(1,len(b)//4))])
    assert np.array_equal(a,direct)
    unchanged=np.ones_like(b,dtype=bool)
    np.put_along_axis(unchanged,np.searchsorted(s,t),False,axis=1)
    short=(m[s,b]*unchanged).sum(1)
    end=np.take_along_axis(options,a[:,:,:,None],axis=3)[...,0].sum(2)
    w=product_prob(p[s])
    u=product_prob(q[t,g])
    whole=e.sum()-e[s].sum()+w@(short+(end*u).sum(1))
    assert abs(whole-plan['value'])<1e-10
    return dict(middle=len(t),terminal=a.shape[0]*16,
                digest=digest(np.array(plan['T']+plan['actions'],dtype='<u2').tobytes()),
                max_tiles=int(TILES[a].sum(2).max()),value_error=abs(float(whole)-plan['value']))


def compare(native,name,tab,prices,h,cap,prior):
    start=header(tab,prices,h,cap)
    values,_=native.call('BOUND '+start)
    base,lo=sweep.bounds(tab,prices,h,cap)
    errors=[float(np.max(np.abs(a-b))) for a,b in ((base,values['base']),(lo,values['lower']))]
    assert max(errors)<1e-10
    sample=name.startswith('sweep') or name=='frozen'
    n=5 if sample else 1
    times={'rust_kernel':[],'rust_roundtrip':[],'numpy_screen':[]}
    for j in range(n):
        # Native kernel time excludes text framing. Round trip includes obtaining the
        # full contingent policy. NumPy screen returns only first decisions.
        fast,wall=native.call('SOLVE '+start)
        times['rust_kernel'].append(fast['ns'])
        times['rust_roundtrip'].append(wall)
        if j%2==0:
            tick=perf_counter_ns()
            check=sweep.screen(tab,prices,h=h,cap=cap)
            times['numpy_screen'].append(perf_counter_ns()-tick)
    full,_=native.call('ALL '+start)
    tick=perf_counter_ns()
    ref=sweep.solve(*tab,h=h,cap=cap)
    times['numpy_full']=[perf_counter_ns()-tick]
    times['rust_full']=[full['ns']]
    assert full['considered']==math.comb(len(tab[0]),h)
    assert full['T_count']==math.comb(len(tab[0]),4)
    for k in ('S','value','finished','T','actions'):
        assert full[k]==fast[k]
    assert fast['finished'] and fast['best_gap']==0.
    assert abs(ref['value']-fast['value'])<1e-10
    for alt in [check]+([prior] if prior else []):
        for k in ('S','T_count','considered','finished'):
            assert fast[k]==alt[k],(name,k,fast[k],alt[k])
        for k in ('value','first_bound','lower'):
            assert abs(fast[k]-alt[k])<1e-10,(name,k)
    limited,_=native.call('SOLVE '+header(tab,prices,h,cap,limit=1))
    stopped=sweep.screen(tab,prices,h=h,cap=cap,limit=1)
    assert limited['S']==stopped['S']
    assert limited['finished']==stopped['finished']
    assert abs(limited['best_gap']-stopped['best_gap'])<1e-9
    assert limited['lower']-1e-10<=ref['value']<=limited['value']+1e-10
    if name=='stress':
        assert not limited['finished'] and limited['best_gap']>1.
    if name.startswith('round_'):
        assert fast['value']==3. and set(fast['actions'])=={0}
    policy=trace(tab,h,cap,ref,fast)
    row={k:fast[k] for k in ('S','value','first_bound','considered','T_count')}
    row.update(candidates=full['considered'],n=len(tab[0]),h=h,cap=cap,
        limit1_gap=limited['best_gap'],bound_error=max(errors),policy=policy,
        ref_error=abs(fast['value']-float(ref['value'])))
    if sample:
        row['ms']={k:round(statistics.median(v)/1.e6,6) for k,v in times.items()}
    return row


def run(native,quick=False):
    malformed=['','SWEEP 0 0 0','SWEEP 16 16 17','SWEEP 1 1 1 NaN 1 1',
               'SWEEP 1 1 1 1 2 -1','SWEEP 1 1 1 1 2 0 extra','SOLVE 4 4 3 1 1 0',
               'SOLVE 4 4 4 0 1 0','BOUND 16 8 772 1 1 -0.1','SOLVE 16 9 1',
               'SWEEP 1 1 1 1 1 1.1','SOLVE 17 8 772 10 1 0']
    for s in malformed:
        native.call(s,good=False)
    rng=np.random.default_rng(51279)
    runs={}
    test=sweeps(rng,native)
    old=json.loads(PREVIOUS.read_bytes())['rows']
    for name,tab,prices,h,cap in cases(rng):
        if quick and name.startswith('sweep'):
            continue
        prior=old[int(name[-1])] if name.startswith('sweep') else None
        runs[name]=compare(native,name,tab,prices,h,cap,prior)
    scores=[v['ms'] for name,v in runs.items() if name.startswith('sweep')]
    result=dict(sweeps=test,rounding=rounding(native),rejected=len(malformed),cases=runs,source_frozen=digest(FROZEN.read_bytes()))
    if scores:
        result['bench']=dict(median_ms={k:round(statistics.median(v[k] for v in scores),6)
                                        for k in scores[0]},
            median_paired_speedup={k:round(statistics.median(v['numpy_screen']/v[k] for v in scores),3)
                                   for k in ('rust_kernel','rust_roundtrip')})
    return result


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    with TemporaryDirectory() as folder:
        native=Native(folder)
        try:
            result=run(native,'--quick' in sys.argv)
        finally:
            native.close()
    if '--emit' in sys.argv:
        result.update(rust=subprocess.check_output(['rustc','--version'],text=True).strip(),numpy=np.__version__)
        print(json.dumps(result,indent=1,allow_nan=False))
    else:
        ref=json.loads((HERE/'result.json').read_text())
        assert ref['rounding']==result['rounding']
        for name,row in result['cases'].items():
            for k in ('S','T_count','considered','candidates'):
                assert row[k]==ref['cases'][name][k]
            assert row['policy']['digest']==ref['cases'][name]['policy']['digest']
            assert abs(row['value']-ref['cases'][name]['value'])<1e-10
        print('rank_native / sweep, masks, lower bounds and all policy histories passed',len(result['cases']))
