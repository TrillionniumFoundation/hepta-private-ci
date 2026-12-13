"""Re-evaluate all archived refined parameters. No optimisation of these parameters here."""
from review import (compile_cpp, build, read, infer, by_region, posterior, sha, HERE,
                     STUDY, LOW, HIGH, NAMES, LN2, Path, np, logsumexp, sys, json)

def check_metric(target,loss):
    report=by_region(loss)
    dev=max(abs(target['bits']-report['bits_per_byte']),
            float(np.max(abs(np.array(target['by_region'])-report['regions']))))
    assert dev<1e-10,dev
    return report,dev

def check_linear(X,kind,P):
    e,g=X
    B=len(e)
    logs=np.log(e)
    if kind=='static': logs=logs.sum(axis=1)
    else: logs=logs.reshape(-1,5)
    selector=g.ravel() if kind=='bucket' else np.zeros(len(logs),dtype=int)
    loss=np.full(len(logs),np.nan)
    bounds=[]
    assert np.max(abs(P.sum(axis=1)-1))<1e-12 and P.min()>=0
    for i,p in enumerate(P):
        sel=selector==i
        L=logs[sel]
        z=logsumexp(L,b=p,axis=1)
        loss[sel]=-z
        # Direct log-domain ratio. Avoid an underflow floor or a per-block product.
        grad=np.mean(np.exp(L-z[:,None]),axis=0,dtype=np.longdouble)
        bounds.append(float((grad.max()-p@grad)/(64 if kind=='static' else 1)))
    assert np.isfinite(loss).all()
    return loss.reshape(B,-1).sum(axis=1),max(bounds)

def switch_slope(s,n,pi,f,lo,hi,constant):
    # Maximal directional derivative of log likelihood on simplex × box.
    g=s[:5]/pi
    hazard=s[5:11]/f-s[11:17]/(1-f)
    if constant: hazard=hazard.sum(keepdims=True); f=f[:1]
    support=np.where(hazard>0,hi,lo)
    bound=(g.max()-pi@g+hazard@(support-f))/(n*64)
    return float(bound)

def matched_em(data,kind,steps,lo,hi):
    pi=np.full(5,.2); f=np.full(6,.25)
    wait=kind!='no_wait'
    for j in range(steps):
        L,s,_=infer(data['cal'],pi,f,wait)
        if j==steps-1: break
        pi=s[:5]/sum(s[:5])
        r=s[5:11]; total=r+s[11:17]
        f=np.clip(np.full(6,r.sum()/total.sum()) if kind=='constant' else r/total,lo,hi)
    T=infer(data['test'],pi,f,wait)[0]
    return dict(cal=float(L.mean()/64/LN2),test=float(T.mean()/64/LN2))

