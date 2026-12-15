"""Exact summaries of source interactions and incremental search traffic."""
from pathlib import Path
import json,hashlib

ROOT=Path(__file__).resolve().parent
def read(name):
    return json.loads((ROOT/name).read_bytes())

def prices(records,kind,metric):
    y=[r['metrics'][kind]['adaptive'][metric] for r in records]
    locked=[r['metrics'][kind]['locked'][metric] for r in records]
    delta=[i-j for i,j in zip(y,locked)]
    assert all(y[i]==y[j] and locked[i]==locked[j] for i,j in ((0,8),(1,7),(3,5)))
    b0=y[2]-y[1];b1=y[3]-y[6]
    c0=y[6]-y[1];c1=y[3]-y[2]
    assert b1-b0==c1-c0 and b0+b1+c0+c1==2*(y[3]-y[1])
    account_A=y[1]-y[0];account_ABC=y[3]-y[4]
    stages=(1,2,3,4,6)
    earned=sum(delta[i]for i in stages)
    sent=sum(records[i]['search']['total']for i in stages)
    return dict(B_first=b0,B_after_C=b1,C_first=c0,C_after_B=c1,interaction=b1-b0,
        B_order_average=(b0+b1)/2,C_order_average=(c0+c1)/2,
        account_A=account_A,account_ABC=account_ABC,account_interaction=account_ABC-account_A,
        reselect_by_state=delta,relative_total=earned,score_bytes=sent,
        positive_break_even_per_MB=round(1e6*earned/sent,7)if earned>0 else None)

def counts(records):
    # A hypothetical support bitmap protocol with a common public roster of owners.
    size=max(r['owners']for r in records)
    assert size in (69,70)
    bitbytes=(size+7)//8
    dense=P=0
    counts=[]
    for r in records:
        fields=(61+512)*2
        costs=r['sources']*fields*(bitbytes+4) # 1 support bitmap + 32-bit row count per side
        counts.append(costs)
        if not r['audit_return']:
            P+=costs
            dense+=r['search']['base']
    return dict(new_state_bytes=P,all_visits=counts,dense_new_bytes=dense)

def summarize(records):
    return {kind:{metric:prices(records,kind,metric)for metric in ('hit','net')}
            for kind in ('all','clean','past')}

def run():
    data=read('results.json')
    folds=[]
    for fold in data['folds']:
        seq=fold['events']
        folds.append(dict(fold=fold['fold'],metrics=summarize(seq),support=counts(seq)))
    joint=[dict(**r,search=r.get('upload')) for r in data['totals']]
    return dict(pins={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest()
        for f in ('results.json','value.md','value.py')},totals=summarize(joint),by_fold=folds)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run(),indent=2,sort_keys=True))
