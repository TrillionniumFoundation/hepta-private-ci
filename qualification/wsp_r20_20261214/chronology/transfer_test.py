"""Replay the locked Dec 14 research policies. Print aggregates, never per-slot positions."""
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'neuron'),str(HERE.parent/'utility')]
import freeze_next
import law
import replay
from bi5_r13 import build, CLOCKS

def run(path,root,day):
    assert day in (11,14)
    for line in (HERE/'lock.sha256').read_text().splitlines():
        expected,filename=line.split()
        assert hashlib.sha256((HERE.parent/filename).read_bytes()).hexdigest()==expected
    d=law.load(path)
    q,audit=build(Path(root)/'2026'/'11'/str(day),f'2026-12-{day}')
    assert len(audit['hours'])==11 and not audit['missing_hours']
    assert set(q)==set('YWXZA')
    z,x=freeze_next.replay(path,q,return_actions=True)
    pr=law.program(law.compile_solver(),law.empirical(d,'joint')[0],32)
    check=json.loads((HERE.parent/'utility/results.json').read_text())['joint_32']['bounds']
    assert check['program']==pr.sha
    result={}
    for k,t in q.items():
        ids=t['ix']
        state=np.zeros(len(t['t']),int)
        state[ids]=1+t['code']+4*(t['post'][:,0]>.5)
        p=SimpleNamespace(t=t['t'],s=state,y=t['pay'],S=9)
        I=np.arange(len(state))
        compare=None
        if day==11 and k!='A':
            original=law.panel(d,k)
            v=np.flatnonzero(original.t//law.DAY==20798)
            assert np.array_equal(original.t[v],p.t)
            assert np.array_equal(original.s[v],p.s)
            ref=original.y[v]
            # R13 sometimes carries unexercisable marks outside the input set.
            np.testing.assert_allclose(ref[ids],p.y[ids],rtol=0,atol=1e-10,equal_nan=True)
            compare='old clock matched'
        armed={}
        for name in [*freeze_next.ARMS,'joint','hour']:
            if name in freeze_next.ARMS:
                act=x[k][name].reshape(-1,12).T
                meter=3
            else:
                act=np.array([law.decide(p,I,pr,name,l,f) for l,f in replay.SC])
                meter=1
            assert np.all(np.isin(act,[-1,0,1])) and not act[:,state==0].any()
            assert (np.abs(act).reshape(-1,4).sum(1)<=2).all()
            r=np.array([replay.score(a,p.y,l,f) for a,(l,f) in zip(act,replay.SC)])
            if name in freeze_next.ARMS:
                s=np.array(z[k]['arms'][name]['stress'])
                np.testing.assert_allclose(r[:,[0,3,4]],s[:,[0,1,3]],rtol=0,atol=1e-9)
            def count(m):
                return int(((m[:,0]>0)&(m[:,meter]>0)&(m[:,4]==0)).sum())
            frozen=np.array([replay.score(act[5],p.y,l,f) for l,f in replay.SC])
            armed[name]=dict(nominal=r[5].tolist(),worst=r.min(0)[:4].tolist(),
                               max_gaps=int(r[:,4].max()),passed=count(r),frozen_passed=count(frozen),
                               changed_steps=int((act!=act[5]).sum()),daily_passed=int(((r[:,0]>0)&(r[:,1]>0)&(r[:,4]==0)).sum()),
                               closed=r.tolist() if name in ('joint','hour','transfer') else None)
        result[k]=dict(slots=len(I),observed=len(ids),old=compare,arms=armed)
    return dict(date=audit['utc'],hours=audit['hours'],data=audit['panels'],program=pr.sha,
                 order=['cash_known','day_NDU_lower','day_NDU_upper','hour_NDU_lower','holes','calls','puts'],
                 clocks=result,gate={name:all(v['arms'][name]['passed']==12 for v in result.values())
                                    for name in result['Y']['arms']})

if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(run(sys.argv[1],sys.argv[2],int(sys.argv[3])),allow_nan=False,indent=1))
