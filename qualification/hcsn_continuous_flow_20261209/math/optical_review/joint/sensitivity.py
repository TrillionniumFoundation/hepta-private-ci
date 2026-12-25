"""Post hoc numerical diagnostic for R17 warm-start solver residuals."""
from independent import (os,json,np,HERE,STUDY,INPUT,load_digits,sha,centers,radial,
                         normalize,optimal,Adam,gradients,peak,digest,objective)

def trace(x,t,xt,b,p0,w0,zero,other_order=False):
    P=p0.copy(); W=w0.copy()
    O=Adam(P,.01); V=Adam(W,.002)
    record={}
    for i in range(1,201):
        H=radial(x,P)
        Z,mean,S=normalize(H)
        gp,gw=gradients(x,P,H,Z,S,W,t)
        raw=gw.copy()
        if i==1:
            if other_order:
                gw=(2./len(x))*(Z.T@(Z@W-t))+.002*W
            if zero:
                gw=np.zeros_like(gw)
            record['raw_residual']=peak(raw)
            record['actual_residual']=peak(gw)
        O.move(P,gp,i)
        np.clip(P,-1.,1.,out=P)
        V.move(W,gw,i)
        if i==1:
            record['first_weight_delta']=peak(W-w0)
        if i in (10,50,200):
            Z,m,s=normalize(radial(x,P))
            pred=((radial(xt,P)-m)/s@W+b).argmax(1).astype('u1')
            record[str(i)]=[objective(Z,W,t),digest(pred)]
    return record
def main():
    os.sched_setaffinity(0,{2})
    X,Y=load_digits(return_X_y=True)
    assert sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())==INPUT
    X=X/8.-1.
    local=json.loads((HERE/'CPU.json').read_bytes())['folds']
    device=json.loads((STUDY/'JOINT_GPU.json').read_bytes())['folds']
    out=[]
    for j,a in enumerate(local):
        g=device[j]
        seed=a['seed']
        idx=np.arange(a['start'],a['start']+a['n'])
        keep=np.delete(np.arange(len(Y)),idx)
        x=X[keep]; y=Y[keep]; T=2*np.eye(10)[y]-1
        b=T.mean(0);t=T-b
        p=centers(x,y,seed)
        Z=normalize(radial(x,p))[0]
        qr=optimal(Z,t)
        normal=np.linalg.solve(Z.T@Z+.001*len(x)*np.eye(50),Z.T@t)
        trials=[('qr',qr,False,False),('normal',normal,False,False),('qr_zero',qr,True,False),
                ('normal_zero',normal,True,False),('qr_reorder',qr,False,True)]
        d=dict(seed=seed,start=a['start'],initial_w_disagreement=peak(qr-normal))
        rec={}
        for name,W,zero,reorder in trials:
            q=trace(x,t,X[idx],b,p,W,zero,reorder)
            for step in ('10','50','200'):
                l=a['models']['warm'+step]
                if name=='qr':assert q[step][0]==l['loss'] and q[step][1]==l['sha']
            rec[name]=q
        d['first_deltas']={name:t0['first_weight_delta'] for name,t0 in rec.items()}
        d['qr_gradient']=rec['qr']['actual_residual']
        d['normal_gradient']=rec['normal']['actual_residual']
        d['steps']={}
        for step in ('10','50','200'):
            native=g['models']['warm'+step]
            score=lambda name:rec[name][step][0]
            d['steps'][step]=dict(absolute_gpu_qr=abs(native[2]-score('qr')),
              absolute_gpu_normal=abs(native[2]-score('normal')),
              discrepancy_solver=abs(score('normal')-score('qr')),
              discrepancy_solver_zero=abs(score('normal_zero')-score('qr_zero')),
              discrepancy_reordered=abs(score('qr')-score('qr_reorder')),
              discrepancy_qr_reset=abs(score('qr')-score('qr_zero')),
              changed_hashes=sum(z[step][1]!=native[4] for z in rec.values()))
        out.append(d)
        print(seed,d['start'],d['steps']['200'],flush=True)
    summary={}
    for step in ('10','50','200'):
        summary[step]={k:[float(np.median(v)),float(max(v))] for k in out[0]['steps'][step]
              for v in [[r['steps'][step][k] for r in out]]}
    print(summary)
    (HERE/'SENSITIVITY.json').write_text(json.dumps(dict(aggregates_median_max=summary,folds=out),separators=(',',':'),allow_nan=False)+'\n')
if __name__=='__main__':main()

