"""Offline check independent of simulator, plus task-level sensitivity."""
from pathlib import Path
from collections import Counter
import hashlib, json, struct, itertools

D=Path(__file__).resolve().parent
def read(k):return json.loads((D/(k+'.json')).read_bytes())

def review():
    prog=read('native/native')
    raw=read('evidence/results')
    cal=read('evidence/calibrated')
    controls=read('evidence/controls')
    body=read('evidence/bottleneck')
    assert (raw['train'],raw['test'],raw['overlap']['text'])==(1184,640,602)
    assert (controls['train_left'],controls['novel_trials'])==(200,38)
    assert raw['machine']==prog['device_sha256']
    for n,expected in [('evidence/weights',raw['fit_sha256']),('native/sender',prog['sender_sha256'])]:
        rows=read(n)
        assert len(rows)==513 and all(len(row)==5 for row in rows)
        assert hashlib.sha256(b''.join(struct.pack('<5i',*r) for r in rows)).hexdigest()==expected
    # Check equality of classification on every bit pattern without using the HIA source.
    w=body['purged']['device_q24']
    h=hashlib.sha256()
    for mask in range(1<<17):
        a=[w[-1][c]+sum(row[c] for j,row in enumerate(w[:-1]) if mask>>j&1) for c in range(5)]
        h.update(bytes([2*int(a[1]>a[0]),1,3,4+int(a[4]>a[3])]))
    assert h.hexdigest()==prog['decision_sha256']
    table=read('evidence/table')
    assert len(table)==40
    for m,mode in enumerate(['original','joint']):
        for j in range(6):
            exp=raw['arms']['constant'+str(j)][mode]
            assert [16*r[m][j][1] for r in table]==exp['clean_by_task']
        # The independent simulator envelope is attained by the known intent.
        assert sum(max(x[1] for x in row[m]) for row in table)==25
        assert raw['arms']['truth'][mode]['clean']==400
        e=cal['purged']['wire']['test'][mode]
        native=prog['receiver_forward'][mode]
        assert all(v==native[k] for k,v in e.items())
        assert sum(native['code_counts'])==640
        assert 4*prog['payload_bytes']==640 and prog['application_bytes']==520
    stats={}
    for scenario in ('normal','purged'):
        test=cal[scenario]
        for name,res in test.items():
            opts=res['by_training_option']
            assert len(opts)==res['candidates']==(2080 if name=='wire_all' else 32)
            win=max(range(len(opts)),key=lambda i:(opts[i][1],-opts[i][3],-opts[i][2]))
            assert res['pick']==win and res['train']==opts[win]
            assert len(set(res['settings']['partition']))==4 if name.startswith('wire') else True
            for arm in ('original','joint'):
                v=test['wire']['test'][arm]
                b=res['test'][arm]
                diff=[i-j for i,j in zip(v['by_task'],b['by_task'],strict=True)]
                assert len(diff)==40 and sum(diff)==v['clean']-b['clean']
                # Exact sign-symmetry distribution conditional on |d|. This is a
                # diagnostic only. No independent user or random assignment claim.
                ctr=Counter({0:1})
                for delta in diff:
                    ctr=Counter({k+delta:c for k,c in ctr.items()})+Counter({k-delta:c for k,c in ctr.items()})
                assert sum(ctr.values())==2**40
                val=sum(diff)
                stats['/'.join((scenario,name,arm))]=dict(clean=val,extra=v['extra']-b['extra'],
                    writes=v['writes']-b['writes'],task_win=sum(x>0 for x in diff),
                    task_tie=diff.count(0),task_loss=sum(x<0 for x in diff),
                    drop_one_range=[val-max(diff),val-min(diff)],
                    symmetric_tail=sum(c for k,c in ctr.items() if abs(k)>=abs(val))/2**40)
    return stats

if __name__=='__main__':
    print(json.dumps(review(),sort_keys=True,indent=2))
