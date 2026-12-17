"""Audit archived fold summaries, no model training or cloud calls."""
from pathlib import Path
import sys
import json
import statistics
import re
import itertools
import math
import hashlib
import ast
import numpy as np

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'optical_study'
sys.path.insert(0,str(HERE.parent/'scan_review'))
import interval_nodes as it

ARMS=['RBF','Sigmoid','CountGate','CountExact','SmoothGate','SmoothExact','LastSmooth']
TABLE=ARMS[2:]
BP=['MLP10','MLP50','MLP200']
ALL=ARMS+BP
SEEDS=[271,577,911]
nitems=1797
FILES=['GPU.json','REPLAY.json','SUMMARY.json','r8.py','replay.py','summarize.py','PROTOCOL.md',
       '../dual_contact/bisect.c','../dual_contact/check.py','../scan_review/interval_nodes.py',
       '../scan_review/THEORY.zh-CN.md']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads((SRC/p).read_text())


def equity_error():
    """Express exact interval Taylor polynomial of E(.08+.05u) in Chebyshev basis."""
    parsed=ast.parse((SRC/'r8.py').read_text())
    coef,=[ast.literal_eval(t.value) for t in parsed.body
           if isinstance(t,ast.Assign) and getattr(t.targets[0],'id',None)=='EQ']
    constants,_=it.setup()
    q=it.q
    degree=it.POWER
    b=it.I(*constants['b'])
    nu=q('-.015625')
    rate=q('.10375')
    loss=q('.73')*q('6.39')
    face=q('61.68')
    coupon=q('6.39')/rate
    premium=it.exp(-rate)*(face-coupon)
    src=[q('.078125')*b*v for v in it.exp_coefs(q(1))]
    src[0]+=coupon+premium-loss-face
    for discount,mult in [(q(0),-premium),(rate,b/10-coupon)]:
        v=(nu*nu+discount/8).sqrt()
        for d in [v,-v]:
            terms=it.multiply(it.exp_coefs((-nu+d)*16),it.phi_coefs(-4*d))
            src=[s+mult*x for s,x in zip(src,terms)]
    E=[q(0),q(0)]
    for k in range(degree-1):
        E.append((3*E[k]+(k+1)*E[k+1]/2-32*src[k])/((k+1)*(k+2)))
    # Horner with the Chebyshev multiplication rules u T_0 = T_1 and
    # 2 u T_k = T_{k-1}+T_{k+1} (k>0).
    d=[E[-1]]
    for c in E[-2::-1]:
        nxt=[c]+[q(0)]*len(d)
        for k,z in enumerate(d):
            nxt[k]+=q('.08')*z
            if k==0:
                nxt[k+1]+=q('.05')*z
            else:
                nxt[k-1]+=q('.025')*z
                nxt[k+1]+=q('.025')*z
        d=nxt
    dif=[(u-(q(coef[k]) if k<len(coef) else q(0))).magnitude() for k,u in enumerate(d)]
    bound=sum(dif)+it.S//10**20
    assert bound<it.S//10**10
    return dict(coefficients=len(coef),scale=it.S,worst_case_numerator=bound,
                chebyshev_coefficient_errors_numerators=dif,upper_decimal=bound/it.S)


def stats(values):
    return {k:float(x) for k,x in zip(['min','q25','median','q75','max','mean'],
             [*np.quantile(values,[0,.25,.5,.75,1]),np.mean(values)])}


def frontier(cases,setup,reuse,median=False):
    records={}
    for a in ALL:
        samples=[z['models'][a][1] for z in cases]
        time=(statistics.median(samples) if median else statistics.mean(samples))/1e6
        if reuse and a in TABLE:
            time+=setup/1e6/reuse
        correct=sum(z['models'][a][0] for z in cases)
        records[a]=(time,correct)
    return [a for a,(t,c) in sorted(records.items(),key=lambda x:x[1][0])
            if not any(u<=t and v>=c and (u<t or v>c) for u,v in records.values())]


def compare(cases,a,b,setup):
    count=np.array([c['n'] for c in cases])
    keep=np.array([c['models'][a][0] for c in cases])
    other=np.array([c['models'][b][0] for c in cases])
    diff=keep-other
    t=np.array([c['models'][a][1] for c in cases])/1e6
    u=np.array([c['models'][b][1] for c in cases])/1e6
    same=np.array([c['models'][a][2]==c['models'][b][2] for c in cases])
    assert not any(same&(diff!=0))
    low=np.where(same,0,np.maximum(abs(diff),1))
    high=np.where(same,0,np.minimum(count,2*count-keep-other))
    ds=diff.reshape(3,5).sum(1)
    df=diff.reshape(3,5).sum(0)
    extra=(int(a in TABLE)-int(b in TABLE))*setup/1e6
    wt=u.mean()-t.mean()
    threshold=None
    if extra>0 and wt>0:
        threshold=math.floor(extra/wt)+1
    return dict(delta_correct=int(diff.sum()),percentage_points=float(diff.sum()*100/count.sum()),
                delta_by_seed=ds.tolist(),delta_by_fold=df.tolist(),
                drop_seed_points=((diff.sum()-ds)*100/(2*nitems)).tolist(),
                drop_fold_points=((diff.sum()-df)*100/(count.sum()-count.reshape(3,5).sum(0))).tolist(),
                fold_seed_better_equal_worse=[int(np.sum(s)) for s in [diff>0,diff==0,diff<0]],
                matching_prediction_hashes=int(same.sum()),
                disagreement_count_bounds=[int(low.sum()),int(high.sum())],
                paired_time_second_over_first=stats(u/t),
                mean_time_second_minus_first_ms=float(wt),paired_delta_second_minus_first_ms=stats(u-t),
                faster_cases=int((t<u).sum()),faster_and_at_least_as_accurate_cases=int(((t<u)&(diff>=0)).sum()),
                threshold_reuses_for_faster_mean=threshold)


