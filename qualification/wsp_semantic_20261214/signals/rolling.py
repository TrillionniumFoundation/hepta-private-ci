"""Prequential conditional laws with fixed temporal discount and no gradients."""
import sys,io,json,base64,zlib,time
from pathlib import Path
import numpy as np
from run import SOURCE,sha,target,G,choose_action,policy
from kernel import kernel,fit
from paired import actions,daily

def adaptive(hx,hp,hy,qx,qp,decay):
    value=np.zeros((len(hx),4));weights=[]
    for j in range(4):
        k=kernel(hx[:,j],hx[:,j],hp[:,j],hp[:,j],'nearest16')*decay[None]
        k/=k.sum(1,keepdims=True);weights.append(k)
    for j in range(3,-1,-1):
        r=weights[j]@hy[:,j]
        wait=G*(weights[j]@value[:,j+1])if j<3 else np.zeros(len(hx))
        value[:,j]=np.maximum(wait,np.where(hp[:,j],r.max(1),-np.inf))
    advantage=np.zeros((len(qx),4,2));effective=[]
    for j in range(4):
        k=kernel(qx[:,j],hx[:,j],qp[:,j],hp[:,j],'nearest16')*decay[None]
        k/=k.sum(1,keepdims=True)
        r=k@hy[:,j];wait=G*(k@value[:,j+1])if j<3 else np.zeros(len(qx))
        advantage[:,j]=r-wait[:,None]
        effective.extend((1/np.sum(k*k,axis=1)).tolist())
    assert value.min()>=0 and value.max()<=4+1.e-12
    return advantage,dict(effective_n_quantiles=np.quantile(effective,[0,.5,1]).tolist(),max_value=float(value.max()))

