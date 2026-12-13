"""Build the fourth cross-source split. Labels are used here to define the experiment."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'retention'))
from adapt import *

def make(cl,other):
    train,valid,history=prepare(cl,other)
    first={s for s,t,g in history}
    full=load(cl,'data_full',FULL)
    shown=set()
    held=set()
    for k in vocabulary(cl):
        orig=[s for s,c in full['train'] if c==k]
        shown.update(map(norm,random.Random(321).sample(orig,2)))
        if k in EXPOSED:
            shown.update(map(norm,random.Random(449).sample(orig,12)))
    old=read(cl,'train',True)
    prior_dev=read(cl,'val',True)
    teach=[(s,k) for s,k,g in train if g!='known']
    learn=[(s,k) for s,k,g in valid if g!='known']
    calibrate=[]
    hold=[]
    for k in vocabulary(cl):
        a=sorted([s for s,t in old if t==k and s not in shown],key=key)
        b=sorted([s for s,t in prior_dev if t==k],key=key)
        # Prior test clauses use [0:36], [36:66] and ([66:] + b)[:30].
        size=10 if k in EXPOSED else 20
        selected=(a[66:]+b)[30:30+size]
        assert len(selected)==size
        hold.extend((s,k,'known')for s in selected)
        reserve=sorted([s for s,t in old+prior_dev if t==k and s not in first and s not in selected],
                       key=lambda s:uid('fourth-reserve/'+s))
        learn.extend((s,k)for s in reserve[:5])
        calibrate.extend(reserve[5:15])
        teach.extend((s,k)for s in reserve[15:])
    assert len(hold)==2850 and len(calibrate)==1500
    banned={norm(s)for v in full.values()for s,t in v}|set(read(cl,'extra'))
    pool=defaultdict(set)
    for src in SOURCE:
        for fold in ('train','valid','test'):
            def loadfile(file):
                addr=f'{ALT}:Datasets/{src}/{fold}/{file}'
                return subprocess.check_output(['git','-C',other,'show',addr],text=True).splitlines()
            for s,t in zip(loadfile('seq.in'),loadfile('label'),strict=True):
                if norm(s) and norm(s)not in banned:
                    pool[norm(s)].add((src,t))
    for src,(_,q) in SOURCE.items():
        seq=sorted([s for s,m in pool.items() if len(m)==1 and next(iter(m))[0]==src and next(iter(m))[1]in q.split()],key=key)
        start=283+2*(334 if src=='HWU64'else 333)
        size=200 if src=='HWU64'else 400
        assert len(seq)>=start+size
        hold.extend((s,'oos',src)for s in seq[start:start+size])
    assert len(hold)==3850 and not {s for s,t,g in hold}&shown
    combined=[s for s,t in teach+learn]+calibrate+[s for s,t,g in history+hold]
    assert len(set(combined))==len(combined)
    order=lambda v:sorted(v,key=lambda r:uid(r[0]))
    return order(teach),order(learn),sorted(calibrate,key=uid),order(history),order(hold)
def verify_folds(cl,other):
    teach,learn,dev,hist,hold=make(cl,other)
    test={s for s,k,g in hold}
    prior=[hist,prepare(cl,other,True,False)[2],batch(cl,other)[2],prepare3(cl,other)[2]]
    assert all(not test&{s for s,t,g in v}for v in prior)
    print(len(teach),len(learn),len(dev),len(hist),len(test),uid(''.join(sorted(map(uid,test)))))
if __name__=='__main__':
    verify_folds(*sys.argv[1:3])
