"""Post-projection checks for runtime behavior and arbitrary coupling of the margins."""
from pathlib import Path
from zipfile import ZipFile
import sys,json,threading
import numpy as np
from combine import Session,Receiver,need
from pair import pools,bounds
from capture import collect,signature
from corpus import labels,names


def all_couplings(h,v,y):
    # Solve four assignment problems per class using full 100x100 cost matrices.
    from scipy.optimize import linear_sum_assignment
    a=h[:,0].astype(int)
    b=np.where(v[:,-1]>0,-1,v[:,0]).astype(int)
    report=bounds(h,v,y)
    for d in range(10):
        t=y==d
        accepted=(a[t,None]==b[t][None,:])&(a[t,None]>=0)
        for offset,mask in [(0,a[t,None]==d),(3,a[t,None]!=d)]:
            cost=(accepted&mask).astype('i4')
            low=cost[linear_sum_assignment(cost)].sum()
            high=cost[linear_sum_assignment(cost,maximize=True)].sum()
            expected=cost.sum()/len(cost)
            need(report['digits'][d][offset:offset+3]==[low,round(float(expected),6),high])


def audit(visual,speech,folder):
    receiver=Receiver(visual,speech)
    with np.load(folder/'private.npz',allow_pickle=False) as f:
        scores=dict(f)
    need(signature(scores)==json.loads((folder/'CAPTURE.json').read_bytes())['signatures'])
    traj,_,labels_pen,_=collect(folder/'uci.zip','tes')
    groups,y,index=labels('held')
    lookup=pools(labels_pen)[y,50*(groups-4)+index]
    for k in ['pen','pen_short']:
        for j in ['sound','sound_short']:
            all_couplings(scores[k][lookup],scores[j],y)
    test=Session(receiver)
    outsider=Session(receiver)
    counts=dict(assignment_extrema=160,undetected_blind_error=0,superseded=0,wrong_ticket=0,api_samples=0,offer_mismatch=0,noted=0,
                withdraw=0,declined=0,competing_confirm=0,stale=0,replayed_offer=0)
    def check(r,state):
        need(r['status']==state and r['authority']=='DENY_ALL' and r['external_actions']==0)
        if state not in ('noted','hypothesis'):need(r['digit'] is None)
    reads=names('held')
    with ZipFile(folder/'voices'/'source.zip')as z:
        entries={m.filename.split('/')[-1]:m for m in z.infolist() if m.filename.endswith('.wav')}
        for i,n in enumerate(reads):
            pen=traj[lookup[i]]
            raw=z.read(entries[n])
            key=test.begin()
            other=outsider.begin()
            # Ticket identity, not a matching integer or sample value, links these two inputs.
            check(test.offer((key,pen),(other,raw)),'rejected')
            counts['wrong_ticket']+=1
            # Prespecified by position in the replay script. Four rounds per voice.
            if i%500>=40:continue
            counts['api_samples']+=1
            v=scores['sound'][i]
            a=scores['pen'][lookup[i],0]
            expect=int(a) if a==v[0] and not v[-1] else -1
            r=test.offer((key,pen),(key,raw))
            actual=-1 if r['digit'] is None else r['digit']
            counts['offer_mismatch']+=int(actual!=expect)
            check(r,'hypothesis' if actual>=0 else 'unknown')
            check(test.offer((key,pen),(key,raw)),'rejected')
            counts['replayed_offer']+=1
            if actual>=0:
                counts['undetected_blind_error']+=int(actual!=y[i])
                check(test.confirm(key,(actual+1)%10),'rejected')
                # These confirmations simulate blindly accepting the displayed number.
                # Deliberate test of the state machine, not evidence of semantic correctness.
                receipts=[]
                def commit():receipts.append(test.confirm(key,actual))
                jobs=[threading.Thread(target=commit)for _ in range(2)]
                for job in jobs:job.start()
                for job in jobs:job.join()
                need(sorted(v['status']for v in receipts)==['noted','rejected'])
                counts['noted']+=1
                counts['competing_confirm']+=1
                check(test.confirm(key,actual),'rejected')
            else:
                check(test.confirm(key,0),'rejected')
                counts['declined']+=1
            check(test.withdraw(key),'withdrawn')
            check(test.withdraw(key),'rejected')
            counts['withdraw']+=1
            # A new revision voids a pending ticket without keeping the evidence.
            obsolete=test.begin()
            current=test.begin()
            check(test.offer((obsolete,pen),(obsolete,raw)),'rejected')
            check(test.confirm(obsolete,0),'rejected')
            check(test.offer((current,[]),(current,b'')),'unknown')
            counts['stale']+=1
            if actual>=0 and counts['superseded']<4:
                first=test.begin()
                check(test.offer((first,pen),(first,raw)),'hypothesis')
                corrected=test.begin()
                check(test.confirm(first,actual),'rejected')
                check(test.offer((corrected,pen),(corrected,raw)),'hypothesis')
                check(test.withdraw(corrected),'withdrawn')
                counts['superseded']+=1
    return counts


if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:4])),sort_keys=True,indent=1))
