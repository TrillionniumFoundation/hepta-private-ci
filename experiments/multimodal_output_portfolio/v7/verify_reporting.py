"""Public consistency checks and speaker-cluster sensitivity. Does not require GRID."""
import hashlib
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
if not __debug__:
    raise SystemExit('assertions required')


def read(name):
    return json.loads((HERE/'results'/f'{name}.json').read_bytes())


def avg(rows):
    return np.asarray(rows).mean(0)


def check():
    cloud=read('kaggle')
    assert cloud[-1]['result_sha256']==hashlib.sha256((HERE/'results/guard.json').read_bytes()).hexdigest()
    assert cloud[-2]['compute_succeeded'] and cloud[-3]['state']=='COLLECTED'
    assert read('teacher_parity')['matched_roots']==6144
    assert read('rr')['pairs_checked']==64
    joint,control,delivery=map(read,('joint','split','delivery'))
    assert joint['updates']==720 and control['controller_updates']==480
    assert read('prefix_train')['updates']==360 and read('prefix_train')['controller_steps']==480
    assert sum(read('prefix')[k]['rows'] for k in ('evaluation','external','replica'))==448
    for key,n in (('external',128),('replica',256)):
        a=delivery[key]
        assert len(set(v['media_sha256'] for v in a.values()))==1
        assert all(v['files']==n*4 and v['early']==n==2*v['late'] for v in a.values())
        for arm,which in [('fixed','uniform'),('live','adaptive')]:
            print(key,arm,avg([v[which] for k,v in joint[key].items() if k.endswith(arm)]))
        for arm in ['fixed_locked','policy_locked','entropy_locked','permuted_locked']:
            print(key,arm,avg([v[arm] for v in control[key].values()]))
    for mode in ('learned','uniform','entropy'):
        print('realized',mode,sum(delivery[s][mode]['correct'] for s in ('external','replica')))
    panel=read('portfolio')['cohorts']
    for key,rows in panel.items():
        for arm in ('uniform','soft','learned','entropy','uncertain','margin','gain'):
            print('hash',key,arm,avg([v['hash'][arm]['all'] for v in rows.values()])[:2])
        for row in rows.values():
            for layout in ('packet','hash'):
                for counts in row[layout]['purchased_mask_counts'].values():
                    assert sum(counts)*2==read('prefix')[key]['rows'] and len(counts)==16
                for arm in ('uniform','soft','learned','entropy','uncertain','margin','gain'):
                    assert row[layout][arm]['all'][1]==row[layout][arm]['text'][1]
    costs=read('feedback')
    assert set(costs)=={'19931','22541','38371'}
    people={}
    for key,num in [('evaluation',2),('external',8),('replica',8)]:
        piece=[s[key] for s in costs.values()]
        arms=[k for k in piece[0] if k.startswith(('pre_','post_'))]
        for obj in piece:
            assert len(set(tuple(obj[k]['summary'][2:]) for k in arms))==1
        for arm in arms:
            raw=np.array([s[arm]['moments'] for s in piece])
            expected=np.array([s[arm]['summary'] for s in piece])
            assert raw.shape==(3,num)
            assert np.max(np.abs(np.log(raw.mean(1))/1.5-expected[:,0])) < 1e-9
            people.setdefault(arm,[]).extend(raw.mean(0).tolist())
            print('feedback',key,arm,expected.mean(0)[:2])
    # Averages over seeds inside a speaker. Keep the three cohort sizes fixed.
    # Each speaker is given the same weight, including those with 16 records.
    people={k:np.array(v) for k,v in people.items()}
    rng=np.random.default_rng(821912)
    idx=np.column_stack([rng.integers(i,j,(20000,j-i)) for i,j in [(0,2),(2,10),(10,18)]])
    out={}
    for late in ('post_entropy','post_max','post_ridge'):
        out[late]={}
        for pre in ('pre_entropy','pre_max','pre_ridge'):
            a,b=people[late],people[pre]
            values=np.log(a[idx].mean(1)/b[idx].mean(1))/1.5
            delta=dict(better=int((a<b).sum()),tied=int((a==b).sum()),
                       change=float(np.log(a.mean()/b.mean())/1.5),
                       sensitivity=np.quantile(values,[.025,.975]).tolist(),
                       largest_worsening=float(np.max(np.log(a/b)/1.5)))
            out[late][pre]=delta
            print(late,pre,delta)
    return out


if __name__=='__main__':
    output=check()
    file=HERE/'results'/'speaker.json'
    if file.exists():
        before=read('speaker')
        for k in output:
            for arm,info in output[k].items():
                for key,value in info.items():
                    np.testing.assert_allclose(value,before[k][arm][key],atol=1e-12,rtol=0.)
    else:
        print(json.dumps(output,sort_keys=True))