def main():
    gpu=read('GPU.json')
    ref=read('REPLAY.json')
    summed=read('SUMMARY.json')
    assert gpu['device']=='cuda' and gpu['passed'] and gpu['schema']=='hepta.optical.r8'
    assert gpu['arms']==ARMS+['MLP']
    assert gpu['input_sha']==ref['input_sha']=='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
    cases=gpu['folds']
    assert len(cases)==len(ref['folds'])==15
    assert 0<gpu['setup_ns'] and 0<=gpu['root_error']<1e-9 and 0<=ref['root_residual']<1e-9
    digest_ok=lambda h:re.fullmatch('[0-9a-f]{64}',h)
    for j,seed in enumerate(SEEDS):
        for i,idx in enumerate(np.array_split(np.arange(nitems),5)):
            k=j*5+i
            row=cases[k]
            prior=ref['folds'][k]
            assert row['seed']==seed and row['start']==idx[0] and row['n']==len(idx)
            assert digest_ok(row['center_sha']) and row['center_ns']>0
            assert all(prior[z]==row[z] for z in ['seed','n','start','center_sha'])
            assert set(prior['models'])==set(ARMS)
            assert list(row['models'])==(BP+ARMS[::-1] if (i+j)%2 else ALL)
            assert 0<row['models']['MLP10'][1]<row['models']['MLP50'][1]<row['models']['MLP200'][1]
            for name,(correct,ns,h) in row['models'].items():
                assert digest_ok(h) and 0<=correct<=len(idx) and ns>0
                if name in ARMS:
                    assert ns>row['center_ns']
                    assert prior['models'][name]==[correct,h]
    sums=[c['n'] for c in cases]
    assert sum(sums)==3*nitems
    table_ms=gpu['setup_ns']/1e6
    report=dict(pins={p:sha(SRC/p) for p in FILES},gpu=gpu['hardware'],torch=gpu['torch'],
                input_sha=gpu['input_sha'],validated_direct_cases=len(ARMS)*len(cases),
                n_replayed_top1=len(ARMS)*sum(sums),BP_replayed=False,
                shared_hx_table_setup_ms=table_ms,operator_packed_bytes=2*16385*2*8,
                equilibrium_chebyshev=equity_error(),center_ms=stats([z['center_ns']/1e6 for z in cases]),
                trial_center_ms=[z['center_ns']/1e6 for z in cases],per_arm={},comparisons={},frontiers={})
    assert summed['direct_winners']==report['n_replayed_top1'] and summed['checked_direct_cases']==105
    for a in ALL:
        correct=[c['models'][a][0] for c in cases]
        samples=np.array([c['models'][a][1]/1e6 for c in cases])
        per_seed=np.array(correct).reshape(3,5).sum(1).tolist()
        pct=sum(correct)*100/sum(sums)
        assert summed['arms'][a]['correct']==per_seed
        assert abs(summed['arms'][a]['percent']-pct)<1e-12
        assert summed['arms'][a]['med_ms']==statistics.median(samples)
        t0=table_ms if a in TABLE else 0.
        row=dict(percent=pct,correct=sum(correct),per_seed=per_seed,time_warm_ms=stats(samples),
                 full_table_once_mean_ms=float(t0+samples.mean()),
                 full_table_per_15_mean_ms=float(t0/15+samples.mean()),
                 forward_order_median_ms=float(np.median(samples[::2])),
                 reverse_order_median_ms=float(np.median(samples[1::2])))
        if a in ARMS:
            row['noncenter_ms']=stats(samples-np.array(report['trial_center_ms']))
        report['per_arm'][a]=row
    for a,b in itertools.combinations(ALL,2):
        report['comparisons'][a+'_minus_'+b]=compare(cases,a,b,gpu['setup_ns'])
    report['comparisons']['SmoothExact_minus_RBF']=compare(cases,'SmoothExact','RBF',gpu['setup_ns'])
    report['comparisons']['SmoothExact_minus_CountExact']=compare(cases,'SmoothExact','CountExact',gpu['setup_ns'])
    for median,choice in [(True,'median'),(False,'mean')]:
        choices={}
        for reuse in [0,1,4,15,20]:
            choices['warm' if reuse==0 else str(reuse)]=frontier(cases,gpu['setup_ns'],reuse,median)
        choices['warm_drop_seed']=[frontier([z for z in cases if z['seed']!=s],0,0,median) for s in SEEDS]
        choices['warm_drop_fold']=[frontier([z for z in cases if z['start']!=w['start']],0,0,median) for w in cases[:5]]
        report['frontiers'][choice]=choices
    return report


if __name__=='__main__':
    report=main()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)

