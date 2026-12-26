"""Independent date-level execution replay and frozen representation ablations."""
import sys,json,io,base64,zlib
from pathlib import Path
import numpy as np
from run import SOURCE,sha,target,G,choose_action,policy
from kernel import fit

def actions(score,ids,mask):
    result=np.zeros(len(ids),dtype='i1')
    for hour in np.unique(ids[mask]//4):
        candidates=np.where(mask&(ids//4==hour))[0]
        for i in candidates:
            call,put=score[i]
            if max(call,put)>0:
                result[i]=1 if call>=put else -1;break
    assert np.array_equal(result,choose_action(score,ids,mask))
    return result

def daily(act,pay,ids,day,dates,lag=1,fee=.1):
    rows=np.zeros((len(dates),6));mapping={d:i for i,d in enumerate(dates)}
    for i,side in enumerate(act):
        if not side:continue
        j=mapping[day[i]];discount=G**int(ids[i]%4)
        assert np.isfinite(pay[i,lag,0])==np.isfinite(pay[i,lag,1])
        if np.isfinite(pay[i,lag]).all():
            cash=side*pay[i,lag,0]-pay[i,lag,1]-fee
            value=discount*np.clip(cash,-4,4);rows[j,:3]+=[cash,value,value]
        else:rows[j,1:4]+=[-4*discount,4*discount,1]
        rows[j,4 if side==1 else 5]+=1
    return rows

def main():
    cfg=json.load(sys.stdin);raw=(Path(cfg['workspace'])/'private.npz').read_bytes();assert sha(raw)==SOURCE
    a=np.load(io.BytesIO(raw),allow_pickle=False);ids=a['ix'];parts=a['part'];days=a['day'];pay=a['pay']
    rb=Path(cfg['representations']).read_bytes();assert sha(rb)=='0e6eb92ea6da2e691e72df316f99b350f83a7f0d09c92a182e9f615754d6522a'
    reps=np.load(io.BytesIO(rb),allow_pickle=False)
    md=(Path(cfg['cache'])/'merged/merged.json').read_bytes();assert sha(md)=='8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'
    doc=json.loads(md);hp=np.array([d['part']for d in doc['days']]);hd=np.array([d['day']for d in doc['days']]);H=len(hp);train=hp=='B'
    present=np.zeros((H,4),bool);present.ravel()[ids]=True
    Y=np.full((H*4,2),-4.);Y[ids]=target(pay,'nominal');Y=Y.reshape(H,4,2)
    base=reps['dense_first65'];scores={'wait':np.zeros((len(ids),2))}
    masks={'primary':np.ones(65,bool),'no_first':np.r_[np.ones(30),np.zeros(8),np.ones(27)].astype(bool),
           'no_reset':np.r_[np.ones(38),np.zeros(20),np.ones(7)].astype(bool),
           'no_belief':np.r_[np.ones(58),np.zeros(7)].astype(bool),
           'clock_only':np.r_[np.ones(6),np.zeros(59)].astype(bool),
           'clock_liquidity':np.r_[np.ones(12),np.zeros(53)].astype(bool),
           'constant':np.zeros(65,bool)}
    for name,keep in masks.items():
        x=np.zeros((H*4,65));x[ids]=base*keep[None]
        method='uniform'if name=='constant'else'nearest16'
        v,_,_=fit(x.reshape(H,4,65),present,Y,train,method,False);scores[name]=v.reshape(-1,2)[ids]
    source=np.load(Path(cfg['dense'])/'selected_heads.npz',allow_pickle=False)
    assert np.array_equal(scores['primary'],source['dense_first65/nearest16/nominal/0'])
    gradient=json.loads((Path(cfg['gradient'])/'results.json').read_bytes())
    gs=np.load(Path(cfg['gradient'])/'selected_heads.npz',allow_pickle=False);assert np.array_equal(gs['ix'],ids)
    for choice,name in gradient['selected'].items():
        if choice.endswith('_utility'):
            scores['gradient_'+choice]=np.zeros((len(ids),2))if name=='wait'else gs[name]
    report={};complete={};pairing={}
    for part in ['C','F']:
        mask=parts==part;dates=np.unique(hd[hp==part]);assert set(np.unique(days[mask]))<=set(dates)
        acts={name:actions(score,ids,mask)for name,score in scores.items()}
        rows={name:daily(act,pay,ids,days,dates)for name,act in acts.items()}
        complete[part]={}
        for name,values in rows.items():
            existing=policy(acts[name],pay,ids,days,mask);g=existing[5]
            observed=values.sum(0)
            assert np.allclose(observed[:4],[g['cash'],g['lo'],g['hi'],g['missing']],atol=1.e-12)
            complete[part][name]=dict(action_sha=sha(acts[name].tobytes()),stress_passes=sum(z['passed']for z in existing),
                nominal=g,by_day=[dict(date=str(d),observed_cash=float(v[0]),lower=float(v[1]),upper=float(v[2]),
                    missing=int(v[3]),call=int(v[4]),put=int(v[5]))for d,v in zip(dates,values,strict=True)])
        rng=np.random.default_rng(18121461);n=len(dates);starts=rng.integers(0,n,size=(20000,(n+1)//2))
        index=np.stack([starts,(starts+1)%n],axis=-1).reshape(20000,-1)[:,:n]
        pairing[part]={}
        for name,v in rows.items():
            if name=='primary':continue
            difference=np.column_stack([rows['primary'][:,1]-v[:,2],rows['primary'][:,2]-v[:,1]])
            # Identical trades share exactly the same unknown outcome; cancel it.
            matched=(acts['primary']!=0)&(acts['primary']==acts[name])&~np.isfinite(pay[:,1,0])
            for i in np.where(matched)[0]:
                j=int(np.searchsorted(dates,days[i]));bound=8*G**int(ids[i]%4)
                difference[j,0]+=bound;difference[j,1]-=bound
            assert np.all(difference[:,0]<=difference[:,1]+1.e-12)
            bootstrap=difference[index].mean(1)
            pairing[part][name]=dict(mean_lower=float(difference[:,0].mean()),mean_upper=float(difference[:,1].mean()),
                interval_95=[float(np.quantile(bootstrap[:,0],.025)),float(np.quantile(bootstrap[:,1],.975))],
                days=[dict(date=str(d),lower=float(z[0]),upper=float(z[1]))for d,z in zip(dates,difference,strict=True)],
                identical_missing_trades_cancelled=int(matched.sum()))
    result=dict(source=SOURCE,primary='dense_first65/nearest16/nominal/0',bootstrap=dict(draws=20000,block_dates=2,seed=18121461,
         interpretation='descriptive conditional retrospective archive; repeated selection/exposure prevents independent confirmation'),
         results=complete,paired_primary_minus_control=pairing)
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700)
    blob=json.dumps(result,separators=(',',':'),allow_nan=False).encode();(out/'paired.json').write_bytes(blob)
    print('RESULT',sha(blob),base64.b64encode(zlib.compress(blob,9)).decode())

if __name__=='__main__':main()
