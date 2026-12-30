"""Reconstruct the verified Q24 sequence and expose optional native Head.decide checks.

The caller may pass an authorized, separately loaded temporal_decode.Head.decide.
This module has no implicit imports or access to the HIA backend.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from av_retry_check import F,Q,T,load_groups,signed


def regenerate(k,group,dt):
    weights,seq=group
    prev=None
    for i,v in enumerate(seq,1):
        one=[int(j==weights[v])*Q*F for j in range(1,9)]
        prev=one if prev is None else [(T*x+dt*z)//(T+dt) for x,z in zip(prev,one,strict=True)]
        yield i,weights[v],[u//F for u in prev]


def recheck(decide=None):
    assert __debug__
    report=json.loads((HERE/'av_retry_evidence.json').read_text())
    totals=Counter();all_dt=[];counterexamples={}
    for t in report['trials']:
        dt=t['interval_us'];sha=sha256();counts=Counter()
        for k,group in load_groups().items():
            rows=list(regenerate(k,group,dt))
            for i,answer,y in rows:
                sha.update(bytes([k,i,answer-1])+b''.join(u.to_bytes(4,'big') for u in y))
                if i==1:continue
                x=rows[i-2][-1]
                exact=signed(x,y)
                assert exact['icon']==answer
                counts['updates']+=1
                counts['unchanged_public_q24']+=int(x==y)
                for eps in range(3):
                    a=[min(Q,max(0,v+(eps if j+1==answer else -eps))) for j,v in enumerate(x)]
                    b=[min(Q,max(0,v+(-eps if j+1==answer else eps))) for j,v in enumerate(y)]
                    proposal=signed(a,b)
                    assert proposal['icon']==answer
                    if decide is not None:
                        z=decide(a,b,dt,eps=eps,complete=True)
                        assert list(z['hia_scores'])==proposal['scores'] and z['decision']==answer-1
                        counts['oracle_checks']+=1
                if dt==1 and k==1 and i==3:
                    assert x==y and answer==7
                    a=x[:];b=y[:]
                    a[4]-=3;a[6]+=3;b[4]+=3;b[6]-=3
                    assert sum(a)==sum(x)==sum(y)==sum(b)
                    result=signed(a,b)
                    assert result['icon']==5
                    counterexamples['eps3']=dict(dt=dt,k=k,i=i,x=x,y=y,changed_x=a,changed_y=b,
                                                true_icon=answer,unsafe_icon=result['icon'])
                if 'missed' not in counterexamples:
                    for j in range(i-2):
                        gap=signed(rows[j][-1],y)
                        if gap['icon'] is not None and gap['icon']!=answer:
                            counterexamples['missed']=dict(k=k,dt=dt,start=j+1,end=i,
                                true_icon=answer,unsafe_icon=gap['icon'])
                            break
        assert sha.hexdigest()==t['decision_sha256']
        totals.update(counts)
        all_dt.append(dict(dt_us=dt,verified_digest=sha.hexdigest(),counts=counts))
    return dict(totals=totals,trials=all_dt,counterexamples=counterexamples,
                supplied_oracle=decide is not None)


if __name__=='__main__':
    if not __debug__:raise SystemExit('requires assertions')
    print(json.dumps(recheck(),sort_keys=True,indent=2))