def verify_all(D):
    archive=json.loads((STUDY/'REFINE.json').read_bytes())
    assert sha(STUDY/'refine.py')==archive['source']
    fixed=json.loads((STUDY/'EXCHANGE.json').read_bytes())
    targets=dict(**archive['scores'],byte_exchange=fixed)
    records={}; scores={}; n=0; peak=0.; pe=0.; ps=0.
    for key,r in targets.items():
        part,kind=key.split('_',1)
        data={k:(x,b if part=='byte' else u) for k,(x,b,u) in D.items()}
        rows='runs' in r
        all_rows=r['runs'] if rows else [r]
        if rows:
            assert [v['start'] for v in all_rows]==[0,1,2]
            assert r['choice']==np.argmin([v['cal']['bits'] for v in all_rows])
        rec=[]
        for idx,item in enumerate(all_rows):
            one={}; z={}
            if rows:
                pi,f=np.array(item['pi']),np.array(item['f'])
                lo,hi=(.0001,.9999) if kind=='relaxed' else (LOW,HIGH)
                assert pi.min()>=1e-10-1e-12 and f.min()>=lo-1e-12 and f.max()<=hi+1e-12
                w=f[:1] if kind=='constant' else f
                if kind=='constant': assert (w[0]==f).all()
                one['active_hazards']=int(sum((w-lo<1e-9)|(hi-w<1e-9)))
                one['pi_floor']=int(sum(pi<1.01e-10))
            for k,X in data.items():
                if rows:
                    L,s,_=infer(X,pi,f,kind!='no_wait')
                    if k=='cal':
                        bound=switch_slope(s,len(L),pi,f,lo,hi,kind=='constant')
                        ps=max(ps,abs(bound-item['stationarity']))
                        one['stationarity']=bound
                    if k=='test':
                        d=posterior(s,len(L))
                        one['identity_change']=d['identity_change_per_transition']
                        one['draw_rate']=d['reset_per_transition']
                else:
                    P=np.atleast_2d(item['p'])
                    L,gap=check_linear(X,'static' if kind=='exchange' else kind,P)
                    if k=='cal':
                        one['calibration_gap']=gap
                        one['certificate_below_1e-8']=bool(gap<1e-8)
                        assert np.isclose(gap,item['gap'],rtol=1e-8,atol=1e-10)
                        assert (gap>=1e-8)==(key=='byte_static')
                report,err=check_metric(item[k],L)
                peak=max(peak,err); n+=40
                one[k]=report['bits_per_byte']
                z[k]=np.array(report['regions'])
            if rows and idx==0:
                me=matched_em(data,kind,item['evaluations'],lo,hi)
                one['em_same_calibration_calls']=me
                pe=max(pe,max(abs(v-item['paired_em'][k]) for k,v in me.items()))
            if idx==r.get('choice',0): scores[key]=z
            rec.append(one)
        records[key]=dict(chosen=r.get('choice',0),runs=rec)
        print(key,rec[records[key]['chosen']]['test'],flush=True)
    assert ps<1e-9 and pe<1e-9,(ps,pe)
    summary={}
    for scheme in ['byte','context']:
        refs=[scheme+'_no_wait',scheme+'_relaxed',scheme+'_bucket','byte_exchange','WB_4']
        key=scheme+'_physical'
        for split in ['valid','test']:
            T=-np.log(D[split][0][:,:,4]).sum(axis=1)
            wb=by_region(T)
            def get(k):
                if k=='WB_4': return wb['bits_per_byte'],np.array(wb['regions'])
                r=records[k]
                return r['runs'][r['chosen']][split],scores[k][split]
            y,regions=get(key)
            summary[key+'_'+split]={}
            for ref in refs:
                q,a=get(ref)
                diff=regions-a
                summary[key+'_'+split][ref]=dict(delta_bpb=y-q,regions_lower=int(sum(diff<0)),
                    min_max_region_delta=[float(diff.min()),float(diff.max())])
    return dict(archive_sha256={f:sha(STUDY/f) for f in ('REFINE.json','EXCHANGE.json')},
                region_scores_checked=n,peak_bpb_error=peak,peak_stationarity_error=ps,
                peak_paired_em_bpb_error=pe,records=records,physical_minus_reference=summary)

def extra(train,pieces):
    # Separate, post hoc resource allocation control using all training bytes.
    all_train=np.r_[train,pieces['cal']]
    d,inputs=build(all_train,{k:pieces[k] for k in ('valid','test')})
    m={k:{name:by_region(-np.log(x[0][:,:,i]).sum(axis=1)) for i,name in enumerate(NAMES)} for k,x in d.items()}
    return dict(inputs=inputs,metrics=m)

if __name__=='__main__':
    compile_cpp()
    train,pieces=read(Path(sys.argv[1]))
    r=verify_all(build(train,pieces)[0])
    print({k:v for k,v in r.items() if k.startswith('peak')},flush=True)
    r['all_train_dictionary']=extra(train,pieces)
    (HERE/'EXTENDED.json').write_text(json.dumps(r,allow_nan=False,indent=2)+'\n')

