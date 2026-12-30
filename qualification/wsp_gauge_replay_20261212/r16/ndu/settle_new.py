"""Separate phase for extension results. Must validate the sealed input and action tapes first."""
from supplement import *
from score import replay
from audit import audit_tables,check_daily
from split_extension import score_strata
from dual_runs import settle
from effects import suite
def main(data,settlements):
    s=sealed();q=get('new_seal.json')
    assert q['parent_seal']==sha(O/'seal.json')and q['inputs']==sha(data)
    assert q['compiler']==sha(D/'supplement.py') and q['reference']==sha(D/'reference.py') and q['score']==sha(D/'score.py')
    assert q['strata']==sha(D/'strata.py') and q['settler']==sha(D/'settle_new.py') and q['split']==sha(D/'split_extension.py')
    assert all(sha(O/k)==v for k,v in q['predictions'].items())
    doc=np.load(data,allow_pickle=False);result=np.load(settlements,allow_pickle=False)
    def inputs(k):return extract(k,doc)
    def payout(x):
        y=result[x.key+'_pay']
        assert y.shape==(4*x.hr,3,2)and np.all(np.isfinite(y[:,:,0])==np.isfinite(y[:,:,1]))
        return y
    assert q['dual_method']==sha(D/'dual_runs.py') and q['dual_fit']==sha(O/'dual_seal.json')
    settle(q['dual'],NEW,inputs,payout,'new_dual_')
    replay(NEW,inputs,payout,'new_')
    assert q['effects']==sha(D/'effects.py')
    suite(NEW,inputs,payout,'new_')
    family=np.load(O/'new_family.npz',allow_pickle=False);acts=np.load(O/'new_frozen.npz',allow_pickle=False)
    daily,cells=audit_tables('new_');dist=get('mixtures.json')
    err=[];sub=[];stress=[];dates=[]
    for k in NEW:
        x=inputs(k);assert np.array_equal(acts[k+'_acts'],walk(x,tables(x,restored())))
        err.append(check_daily(x,payout(x),acts[k+'_acts'],family[k],daily,cells,dist,s['arms']))
        a,b,c=score_strata(x,payout(x),acts[k+'_acts'],family[k],s['arms'],dist)
        sub.extend(a);stress.extend(b);dates.extend(c)
    save('new_strata.csv',sub);save('new_strata_stress.csv',stress);save('new_strata_daily.csv',dates)
    js('new_verified.json' ,dict(forecast=sha(O/'new_seal.json'),payout=sha(settlements),daily=len(daily),cells=len(cells),max_error=max(err)))
if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('data',type=Path);parser.add_argument('settlements',type=Path)
    args=parser.parse_args();main(args.data,args.settlements)