def main():
    cfg=json.load(sys.stdin);blob=(Path(cfg['workspace'])/'private.npz').read_bytes();assert sha(blob)==SOURCE
    a=np.load(io.BytesIO(blob),allow_pickle=False);ids=a['ix'];parts=a['part'];days=a['day'];anchors=a['anchor'];pay=a['pay']
    data=Path(cfg['representations']).read_bytes();assert sha(data)=='0e6eb92ea6da2e691e72df316f99b350f83a7f0d09c92a182e9f615754d6522a'
    reps=np.load(io.BytesIO(data),allow_pickle=False);X=reps['dense_first65']
    blob=(Path(cfg['cache'])/'merged/merged.json').read_bytes();assert sha(blob)=='8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'
    md=json.loads(blob);hp=np.array([r['part']for r in md['days']]);hd=np.array([r['day']for r in md['days']]);H=len(hp)
    dates_int=hd.astype('datetime64[D]').astype(int)
    present=np.zeros((H,4),bool);present.ravel()[ids]=True
    x=np.zeros((H*4,X.shape[1]));x[ids]=X;x=x.reshape(H,4,-1)
    Y=np.full((H*4,2),-4.);Y[ids]=target(pay,'nominal');Y=Y.reshape(H,4,2)
    static,_,_=fit(x,present,Y,hp=='B','nearest16');static=static.reshape(-1,2)[ids]
    saved=np.load(Path(cfg['dense'])/'selected_heads.npz',allow_pickle=False)
    assert np.array_equal(static,saved['dense_first65/nearest16/nominal/0'])
    C=parts=='C';F=parts=='F';last_c=int(anchors[C].max()+311000);first_f=int(anchors[F].min())
    assert last_c<first_f
    scores={k:np.zeros((len(ids),2))for k in ['ema2','ema10','all_past']};scores['static']=static
    audit=[];time_start=time.perf_counter()
    def run_date(day,keys,stage):
        history=hd<day;query=(hd==day)&(hp==stage);rowhist=days<day;rowquery=(days==day)&(parts==stage)
        if stage=='C':assert not np.any(rowhist&(parts=='F'))
        if not rowquery.any():
            cutoff=int(np.datetime64(day,'ms').astype(int))
            assert int(anchors[rowhist].max()+311000)<cutoff
            audit.append(dict(date=str(day),stage=stage,history_hours=int(history.sum()),
                history_inputs=int(rowhist.sum()),latest_source_date=str(max(hd[history])),
                status='no_valid_input_force_wait',models={}))
            return
        assert int(anchors[rowhist].max()+311000)<int(anchors[rowquery].min())
        qhours=np.where(query)[0];qh={int(h):j for j,h in enumerate(qhours)}
        rowind=np.where(rowquery)[0]
        age=np.datetime64(day,'D').astype(int)-dates_int[history]
        assert age.min()>=1
        record=dict(date=str(day),stage=stage,history_hours=int(history.sum()),history_inputs=int(rowhist.sum()),latest_source_date=str(max(hd[history])),models={})
        for key in keys:
            if key=='static' or key=='wait':continue
            half={'ema2':2.,'ema10':10.,'all_past':np.inf}[key]
            decay=np.exp2(-age/half);v,stats=adaptive(x[history],present[history],Y[history],x[query],present[query],decay)
            for i in rowind:scores[key][i]=v[qh[int(ids[i]//4)],int(ids[i]%4)]
            record['models'][key]=stats
        audit.append(record)
    for day in np.unique(hd[hp=='C']):run_date(day,['ema2','ema10','all_past'],'C')
    c_scores={key:policy(choose_action(value,ids,C),pay,ids,days,C)for key,value in scores.items()}
    chosen=max(c_scores,key=lambda key:c_scores[key][5]['lo'])
    if c_scores[chosen][5]['lo']<=0:chosen='wait'
    frozen=sha(json.dumps({'selection':chosen,'C':c_scores},sort_keys=True,separators=(',',':')).encode())
    scores['wait']=np.zeros((len(ids),2))
    evaluate=sorted({chosen,'static','all_past','wait'})
    for day in np.unique(hd[hp=='F']):run_date(day,evaluate,'F')
    # Shared final C/F date uses separate C/F rows and the identical prior-date law.
    assert chosen==('wait'if max(v[5]['lo']for v in c_scores.values())<=0 else max(c_scores,key=lambda key:c_scores[key][5]['lo']))
    results={};differences={}
    for part,mask in [('F',F),('later',F&(days>max(days[C])))]:
        assigned=(hp=='F')&((hd>max(days[C]))if part=='later'else np.ones(H,bool))
        dates=np.unique(hd[assigned]);n=len(dates);acts={k:actions(scores[k],ids,mask)for k in evaluate}
        values={k:daily(v,pay,ids,days,dates)for k,v in acts.items()}
        results[part]={}
        for key in evaluate:
            st=policy(acts[key],pay,ids,days,mask)
            results[part][key]=dict(policy=st,action_sha=sha(acts[key].tobytes()),
                by_day=[dict(date=str(d),cash=float(v[0]),lo=float(v[1]),hi=float(v[2]),missing=int(v[3]))for d,v in zip(dates,values[key],strict=True)])
        rng=np.random.default_rng(18121461);starts=rng.integers(0,n,size=(20000,(n+1)//2));ind=np.stack([starts,(starts+1)%n],axis=-1).reshape(20000,-1)[:,:n]
        differences[part]={}
        for baseline in ['static','wait']:
            delta=np.column_stack([values[chosen][:,1]-values[baseline][:,2],values[chosen][:,2]-values[baseline][:,1]])
            same=(acts[chosen]!=0)&(acts[chosen]==acts[baseline])&~np.isfinite(pay[:,1,0])
            for i in np.where(same)[0]:
                j=np.searchsorted(dates,days[i]);bound=8*G**int(ids[i]%4);delta[j]+=[bound,-bound]
            b=delta[ind].mean(1)
            differences[part][baseline]=dict(mean_lower=float(delta[:,0].mean()),mean_upper=float(delta[:,1].mean()),
                interval_95=[float(np.quantile(b[:,0],.025)),float(np.quantile(b[:,1],.975))])
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700)
    np.savez(out/'heads.npz',ix=ids,**{k:scores[k]for k in evaluate})
    result=dict(source=SOURCE,selection=chosen,c_choice_sha=frozen,calibration=c_scores,results=results,
        paired_selected_minus_baseline=differences,timing_audit=audit,c_endpoint_to_f_anchor_ms=first_f-last_c,
        elapsed_seconds=time.perf_counter()-time_start,interpretation='reused retrospective archive, no independent confirmation')
    blob=json.dumps(result,separators=(',',':'),allow_nan=False).encode();(out/'rolling.json').write_bytes(blob)
    print('RESULT',sha(blob),base64.b64encode(zlib.compress(blob,9)).decode())

if __name__=='__main__':main()
