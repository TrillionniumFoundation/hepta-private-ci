"""Independent reconstruction of the sparse gate and continuation edits."""
import verify as u
import numpy as np,hashlib,json,csv,itertools
D=u.D
meta=json.loads((D/'joint_manifest.json').read_text())
for path,key in [('joint_words.npz','words'),('joint_tapes.npz','actions')]:
    assert u.sha(D/path)==meta[key]
patch=np.load(D/'joint_words.npz')
actions=np.load(D/'joint_tapes.npz')
scores=list(csv.DictReader((D/'joint_score.csv').open()))
fit=list(csv.DictReader((D/'joint_fit.csv').open()))
base={key:x for key,x in u.W.items()if key.startswith('edit_')}
def check():
    records=[];max_err=0.;cells=0;predictions=0
    for run in fit:
        name=run['arm'];tag=name+'__'
        keys=[k[len(tag):]for k in patch if k.startswith(tag)]
        assert all(k.startswith('gate_') or k[1:] in ('_mean_1','_mean_0','_diff_1')for k in keys)
        count=sum(np.sum(base['edit_'+k]!=patch[tag+k])for k in keys)
        assert count==int(run['changed'])
        for mode in ('joint','gate_only','downstream_only','parent'):
            u.W=dict(base)
            for key in keys:
                gate=key.startswith('gate_')
                if mode=='joint' or (mode=='gate_only' and gate)or (mode=='downstream_only' and not gate):
                    u.W['edit_'+key]=patch[tag+key]
            V=np.vstack([u.W['edit_odd_1'].T]+[u.W['edit_'+str(j)+'_diff_1'].T for j in range(4)])
            for k in 'TNDYWXZ':
                ix,d,f,b,p,y=u.inputs(k)
                q,tab,a=u.score(ix,f,b,p,y,V)
                if mode!='parent':assert np.array_equal(a,actions[tag+mode+'__'+k])
                predictions+=len(ix)
                rec=next(row for row in scores if (row['arm'],row['panel'],row['trial'])==(mode,k,name))
                assert int(rec['trades'])==sum(abs(a))
                ds=u.panel(k)[0][::4]//u.DAY
                mats=np.array([~np.isin(ds,rm)for rm in itertools.combinations(set(ds),2)])
                mats=mats/mats.sum(1,keepdims=True)
                passes=0;floor=[]
                for lag,fee in itertools.product(range(3),(0.,.1,.25,.5)):
                    g,c=y[:,lag].T;r=np.where(a==0,0.,a*g-c-fee)
                    missing=np.sum(np.isnan(r));cash=np.nansum(r.reshape(-1,4),1)
                    low=np.zeros(len(ds))
                    for j in [3,2,1,0]:low=np.fmax(-4.,np.minimum(4.,r[j::4]+15*low/16))
                    val=min((mats@low).min(),(mats@cash).min())
                    passes+=int(not missing and val>0)
                    floor.append(val);cells+=1
                max_err=max(max_err,abs(min(floor)-min(float(rec['known_cash_floor']),float(rec['utility_floor']))))
                assert int(rec['passes'])==passes
                records.append(dict(trial=name,arm=mode,panel=k,scope=rec['scope'],passes=passes,
                             trades=int(abs(a).sum()),worst=min(floor)))
    assert max_err<1.e-10
    u.write('joint_verified',records)
    result=dict(cells=cells,readout_evaluations=predictions,changed_support_verified=True,max_floor_error=max_err,
        original_untouched=all(u.sha(u.ROOT/f)==v for f,v in u.meta['inputs'].items()))
    (D/'joint_check.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
if __name__=='__main__':check()
